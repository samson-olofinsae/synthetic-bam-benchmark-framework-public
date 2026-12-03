import csv
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts/validate_p06_v0.2_B_metrics.py"
CONTRACT = REPO / "config/p06_v0.2_B_metric_expectations.tsv"
EVIDENCE = (
    REPO / "results/calibration/p06_v0.2/"
    "comparison_B_reference_placement"
)


class TestP06BMetricValidation(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix="p06_b_regression_"
        )
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.script = (
            self.root / "scripts/validate_p06_v0.2_B_metrics.py"
        )
        self.contract = (
            self.root / "config/p06_v0.2_B_metric_expectations.tsv"
        )
        self.evidence = (
            self.root / "results/calibration/p06_v0.2/"
            "comparison_B_reference_placement"
        )

        for directory in (
            self.script.parent,
            self.contract.parent,
            self.evidence,
        ):
            directory.mkdir(parents=True, exist_ok=True)

        shutil.copy2(SCRIPT, self.script)
        shutil.copy2(CONTRACT, self.contract)

        for label in ("B0_control", "B1_treatment"):
            for kind in ("flagstat", "idxstats", "stats"):
                filename = f"{label}.{kind}.txt"
                shutil.copy2(
                    EVIDENCE / filename,
                    self.evidence / filename,
                )

    def run_validator(self):
        return subprocess.run(
            [sys.executable, str(self.script)],
            cwd=self.root,
            capture_output=True,
            text=True,
        )

    def test_valid_evidence_passes(self):
        result = self.run_validator()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SUMMARY: 24/24 PASS", result.stdout)
        self.assertIn(
            "P06_V0.2_B_METRIC_VALIDATION: PASS",
            result.stdout,
        )

    def test_wrong_expectation_fails(self):
        with self.contract.open(newline="") as handle:
            reader = csv.DictReader(handle, delimiter="\t")
            fields = reader.fieldnames
            rows = list(reader)

        changed = 0

        for row in rows:
            if row["metric"] == "stats_bases_mapped_cigar":
                self.assertEqual(row["treatment"], "10")
                row["treatment"] = "11"
                changed += 1

        self.assertEqual(changed, 1)

        with self.contract.open("w", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=fields,
                delimiter="\t",
            )
            writer.writeheader()
            writer.writerows(rows)

        result = self.run_validator()

        self.assertEqual(result.returncode, 1)
        self.assertIn("SUMMARY: 23/24 PASS", result.stdout)
        self.assertIn(
            "P06_V0.2_B_METRIC_VALIDATION: FAIL",
            result.stdout,
        )

    def test_missing_required_metric_fails(self):
        path = self.evidence / "B1_treatment.stats.txt"

        lines = path.read_text().splitlines()

        filtered = [
            line for line in lines
            if not (
                line.startswith("SN\t")
                and line.split("\t")[1] == "bases mapped (cigar):"
            )
        ]

        self.assertEqual(len(lines) - len(filtered), 1)

        path.write_text("\n".join(filtered) + "\n")

        result = self.run_validator()

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "TREATMENT stats_bases_mapped_cigar",
            result.stdout,
        )
        self.assertIn("observed=None", result.stdout)
        self.assertIn(
            "P06_V0.2_B_METRIC_VALIDATION: FAIL",
            result.stdout,
        )


if __name__ == "__main__":
    unittest.main()
