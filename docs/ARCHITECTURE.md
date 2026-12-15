# Architecture and Backend

## 1. The big picture

```
 FASTQ / FASTR file
        │  (you upload)
        ▼
┌───────────────────┐   S3 event notification    ┌─────────────────────┐
│ S3 uploads bucket │ ─────────────────────────▶ │ Lambda              │
│ (raw files)       │   "all object create"      │ fastq-processor     │
└───────────────────┘                            │ Python 3.12         │
                                                 └──────────┬──────────┘
                                                            │ writes
                                                            ▼
                                              ┌───────────────────────────┐
                                              │ S3 processed bucket       │
                                              │  processed/   per-read CSV│
                                              │  summaries/   file JSON   │
                                              │  athena-results/ queries  │
                                              └─────────────┬─────────────┘
                              crawls processed/ │           │ reads
                                                ▼           │
                                        ┌──────────────┐    │
                                        │ AWS Glue     │    │
                                        │ crawler +    │    │
                                        │ Data Catalog │    │
                                        │ fastq_db     │    │
                                        │  └ processed │    │
                                        └──────┬───────┘    │
                                               ▼            ▼
                                        ┌──────────────────────┐   ODBC   ┌───────────┐
                                        │ Amazon Athena (SQL)  │ ───────▶ │ Power BI  │
                                        └──────────────────────┘          └───────────┘
```

**Serverless** means there is no server to run or patch, and nothing is billed
while no file is being processed.

## 2. Components

| Component | Name used in the project | Role |
|---|---|---|
| S3 bucket (input) | `dulce-msproject-uploads` | Holds raw FASTQ/FASTR files. Has an event notification (`trigger-fastq-processor`, all object-create events) that invokes Lambda. |
| S3 bucket (output) | `dulce-msproject-processed` | Holds results. Prefixes: `processed/` (CSVs only), `summaries/` (JSON), `athena-results/` (Athena query output). |
| Lambda function | `fastq-processor` | Python 3.12, x86_64, handler `lambda_function.handler`. Reads the uploaded file, decodes qualities, writes a CSV and a JSON summary. |
| Glue crawler | `fastq-crawler` | Scans `processed/`, infers the schema, and registers it. |
| Glue database / table | `fastq_db` / `processed` | 11 columns (see [DATA_FORMATS.md](DATA_FORMATS.md)). |
| Athena workgroup | `primary` (engine v3) | Runs SQL over the CSVs in S3. |
| Power BI | Desktop on Windows | Dashboard; reads Athena via the Athena ODBC driver 2.x. |

Bucket names are globally unique across all of AWS, so you must choose your
own (for example `yourname-fastq-uploads` and `yourname-fastq-processed`).

## 3. Why two buckets?

If Lambda wrote its output into the same bucket that triggers it, each output
file would trigger Lambda again, producing an endless loop. Using a separate
output bucket removes the problem. (A single bucket with prefix filters on the
trigger can also work, but two buckets is simpler and safer.)

## 4. What the Lambda does, step by step

Source: [`cloud/lambda/`](../cloud/lambda/)

1. S3 sends an event listing the new object's bucket and key. The key is
   URL-decoded (`unquote_plus`) because spaces arrive as `+`.
2. `process_one_file` downloads the object to `/tmp/<filename>`.
3. `detect_file_format` looks at the extension (ignoring a trailing `.gz`):
   `.fastr` → FASTR, anything else → FASTQ.
4. `parse_fastq_file` reads the file record by record:
   - For FASTR, parses the `#KEY=VALUE` header block into metadata.
   - Decides whether to use the LUT (non-empty `QUAL_SCALE`) or plain Phred+33.
   - Skips and warns on malformed records (length mismatch, empty read,
     truncated final record) instead of failing the whole file.
   - Computes per-read min/max/mean Q, accuracy, low-quality count/percentage
     and distinct quality characters, plus file-level totals.
5. `reads_to_csv_rows` builds the CSV (header row with snake_case names) and it
   is written straight to `s3://<OUTPUT_BUCKET>/processed/<file>.csv`.
6. A file-level summary is written to
   `s3://<OUTPUT_BUCKET>/summaries/<file>.summary.json`.
7. `/tmp/<filename>` is removed to keep warm containers tidy.
8. If one record in a multi-file event fails, the error is logged and the other
   files still run; the function then returns HTTP-style status `207` (partial
   success) instead of `200`.

### Code files

| File | Purpose |
|---|---|
| `lambda_function.py` | The entry point. Handles S3 events, reads configuration, writes outputs. |
| `fastq_processor.py` | Parsing engine and statistics; standard library only. |
| `lut_utils.py` | `QualityLUT` class: loads the lookup table, `encode()` and `decode()`. |
| `dummy_lut.txt` | The lookup table data. Must be in the same zip. |

`fastq_processor.py` and `lut_utils.py` contain the same logic as the Streamlit
app, so results from the app and from the cloud agree.

### Configuration (Lambda environment variables)

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `OUTPUT_BUCKET` | **yes** | none | Bucket that receives results. The function raises an error if unset. |
| `OUTPUT_PREFIX` | no | `processed/` | Folder for per-read CSVs. Include the trailing `/`. |
| `SUMMARY_PREFIX` | no | `summaries/` | Folder for JSON summaries. |
| `THRESHOLD` | no | `30` | Low-quality cutoff. |

## 5. Data flow into Athena

Glue's crawler reads the CSVs under `processed/` and registers table
`fastq_db.processed`. **New CSVs with the same layout are picked up
automatically by Athena** because the table points at the folder; the crawler
only needs to run again if the columns change. Athena then queries the CSVs in
place. Nothing is copied into a database server.

## 6. Permissions model

| Identity | Needs |
|---|---|
| You (admin user) | Permission to create buckets, a Lambda function, an IAM role, a Glue crawler and database. |
| Lambda execution role | Read the uploads bucket, write the processed bucket, write CloudWatch logs. |
| Glue crawler role | Standard Glue service role plus read access to `processed/`. |
| Power BI IAM user (programmatic access only) | Run Athena queries, read the Glue catalog, read `processed/`, and write to `athena-results/`. |

The project used AWS-managed policies for speed (`AmazonS3FullAccess` on the
Lambda role; `AmazonAthenaFullAccess`, `AWSGlueConsoleFullAccess`,
`AmazonS3FullAccess` on the Power BI user). These work but are broader than
needed. Tighter example policies are in [`cloud/iam/`](../cloud/iam/); they have
not been tested end to end, so try them in a test account first.

## 7. Design decisions

| Decision | Reason |
|---|---|
| Serverless | No server to maintain; pay only when files are processed. |
| Two buckets | Prevents a recursive Lambda loop. |
| CSV for Athena, JSON in a separate folder | Athena reads every file in a table's folder; JSON mixed in produced wrong results. |
| `snake_case` column names | Avoids quoting problems in Athena and Power BI. |
| Generic ODBC connector in Power BI | Power BI's built-in Athena connector failed with an `AwsRegion` error even though the ODBC test passed. See [POWER_BI.md](POWER_BI.md). |
| Shared stdlib-only parsing module | Deploys to Lambda without bundling pandas or plotly, and keeps all phases consistent. |
