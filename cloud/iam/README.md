# Example IAM policies (least privilege)

These JSON policies are **recommended hardening**, not what the original
project used (the project attached AWS-managed policies such as
`AmazonS3FullAccess`). They have **not been tested end to end**, so try them
in a test account and expect to adjust.

Replace `YOUR-UPLOADS-BUCKET` and `YOUR-PROCESSED-BUCKET` before use.

| File | Attach to |
|---|---|
| `lambda-role-policy.json` | The Lambda execution role, in addition to the basic-execution policy that writes CloudWatch logs |
| `powerbi-user-policy.json` | The IAM user whose access key Power BI uses |
