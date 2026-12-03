#!/usr/bin/env python3

"""
Streaming validator for full-scale P03 BAM construction.

Compares the source BAM and generated P03 BAM record by record.

For each source record:
    1. exactly one output record must exist;
    2. for the first N eligible source records, the output record must be
       identical except that FLAG has DUPLICATE (0x400) added;
    3. every other output record must be identical to its source record.

After the source is exhausted, no additional output records are permitted.

Memory use is constant with respect to BAM size.
"""

import argparse
import subprocess
import sys


UNMAPPED = 0x4
SECONDARY = 0x100
DUPLICATE = 0x400
SUPPLEMENTARY = 0x800


def parse_args():
    parser = argparse.ArgumentParser(
        description="Stream-validate a P03-generated BAM against its source."
    )
    parser.add_argument(
        "source_bam",
        help="Original source BAM.",
    )
    parser.add_argument(
        "output_bam",
        help="Generated P03 BAM.",
    )
    parser.add_argument(
        "--n-duplicate",
        type=int,
        required=True,
        help="Exact expected number of eligible records marked duplicate.",
    )
    return parser.parse_args()


def is_eligible(flag):
    return (
        not flag & UNMAPPED
        and not flag & SECONDARY
        and not flag & SUPPLEMENTARY
        and not flag & DUPLICATE
    )


def split_record(line, label, record_number):
    fields = line.rstrip("\n").split("\t")

    if len(fields) < 11:
        raise SystemExit(
            f"FAIL: malformed {label} SAM record at record "
            f"{record_number}"
        )

    try:
        flag = int(fields[1])
    except ValueError:
        raise SystemExit(
            f"FAIL: invalid FLAG in {label} record "
            f"{record_number}: {fields[1]!r}"
        )

    return fields, flag


def finish_process(process, label):
    return_code = process.wait()

    if return_code != 0:
        raise SystemExit(
            f"FAIL: samtools view failed for {label} "
            f"with exit status {return_code}"
        )


def main():
    args = parse_args()

    if args.n_duplicate < 0:
        raise SystemExit("FAIL: --n-duplicate must be >= 0")

    source_process = subprocess.Popen(
        ["samtools", "view", args.source_bam],
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    output_process = subprocess.Popen(
        ["samtools", "view", args.output_bam],
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    if source_process.stdout is None or output_process.stdout is None:
        raise SystemExit("FAIL: unable to open SAMtools output streams")

    source_records = 0
    output_records = 0
    eligible_seen = 0
    modified_duplicates = 0

    try:
        for source_line in source_process.stdout:
            source_records += 1

            output_line = output_process.stdout.readline()

            if output_line == "":
                raise SystemExit(
                    "FAIL: generated BAM ended before source BAM at "
                    f"source record {source_records}"
                )

            output_records += 1

            source_fields, source_flag = split_record(
                source_line,
                "source",
                source_records,
            )
            output_fields, output_flag = split_record(
                output_line,
                "generated",
                output_records,
            )

            eligible = is_eligible(source_flag)

            if eligible:
                eligible_seen += 1

            should_modify = eligible and modified_duplicates < args.n_duplicate

            if should_modify:
                expected_flag = source_flag | DUPLICATE

                if output_flag != expected_flag:
                    raise SystemExit(
                        "FAIL: incorrect duplicate FLAG at source "
                        f"record {source_records}: observed "
                        f"{output_flag}, expected {expected_flag}"
                    )

                source_nonflag = source_fields[:1] + source_fields[2:]
                output_nonflag = output_fields[:1] + output_fields[2:]

                if source_nonflag != output_nonflag:
                    raise SystemExit(
                        "FAIL: duplicate-marked output differs from source "
                        "in one or more non-FLAG SAM fields at source "
                        f"record {source_records}"
                    )

                modified_duplicates += 1

            else:
                if output_line != source_line:
                    raise SystemExit(
                        "FAIL: non-selected source record not preserved "
                        f"exactly at source record {source_records}"
                    )

        extra_output = output_process.stdout.readline()

        if extra_output != "":
            raise SystemExit(
                "FAIL: generated BAM contains unexpected records "
                "after source BAM was exhausted"
            )

        if modified_duplicates != args.n_duplicate:
            raise SystemExit(
                f"FAIL: expected {args.n_duplicate} duplicate-marked "
                f"records, validated {modified_duplicates}; "
                f"eligible source records seen={eligible_seen}"
            )

        if source_records != output_records:
            raise SystemExit(
                "FAIL: source/output alignment record counts differ: "
                f"source={source_records}, output={output_records}"
            )

        finish_process(source_process, "source BAM")
        finish_process(output_process, "generated BAM")

    except BaseException:
        source_process.kill()
        output_process.kill()
        source_process.wait()
        output_process.wait()
        raise

    print("PASS: P03 streaming construction validation")
    print(f"source_bam={args.source_bam}")
    print(f"output_bam={args.output_bam}")
    print(f"source_records={source_records}")
    print(f"output_records={output_records}")
    print(f"eligible_source_records={eligible_seen}")
    print(f"validated_duplicate_records={modified_duplicates}")
    print("all_nonselected_records_preserved=yes")
    print("all_non_FLAG_fields_identical=yes")
    print("duplicate_FLAG_rule=source_FLAG|0x400")
    print("source_output_record_counts_equal=yes")
    print("unexpected_output_records=0")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.exit(1)
