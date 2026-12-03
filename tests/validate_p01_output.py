#!/usr/bin/env python3

"""
Validate the structural invariants of a P01-generated BAM.

The generator emits each added secondary immediately after its source
primary. For the first N primary-secondary pairs, this validator requires:

    secondary FLAG = primary FLAG | 0x100

and every other SAM field to be identical.

After those N pairs, no additional secondary records are permitted.
"""

import argparse
import subprocess


SECONDARY = 0x100


def parse_args():
    parser = argparse.ArgumentParser(
        description="Validate P01 primary-secondary construction invariants."
    )
    parser.add_argument(
        "bam",
        help="P01-generated BAM to validate.",
    )
    parser.add_argument(
        "--n-secondary",
        type=int,
        required=True,
        help="Expected number of added secondary records.",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    if args.n_secondary < 0:
        raise SystemExit("FAIL: --n-secondary must be >= 0")

    result = subprocess.run(
        ["samtools", "view", args.bam],
        check=True,
        text=True,
        capture_output=True,
    )

    lines = result.stdout.splitlines()
    records = [line.split("\t") for line in lines]

    minimum_records = 2 * args.n_secondary

    if len(records) < minimum_records:
        raise SystemExit(
            f"FAIL: {len(records)} output records cannot contain "
            f"{args.n_secondary} primary-secondary pairs"
        )

    for i in range(args.n_secondary):
        primary = records[2 * i]
        secondary = records[2 * i + 1]

        if len(primary) < 11 or len(secondary) < 11:
            raise SystemExit(
                f"FAIL pair {i + 1}: malformed SAM record"
            )

        primary_flag = int(primary[1])
        secondary_flag = int(secondary[1])

        expected_secondary_flag = primary_flag | SECONDARY

        if primary_flag & SECONDARY:
            raise SystemExit(
                f"FAIL pair {i + 1}: source record is already secondary"
            )

        if secondary_flag != expected_secondary_flag:
            raise SystemExit(
                f"FAIL pair {i + 1}: FLAG {primary_flag} -> "
                f"{secondary_flag}, expected {expected_secondary_flag}"
            )

        primary_nonflag = primary[:1] + primary[2:]
        secondary_nonflag = secondary[:1] + secondary[2:]

        if primary_nonflag != secondary_nonflag:
            differing = [
                field_number
                for field_number, (a, b) in enumerate(
                    zip(primary, secondary),
                    start=1,
                )
                if a != b
            ]

            if len(primary) != len(secondary):
                differing.append("field_count")

            raise SystemExit(
                f"FAIL pair {i + 1}: fields other than FLAG differ; "
                f"differing SAM fields={differing}"
            )

    for record_number, record in enumerate(
        records[2 * args.n_secondary:],
        start=(2 * args.n_secondary) + 1,
    ):
        flag = int(record[1])

        if flag & SECONDARY:
            raise SystemExit(
                f"FAIL: unexpected secondary at output record "
                f"{record_number}"
            )

    observed_secondary = sum(
        bool(int(record[1]) & SECONDARY)
        for record in records
    )

    if observed_secondary != args.n_secondary:
        raise SystemExit(
            f"FAIL: expected {args.n_secondary} secondary records, "
            f"observed {observed_secondary}"
        )

    print("PASS: P01 field-level construction validation")
    print(f"bam={args.bam}")
    print(f"validated_secondary_pairs={args.n_secondary}")
    print(f"observed_secondary_records={observed_secondary}")
    print("all_non_FLAG_fields_identical=yes")
    print("secondary_FLAG_rule=primary_FLAG|0x100")
    print("unexpected_secondary_records=0")


if __name__ == "__main__":
    main()
