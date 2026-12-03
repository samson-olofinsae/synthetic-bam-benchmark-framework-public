#!/usr/bin/env python3

"""
Streaming validator for full-scale P05 MAPQ construction.

Compares the source BAM and generated P05 BAM record by record.

For each source record:
    1. exactly one output record must exist;
    2. for the first N eligible source records, the output record must be
       identical except that MAPQ changes from 30 to 29;
    3. every other output record must be identical to its source record.

After the source is exhausted, no additional output records are permitted.

Memory use is constant with respect to BAM size.
"""

import argparse
import subprocess
import sys


UNMAPPED = 0x4
SECONDARY = 0x100
QCFAIL = 0x200
DUPLICATE = 0x400
SUPPLEMENTARY = 0x800
SOURCE_MAPQ = 30
TARGET_MAPQ = 29


def parse_args():
    parser = argparse.ArgumentParser(
        description="Stream-validate a P05-generated BAM against its source."
    )
    parser.add_argument(
        "source_bam",
        help="Original source BAM.",
    )
    parser.add_argument(
        "output_bam",
        help="Generated P05 BAM.",
    )
    parser.add_argument(
        "--n-mapq",
        type=int,
        required=True,
        help="Exact expected number of eligible records changed from MAPQ 30 to 29.",
    )
    parser.add_argument(
        "--expected-eligible",
        type=int,
        required=True,
        help="Frozen baseline eligible-record count.",
    )
    return parser.parse_args()


def is_eligible(flag):
    return (
        not flag & UNMAPPED
        and not flag & SECONDARY
        and not flag & SUPPLEMENTARY
        and not flag & QCFAIL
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

    try:
        mapq = int(fields[4])
    except ValueError:
        raise SystemExit(f"FAIL: invalid MAPQ in {label} record {record_number}")
    if not 0 <= mapq <= 255:
        raise SystemExit(f"FAIL: MAPQ outside 0-255 in {label} record {record_number}")
    return fields, flag, mapq


def finish_process(process, label):
    return_code = process.wait()

    if return_code != 0:
        raise SystemExit(
            f"FAIL: samtools view failed for {label} "
            f"with exit status {return_code}"
        )


def main():
    args = parse_args()

    if args.n_mapq < 0:
        raise SystemExit("FAIL: --n-mapq must be >= 0")

    if args.expected_eligible < 0:
        raise SystemExit("FAIL: --expected-eligible must be >= 0")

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
    modified_mapq = 0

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

            source_fields, source_flag, source_mapq = split_record(
                source_line,
                "source",
                source_records,
            )
            output_fields, output_flag, output_mapq = split_record(
                output_line,
                "generated",
                output_records,
            )

            eligible = is_eligible(source_flag) and source_mapq == SOURCE_MAPQ

            if eligible:
                eligible_seen += 1

            should_modify = eligible and modified_mapq < args.n_mapq

            if should_modify:
                if output_mapq != TARGET_MAPQ:
                    raise SystemExit(
                        f"FAIL: incorrect MAPQ at source record {source_records}: "
                        f"observed={output_mapq}, expected={TARGET_MAPQ}"
                    )
                if source_fields[:4] + source_fields[5:] != output_fields[:4] + output_fields[5:]:
                    raise SystemExit(
                        f"FAIL: non-MAPQ SAM fields differ at source record {source_records}"
                    )
                modified_mapq += 1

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

        if eligible_seen != args.expected_eligible:
            raise SystemExit(
                f"FAIL: eligible source count mismatch: "
                f"observed={eligible_seen}, "
                f"expected={args.expected_eligible}"
            )

        if modified_mapq != args.n_mapq:
            raise SystemExit(
                f"FAIL: expected {args.n_mapq} mapq-modified "
                f"records, validated {modified_mapq}; "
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

    print("PASS: P05 streaming construction validation")
    print(f"source_bam={args.source_bam}")
    print(f"output_bam={args.output_bam}")
    print(f"source_records={source_records}")
    print(f"output_records={output_records}")
    print(f"eligible_source_records={eligible_seen}")
    print(f"expected_eligible_records={args.expected_eligible}")
    print(f"validated_mapq_records={modified_mapq}")
    print("all_nonselected_records_preserved=yes")
    print("all_non_MAPQ_fields_identical=yes")
    print("mapq_rule=30_to_29")
    print("source_output_record_counts_equal=yes")
    print("unexpected_output_records=0")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.exit(1)
