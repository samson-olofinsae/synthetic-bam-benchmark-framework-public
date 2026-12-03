#!/usr/bin/env python3
"""Validate the P06 v0.2-A CIGAR-only synthetic transformation."""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path("results/calibration/p06_v0.2/comparison_A_cigar_only")

EXPECTED_SEQUENCE = "ACGTTGCAAGTTGACCGTAA"
EXPECTED_QUALITY = "I" * 20
EXPECTED_REFERENCES = {"chrSynA": 100, "chrSynB": 100}

EXPECTED_FIELDS = {
    0: "P06_SYN_001",
    1: "0",
    2: "chrSynA",
    3: "21",
    4: "60",
    6: "*",
    7: "0",
    8: "0",
    9: EXPECTED_SEQUENCE,
    10: EXPECTED_QUALITY,
}

CIGAR_PATTERN = re.compile(r"(\d+)([MIDNSHP=X])")


def parse_sam(text):
    headers = []
    records = []

    for line in text.splitlines():
        if not line:
            continue
        if line.startswith("@"):
            headers.append(line)
        else:
            records.append(line.split("\t"))

    return headers, records


def reference_dictionary(headers):
    references = {}

    for line in headers:
        if not line.startswith("@SQ\t"):
            continue

        attributes = dict(
            field.split(":", 1)
            for field in line.split("\t")[1:]
        )

        name = attributes["SN"]
        length = int(attributes["LN"])

        if name in references:
            raise ValueError(f"Duplicate reference: {name}")

        references[name] = length

    return references


def cigar_lengths(cigar):
    tokens = CIGAR_PATTERN.findall(cigar)

    if not tokens:
        raise ValueError(f"Invalid CIGAR: {cigar}")

    reconstructed = "".join(
        f"{length}{operation}"
        for length, operation in tokens
    )

    if reconstructed != cigar:
        raise ValueError(f"Malformed CIGAR: {cigar}")

    if any(int(length) <= 0 for length, _ in tokens):
        raise ValueError(f"Zero-length CIGAR operation: {cigar}")

    query_length = sum(
        int(length)
        for length, operation in tokens
        if operation in "MIS=X"
    )

    reference_length = sum(
        int(length)
        for length, operation in tokens
        if operation in "MDN=X"
    )

    aligned_bases = sum(
        int(length)
        for length, operation in tokens
        if operation in "MI=X"
    )

    return query_length, reference_length, aligned_bases


def validate_record(record, expected_cigar, label):
    if len(record) != 12:
        raise ValueError(
            f"{label}: expected 12 SAM fields, found {len(record)}"
        )

    for index, expected in EXPECTED_FIELDS.items():
        if record[index] != expected:
            raise ValueError(
                f"{label}: field {index + 1} differs: "
                f"{record[index]!r} != {expected!r}"
            )

    if record[5] != expected_cigar:
        raise ValueError(
            f"{label}: unexpected CIGAR {record[5]}"
        )

    if record[11] != "NM:i:0":
        raise ValueError(
            f"{label}: unexpected optional tag {record[11]}"
        )

    query_length, reference_length, aligned_bases = (
        cigar_lengths(record[5])
    )

    if query_length != len(record[9]):
        raise ValueError(f"{label}: CIGAR/query length mismatch")

    if len(record[9]) != len(record[10]):
        raise ValueError(f"{label}: sequence/quality mismatch")

    start = int(record[3])
    end = start + reference_length - 1

    if start < 1 or end > EXPECTED_REFERENCES[record[2]]:
        raise ValueError(f"{label}: reference span out of bounds")

    return aligned_bases


def load_single_sam(path):
    headers, records = parse_sam(path.read_text())

    if len(records) != 1:
        raise ValueError(
            f"{path}: expected one record, found {len(records)}"
        )

    return headers, records[0]


def decoded_bam(path):
    result = subprocess.run(
        ["samtools", "view", "-h", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )

    return parse_sam(result.stdout)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--treatment-sam",
        type=Path,
        default=ROOT / "A1_treatment.sam",
    )
    args = parser.parse_args()

    control_sam = ROOT / "A0_control.sam"
    treatment_sam = args.treatment_sam

    control_headers, control = load_single_sam(control_sam)
    treatment_headers, treatment = load_single_sam(
        treatment_sam
    )

    if control_headers != treatment_headers:
        raise ValueError("Control/treatment SAM headers differ")

    if reference_dictionary(control_headers) != EXPECTED_REFERENCES:
        raise ValueError("Unexpected SAM reference dictionary")

    control_aligned = validate_record(
        control, "20M", "A0"
    )
    treatment_aligned = validate_record(
        treatment, "10M10S", "A1"
    )

    changed_fields = [
        index
        for index, (left, right) in enumerate(
            zip(control, treatment)
        )
        if left != right
    ]

    if changed_fields != [5]:
        raise ValueError(
            f"Unexpected changed SAM fields: {changed_fields}"
        )

    print("SAM_CIGAR_ONLY_TRANSFORMATION: PASS")
    print(f"A0_ALIGNED_BASES: {control_aligned}")
    print(f"A1_ALIGNED_BASES: {treatment_aligned}")

    for stem, expected_record in (
        ("A0_control", control),
        ("A1_treatment", treatment),
    ):
        bam = ROOT / f"{stem}.bam"
        bam_headers, bam_records = decoded_bam(bam)

        if len(bam_records) != 1:
            raise ValueError(f"{stem}: BAM record count mismatch")

        if bam_records[0] != expected_record:
            raise ValueError(
                f"{stem}: SAM/BAM alignment fields differ"
            )

        if reference_dictionary(bam_headers) != EXPECTED_REFERENCES:
            raise ValueError(
                f"{stem}: BAM reference dictionary mismatch"
            )

        print(f"{stem}_SAM_BAM_EQUIVALENCE: PASS")

    print("P06_V0.2_A_TRANSFORMATION_VALIDATION: PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        ValueError,
        KeyError,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
