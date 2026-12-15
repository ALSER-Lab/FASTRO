"""
fastq_processor.py

The core FASTQ/FASTR parsing engine, with zero dependencies beyond the
standard library and lut_utils.py. This is the same logic used in the
Streamlit app (desktop_app/App.py), extracted into its
own module so it can be dropped straight into an AWS Lambda deployment
package without needing pandas, plotly, or streamlit installed there.

Public functions:
    detect_file_format(filename) -> "fastq" | "fastr"
    parse_fastr_metadata(header_line) -> (key, value) | None
    decode_quality_line(seq, qual, use_lut, lut) -> list[int]
    parse_fastq_file(path, threshold, file_format, lut) -> (list[ReadStats], FileStats)
    write_filtered_fastq(path_in, path_out, threshold, file_format, lut) -> int
    reads_to_csv_rows(reads) -> list[list[str]]  (header row + data rows)
"""

import os
import gzip
import io
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from lut_utils import QualityLUT


def qscore_to_accuracy(qscore: float) -> float:
    """Convert a Phred quality score to a percentage accuracy (0-100)."""
    return 100.0 * (1.0 - 10.0 ** (-qscore / 10.0))


def open_maybe_gzip(path: str):
    """Open a file transparently, whether or not it's gzip-compressed."""
    if path.endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


def detect_file_format(filename: str) -> str:
    """Guess file format from its extension (ignoring a trailing .gz)."""
    name = filename[:-3] if filename.endswith(".gz") else filename
    ext = os.path.splitext(name)[1].lower()
    if ext == ".fastr":
        return "fastr"
    return "fastq"


def parse_fastr_metadata(header_line: str) -> Optional[tuple]:
    """Parse one '#KEY=VALUE' metadata line from a FASTR header block.
    Returns (key, value) or None for a non-KEY=VALUE line (e.g. a bare
    '#' separator line)."""
    content = header_line.rstrip("\n")[1:]  # drop leading '#'
    if "=" in content:
        key, _, value = content.partition("=")
        return key.strip(), value.strip()
    return None


def decode_quality_line(seq: str, qual: str, use_lut: bool,
                         lut: Optional[QualityLUT]) -> List[int]:
    """Turn a raw quality-line string into real Phred scores."""
    if use_lut:
        if lut is None:
            raise ValueError("LUT decoding required but no LUT is loaded")
        scores = []
        for base, qch in zip(seq, qual):
            stored = ord(qch) - 33
            is_n = (base.upper() == "N")
            scores.append(lut.decode(stored, is_n_base=is_n))
        return scores
    return [ord(c) - 33 for c in qual]  # standard Phred+33


@dataclass
class ReadStats:
    """Per-read statistics - one row per FASTQ/FASTR record."""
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


def parse_fastq_file(path: str, threshold: int = 30,
                      file_format: str = "fastq",
                      lut: Optional[QualityLUT] = None):
    """Parse a single FASTQ or FASTR file.
    Returns (list[ReadStats], FileStats). Malformed records are skipped
    with a warning instead of crashing the whole analysis.

    FASTR files start with a '#KEY=VALUE' metadata header block before
    the actual 4-line read records -- that block is parsed into
    fstats.metadata and skipped. Whether the quality lines that follow
    are LUT-compressed or plain Phred+33 is inferred from the
    '#QUAL_SCALE=' metadata field: non-empty means "apply the LUT",
    empty/absent means plain Phred+33."""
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
    Any FASTR metadata header block is copied through unchanged."""
    written = 0
    with open_maybe_gzip(path_in) as fin, open(path_out, "w") as fout:
        header = fin.readline()
        metadata = {}

        if file_format == "fastr":
            while header and header.startswith("#"):
                fout.write(header)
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


def reads_to_csv_rows(reads: List[ReadStats]) -> List[List[str]]:
    """Convert ReadStats objects into CSV rows (header row + data rows),
    with no dependency on pandas -- just the stdlib csv module upstream."""
    # snake_case on purpose: no spaces/hyphens, so Glue/Athena/Power BI can
    # use the column names without quoting.
    header_row = ["file", "read_number", "header", "length", "min_q_score",
                  "max_q_score", "avg_q_score", "avg_accuracy",
                  "low_quality_count", "low_quality_pct", "unique_characters"]
    rows = [header_row]
    for r in reads:
        rows.append([r.file, r.read_num, r.header, r.length, r.min_q, r.max_q,
                     r.avg_q, r.avg_accuracy, r.low_quality_count,
                     r.low_quality_pct, r.unique_chars])
    return rows
