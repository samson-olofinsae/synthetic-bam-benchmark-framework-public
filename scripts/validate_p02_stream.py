#!/usr/bin/env python3

"""
Streaming validator for full-scale P02 BAM construction.

Compares the source BAM and generated P02 BAM record by record.

For each source record:
    1. the next output record must be identical to the source record;
    2. for the first N eligible source records, the following output record
       must be identical except that FLAG has SUPPLEMENTARY (0x800) added.

After the source is exhausted, no additional output records are permitted.

Memory use is constant with respect to BAM size.
"""

import argparse
import subprocess
import sys


SECONDARY = 0x100
UNMAPPED = 0x4
SUPPLEMENTARY = 0x800


def parse_args():
    parser = argparse.ArgumentParser(
        description="Stream-validate a P02-generated BAM against its source."
    )
    parser.add_argument(
        "source_bam",
        help="Original source BAM.",
    )
    parser.add_argument(
        "output_bam",
        help="Generated P02 BAM.",
    )
    parser.add_argument(
        "--n-supplementary",
        type=int,
        required=True,
        help="Exact expected number of inserted supplementary records.",
    )
    return parser.parse_args()


def is_eligible(flag):
    return (
        not flag & UNMAPPED
        and not flag & SECONDARY
        and not flag & SUPPLEMENTARY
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

    if args.n_supplementary < 0:
        raise SystemExit("FAIL: --n-supplementary must be >= 0")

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
    inserted_supplementaries = 0
    eligible_seen = 0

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

            if output_line != source_line:
                raise SystemExit(
                    "FAIL: source record not preserved exactly at "
                    f"source record {source_records}"
                )

            source_fields, source_flag = split_record(
                source_line,
                "source",
                source_records,
            )

            if not is_eligible(source_flag):
                continue

            eligible_seen += 1

            if inserted_supplementaries >= args.n_supplementary:
                continue

            supplementary_line = output_process.stdout.readline()

            if supplementary_line == "":
                raise SystemExit(
                    "FAIL: missing expected supplementary after source "
                    f"record {source_records}"
                )

            output_records += 1

            supplementary_fields, supplementary_flag = split_record(
                supplementary_line,
                "generated supplementary",
                output_records,
            )

            expected_flag = source_flag | SUPPLEMENTARY

            if supplementary_flag != expected_flag:
                raise SystemExit(
                    "FAIL: incorrect supplementary FLAG after source "
                    f"record {source_records}: observed "
                    f"{supplementary_flag}, expected {expected_flag}"
                )

            source_nonflag = source_fields[:1] + source_fields[2:]
            supplementary_nonflag = (
                supplementary_fields[:1] + supplementary_fields[2:]
            )

            if source_nonflag != supplementary_nonflag:
                raise SystemExit(
                    "FAIL: generated supplementary differs from source "
                    "in one or more non-FLAG SAM fields after source "
                    f"record {source_records}"
                )

            inserted_supplementaries += 1

        extra_output = output_process.stdout.readline()

        if extra_output != "":
            raise SystemExit(
                "FAIL: generated BAM contains unexpected records "
                "after source BAM was exhausted"
            )

        if inserted_supplementaries != args.n_supplementary:
            raise SystemExit(
                f"FAIL: expected {args.n_supplementary} inserted "
                f"supplementaries, validated {inserted_supplementaries}; "
                f"eligible source records seen={eligible_seen}"
            )

        finish_process(source_process, "source BAM")
        finish_process(output_process, "generated BAM")

    except BaseException:
        source_process.kill()
        output_process.kill()
        source_process.wait()
        output_process.wait()
        raise

    print("PASS: P02 streaming construction validation")
    print(f"source_bam={args.source_bam}")
    print(f"output_bam={args.output_bam}")
    print(f"source_records={source_records}")
    print(f"output_records={output_records}")
    print(f"eligible_source_records={eligible_seen}")
    print(f"validated_supplementary_records={inserted_supplementaries}")
    print("all_source_records_preserved=yes")
    print("all_non_FLAG_fields_identical=yes")
    print("supplementary_FLAG_rule=source_FLAG|0x800")
    print("unexpected_output_records=0")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.exit(1)
