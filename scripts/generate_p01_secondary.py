#!/usr/bin/env python3

"""
Generate the P01 secondary-alignment perturbation in SAM format.

For the first N eligible primary-mapped alignment records encountered in
input traversal order, emit:

    1. the original record unchanged; and
    2. an exact copy whose only intentional change is addition of the
       SAM SECONDARY flag (0x100).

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
        description="Generate P01 mapped-secondary alignment records."
    )
    parser.add_argument(
        "--n-secondary",
        type=int,
        required=True,
        help="Exact number of secondary records to add.",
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

    if args.n_secondary < 0:
        raise SystemExit("ERROR: --n-secondary must be >= 0")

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

        if added >= args.n_secondary:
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
        secondary = fields.copy()

        # P01's sole intentional record-level modification.
        secondary[1] = str(flag | SECONDARY)

        sys.stdout.write("\t".join(secondary) + "\n")
        added += 1

    if added != args.n_secondary:
        raise SystemExit(
            "ERROR: requested "
            f"{args.n_secondary} secondary records but only {added} "
            "eligible records were available"
        )

    print(
        f"P01 generation complete: "
        f"input_alignments={input_alignments} "
        f"secondary_added={added}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
