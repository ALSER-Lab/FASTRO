import os
import gzip
import io
import tempfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lut_utils import QualityLUT

# The FASTR LUT file must sit next to this script (bundled with the app).
LUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dummy_lut.txt")


@st.cache_resource(show_spinner=False)
def get_lut() -> Optional[QualityLUT]:
    """Load the FASTR quality LUT once and cache it. Returns None (with
    a Streamlit error shown once) if the LUT file isn't bundled with the app."""
    try:
        return QualityLUT.load(LUT_PATH)
    except (FileNotFoundError, ValueError) as e:
        st.error(
            f"Could not load the FASTR quality LUT ('{LUT_PATH}'): {e}. "
            "FASTR files cannot be decoded correctly without it."
        )
        return None


def detect_file_format(filename: str) -> str:
    """Guess file format from its extension (ignoring a trailing .gz)."""
    name = filename[:-3] if filename.endswith(".gz") else filename
    ext = os.path.splitext(name)[1].lower()
    if ext == ".fastr":
        return "fastr"
    return "fastq"  # default: standard Phred+33 FASTQ/FASTA-like files


# PART 1: PARSING ENGINE
def qscore_to_accuracy(qscore: float) -> float:
    """Convert a Phred quality score to a percentage accuracy (0-100)."""
    return 100.0 * (1.0 - 10.0 ** (-qscore / 10.0))


def open_maybe_gzip(path: str):
    """Open a file transparently, whether or not it's gzip-compressed,
    so .fastq, .fastr, .fasta, and their .gz versions all just work."""
    if path.endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


@dataclass
class ReadStats:
    """Per-read statistics - one row per FASTQ record."""
    file: str
    read_num: int
    header: str
    length: int
    min_q: int
    max_q: int
    avg_q: float
    avg_accuracy: float
    low_quality_count: int
    low_quality_pct: float
    unique_chars: str


@dataclass
class FileStats:
    """Aggregated statistics for one whole file."""
    file: str
    file_format: str = "fastq"
    read_count: int = 0
    total_bases: int = 0
    total_low_quality: int = 0
    total_qscore: int = 0
    min_qscore: int = 999
    max_qscore: int = -1
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, str] = field(default_factory=dict)
    # position (0-based) -> list of qscores at that position, across all reads
    per_position_qscores: Dict[int, List[int]] = field(default_factory=dict)

    @property
    def avg_qscore(self) -> Optional[float]:
        if self.total_bases == 0:
            return None
        return self.total_qscore / self.total_bases

    @property
    def avg_accuracy(self) -> Optional[float]:
        avg = self.avg_qscore
        return None if avg is None else qscore_to_accuracy(avg)

    @property
    def low_quality_pct(self) -> Optional[float]:
        if self.total_bases == 0:
            return None
        return (self.total_low_quality / self.total_bases) * 100.0


def decode_quality_line(seq: str, qual: str, use_lut: bool,
                         lut: Optional[QualityLUT]) -> List[int]:
    """Turn a raw quality-line string into a list of real Phred scores."""
    if use_lut:
        if lut is None:
            raise ValueError("LUT decoding required but no LUT is loaded")
        scores = []
        for base, qch in zip(seq, qual):
            stored = ord(qch) - 33
            is_n = (base.upper() == "N")
            scores.append(lut.decode(stored, is_n_base=is_n))
        return scores
    # Standard Phred+33: the quality char IS the Phred score.
    return [ord(c) - 33 for c in qual]


def parse_fastr_metadata(header_line: str) -> Optional[tuple]:
    """Parse one '#KEY=VALUE' metadata line from a FASTR header block.
    Returns (key, value) or None if the line isn't a KEY=VALUE line
    (e.g. a bare '#' separator line)."""
    content = header_line.rstrip("\n")[1:]  # drop leading '#'
    if "=" in content:
        key, _, value = content.partition("=")
        return key.strip(), value.strip()
    return None


def parse_fastq_file(path: str, threshold: int = 30,
                      file_format: str = "fastq",
                      lut: Optional[QualityLUT] = None):
    """Parse a single FASTQ or FASTR file.
    Returns (list[ReadStats], FileStats). Malformed records are skipped
    with a warning instead of crashing the whole analysis.

    FASTR files start with a '#KEY=VALUE' metadata header block (run
    info, instrument, etc.) before the actual 4-line read records --
    that block is parsed into fstats.metadata and skipped. Whether the
    quality lines that follow are LUT-compressed or plain Phred+33 is
    inferred from the '#QUAL_SCALE=' metadata field: non-empty means
    "apply the LUT", empty/absent means plain Phred+33 (matching the
    sample FASTR data this was built against)."""
    reads: List[ReadStats] = []
    fstats = FileStats(file=os.path.basename(path), file_format=file_format)

    with open_maybe_gzip(path) as f:
        header = f.readline()

        if file_format == "fastr":
            while header and header.startswith("#"):
                parsed = parse_fastr_metadata(header)
                if parsed:
                    key, value = parsed
                    fstats.metadata[key] = value
                header = f.readline()

        use_lut = (file_format == "fastr"
                   and fstats.metadata.get("QUAL_SCALE", "").strip() != "")

        read_num = 0
        while header:
            seq = f.readline()
            plus = f.readline()
            qual = f.readline()
            read_num += 1

            if not seq or not plus or not qual:
                fstats.warnings.append(f"Read {read_num}: file ends mid-record; stopping.")
                break

            header_s, seq, qual = header.strip(), seq.strip(), qual.strip()

            if len(seq) != len(qual):
                fstats.warnings.append(
                    f"Read {read_num}: sequence length ({len(seq)}) != "
                    f"quality length ({len(qual)}); skipped.")
                header = f.readline()
                continue

            length = len(qual)
            if length == 0:
                fstats.warnings.append(f"Read {read_num}: empty read; skipped.")
                header = f.readline()
                continue

            try:
                qscores = decode_quality_line(seq, qual, use_lut, lut)
            except ValueError as e:
                fstats.warnings.append(f"Read {read_num}: {e}; skipped.")
                header = f.readline()
                continue

            min_q, max_q = min(qscores), max(qscores)
            avg_q = sum(qscores) / length
            low_q_count = sum(1 for q in qscores if q < threshold)

            for i, q in enumerate(qscores):
                fstats.per_position_qscores.setdefault(i, []).append(q)

            fstats.read_count += 1
            fstats.total_bases += length
            fstats.total_low_quality += low_q_count
            fstats.total_qscore += sum(qscores)
            fstats.min_qscore = min(fstats.min_qscore, min_q)
            fstats.max_qscore = max(fstats.max_qscore, max_q)

            reads.append(ReadStats(
                file=fstats.file, read_num=read_num, header=header_s, length=length,
                min_q=min_q, max_q=max_q, avg_q=round(avg_q, 2),
                avg_accuracy=round(qscore_to_accuracy(avg_q), 4),
                low_quality_count=low_q_count,
                low_quality_pct=round((low_q_count / length) * 100.0, 2),
                unique_chars="".join(sorted(set(qual))),
            ))

            header = f.readline()

    return reads, fstats


def write_filtered_fastq(path_in: str, path_out: str, threshold: int,
                          file_format: str = "fastq",
                          lut: Optional[QualityLUT] = None) -> int:
    """Write a new file with bases below `threshold` removed from both
    the sequence and quality lines. Returns number of reads written.
    Works on real Phred scores -- for FASTR input, quality characters
    are decoded (plain or via the LUT, depending on QUAL_SCALE) before
    comparing against the threshold. Any FASTR metadata header block is
    copied through unchanged at the top of the output file."""
    written = 0
    with open_maybe_gzip(path_in) as fin, open(path_out, "w") as fout:
        header = fin.readline()
        metadata = {}

        if file_format == "fastr":
            while header and header.startswith("#"):
                fout.write(header)  # preserve the metadata block as-is
                parsed = parse_fastr_metadata(header)
                if parsed:
                    key, value = parsed
                    metadata[key] = value
                header = fin.readline()

        use_lut = (file_format == "fastr"
                   and metadata.get("QUAL_SCALE", "").strip() != "")

        while header:
            seq, plus, qual = fin.readline(), fin.readline(), fin.readline()
            if not qual:
                break
            header, seq, plus, qual = header.strip(), seq.strip(), plus.strip(), qual.strip()
            if len(seq) != len(qual) or len(qual) == 0:
                header = fin.readline()
                continue
            try:
                qscores = decode_quality_line(seq, qual, use_lut, lut)
            except ValueError:
                header = fin.readline()
                continue
            keep_seq, keep_qual = [], []
            for base, qch, qscore in zip(seq, qual, qscores):
                if qscore >= threshold:
                    keep_seq.append(base)
                    keep_qual.append(qch)
            fout.write(f"{header}\n{''.join(keep_seq)}\n{plus}\n{''.join(keep_qual)}\n")
            written += 1
            header = fin.readline()
    return written


# PART 2: CHART BUILDERS

def build_per_position_quality_chart(file_stats_by_name, threshold):
    """Classic 'per base sequence quality' chart: mean line + min/max
    shaded band, one trace group per file, plus a threshold line."""
    fig = go.Figure()
    for fname, fstats in file_stats_by_name.items():
        positions = sorted(fstats.per_position_qscores.keys())
        if not positions:
            continue
        means = [sum(fstats.per_position_qscores[p]) / len(fstats.per_position_qscores[p])
                 for p in positions]
        mins = [min(fstats.per_position_qscores[p]) for p in positions]
        maxs = [max(fstats.per_position_qscores[p]) for p in positions]
        x_positions = [p + 1 for p in positions]

        fig.add_trace(go.Scatter(
            x=x_positions + x_positions[::-1], y=maxs + mins[::-1],
            fill="toself", fillcolor="rgba(100,150,220,0.15)",
            line=dict(color="rgba(0,0,0,0)"), hoverinfo="skip",
            showlegend=False, name=f"{fname} (range)",
        ))
        fig.add_trace(go.Scatter(
            x=x_positions, y=means, mode="lines+markers", name=f"{fname} (mean)",
            hovertemplate="Position %{x}<br>Mean Q-score: %{y:.2f}<extra>%{fullData.name}</extra>",
        ))

    fig.add_hline(y=threshold, line_dash="dash", line_color="red",
                  annotation_text=f"Threshold Q{threshold}", annotation_position="top left")
    fig.update_layout(
        title="Per-Base Sequence Quality (mean, shaded band = min/max)",
        xaxis_title="Position in read", yaxis_title="Phred Q-score",
        template="plotly_white", hovermode="x unified",
        legend=dict(orientation="h", y=-0.2),
    )
    return fig


def build_read_avg_quality_histogram(all_reads):
    df = pd.DataFrame([r.__dict__ for r in all_reads])
    fig = go.Figure()
    for fname, group in df.groupby("file"):
        fig.add_trace(go.Histogram(
            x=group["avg_q"], name=fname, opacity=0.65,
            hovertemplate="Avg Q-score: %{x}<br>Reads: %{y}<extra>%{fullData.name}</extra>",
        ))
    fig.update_layout(
        title="Distribution of Per-Read Average Quality",
        xaxis_title="Average Q-score of read", yaxis_title="Number of reads",
        barmode="overlay", template="plotly_white",
    )
    return fig


def build_read_length_histogram(all_reads):
    df = pd.DataFrame([r.__dict__ for r in all_reads])
    fig = go.Figure()
    for fname, group in df.groupby("file"):
        fig.add_trace(go.Histogram(
            x=group["length"], name=fname, opacity=0.65,
            hovertemplate="Length: %{x}<br>Reads: %{y}<extra>%{fullData.name}</extra>",
        ))
    fig.update_layout(
        title="Read Length Distribution",
        xaxis_title="Read length (bases)", yaxis_title="Number of reads",
        barmode="overlay", template="plotly_white",
    )
    return fig


def build_per_file_comparison_chart(file_stats_by_name):
    names = list(file_stats_by_name.keys())
    avg_q = [fs.avg_qscore or 0 for fs in file_stats_by_name.values()]
    low_pct = [fs.low_quality_pct or 0 for fs in file_stats_by_name.values()]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=names, y=avg_q, name="Average Q-score",
                          hovertemplate="%{x}<br>Avg Q-score: %{y:.2f}<extra></extra>"))
    fig.add_trace(go.Bar(x=names, y=low_pct, name="Low-quality % of bases",
                          hovertemplate="%{x}<br>Low-quality: %{y:.2f}%<extra></extra>"))
    fig.update_layout(title="Per-File Comparison", barmode="group",
                      template="plotly_white", yaxis_title="Value")
    return fig



# PART 3: STREAMLIT UI  - the page

st.set_page_config(page_title="FASTQ Quality Analyzer", layout="wide")
st.title("🧬 FASTQ Quality Analyzer")
st.write(
    "Upload one or more FASTQ/fastr files "
    "to get an interactive quality report."
)

with st.sidebar:
    st.header("Settings")
    threshold = st.slider("Low-quality threshold (Q-score)", 0, 60, 30)
    uploaded_files = st.file_uploader(
        "FASTQ / FASTR file(s)",
        type=["fastq", "fq", "fastr", "gz"],
        accept_multiple_files=True,
    )
    st.caption(
        "Files ending in .fastr are decoded through the FASTR quality LUT "
        "(compressed quality values, with N bases assigned a fixed "
        "quality). All other extensions are treated as standard "
        "Phred+33 FASTQ. .gz versions of either are also supported."
    )
    if get_lut() is None:
        st.warning("FASTR LUT failed to load — .fastr files will be skipped.")


@st.cache_data(show_spinner=False)
def analyze_uploaded_files(file_bytes_by_name: dict, threshold: int):
    """Writes each uploaded file's bytes to a temp file (the parser
    works on file paths) and parses it. Cached so Streamlit doesn't
    re-parse on every widget interaction."""
    lut = get_lut()
    all_reads = []
    file_stats_by_name = {}
    with tempfile.TemporaryDirectory() as tmpdir:
        for fname, data in file_bytes_by_name.items():
            tmp_path = os.path.join(tmpdir, fname)
            with open(tmp_path, "wb") as f:
                f.write(data)
            fmt = detect_file_format(fname)
            reads, fstats = parse_fastq_file(tmp_path, threshold, file_format=fmt, lut=lut)
            fstats.file_format = fmt
            all_reads.extend(reads)
            file_stats_by_name[fstats.file] = fstats
    return all_reads, file_stats_by_name


if not uploaded_files:
    st.info("Add files in the sidebar to get started.")
    st.stop()

file_bytes_by_name = {f.name: f.getvalue() for f in uploaded_files}

with st.spinner("Analyzing..."):
    all_reads, file_stats_by_name = analyze_uploaded_files(file_bytes_by_name, threshold)

if not all_reads:
    st.warning("No valid reads were found in the uploaded file(s).")
    st.stop()

total_warnings = sum(len(fs.warnings) for fs in file_stats_by_name.values())
st.success(
    f"Analyzed {len(all_reads)} reads across {len(file_stats_by_name)} file(s)."
    + (f" {total_warnings} warning(s) - malformed reads were skipped." if total_warnings else "")
)


st.subheader("Per-Base Sequence Quality")
st.plotly_chart(build_per_position_quality_chart(file_stats_by_name, threshold),
                use_container_width=True)

col1, col2 = st.columns(2)
with col1:
    st.subheader("Per-Read Average Quality")
    st.plotly_chart(build_read_avg_quality_histogram(all_reads), use_container_width=True)
with col2:
    st.subheader("Read Length Distribution")
    st.plotly_chart(build_read_length_histogram(all_reads), use_container_width=True)

if len(file_stats_by_name) > 1:
    st.subheader("Per-File Comparison")
    st.plotly_chart(build_per_file_comparison_chart(file_stats_by_name), use_container_width=True)

# Per-read data table + CSV export
st.subheader("Per-Read Data")
df = pd.DataFrame([r.__dict__ for r in all_reads])
st.dataframe(df, use_container_width=True, height=300)
st.download_button(
    "⬇️ Download per-read CSV",
    data=df.to_csv(index=False).encode("utf-8"),
    file_name="fastq_results.csv",
    mime="text/csv",
)

# Filtered FASTQ export - one button per uploaded file
st.subheader("Filtered FASTQ Export")
st.write(f"Removes bases below Q{threshold} from both sequence and quality lines.")

with tempfile.TemporaryDirectory() as tmpdir:
    lut = get_lut()
    for fname, data in file_bytes_by_name.items():
        in_path = os.path.join(tmpdir, fname)
        with open(in_path, "wb") as f:
            f.write(data)
        out_path = os.path.join(tmpdir, f"filtered_{fname}")
        fmt = detect_file_format(fname)
        write_filtered_fastq(in_path, out_path, threshold, file_format=fmt, lut=lut)
        with open(out_path, "rb") as f:
            st.download_button(
                f"⬇️ Download filtered_{fname}",
                data=f.read(),
                file_name=f"filtered_{fname}",
                mime="text/plain",
                key=f"filtered_{fname}",
            )