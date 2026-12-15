"""
lambda_function.py

AWS Lambda handler for the "Automatic processing" step of the pipeline:

    S3 (raw upload) --triggers--> Lambda --writes results to--> S3 (processed)

Deployment package layout (all in the same .zip, or split into a Lambda
Layer for the shared modules):
    lambda_function.py   <- this file (the Lambda entry point)
    fastq_processor.py   <- the parsing engine (no external deps)
    lut_utils.py          <- the FASTR quality LUT decoder (no external deps)
    dummy_lut.txt          <- the LUT data file

boto3 does NOT need to be bundled -- it's built into every Lambda
Python runtime automatically.

Configuration (set these as Lambda environment variables):
    OUTPUT_BUCKET   - S3 bucket to write processed results to (required)
    OUTPUT_PREFIX   - key prefix for per-read CSVs (default: "processed/")
    SUMMARY_PREFIX  - key prefix for summary JSON files (default: "summaries/")
    THRESHOLD       - low-quality Q-score threshold (default: 30)

Trigger setup: add an S3 "All object create events" notification on
your raw-uploads bucket pointing at this function. See the setup notes
at the bottom of this file for the exact console steps.
"""

import os
import csv
import io
import json
import urllib.parse

import boto3

from lut_utils import QualityLUT
from fastq_processor import (
    parse_fastq_file,
    detect_file_format,
    reads_to_csv_rows,
)

s3 = boto3.client("s3")

# The LUT is tiny and identical for every invocation, so load it once
# per warm Lambda container instead of on every single request.
_LUT_CACHE = None


def get_lut():
    global _LUT_CACHE
    if _LUT_CACHE is None:
        lut_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dummy_lut.txt")
        _LUT_CACHE = QualityLUT.load(lut_path)
    return _LUT_CACHE


def process_one_file(bucket: str, key: str, output_bucket: str, output_prefix: str,
                      threshold: int, summary_prefix: str = "summaries/"):
    """Download one file from S3, parse it, and upload the per-read CSV
    and a JSON file summary back to S3. Returns a small result dict."""
    filename = os.path.basename(key)
    local_path = f"/tmp/{filename}"

    s3.download_file(bucket, key, local_path)

    file_format = detect_file_format(filename)
    lut = get_lut()

    reads, fstats = parse_fastq_file(local_path, threshold=threshold,
                                      file_format=file_format, lut=lut)

    # --- Per-read CSV, written straight to S3 without touching disk ---
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer)
    for row in reads_to_csv_rows(reads):
        writer.writerow(row)

    csv_key = f"{output_prefix}{filename}.csv"
    s3.put_object(Bucket=output_bucket, Key=csv_key,
                  Body=csv_buffer.getvalue().encode("utf-8"),
                  ContentType="text/csv")

    # --- File-level summary JSON (handy for a quick dashboard tile) ---
    summary = {
        "file": fstats.file,
        "file_format": fstats.file_format,
        "metadata": fstats.metadata,
        "read_count": fstats.read_count,
        "total_bases": fstats.total_bases,
        "min_qscore": fstats.min_qscore if fstats.read_count else None,
        "max_qscore": fstats.max_qscore if fstats.read_count else None,
        "avg_qscore": fstats.avg_qscore,
        "avg_accuracy": fstats.avg_accuracy,
        "low_quality_pct": fstats.low_quality_pct,
        "warnings": fstats.warnings,
    }
    # Kept in a separate prefix from the CSVs: Athena reads EVERY file under
    # a table's folder, so JSON next to the CSVs would show up as junk rows.
    summary_key = f"{summary_prefix}{filename}.summary.json"
    s3.put_object(Bucket=output_bucket, Key=summary_key,
                  Body=json.dumps(summary, indent=2).encode("utf-8"),
                  ContentType="application/json")

    os.remove(local_path)  # keep /tmp tidy across warm-container reuse

    return {
        "input": f"s3://{bucket}/{key}",
        "csv_output": f"s3://{output_bucket}/{csv_key}",
        "summary_output": f"s3://{output_bucket}/{summary_key}",
        "reads_processed": fstats.read_count,
        "warnings": len(fstats.warnings),
    }


def handler(event, context):
    """Entry point Lambda calls. `event` is an S3 event notification,
    which can contain one or more file uploads in a single invocation."""
    output_bucket = os.environ.get("OUTPUT_BUCKET")
    if not output_bucket:
        raise RuntimeError("OUTPUT_BUCKET environment variable is not set")
    output_prefix = os.environ.get("OUTPUT_PREFIX", "processed/")
    summary_prefix = os.environ.get("SUMMARY_PREFIX", "summaries/")
    threshold = int(os.environ.get("THRESHOLD", "30"))

    results = []
    errors = []

    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        # S3 keys in event notifications are URL-encoded (e.g. spaces as '+')
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

        try:
            result = process_one_file(bucket, key, output_bucket, output_prefix,
                                      threshold, summary_prefix)
            results.append(result)
            print(f"Processed s3://{bucket}/{key} -> "
                  f"{result['reads_processed']} reads, "
                  f"{result['warnings']} warning(s)")
        except Exception as e:
            # Log and continue -- one bad file in a batch shouldn't fail
            # every other file in the same S3 event.
            print(f"ERROR processing s3://{bucket}/{key}: {e}")
            errors.append({"input": f"s3://{bucket}/{key}", "error": str(e)})

    return {
        "statusCode": 200 if not errors else 207,  # 207 = partial success
        "processed": results,
        "errors": errors,
    }


# ---------------------------------------------------------------------
# Setup notes (console steps -- not executable, just a reference):
#
# 1. Package this file + fastq_processor.py + lut_utils.py + dummy_lut.txt
#    into a .zip (no third-party packages needed -- boto3 is preinstalled).
# 2. Create the Lambda function (Python 3.12 runtime), upload the .zip.
# 3. Set environment variables: OUTPUT_BUCKET, OUTPUT_PREFIX (optional),
#    THRESHOLD (optional).
# 4. Attach an execution role with:
#      - s3:GetObject on the raw-uploads bucket
#      - s3:PutObject on the processed-output bucket
#      - the default CloudWatch Logs permissions (for the print() output)
# 5. In the raw-uploads S3 bucket: Properties -> Event notifications ->
#    Create event notification -> Event types: "All object create events"
#    -> Destination: this Lambda function.
# 6. Test: upload a .fastq or .fastr file to the raw bucket, then check
#    the processed bucket for "<filename>.csv" and "<filename>.summary.json",
#    and check CloudWatch Logs for this function if nothing appears.
# ---------------------------------------------------------------------
