#!/usr/bin/env python3
"""P07 structural-candidate ledger prototype.

Synthetic validation only. Does not generate or modify BAM files.
"""

import hashlib
import sqlite3

from p07_mate_eligibility import (
    classify,
    parse_record,
    segment,
    structural_candidate,
)


def initialise_ledger(connection):
    connection.execute("""
        CREATE TABLE structural_candidate_ledger (
            qname TEXT NOT NULL,
            segment TEXT NOT NULL,
            source_sha256 TEXT NOT NULL,
            classification TEXT NOT NULL,
            multiplicity INTEGER NOT NULL
                CHECK (multiplicity > 0),
            PRIMARY KEY (
                qname,
                segment,
                source_sha256,
                classification
            )
        )
    """)


def insert_group(group_lines, connection):
    """Insert structural occurrences from one complete QNAME group."""

    records = [parse_record(line) for line in group_lines]

    if not records:
        return {
            "structural_occurrences": 0,
            "eligible_occurrences": 0,
        }

    qnames = {record["qname"] for record in records}

    if len(qnames) != 1:
        raise ValueError("MIXED_QNAME_GROUP")

    structural = 0
    eligible = 0

    for record, line in zip(records, group_lines):
        if not structural_candidate(record):
            continue

        classification = classify(record, records)
        digest = hashlib.sha256(
            line.encode("utf-8")
        ).hexdigest()

        connection.execute(
            """
            INSERT INTO structural_candidate_ledger (
                qname,
                segment,
                source_sha256,
                classification,
                multiplicity
            )
            VALUES (?, ?, ?, ?, 1)
            ON CONFLICT (
                qname,
                segment,
                source_sha256,
                classification
            )
            DO UPDATE SET
                multiplicity = multiplicity + 1
            """,
            (
                record["qname"],
                segment(record["flag"]),
                digest,
                classification,
            ),
        )

        structural += 1

        if classification == "ELIGIBLE":
            eligible += 1

    return {
        "structural_occurrences": structural,
        "eligible_occurrences": eligible,
    }
