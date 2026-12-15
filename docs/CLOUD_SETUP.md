# Rebuilding the Cloud Pipeline (Step by Step)

Estimated time for a first-time setup: a few hours, mostly spent on permissions.
Use **one AWS region** throughout (the project used **us-east-2**).
Replace the example bucket names with your own unique names.

> Console screens change over time. If a menu has moved, search for the service
> name in the AWS Console search bar.

## Step 0. Prepare

1. Create an AWS account and sign in.
2. Create an IAM user for yourself (or use an administrator user) with enough
   rights to create IAM roles. If you see **"Access denied" while creating the
   Lambda or its role**, your user lacks `iam:CreateRole`-type permissions and
   needs them added.
3. Set a **budget alert** (Billing → Budgets) so there are no surprises.

## Step 1. Create the S3 buckets

Create two buckets in your region, with *Block all public access* left on:

| Purpose | Example name |
|---|---|
| Raw uploads | `dulce-msproject-uploads` |
| Results | `dulce-msproject-processed` |

## Step 2. Build the Lambda deployment package

From the repository root:

```bash
cd cloud/lambda
zip -r ../fastq-processor-deployment.zip lambda_function.py fastq_processor.py lut_utils.py dummy_lut.txt
```

The four files must be at the **top level** of the zip (not inside a folder).
`boto3` is already provided by Lambda; do not bundle it.

## Step 3. Create the Lambda function

Lambda → Create function → *Author from scratch*:

| Setting | Value |
|---|---|
| Name | `fastq-processor` |
| Runtime | Python 3.12 |
| Architecture | x86_64 |
| Execution role | Create a new role with basic Lambda permissions |

Then:

1. **Upload** `fastq-processor-deployment.zip` (Code → Upload from → .zip file).
2. **Runtime settings → Handler** must be exactly `lambda_function.handler`.
   (A wrong handler name was one of the project's errors: *"No module named …"* or
   *"handler not found"*.)
3. **Configuration → General configuration**: raise the **timeout** from the
   3-second default (30 seconds is plenty for small files); memory 128 MB is
   fine for small files.
4. **Configuration → Environment variables**:

   | Key | Value |
   |---|---|
   | `OUTPUT_BUCKET` | your results bucket name |
   | `OUTPUT_PREFIX` | `processed/` |
   | `THRESHOLD` | `30` |
   | `SUMMARY_PREFIX` | `summaries/` *(optional; this is the default)* |

## Step 4. Give Lambda permission to use S3

Configuration → Permissions → click the execution role name → *Add permissions*.
Quick option: attach `AmazonS3FullAccess`. Better: attach the least-privilege
policy in [`cloud/iam/lambda-role-policy.json`](../cloud/iam/lambda-role-policy.json)
after replacing the bucket names.

## Step 5. Add the S3 trigger

Uploads bucket → Properties → *Event notifications* → Create:

| Setting | Value |
|---|---|
| Name | `trigger-fastq-processor` |
| Event types | All object create events |
| Destination | Lambda function → `fastq-processor` |

## Step 6. Test the Lambda

Upload `sample_data/illumina.fastr` to the uploads bucket. Within seconds you
should see in the results bucket:

```
processed/illumina.fastr.csv
summaries/illumina.fastr.summary.json
```

If nothing appears, open CloudWatch Logs → Log groups → `/aws/lambda/fastq-processor`
and read the latest log stream. See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Step 7. Create the Glue database and crawler

1. Glue → Databases → Add database: `fastq_db`.
2. Glue → Crawlers → Create crawler:

   | Setting | Value |
   |---|---|
   | Name | `fastq-crawler` |
   | Data source | S3 path `s3://<your-results-bucket>/processed/` (**the `processed/` folder only**, not the bucket root) |
   | IAM role | A new Glue service role (the project's was `AWSGlueServiceRole-fastq`) with read access to that folder |
   | Target database | `fastq_db` |
   | Schedule | On demand |

3. Run the crawler once. You should get a table named `processed` with 11
   columns (`file`, `read_number`, `header`, `length`, `min_q_score`,
   `max_q_score`, `avg_q_score`, `avg_accuracy`, `low_quality_count`,
   `low_quality_pct`, `unique_characters`).

New files with the same columns appear in Athena automatically; re-run the
crawler only if the columns change.

## Step 8. Query with Athena

1. Athena → Settings: set the **query result location** to
   `s3://<your-results-bucket>/athena-results/`.
2. Choose database `fastq_db` and run the queries in
   [`cloud/athena/example_queries.sql`](../cloud/athena/example_queries.sql).

## Step 9. (Optional) Power BI

Create the IAM user and connect Power BI as described in [POWER_BI.md](POWER_BI.md).

## Step 10. Clean up (to avoid charges)

Delete the Lambda function, the crawler, the Glue database, the Power BI IAM
user's access keys, and empty then delete both buckets.

## Checklist

- [ ] Two buckets exist in the same region
- [ ] Lambda handler is `lambda_function.handler`
- [ ] `OUTPUT_BUCKET` is set
- [ ] Lambda role can read uploads and write results
- [ ] Trigger exists on the **uploads** bucket (not the results bucket)
- [ ] Only CSVs are inside `processed/`
- [ ] Crawler points at `processed/`
- [ ] Athena result location is set
