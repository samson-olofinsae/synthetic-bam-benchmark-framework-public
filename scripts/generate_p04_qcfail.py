#!/usr/bin/env python3
"""Deterministically add QCFAIL (0x200) to the first N eligible SAM records."""

import argparse
import sys

EXCLUDED = 0x4 | 0x100 | 0x200 | 0x800
QCFAIL = 0x200


def is_eligible(flag):
    return (flag & EXCLUDED) == 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-qcfail", type=int, required=True)
    args = parser.parse_args()

    if args.n_qcfail < 0:
        raise SystemExit("ERROR: --n-qcfail must be >= 0")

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

        if modified < args.n_qcfail and is_eligible(flag):
            fields[1] = str(flag | QCFAIL)
            sys.stdout.write("\t".join(fields) + "\n")
            modified += 1
        else:
            sys.stdout.write(line)

    if modified != args.n_qcfail:
        raise SystemExit(
            f"ERROR: requested {args.n_qcfail} modifications; "
            f"completed {modified}"
        )

    print(
        f"P04 generation complete: input_alignments={alignments} "
        f"qcfail_records_modified={modified}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
