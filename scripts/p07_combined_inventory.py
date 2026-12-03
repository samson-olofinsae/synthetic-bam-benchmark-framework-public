#!/usr/bin/env python3
"""P07 combined SQLite inventory builder.

Synthetic validation only.
No BAM modification or production execution.
"""

from p07_candidate_inventory import (
    audit_and_insert,
    initialise_inventory,
)
from p07_structural_candidate_ledger import (
    initialise_ledger,
    insert_group,
)
from p07_integrated_target_selection import (
    verify_inventory_consistency,
)
from p07_mate_eligibility import (
    MAX_GROUP_SIZE,
    parse_record,
)


def build_combined_inventory(lines, connection):
    """Build both P07 inventories atomically from grouped SAM input."""

    if connection.in_transaction:
        raise ValueError("ACTIVE_TRANSACTION_NOT_SUPPORTED")

    connection.execute("BEGIN IMMEDIATE")

    try:
        initialise_inventory(connection)
        initialise_ledger(connection)

        group = []
        current_qname = None

        alignment_records = 0
        qname_groups = 0
        eligible_candidates = 0
        structural_occurrences = 0
        ledger_eligible = 0

        def finish_group():
            nonlocal qname_groups
            nonlocal eligible_candidates
            nonlocal structural_occurrences
            nonlocal ledger_eligible

            if not group:
                return

            eligible_candidates += audit_and_insert(
                group, connection
            )

            result = insert_group(
                [line for _, line in group],
                connection,
            )

            structural_occurrences += result[
                "structural_occurrences"
            ]

            ledger_eligible += result[
                "eligible_occurrences"
            ]

            connection.execute(
                "INSERT INTO completed_qname_groups VALUES (?)",
                (current_qname,),
            )

            qname_groups += 1

        for line in lines:
            if line.startswith("@"):
                continue

            record = parse_record(line)
            qname = record["qname"]

            if current_qname is not None and qname != current_qname:
                finish_group()
                group = []

                if connection.execute(
                    """
                    SELECT 1
                    FROM completed_qname_groups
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
            alignment_records += 1

        finish_group()

        stored = connection.execute(
            "SELECT COUNT(*) FROM candidate_inventory"
        ).fetchone()[0]

        if stored != eligible_candidates:
            raise ValueError("INVENTORY_COUNT_MISMATCH")

        if ledger_eligible != eligible_candidates:
            raise ValueError("LEDGER_ELIGIBILITY_COUNT_MISMATCH")

        verify_inventory_consistency(connection)

        connection.commit()

        return {
            "alignment_records": alignment_records,
            "qname_groups": qname_groups,
            "eligible_candidates": eligible_candidates,
            "stored_candidates": stored,
            "structural_occurrences": structural_occurrences,
            "ledger_eligible": ledger_eligible,
        }

    except BaseException:
        connection.rollback()
        raise
