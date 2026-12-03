#!/usr/bin/env python3

"""
Generate the P02 supplementary-alignment perturbation in SAM format.

For the first N eligible primary-mapped alignment records encountered in
input traversal order, emit:

    1. the original record unchanged; and
    2. an exact copy whose only intentional change is addition of the
       SAM SUPPLEMENTARY flag (0x800).

Input and output are SAM streams. BAM decoding/encoding is handled
externally by samtools.
"""

import argparse
import sys


SECONDARY = 0x100
UNMAPPED = 0x4
SUPPLEMENTARY = 0x800


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate P02 mapped-supplementary alignment records."
    )
    parser.add_argument(
        "--n-supplementary",
        type=int,
        required=True,
        help="Exact number of supplementary records to add.",
    )
    return parser.parse_args()


def is_eligible(flag):
    """Return True for a mapped, primary, non-supplementary alignment."""
    return (
        not flag & UNMAPPED
        and not flag & SECONDARY
        and not flag & SUPPLEMENTARY
    )


def main():
    args = parse_args()

    if args.n_supplementary < 0:
        raise SystemExit("ERROR: --n-supplementary must be >= 0")

    added = 0
    input_alignments = 0

    for line_number, line in enumerate(sys.stdin, start=1):

        # Preserve SAM headers exactly as received.
        if line.startswith("@"):
            sys.stdout.write(line)
            continue

        input_alignments += 1

        # Preserve every original alignment record unchanged.
        sys.stdout.write(line)

        if added >= args.n_supplementary:
            continue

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

        if not is_eligible(flag):
            continue

        # Construct an independent textual copy.
        supplementary = fields.copy()

        # P02's sole intentional record-level modification.
        supplementary[1] = str(flag | SUPPLEMENTARY)

        sys.stdout.write("\t".join(supplementary) + "\n")
        added += 1

    if added != args.n_supplementary:
        raise SystemExit(
            "ERROR: requested "
            f"{args.n_supplementary} supplementary records but only {added} "
            "eligible records were available"
        )

    print(
        f"P02 generation complete: "
        f"input_alignments={input_alignments} "
        f"supplementary_added={added}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
