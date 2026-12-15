# Getting Started (for a new user)

This page lists **what you need** for each phase and how to run it. You do not
need all three phases; pick the one that fits your situation.

| I want to... | Use | Needs an AWS account? | Needs a command line? |
|---|---|---|---|
| Quickly analyze files in a terminal | Phase 1, C | No | Yes |
| Explore files with interactive charts | Phase 2, Python app | No | Only to start it |
| Process every upload automatically and query with SQL | Phase 3, cloud | **Yes** | Partly |

## 1. Requirements

### Common to everything
- A computer running Windows, macOS or Linux.
- A copy of this repository (see "Get the code" below).
- Sequencing files in `.fastq`, `.fq`, `.fastr`, or gzipped versions (`.gz`).
  Small examples are in [`sample_data/`](../sample_data/).

### Phase 1: C analyzer
| Requirement | Notes |
|---|---|
| A C compiler (`gcc` or `clang`) | macOS: run `xcode-select --install`. Linux: `sudo apt install build-essential`. Windows: use WSL, or MinGW-w64. |
| POSIX `getline()` and `getopt_long()` | Available on macOS and Linux. On plain Windows use WSL. |

### Phase 2: Python app
| Requirement | Notes |
|---|---|
| Python 3.9 or newer | Check with `python --version` |
| `streamlit` ≥ 1.35, `plotly` ≥ 5.20, `pandas` ≥ 2.0 | Installed from `desktop_app/requirements.txt` |
| A web browser | The app opens at `http://localhost:8501` |

### Phase 3: Cloud pipeline
| Requirement | Notes |
|---|---|
| An AWS account | Costs for files this small are expected to be a tiny fraction of a cent, but check current AWS pricing and set a budget alert. |
| Region | The project used **us-east-2** (Ohio). Use one region consistently for every service. |
| An IAM user able to create roles, Lambda functions, S3 buckets, Glue and Athena resources | The project needed broader permissions than a default user to create the Lambda execution role. |
| Python 3.12 Lambda runtime | Selected when creating the function. `boto3` is built in; nothing to bundle. |
| For the dashboard: a **Windows** computer with Power BI Desktop and the Amazon Athena ODBC driver 2.x | Power BI Desktop does not run on macOS. |

## 2. Get the code

**With Git:**
```bash
git clone https://github.com/ALSER-Lab/FASTRO.git
cd FASTRO
```

**Without Git:** on the repository page click **Code → Download ZIP**, then unzip.

## 3. Check that everything works (no installs needed)

```bash
python -m unittest discover tests -v
```
All 11 tests should pass. They confirm the decoding math, the FASTR lookup
table, the example numbers from the project, and the Lambda handler (using a
fake S3, so no AWS account is needed).

## 4. Run Phase 1 (C)

```bash
cd c_analyzer
gcc -O2 -Wall -o fastq_quality fastq_quality.c -lm
./fastq_quality -i ../sample_data/test2.fastq
```

| Option | Meaning |
|---|---|
| `-i, --input FILE` | Input FASTQ file. Repeat to analyze several files (a combined summary is printed). |
| `-t, --threshold N` | Quality cutoff, default 30. |
| `-u, --unique` | List each distinct quality character with its ASCII code, Q-score and accuracy. |
| `--csv FILE` | Save per-read results to a CSV file. |
| `--filter FILE` | Write a new FASTQ with bases below the threshold removed. |
| `-h, --help` | Show help. |

Example with everything on:
```bash
./fastq_quality -i ../sample_data/test1.fastq -i ../sample_data/test2.fastq \
    -t 30 -u --csv results.csv --filter filtered.fastq
```

Notes: the C tool reads **standard FASTQ only**. It does not decode FASTR
lookup-table qualities or gzipped files (use Phase 2 or 3 for those). `test1.fastq`
deliberately contains one read whose sequence and quality lengths differ, so
you will see a "skipping this read" warning; that is the validation working.

## 5. Run Phase 2 (Python app)

```bash
cd desktop_app
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run App.py
```

In the sidebar: choose a threshold (0–60, default 30) and upload one or more
files. The page shows per-base quality, histograms of read quality and length,
a per-file comparison (when you upload more than one file), a per-read table, a
CSV download, and a filtered-file download for each upload.

`App.py` expects `lut_utils.py` and `dummy_lut.txt` in the **same folder**; they
are already there.

## 6. Run Phase 3 (cloud)

Follow [CLOUD_SETUP.md](CLOUD_SETUP.md). In short: create two S3 buckets, deploy
the Lambda from `cloud/lambda/`, add an S3 trigger, create a Glue crawler, query
with Athena, and optionally connect Power BI ([POWER_BI.md](POWER_BI.md)).

## 7. Keep your keys safe

Never put AWS access keys in code, in screenshots, or in this repository.
If you ever commit a key by accident, deactivate it in the AWS IAM console
immediately and create a new one. Deleting the file from Git is not enough.
