# Data Formats and Output Columns

## FASTQ

A text file with four lines per read:

| Line | Content |
|---|---|
| 1 | `@` followed by the read name |
| 2 | The bases (A, C, G, T, sometimes N for "unknown") |
| 3 | `+` (optionally followed by the name again) |
| 4 | One quality character per base |

## Phred+33 quality scores

Each quality character encodes a Phred score **Q**:

```
Q = ASCII code of the character − 33
error probability = 10 ^ (−Q / 10)
accuracy (%)      = 100 × (1 − 10 ^ (−Q / 10))
```

| Character | ASCII | Q | Accuracy |
|---|---:|---:|---:|
| `+` | 43 | 10 | 90 % |
| `5` | 53 | 20 | 99 % |
| `?` | 63 | 30 | 99.9 % |
| `D` | 68 | 35 | 99.9684 % |
| `I` | 73 | 40 | 99.99 % |

A base is **low quality** if its Q is **below** the threshold (default 30);
bases at or above the threshold are kept by the filter.

## FASTR

A FASTR file starts with a header block of `#KEY=VALUE` lines (instrument, run
number, flow cell, etc.), then the usual four-line records. Example header:

```
#MODE=0
#SEQ-TYPE=illumina
#INSTRUMENT=M01368
#QUAL_SCALE=
#
```

Quality characters in a FASTR file may be compressed with a **lookup table
(LUT)**. **Rule used in this project** (inferred from the sample data, so
confirm it against the FASTR specification you are following): if the
`#QUAL_SCALE=` field is **non-empty**, qualities are decoded through the LUT;
if it is empty or missing, normal Phred+33 decoding is used. The sample files in
`sample_data/` have an empty `QUAL_SCALE`, so they use plain Phred+33.

## The lookup table (`dummy_lut.txt`)

- 94 possible Phred values (0–93) map onto 63 storage slots (stored values 0–62).
- Encoding: `stored = min(phred, 62)`.
- Decoding: stored values 0–61 return exactly the original quality; stored value
  62 stands for "62 or higher", so the exact original is lost (lossy at the top).
- `N` bases always decode to a fixed quality of **2**, taken from the file's
  `N` row, regardless of what was stored.
- File format: `N  <phred>` row, then `<phred>  <scaled value 1-63>` rows,
  separated by two spaces; lines starting with `#` are comments.

The standalone program [`tools/fastr_lut.c`](../tools/fastr_lut.c) demonstrates
the encode/decode round trip.

## Output columns (CSV from Python/Lambda, and the Athena table `fastq_db.processed`)

| Column | Meaning |
|---|---|
| `file` | Name of the input file |
| `read_number` | Position of the record in the file (1-based) |
| `header` | The read's name line |
| `length` | Number of bases |
| `min_q_score` / `max_q_score` | Lowest / highest Q in the read |
| `avg_q_score` | Mean Q across the read's bases |
| `avg_accuracy` | Accuracy (%) implied by the mean Q |
| `low_quality_count` | Bases below the threshold |
| `low_quality_pct` | `low_quality_count / length × 100` |
| `unique_characters` | Distinct quality characters in the read |

Column names are `snake_case` on purpose: Athena and Power BI handle them
without quoting. (The C tool's CSV uses different, human-readable headings and
no `header` column; it is not the file Athena reads.)

## File summary JSON (cloud only)

For every upload, Lambda also writes `summaries/<file>.summary.json` with the
file's format, FASTR metadata, read count, total bases, min/max/mean Q, mean
accuracy, low-quality percentage, and any warnings. It lives in a different
folder from the CSVs because **Athena reads every file in a table's folder**; a
JSON file inside `processed/` shows up as junk rows.
