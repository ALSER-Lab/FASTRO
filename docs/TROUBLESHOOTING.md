# Troubleshooting (problems met during the project)

| Symptom | Cause | Fix |
|---|---|---|
| "Access denied" when creating the Lambda or its role | The IAM user lacked permissions such as creating roles | Add the needed IAM permissions to the admin user, then retry |
| Lambda error: handler / module not found | Handler setting did not match the file and function | Set handler to `lambda_function.handler`; confirm the files are at the top level of the zip |
| Lambda log says `OUTPUT_BUCKET environment variable is not set` | Missing env var | Add `OUTPUT_BUCKET` in Configuration → Environment variables |
| Lambda runs, but timeouts occur | Default timeout is 3 seconds | Increase the timeout (e.g. 30 s) and memory |
| Nothing happens after upload | Trigger missing or on the wrong bucket | Add the event notification to the **uploads** bucket; check CloudWatch Logs |
| Lambda runs again and again | Output written to the bucket that triggers it | Use a separate output bucket |
| Athena shows strange or wrong rows | JSON (or other non-CSV files) inside the table's folder | Keep only CSVs under `processed/`; JSON goes to `summaries/`. Then re-run the crawler if needed |
| Athena column names need quotes or fail | Names with spaces or hyphens | The pipeline uses `snake_case` headers |
| Athena: no query result location | Workgroup setting missing | Set it to `s3://<results-bucket>/athena-results/` |
| Power BI: "Required connection parameter is missing: AwsRegion" | Built-in Athena connector issue | Use the generic ODBC connector with the full connection string ([POWER_BI.md](POWER_BI.md)) |
| Power BI: "No output location provided" | Wrong parameter name | Use `S3OutputLocation=` |
| Power BI cards show 1 or odd numbers | Cross-filtering from a clicked bar | Click empty canvas |
| Low-quality chart equals the read count | Aggregation set to Count | Change to Sum |
| Slicer will not multi-select | Default single-select behavior | Ctrl+click, or turn on *Select all* |
| New file missing from the dashboard | Dashboard not refreshed | Home → Refresh |
| C program: `getline`/`getopt_long` not found | Windows without POSIX layer | Use WSL, macOS or Linux |
| C program: "skipping this read" warning | A record has different sequence and quality lengths | Expected for `sample_data/test1.fastq` (deliberate); otherwise check the file |
| Streamlit: "Could not load the FASTR quality LUT" | `dummy_lut.txt` not next to `App.py` | Keep both in `desktop_app/` |
