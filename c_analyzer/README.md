# Phase 1: C analyzer

Command-line tool that reads one or more **standard FASTQ** files and reports
Phred statistics per read, per file and combined.

## Build
```bash
gcc -O2 -Wall -o fastq_quality fastq_quality.c -lm
```
Requires a POSIX system (`getline`, `getopt_long`): macOS, Linux, or WSL on Windows.

## Run
```bash
./fastq_quality -i ../sample_data/test2.fastq -t 30 -u --csv results.csv --filter filtered.fastq
./fastq_quality --help
```

## How it works
1. Open each input file and read four lines at a time with `getline()`.
2. Check that the sequence and quality lines have equal length (otherwise warn and skip).
3. Convert each quality character to `Q = ASCII − 33`.
4. Track min, max, total, low-quality count (Q below the threshold) and the set of unique characters.
5. Print per-read statistics; add per-file and combined summaries.
6. Optionally write a CSV and a filtered FASTQ (low-quality bases removed from both sequence and quality lines, so lengths stay equal).

## Limitations
Standard FASTQ only; no `.gz`; no FASTR lookup-table decoding. See
[../docs/LIMITATIONS_AND_FUTURE_WORK.md](../docs/LIMITATIONS_AND_FUTURE_WORK.md).
