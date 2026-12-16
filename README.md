# Genomic Sequencing Data Analysis and Visualization

**Author:** Dulce Osorio · M.S. Capstone Project · Advisor: Dr. Mohammed Alser

A set of tools that turn the *encoded* quality scores in DNA sequencing files
(FASTQ and FASTR) into statistics, filtered files, charts and dashboards.
The same analysis is implemented three ways, each one easier to use or more
automatic than the one before it:

| Phase | Folder | What it is | Best for |
|-------|--------|------------|----------|
| 1 | [`c_analyzer/`](c_analyzer/) | Command-line analyzer written in C | Fast, scriptable analysis in a terminal |
| 2 | [`Python_app/`](Python_app/) | Interactive Python app (Streamlit + Plotly) that runs in your browser | Exploring files with charts, no command line needed |
| 3 | [`cloud/`](cloud/) | Serverless AWS pipeline: S3 → Lambda → Glue → Athena → Power BI | Automatic processing of every uploaded file, SQL queries, dashboard |

Supporting folders: [`tools/`](tools/) (standalone FASTR lookup-table program),
[`sample_data/`](sample_data/) (small test files), [`tests/`](tests/) (automated
checks), and [`docs/`](docs/) (detailed documentation).

---

## Why this project exists

Sequencing machines report how confident they are in every base they read
(A, C, G or T) as a **Phred quality score**, but the score is stored as a single
ASCII character on the fourth line of each record, so a human cannot judge the
quality by looking at the file. These tools decode those characters, count the
bases that fall below a quality threshold (default **Q30**, i.e. 99.9 % accuracy),
and present the results in a form people can understand.

```
@READ_001          <- 1. read name
ATCGA              <- 2. bases
+                  <- 3. separator
I5DI?              <- 4. quality characters  ->  Q40, Q20, Q35, Q40, Q30
```

Worked example (threshold Q30): mean quality = 33, one low-quality base (the Q20),
so 20 % of the read is low quality. This exact example is checked in
[`tests/test_processor.py`](tests/test_processor.py).

---

## Quick start

> New to all of this? Read **[docs/GETTING_STARTED.md](docs/GETTING_STARTED.md)**,
> which lists every requirement and walks through each phase step by step.

**Try the Python tests first (needs only Python 3.9+, no installs):**

```bash
python -m unittest discover tests -v
```

**Phase 1 – C analyzer:**

```bash
cd c_analyzer
gcc -O2 -Wall -o fastq_quality fastq_quality.c -lm
./fastq_quality -i ../sample_data/test2.fastq -t 30 --csv results.csv
```

**Phase 2 – interactive app:**

```bash
cd Python_app
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run App.py
```

Then upload a file from [`sample_data/`](sample_data/) in the sidebar.

**Phase 3 – cloud pipeline:** needs an AWS account. Follow
[docs/CLOUD_SETUP.md](docs/CLOUD_SETUP.md).

---

## Results from the project

Two FASTR files were uploaded to the cloud pipeline, and both were processed
automatically and queried with SQL in Athena:

| File | Reads | Bases | Mean read quality |
|------|------:|------:|------------------:|
| `illumina.fastr` | 5 | 310 | 39.58 |
| `illumina_test2.fastr` | 8 | 496 | 34.05 |
| **Combined (dashboard)** | **13** | **806** | |

The numbers above are reproduced locally by the automated tests. Processing
speed and cost were **not** formally benchmarked; see
[docs/LIMITATIONS_AND_FUTURE_WORK.md](docs/LIMITATIONS_AND_FUTURE_WORK.md).

---

## Repository layout

```
.
├── README.md
├── LICENSE
├── c_analyzer/            Phase 1: C command-line tool
│   └── fastq_quality.c
├── Python_app/            Phase 2: Streamlit app
│   ├── App.py
│   ├── lut_utils.py
│   ├── dummy_lut.txt
│   └── requirements.txt
├── cloud/                 Phase 3: AWS backend
│   ├── lambda/            Code deployed to AWS Lambda
│   ├── athena/            Example SQL
│   └── iam/               Example IAM policies
├── tools/                 Standalone FASTR lookup-table program (C)
├── sample_data/           Small FASTQ/FASTR files for testing
├── tests/                 Automated checks (standard library only)
└── docs/                  Detailed documentation
```

## Documentation index

| Document | What it answers |
|----------|-----------------|
| [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) | What do I need installed, and how do I run each phase? |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | How does the backend work, and why was it designed this way? |
| [docs/CLOUD_SETUP.md](docs/CLOUD_SETUP.md) | How do I rebuild the AWS pipeline from scratch? |
| [docs/POWER_BI.md](docs/POWER_BI.md) | How do I connect Power BI to Athena? |
| [docs/DATA_FORMATS.md](docs/DATA_FORMATS.md) | What are FASTQ, FASTR, Phred+33 and the LUT? What do the output columns mean? |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Errors I hit and how I fixed them |
| [docs/LIMITATIONS_AND_FUTURE_WORK.md](docs/LIMITATIONS_AND_FUTURE_WORK.md) | What this does *not* do yet |

## Security note

Never commit AWS access keys, secret keys, or credential CSV files. The
`.gitignore` blocks common credential file names, but always double-check
before uploading. The Power BI connection string in the docs contains no
credentials; those are typed into Power BI separately.

## License

MIT, see [LICENSE](LICENSE).

## References

1. Ewing, B. & Green, P. (1998). Base-calling of automated sequencer traces using phred. II. Error probabilities. *Genome Research*, 8(3), 186–194.
2. Cock, P. J. A. et al. (2010). The Sanger FASTQ file format for sequences with quality scores, and the Solexa/Illumina FASTQ variants. *Nucleic Acids Research*, 38(6), 1767–1771. https://doi.org/10.1093/nar/gkp1137
3. Chen, S. et al. (2018). fastp: an ultra-fast all-in-one FASTQ preprocessor. *Bioinformatics*, 34(17), i884–i890.
4. Adrian Tkachenko, Sepehr Salem, Ayotomiwa Ezekiel Adeniyi, Zulal Bingol, Mohammed Nayeem Uddin, Akshat Prasanna, Alexander Zelikovsky, Serghei Mangul, Can Alkan and Mohammed Alser. "FASTR: Reimagining FASTQ via Compact Image-inspired Representation" bioRxiv (2026). link.

