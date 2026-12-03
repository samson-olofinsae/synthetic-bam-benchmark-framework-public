#!/usr/bin/env python3

"""
Generate the P03 duplicate-flag perturbation in SAM format.

For the first N eligible alignment records encountered in input traversal
order, preserve the record in place while adding only the SAM DUPLICATE
flag (0x400).

No alignment records are added or removed. All non-FLAG SAM fields are
preserved exactly. Input and output are SAM streams; BAM decoding/encoding
is handled externally by samtools.
"""

import argparse
import sys


UNMAPPED = 0x4
SECONDARY = 0x100
DUPLICATE = 0x400
SUPPLEMENTARY = 0x800


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate P03 duplicate-flag perturbations."
    )
    parser.add_argument(
        "--n-duplicate",
        type=int,
        required=True,
        help="Exact number of eligible records to mark as duplicate.",
    )
    return parser.parse_args()


def is_eligible(flag):
    """Return True for a mapped, primary, non-supplementary, non-duplicate record."""
    return (
        not flag & UNMAPPED
        and not flag & SECONDARY
        and not flag & SUPPLEMENTARY
        and not flag & DUPLICATE
    )


def main():
    args = parse_args()

    if args.n_duplicate < 0:
        raise SystemExit("ERROR: --n-duplicate must be >= 0")

    modified = 0
    input_alignments = 0

    for line_number, line in enumerate(sys.stdin, start=1):

        # Preserve SAM headers exactly as received.
        if line.startswith("@"):
            sys.stdout.write(line)
            continue

        input_alignments += 1

        fields = line.rstrip("\n").split("\t")

        if len(fields) < 11:
            raise SystemExit(
                f"ERROR: malformed SAM alignment at input line {line_number}"
            )

        try:
            flag = int(fields[1])
        except ValueError:
            raise SystemExit(
                f"ERROR: invalid FLAG at input line {line_number}: "
                f"{fields[1]!r}"
            )

        if modified < args.n_duplicate and is_eligible(flag):
            duplicate = fields.copy()

            # P03's sole intentional record-level modification.
            duplicate[1] = str(flag | DUPLICATE)

            sys.stdout.write("\t".join(duplicate) + "\n")
            modified += 1
        else:
            # Preserve every non-selected alignment record exactly.
            sys.stdout.write(line)

    if modified != args.n_duplicate:
        raise SystemExit(
            "ERROR: requested "
            f"{args.n_duplicate} duplicate-flag modifications but only "
            f"{modified} eligible records were available"
        )

    print(
        f"P03 generation complete: "
        f"input_alignments={input_alignments} "
        f"duplicate_records_modified={modified}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
