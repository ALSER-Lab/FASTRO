# FASTQ Quality Analyzer
## Overview

Program reads FASTQ files, extracts quality score lines, converts ASCII quality characters into Phred Q-scores, and calculates quality statistics for sequencing reads.

---

## FASTQ File Structure

A FASTQ file contains four lines per sequencing read:

```text
Line 1: Read Header
Line 2: DNA Sequence
Line 3: Separator (+)
Line 4: Quality Scores
```

Example:

```text
@M01368:85:000000000-A6LPR:1:1101:13854:1938 1:N:0:1
GATCGGAAGAGCACACGTCTGAACTCCAGTCACATGTAATCTCGTATGCCGTCTTCTGCTTG
+
DDDDDHIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIII
```

The program focuses on the fourth line, which contains the quality scores.

---

## How Quality Scores Work

FASTQ quality scores are stored as ASCII characters.

The program converts each character into a Q-score using:

```text
Q-score = ASCII Value - 33
```

Example:

```text
Character | ASCII | Q-score
D         | 68    | 35
H         | 72    | 39
I         | 73    | 40
```

Higher Q-scores indicate higher sequencing quality.

---

## Features

Program can:

* Read FASTQ files
* Convert ASCII characters to Q-scores
* Calculate quality statistics for each read
* Calculate quality statistics for the entire file
* Identify unique quality characters
* Calculate quality accuracy percentages
* Count low-quality bases below a threshold
* Export results to a CSV file
* Generate a filtered FASTQ file
* Support command-line options

---

## Statistics Reported Per Read

For each read, program reports:

* Read Header
* Read Length
* Minimum Q-score
* Maximum Q-score
* Q-score Range
* Average Q-score
* Average Accuracy Percentage
* Low-quality Base Count
* Low-quality Percentage
* Unique Quality Characters

Example:

```text
========== Read 1 ==========
Header: @M01368:85:000000000-A6LPR:1:1101:13854:1938 1:N:0:1
Read Length: 62 bases
Minimum Q-score: 35
Maximum Q-score: 40
Range of Q-scores: 35 - 40
Average Q-score: 39.58
Average Accuracy: 99.9874%
Low-quality bases below Q30: 0
Low-quality percentage: 0.00%
Unique quality characters in this read: D H I
  Character: D | ASCII: 68 | Q-score: 35 | Quality Rate: 99.9684%
  Character: H | ASCII: 72 | Q-score: 39 | Quality Rate: 99.9874%
  Character: I | ASCII: 73 | Q-score: 40 | Quality Rate: 99.9900%
```

---

## File Summary

After processing all reads, the program reports:

* Total Reads
* Total Bases Analyzed
* File Minimum Q-score
* File Maximum Q-score
* File Q-score Range
* File Average Q-score
* File Average Accuracy
* Total Low-quality Bases
* Low-quality Percentage
* Unique Quality Characters

Example:

```text
========== FASTQ FILE SUMMARY ==========
Total Reads: 5
Total Bases Analyzed: 310
File Minimum Q-score: 35
File Maximum Q-score: 40
File Q-score Range: 35 - 40
File Average Q-score: 39.58
File Average Accuracy: 99.9874%
Total Low-quality Bases Below Q30: 0
Low-quality Percentage: 0.00%

========== UNIQUE QUALITY CHARACTERS IN FILE ==========
Character: D | ASCII: 68 | Q-score: 35 | Quality Rate: 99.9684%
Character: H | ASCII: 72 | Q-score: 39 | Quality Rate: 99.9874%
Character: I | ASCII: 73 | Q-score: 40 | Quality Rate: 99.9900%

CSV report created: results.csv
Filtered FASTQ file created: filtered.fastq
```

---

## Command-Line Options

```text
Option  | Description
-i      | Input FASTQ file
-t      | Quality threshold (default Q30)
-u      | Print unique quality characters per read
-csv    | Save results to CSV
-filter | Create a filtered FASTQ file
```

---

## Compilation

Compile the program in terminal using:

```bash
gcc fastq_quality_v3.c -o fastq_quality_v3 -lm
```

---

## Running the Program

### Basic Analysis

```bash
./fastq_quality_v3 -i data/illumina.fastq
```

### Show Unique Characters

```bash
./fastq_quality_v3 -i data/illumina.fastq -u
```

### Export Results to CSV

```bash
./fastq_quality_v3 -i data/illumina.fastq -csv results.csv
```

### Generate Filtered FASTQ File

```bash
./fastq_quality_v3 -i data/illumina.fastq -filter filtered.fastq
```

### Run All Features

```bash
./fastq_quality_v3 -i data/illumina.fastq -t 30 -u -csv results.csv -filter filtered.fastq
```

---

## Output Files

### CSV Report

The CSV file contains:

* Read Number
* Read Length
* Min Q-score
* Max Q-score
* Average Q-score
* Average Accuracy
* Low Quality Count
* Low Quality Percentage
* Unique Characters

### Filtered FASTQ File

When filtering is enabled, program creates a new FASTQ file that removes bases with Q-scores below the selected threshold.

---

## Author

Dulce Osorio

FASTRO

