#!/usr/bin/env python3
"""Deterministically change MAPQ 30 to 29 in the first N eligible SAM records."""

import argparse
import sys

EXCLUDED = 0x4 | 0x100 | 0x200 | 0x400 | 0x800
SOURCE_MAPQ = 30
TARGET_MAPQ = 29


def is_eligible(flag):
    return (flag & EXCLUDED) == 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-mapq", type=int, required=True)
    args = parser.parse_args()

    if args.n_mapq < 0:
        raise SystemExit("ERROR: --n-mapq must be >= 0")

    modified = 0
    alignments = 0

    for line_number, line in enumerate(sys.stdin, 1):
        if line.startswith("@"):
            sys.stdout.write(line)
            continue

        alignments += 1
        fields = line.rstrip("\n").split("\t")

        if len(fields) < 11:
            raise SystemExit(
                f"ERROR: malformed SAM record at line {line_number}"
            )

        try:
            flag = int(fields[1])
        except ValueError:
            raise SystemExit(
                f"ERROR: invalid FLAG at line {line_number}"
            )

        try:
            mapq = int(fields[4])
        except ValueError:
            raise SystemExit(f"ERROR: invalid MAPQ at line {line_number}")

        if not 0 <= mapq <= 255:
            raise SystemExit(f"ERROR: MAPQ outside 0-255 at line {line_number}")

        if modified < args.n_mapq and is_eligible(flag) and mapq == SOURCE_MAPQ:
            fields[4] = str(TARGET_MAPQ)
            sys.stdout.write("\t".join(fields) + "\n")
            modified += 1
        else:
            sys.stdout.write(line)

    if modified != args.n_mapq:
        raise SystemExit(
            f"ERROR: requested {args.n_mapq} modifications; "
            f"completed {modified}"
        )

    print(
        f"P05 generation complete: input_alignments={alignments} "
        f"mapq_records_modified={modified}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
