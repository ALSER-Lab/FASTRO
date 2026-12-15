"""
Runs the real Lambda handler locally with a fake S3 (no AWS account needed).

    python -m unittest discover tests -v
"""
import os
import sys
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "sample_data")
STORE = {}


class FakeS3:
    def download_file(self, bucket, key, path):
        with open(os.path.join(SAMPLES, os.path.basename(key)), "rb") as src, \
             open(path, "wb") as dst:
            dst.write(src.read())

    def put_object(self, Bucket, Key, Body, ContentType=None):
        STORE[(Bucket, Key)] = Body


sys.modules["boto3"] = types.SimpleNamespace(client=lambda name: FakeS3())
sys.path.insert(0, os.path.join(ROOT, "cloud", "lambda"))
os.environ["OUTPUT_BUCKET"] = "fake-processed"
import lambda_function  # noqa: E402


class HandlerTest(unittest.TestCase):
    def test_upload_event_creates_csv_and_summary(self):
        event = {"Records": [{"s3": {"bucket": {"name": "fake-uploads"},
                                     "object": {"key": "illumina.fastr"}}}]}
        out = lambda_function.handler(event, None)
        self.assertEqual(out["statusCode"], 200)
        self.assertIn(("fake-processed", "processed/illumina.fastr.csv"), STORE)
        self.assertIn(("fake-processed", "summaries/illumina.fastr.summary.json"), STORE)
        rows = STORE[("fake-processed", "processed/illumina.fastr.csv")].decode().splitlines()
        self.assertEqual(len(rows), 1 + 5)   # header + 5 reads

    def test_missing_output_bucket_raises(self):
        saved = os.environ.pop("OUTPUT_BUCKET")
        try:
            with self.assertRaises(RuntimeError):
                lambda_function.handler({"Records": []}, None)
        finally:
            os.environ["OUTPUT_BUCKET"] = saved


if __name__ == "__main__":
    unittest.main()
