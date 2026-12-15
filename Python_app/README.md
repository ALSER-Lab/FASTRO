# Phase 2: Streamlit app

Interactive quality report in the browser.

## Run
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run App.py
```
Open the address Streamlit prints (usually http://localhost:8501).

## Files
| File | Purpose |
|---|---|
| `App.py` | Parsing, statistics, charts (Plotly) and the Streamlit page |
| `lut_utils.py` | FASTR quality lookup-table loader (`QualityLUT`) |
| `dummy_lut.txt` | Lookup table data (must sit next to `App.py`) |
| `requirements.txt` | `streamlit`, `plotly`, `pandas` |

## Features
- Upload `.fastq`, `.fq`, `.fastr` and gzipped versions (several at once)
- Threshold slider 0–60 (default 30)
- Charts: per-base quality (mean line and min/max band), per-read mean quality histogram, read-length histogram, per-file comparison
- Per-read table and CSV download
- Filtered file download for each upload (low-quality bases removed; FASTR header block is preserved)
- Malformed reads are skipped and counted as warnings instead of stopping the analysis

## FASTR handling
If the file's `#QUAL_SCALE=` field is non-empty, qualities are decoded through
the lookup table; otherwise Phred+33 is used. See
[../docs/DATA_FORMATS.md](../docs/DATA_FORMATS.md).
