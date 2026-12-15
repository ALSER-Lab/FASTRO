# Phase 3: Cloud backend (AWS)

| Folder | Contents |
|---|---|
| `lambda/` | Code zipped and deployed as the `fastq-processor` Lambda function |
| `athena/` | Example SQL queries |
| `iam/` | Example least-privilege IAM policies (untested suggestions) |

Architecture: [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md)
Step-by-step rebuild: [../docs/CLOUD_SETUP.md](../docs/CLOUD_SETUP.md)
Dashboard: [../docs/POWER_BI.md](../docs/POWER_BI.md)

Build the deployment package:
```bash
cd lambda
zip -r ../fastq-processor-deployment.zip lambda_function.py fastq_processor.py lut_utils.py dummy_lut.txt
```

Test the handler locally (fake S3, no AWS account):
```bash
python -m unittest discover ../tests -v
```
