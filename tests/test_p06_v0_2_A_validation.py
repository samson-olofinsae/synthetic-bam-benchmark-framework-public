#!/usr/bin/env python3
"""Regression tests for P06 v0.2-A CIGAR-only calibration."""

import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = (
    ROOT
    / "results/calibration/p06_v0.2/comparison_A_cigar_only"
)
REFERENCE = (
    ROOT
    / "results/calibration/p06_chimeric_semantics/reference.fa"
)
CONTRACT = ROOT / "config/p06_v0.2_A_metric_expectations.tsv"

TRANSFORMATION = SCRIPTS / "validate_p06_v0.2_A_transformation.py"
METRICS = SCRIPTS / "validate_p06_v0.2_A_metrics.py"


class P06ComparisonAValidationTests(unittest.TestCase):

    def run_validator(self, script, *arguments):
        return subprocess.run(
            [sys.executable, str(script), *map(str, arguments)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

    def test_transformation_positive_path(self):
        result = self.run_validator(TRANSFORMATION)

        self.assertEqual(
            result.returncode, 0,
            msg=result.stdout + result.stderr,
        )
        self.assertIn(
            "P06_V0.2_A_TRANSFORMATION_VALIDATION: PASS",
            result.stdout,
        )
        self.assertIn("A0_ALIGNED_BASES: 20", result.stdout)
        self.assertIn("A1_ALIGNED_BASES: 10", result.stdout)

    def test_transformation_rejects_mapq_change(self):
        original = FIXTURES / "A1_treatment.sam"
        lines = original.read_text().splitlines()

        indices = [
            i for i, line in enumerate(lines)
            if line and not line.startswith("@")
        ]
        self.assertEqual(len(indices), 1)

        index = indices[0]
        fields = lines[index].split("\t")

        self.assertEqual(fields[4], "60")
        self.assertEqual(fields[5], "10M10S")

        fields[4] = "59"
        lines[index] = "\t".join(fields)

        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "A1_invalid_mapq.sam"
            altered.write_text("\n".join(lines) + "\n")

            result = self.run_validator(
                TRANSFORMATION,
                "--treatment-sam",
                altered,
            )

        self.assertEqual(result.returncode, 2)
        self.assertIn(
            "A1: field 5 differs",
            result.stderr,
        )

    def test_metric_positive_path(self):
        result = self.run_validator(METRICS)

        self.assertEqual(
            result.returncode, 0,
            msg=result.stdout + result.stderr,
        )
        self.assertIn(
            "SUMMARY: 24/24 metric checks passed",
            result.stdout,
        )

    def test_metric_rejects_wrong_expectation(self):
        with CONTRACT.open(newline="") as handle:
            reader = csv.DictReader(handle, delimiter="\t")
            fieldnames = reader.fieldnames
            rows = list(reader)

        self.assertEqual(
            fieldnames,
            ["metric", "control", "treatment"],
        )

        targets = [
            row for row in rows
            if row["metric"] == "stats_bases_mapped_cigar"
        ]
        self.assertEqual(len(targets), 1)
        self.assertEqual(targets[0]["treatment"], "10")

        targets[0]["treatment"] = "11"

        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "incorrect_contract.tsv"

            with altered.open("w", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=fieldnames,
                    delimiter="\t",
                )
                writer.writeheader()
                writer.writerows(rows)

            result = self.run_validator(
                METRICS,
                "--contract",
                altered,
            )

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "SUMMARY: 23/24 metric checks passed",
            result.stdout,
        )
        self.assertIn(
            "stats_bases_mapped_cigar",
            result.stdout,
        )

    def test_reference_compatibility(self):
        for stem, aligned_length in (
            ("A0_control", 20),
            ("A1_treatment", 10),
        ):
            with self.subTest(condition=stem):
                sam = FIXTURES / f"{stem}.sam"

                records = [
                    line.split("\t")
                    for line in sam.read_text().splitlines()
                    if line and not line.startswith("@")
                ]
                self.assertEqual(len(records), 1)

                record = records[0]
                chrom = record[2]
                start = int(record[3])
                sequence = record[9]

                self.assertEqual(len(sequence), 20)

                region = (
                    f"{chrom}:{start}-"
                    f"{start + aligned_length - 1}"
                )

                result = subprocess.run(
                    ["samtools", "faidx", str(REFERENCE), region],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )

                self.assertEqual(
                    result.returncode, 0,
                    msg=result.stderr,
                )

                reference_bases = "".join(
                    line.strip()
                    for line in result.stdout.splitlines()
                    if not line.startswith(">")
                ).upper()

                self.assertEqual(
                    reference_bases,
                    sequence[:aligned_length].upper(),
                )
                self.assertEqual(
                    len(reference_bases),
                    aligned_length,
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
