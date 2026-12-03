#!/usr/bin/env python3
"""P07 mate-aware SQLite inventory with fail-closed QNAME grouping."""

import hashlib
import sqlite3

from p07_mate_eligibility import (
    MAX_GROUP_SIZE,
    classify,
    parse_record,
    segment,
    structural_candidate,
)


def initialise_inventory(connection):
    connection.execute("""
        CREATE TABLE candidate_inventory (
            qname TEXT NOT NULL,
            segment TEXT NOT NULL,
            source_sha256 TEXT NOT NULL,
            PRIMARY KEY (qname, segment)
        )
    """)
    connection.execute("""
        CREATE TABLE completed_qname_groups (
            qname TEXT PRIMARY KEY
        )
    """)


def audit_and_insert(group, connection):
    records = [record for record, _ in group]
    eligible = 0

    for record, line in group:
        if not structural_candidate(record):
            continue
        if classify(record, records) != "ELIGIBLE":
            continue

        identity = (record["qname"], segment(record["flag"]))
        digest = hashlib.sha256(line.encode("utf-8")).hexdigest()

        try:
            connection.execute(
                """
                INSERT INTO candidate_inventory
                (qname, segment, source_sha256)
                VALUES (?, ?, ?)
                """,
                (identity[0], identity[1], digest),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError(
                "DUPLICATE_ELIGIBLE_INVENTORY_IDENTITY"
            ) from exc

        eligible += 1

    return eligible


def build_inventory(lines, connection):
    if connection.in_transaction:
        raise ValueError("ACTIVE_TRANSACTION_NOT_SUPPORTED")

    connection.execute("BEGIN")

    try:
        initialise_inventory(connection)

        group = []
        current_qname = None
        alignment_records = 0
        eligible_candidates = 0
        qname_groups = 0

        for line in lines:
            if line.startswith("@"):
                continue

            record = parse_record(line)
            qname = record["qname"]
            alignment_records += 1

            if current_qname is not None and qname != current_qname:
                eligible_candidates += audit_and_insert(
                    group, connection
                )
                connection.execute(
                    "INSERT INTO completed_qname_groups VALUES (?)",
                    (current_qname,),
                )
                qname_groups += 1
                group = []

                if connection.execute(
                    """
                    SELECT 1 FROM completed_qname_groups
                    WHERE qname = ?
                    """,
                    (qname,),
                ).fetchone():
                    raise ValueError(
                        "NONCONSECUTIVE_QNAME_REAPPEARANCE"
                    )

            if len(group) >= MAX_GROUP_SIZE:
                raise ValueError("QNAME_GROUP_SIZE_EXCEEDED")

            group.append((record, line))
            current_qname = qname

        if group:
            eligible_candidates += audit_and_insert(
                group, connection
            )
            connection.execute(
                "INSERT INTO completed_qname_groups VALUES (?)",
                (current_qname,),
            )
            qname_groups += 1

        stored = connection.execute(
            "SELECT COUNT(*) FROM candidate_inventory"
        ).fetchone()[0]

        if stored != eligible_candidates:
            raise ValueError("INVENTORY_COUNT_MISMATCH")

        connection.commit()

        return {
            "alignment_records": alignment_records,
            "qname_groups": qname_groups,
            "eligible_candidates": eligible_candidates,
            "stored_candidates": stored,
        }

    except BaseException:
        connection.rollback()
        raise
