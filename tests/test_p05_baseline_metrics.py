#!/usr/bin/env python3
"""Isolated tests for P05 baseline metric parsing."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build_p05_baseline_metrics import parse_flagstat, parse_stats


HISTOGRAM_HEADER = (
    "# Mapping qualities for reads "
    "!(UNMAP|SECOND|SUPPL|QCFAIL|DUP).\n"
)

VALID_STATS = (
    HISTOGRAM_HEADER
    + "SN\treads QC failed:\t0\n"
    + "MAPQ\t30\t10\n"
    + "MAPQ\t255\t80\n"
)

VALID_FLAGSTAT = (
    "100 + 0 in total (QC-passed reads + QC-failed reads)\n"
    "90 + 0 mapped (90.00% : N/A)\n"
    "90 + 0 primary mapped (90.00% : N/A)\n"
)


class P05BaselineParserTests(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def report(self, name, content):
        path = self.root / name
        path.write_text(content)
        return path

    def test_valid_flagstat(self):
        result = parse_flagstat(
            self.report("valid.flagstat.txt", VALID_FLAGSTAT)
        )
        self.assertEqual(result["flagstat_total_qc_passed"], 100)
        self.assertEqual(result["flagstat_mapped_qc_passed"], 90)
        self.assertEqual(result["flagstat_primary_mapped_qc_passed"], 90)

    def test_missing_flagstat_category_rejected(self):
        content = VALID_FLAGSTAT.replace(
            "90 + 0 primary mapped (90.00% : N/A)\n", ""
        )
        with self.assertRaises(ValueError):
            parse_flagstat(self.report("missing.flagstat.txt", content))

    def test_valid_mapq_and_absent_bin(self):
        result = parse_stats(self.report("valid.stats.txt", VALID_STATS))
        self.assertEqual(result["stats_reads_QC_failed"], 0)
        self.assertEqual(result["stats_mapq_29"], 0)
        self.assertEqual(result["stats_mapq_30"], 10)
        self.assertEqual(result["stats_mapq_255"], 80)

    def test_duplicate_mapq_bin_rejected(self):
        content = VALID_STATS + "MAPQ\t30\t1\n"
        with self.assertRaises(ValueError):
            parse_stats(self.report("duplicate.stats.txt", content))

    def test_duplicate_histogram_definition_rejected(self):
        content = HISTOGRAM_HEADER + VALID_STATS
        with self.assertRaises(ValueError):
            parse_stats(self.report("duplicate_header.stats.txt", content))

    def test_missing_histogram_definition_rejected(self):
        content = VALID_STATS.replace(HISTOGRAM_HEADER, "")
        with self.assertRaises(ValueError):
            parse_stats(self.report("missing_header.stats.txt", content))

    def test_invalid_mapq_bin_rejected(self):
        content = VALID_STATS + "MAPQ\t256\t1\n"
        with self.assertRaises(ValueError):
            parse_stats(self.report("invalid_bin.stats.txt", content))

    def test_duplicate_qc_failed_field_rejected(self):
        content = VALID_STATS + "SN\treads QC failed:\t0\n"
        with self.assertRaises(ValueError):
            parse_stats(self.report("duplicate_qc.stats.txt", content))


if __name__ == "__main__":
    unittest.main(verbosity=2)
