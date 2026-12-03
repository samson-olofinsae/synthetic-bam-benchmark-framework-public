#!/usr/bin/env python3
"""P07 combined-inventory reconciliation.

Checks a staged SQLite inventory and builder summary against
an independently supplied expected-count contract.

Does not establish source provenance or publish acceptance.
"""

import argparse
import json
import sqlite3
from pathlib import Path

from p07_integrated_target_selection import (
    verify_inventory_consistency,
)


def require_count(mapping, key):
    value = mapping.get(key)
    if type(value) is not int or value < 0:
        raise ValueError(f"INVALID_COUNT:{key}")
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument("--expected", required=True)
    args = parser.parse_args()

    summary = json.loads(
        Path(args.summary).read_text(encoding="utf-8")
    )
    expected = json.loads(
        Path(args.expected).read_text(encoding="utf-8")
    )

    expected_mapping = {
        "alignment_records": "alignment_records",
        "qname_groups": "qname_groups",
        "eligible_candidates": "ELIGIBLE",
        "stored_candidates": "ELIGIBLE",
        "structural_occurrences": "structural_candidates",
        "ledger_eligible": "ELIGIBLE",
    }

    for observed_key, expected_key in expected_mapping.items():
        observed = require_count(summary, observed_key)
        target = require_count(expected, expected_key)

        if observed != target:
            raise ValueError(
                f"CENSUS_MISMATCH:{observed_key}:"
                f"observed={observed}:expected={target}"
            )

    database = Path(args.database).resolve(strict=True)

    connection = sqlite3.connect(
        f"file:{database}?mode=ro",
        uri=True,
    )

    try:
        integrity = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        if integrity != "ok":
            raise ValueError("SQLITE_INTEGRITY_FAILED")

        verify_inventory_consistency(connection)

        stored = connection.execute(
            "SELECT COUNT(*) FROM candidate_inventory"
        ).fetchone()[0]

        groups = connection.execute(
            "SELECT COUNT(*) FROM completed_qname_groups"
        ).fetchone()[0]

        classifications = dict(connection.execute("""
            SELECT classification, SUM(multiplicity)
            FROM structural_candidate_ledger
            GROUP BY classification
        """).fetchall())

        if stored != summary["stored_candidates"]:
            raise ValueError("STORED_CANDIDATE_MISMATCH")

        if groups != summary["qname_groups"]:
            raise ValueError("QNAME_GROUP_MISMATCH")

        expected_classes = {
            "ELIGIBLE": require_count(expected, "ELIGIBLE"),
            "MATE_ABSENT": require_count(
                expected, "MATE_ABSENT"
            ),
        }

        for classification in (
            set(classifications) | set(expected_classes)
        ):
            observed = classifications.get(classification, 0)
            target = expected_classes.get(classification, 0)

            if observed != target:
                raise ValueError(
                    f"CLASSIFICATION_MISMATCH:{classification}:"
                    f"observed={observed}:expected={target}"
                )

        if sum(classifications.values()) != (
            summary["structural_occurrences"]
        ):
            raise ValueError("STRUCTURAL_TOTAL_MISMATCH")

    finally:
        connection.close()

    print("P07 INVENTORY RECONCILIATION: PASS")


if __name__ == "__main__":
    main()
