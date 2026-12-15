# Connecting Power BI to Athena

Power BI Desktop runs on **Windows only**. On macOS use a Windows PC, a
Windows virtual machine, or a university virtual lab that allows installing the
Athena ODBC driver (the project's university lab did not have it, so a personal
Windows laptop was used).

## 1. Create a read-only IAM user for Power BI

1. IAM → Users → Create user, e.g. `powerbi-athena`. **Do not** give it console access.
2. Attach permissions to run Athena queries, read the Glue catalog, read the
   results bucket, and write to `athena-results/`. Example:
   [`cloud/iam/powerbi-user-policy.json`](../cloud/iam/powerbi-user-policy.json).
   (The project used `AmazonAthenaFullAccess`, `AWSGlueConsoleFullAccess` and
   `AmazonS3FullAccess`.)
3. Security credentials → *Create access key* (use case: "Application running
   outside AWS"). Download or copy the **Access key ID** and **Secret access
   key** and store them somewhere private. **Never post them or commit them.**

## 2. Install the driver

Install the **Amazon Athena ODBC driver 2.x** for Windows (the project used
2.5.0.0, 64-bit). Search "Amazon Athena ODBC driver" in the AWS documentation
for the current download.

## 3. Connect from Power BI Desktop

The built-in *Amazon Athena* connector failed with
**"Required connection parameter is missing: AwsRegion"**, even though the ODBC
DSN's *Test* succeeded. The working method is the **generic ODBC connector**
with an explicit connection string:

1. **Home → Get data → More… → ODBC → Connect.**
2. Leave the DSN box empty (set to "(None)"). Open **Advanced options** and paste
   the connection string into the connection-string box:

   ```
   Driver={Amazon Athena ODBC (x64)};AwsRegion=us-east-2;Workgroup=primary;Catalog=AwsDataCatalog;Schema=fastq_db;S3OutputLocation=s3://dulce-msproject-processed/athena-results/;AuthenticationType=IAM Credentials
   ```

   Replace the region and bucket with yours. The parameter is called
   **`S3OutputLocation`**; using `OutputLocation` produces *"No output
   location provided"*.
3. When asked for credentials choose **Database**:
   - User name = your **Access Key ID**
   - Password = your **Secret Access Key**
4. In the Navigator choose the `processed` table, then **Load** (Import mode).

## 4. The dashboard

| Visual | Fields |
|---|---|
| Multi-row card | Count of `read_number`, Sum of `length`, Average of `avg_q_score` |
| Clustered column chart | `avg_q_score` by `read_number` |
| Clustered column chart | Sum of `low_quality_count` by `read_number` |
| Slicer | `file` (Ctrl+click to select several files, or use *Select all*) |

Tips learned the hard way:
- Use **Sum** (not Count) for `low_quality_count`, or the chart counts rows instead of low-quality bases.
- Clicking a bar cross-filters the cards; click empty canvas to clear it.

## 5. Updating the dashboard

After a new file is uploaded and processed, click **Home → Refresh**. Power BI
re-runs the query against Athena, so the new file appears. Refresh is
**manual** in this project. Automatic refresh would need the Power BI Service
(and possibly a gateway); see
[LIMITATIONS_AND_FUTURE_WORK.md](LIMITATIONS_AND_FUTURE_WORK.md).

## 6. Security

- Do not save credentials in a file that goes into Git. Add `.pbix` files to
  Git only if you are sure no credentials or private data are stored in them.
- Delete or deactivate the access key when the project is finished.
