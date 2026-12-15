# Limitations and Future Work

## What has and has not been measured

| Aspect | Status |
|---|---|
| Correctness on test files | Verified: 13 reads / 806 bases across two files; matches the numbers from Athena and the dashboard. Automated tests reproduce them. |
| Automation | Verified: once a file lands in the uploads bucket, processing, cataloging and querying need no manual step. |
| Dashboard update | A manual **Refresh** in Power BI Desktop is required. |
| Processing speed | **Not formally benchmarked.** No timing measurements were recorded. |
| Cost | **Not measured.** Files were tiny; costs are expected to be minimal but this was not confirmed against a bill. |
| Large files | Not tested. |

## Known limitations

**Cloud**
- Lambda has a maximum run time (15 minutes), limited memory and limited `/tmp`
  space, so very large sequencing files will not fit this design as is.
- The whole file is downloaded and per-position scores are kept in memory.
- The cloud pipeline writes statistics only; it does not write filtered FASTQ files.
- The Glue crawler is run manually; the dashboard is refreshed manually.
- IAM permissions used in the project were broader than necessary.
- There is no monitoring or alerting beyond CloudWatch logs.

**Python app**
- All reads of an upload are held in memory.
- It runs locally; there is no multi-user hosting.
- The "use the LUT if `QUAL_SCALE` is non-empty" rule is inferred from sample data.

**C analyzer**
- Standard FASTQ only (no FASTR LUT decoding, no `.gz`).
- Reads skipped for mismatched lengths are still counted in the read counter.
- The `-t` value is read with `atoi` and is not validated.

## Future work

1. Test with large, real datasets; record processing time and AWS cost.
2. Scheduled or automatic dashboard refresh (Power BI Service + gateway, or an alternative dashboard that queries Athena directly).
3. Stream large files instead of holding them in memory; consider AWS Glue or batch jobs for very large inputs.
4. Store results as Parquet to reduce Athena query cost.
5. Tighten IAM policies (see [`cloud/iam/`](../cloud/iam/)) and add monitoring.
6. Add FASTR LUT decoding and `.gz` support to the C program, and share one set of functions across all three phases.
7. Compare results with FastQC.
8. Test with more FASTR files.
