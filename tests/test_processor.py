"""
Self-checks for the Python parsing engine (no AWS account needed).

Run from the repository root:
    python -m unittest discover tests -v

These tests use only the Python standard library. They confirm the same
numbers reported in the project: illumina.fastr -> 5 reads / 310 bases /
mean Q 39.58, illumina_test2.fastr -> 8 reads / 496 bases / mean Q 34.05.
"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "cloud", "lambda"))

from lut_utils import QualityLUT                      # noqa: E402
from fastq_processor import (                          # noqa: E402
    parse_fastq_file, detect_file_format, reads_to_csv_rows,
    write_filtered_fastq, qscore_to_accuracy,
)

SAMPLES = os.path.join(ROOT, "sample_data")
LUT = QualityLUT.load(os.path.join(ROOT, "cloud", "lambda", "dummy_lut.txt"))


def analyze(name, threshold=30):
    path = os.path.join(SAMPLES, name)
    return parse_fastq_file(path, threshold, detect_file_format(name), LUT)


class ProjectResults(unittest.TestCase):
    def test_illumina_fastr(self):
        reads, fs = analyze("illumina.fastr")
        self.assertEqual(fs.read_count, 5)
        self.assertEqual(fs.total_bases, 310)
        self.assertEqual(round(sum(r.avg_q for r in reads) / len(reads), 2), 39.58)

    def test_illumina_test2_fastr(self):
        reads, fs = analyze("illumina_test2.fastr")
        self.assertEqual(fs.read_count, 8)
        self.assertEqual(fs.total_bases, 496)
        self.assertEqual(round(sum(r.avg_q for r in reads) / len(reads), 2), 34.05)

    def test_combined_totals(self):
        a = analyze("illumina.fastr")[1]
        b = analyze("illumina_test2.fastr")[1]
        self.assertEqual(a.read_count + b.read_count, 13)
        self.assertEqual(a.total_bases + b.total_bases, 806)


class Basics(unittest.TestCase):
    def test_worked_example_from_slides(self):
        # Quality line I5DI? -> Q 40,20,35,40,30 -> mean 33, 1 low-quality base
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "ex.fastq")
            with open(p, "w") as f:
                f.write("@READ_001\nATCGA\n+\nI5DI?\n")
            reads, fs = parse_fastq_file(p, 30, "fastq", LUT)
        r = reads[0]
        self.assertEqual((r.min_q, r.max_q, r.avg_q), (20, 40, 33.0))
        self.assertEqual(r.low_quality_count, 1)
        self.assertEqual(r.low_quality_pct, 20.0)

    def test_accuracy_table(self):
        self.assertAlmostEqual(qscore_to_accuracy(20), 99.0)
        self.assertAlmostEqual(qscore_to_accuracy(30), 99.9)
        self.assertAlmostEqual(qscore_to_accuracy(40), 99.99)

    def test_mismatched_read_is_skipped_with_warning(self):
        reads, fs = analyze("test1.fastq")
        self.assertTrue(any("skipped" in w for w in fs.warnings))

    def test_filter_removes_low_quality_bases(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "in.fastq"), os.path.join(d, "out.fastq")
            # Q: A=40 T=20 C=35 G=15 A=40 C=39  (threshold 30)
            with open(src, "w") as f:
                f.write("@r\nATCGAC\n+\nI5D0IH\n")
            write_filtered_fastq(src, out, 30, "fastq", LUT)
            lines = open(out).read().split("\n")
        self.assertEqual(lines[1], "ACAC")
        self.assertEqual(len(lines[1]), len(lines[3]))

    def test_csv_header_matches_athena_columns(self):
        reads, _ = analyze("illumina.fastr")
        header = reads_to_csv_rows(reads)[0]
        self.assertEqual(header, [
            "file", "read_number", "header", "length", "min_q_score",
            "max_q_score", "avg_q_score", "avg_accuracy", "low_quality_count",
            "low_quality_pct", "unique_characters"])

    def test_lut_n_base_and_cap(self):
        self.assertEqual(LUT.decode(10, is_n_base=True), 2)
        self.assertEqual(LUT.encode(90), 62)
        self.assertEqual(LUT.decode(62), 62)


if __name__ == "__main__":
    unittest.main()
