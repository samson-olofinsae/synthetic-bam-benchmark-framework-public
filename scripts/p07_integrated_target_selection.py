#!/usr/bin/env python3
"""P07 integrated source-order selection and reconciliation.

Synthetic validation only. Does not modify BAM records.
"""

import hashlib

from p07_mate_eligibility import (
    parse_record,
    segment,
    structural_candidate,
)


def verify_inventory_consistency(connection):
    """Require one-to-one correspondence for eligible identities."""

    errors = connection.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT i.qname, i.segment, i.source_sha256
            FROM candidate_inventory AS i
            LEFT JOIN structural_candidate_ledger AS l
              ON i.qname = l.qname
             AND i.segment = l.segment
             AND i.source_sha256 = l.source_sha256
             AND l.classification = 'ELIGIBLE'
             AND l.multiplicity = 1
            WHERE l.qname IS NULL

            UNION ALL

            SELECT l.qname, l.segment, l.source_sha256
            FROM structural_candidate_ledger AS l
            LEFT JOIN candidate_inventory AS i
              ON l.qname = i.qname
             AND l.segment = i.segment
             AND l.source_sha256 = i.source_sha256
            WHERE l.classification = 'ELIGIBLE'
              AND (l.multiplicity != 1 OR i.qname IS NULL)
        )
    """).fetchone()[0]

    if errors:
        raise ValueError("CROSS_INVENTORY_CONSISTENCY_FAILED")

    structural_errors = connection.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT
                qname,
                segment,
                source_sha256
            FROM structural_candidate_ledger
            GROUP BY
                qname,
                segment,
                source_sha256
            HAVING COUNT(DISTINCT classification) != 1
               OR SUM(
                    CASE
                        WHEN classification = 'ELIGIBLE'
                         AND multiplicity != 1
                        THEN 1
                        ELSE 0
                    END
               ) > 0
        )
    """).fetchone()[0]

    if structural_errors:
        raise ValueError("STRUCTURAL_LEDGER_INTEGRITY_FAILED")


def select_integrated(lines, connection, target_count):
    """Select targets after complete single-pass reconciliation."""

    if not isinstance(target_count, int) or isinstance(target_count, bool):
        raise ValueError("INVALID_TARGET_COUNT")

    if target_count < 0:
        raise ValueError("NEGATIVE_TARGET_COUNT")

    if connection.in_transaction:
        raise ValueError("ACTIVE_TRANSACTION_NOT_SUPPORTED")

    try:
        connection.execute("BEGIN IMMEDIATE")

        verify_inventory_consistency(connection)

        expected_eligible = connection.execute("""
            SELECT COUNT(*) FROM candidate_inventory
        """).fetchone()[0]

        connection.execute("""
            CREATE TEMP TABLE p07_integrated_structural_seen (
                qname TEXT NOT NULL,
                segment TEXT NOT NULL,
                source_sha256 TEXT NOT NULL,
                observed_count INTEGER NOT NULL
                    CHECK (observed_count > 0),
                PRIMARY KEY (qname, segment, source_sha256)
            )
        """)

        connection.execute("""
            CREATE TEMP TABLE p07_integrated_eligible_seen (
                qname TEXT NOT NULL,
                segment TEXT NOT NULL,
                PRIMARY KEY (qname, segment)
            )
        """)

        alignment_records = 0
        structural_occurrences = 0
        eligible_occurrences = 0
        selected = []

        for line in lines:
            if line.startswith("@"):
                continue

            alignment_records += 1
            record = parse_record(line)

            if not structural_candidate(record):
                continue

            qname = record["qname"]
            seg = segment(record["flag"])
            digest = hashlib.sha256(
                line.encode("utf-8")
            ).hexdigest()

            key = (qname, seg, digest)

            expected = connection.execute("""
                SELECT SUM(multiplicity)
                FROM structural_candidate_ledger
                WHERE qname = ?
                  AND segment = ?
                  AND source_sha256 = ?
            """, key).fetchone()[0]

            if expected is None:
                raise ValueError("UNEXPECTED_STRUCTURAL_CANDIDATE")

            connection.execute("""
                INSERT INTO p07_integrated_structural_seen
                VALUES (?, ?, ?, 1)
                ON CONFLICT (qname, segment, source_sha256)
                DO UPDATE SET
                    observed_count = observed_count + 1
            """, key)

            observed = connection.execute("""
                SELECT observed_count
                FROM p07_integrated_structural_seen
                WHERE qname = ?
                  AND segment = ?
                  AND source_sha256 = ?
            """, key).fetchone()[0]

            if observed > expected:
                raise ValueError("STRUCTURAL_MULTIPLICITY_EXCEEDED")

            structural_occurrences += 1

            eligible_row = connection.execute("""
                SELECT source_sha256
                FROM candidate_inventory
                WHERE qname = ? AND segment = ?
            """, (qname, seg)).fetchone()

            if eligible_row is None:
                continue

            if digest != eligible_row[0]:
                raise ValueError("SOURCE_RECORD_IDENTITY_MISMATCH")

            try:
                connection.execute("""
                    INSERT INTO p07_integrated_eligible_seen
                    VALUES (?, ?)
                """, (qname, seg))
            except Exception as exc:
                raise ValueError(
                    "DUPLICATE_ELIGIBLE_OCCURRENCE"
                ) from exc

            eligible_occurrences += 1

            if len(selected) < target_count:
                selected.append({
                    "source_ordinal": alignment_records,
                    "qname": qname,
                    "segment": seg,
                    "source_sha256": digest,
                })

        structural_mismatches = connection.execute("""
            SELECT COUNT(*)
            FROM (
                SELECT e.qname, e.segment, e.source_sha256
                FROM (
                    SELECT
                        qname,
                        segment,
                        source_sha256,
                        SUM(multiplicity) AS expected_count
                    FROM structural_candidate_ledger
                    GROUP BY qname, segment, source_sha256
                ) AS e
                LEFT JOIN p07_integrated_structural_seen AS s
                  ON e.qname = s.qname
                 AND e.segment = s.segment
                 AND e.source_sha256 = s.source_sha256
                WHERE COALESCE(s.observed_count, 0)
                      != e.expected_count
            )
        """).fetchone()[0]

        if structural_mismatches:
            raise ValueError(
                "STRUCTURAL_LEDGER_RECONCILIATION_FAILED"
            )

        if eligible_occurrences != expected_eligible:
            raise ValueError(
                "ELIGIBILITY_INVENTORY_RECONCILIATION_FAILED"
            )

        if len(selected) != target_count:
            raise ValueError("INSUFFICIENT_ELIGIBLE_RECORDS")

        connection.execute(
            "DROP TABLE p07_integrated_eligible_seen"
        )
        connection.execute(
            "DROP TABLE p07_integrated_structural_seen"
        )

        connection.commit()

        return {
            "alignment_records": alignment_records,
            "structural_occurrences": structural_occurrences,
            "eligible_occurrences": eligible_occurrences,
            "target_count": target_count,
            "selected": selected,
        }

    except BaseException:
        connection.rollback()
        raise
