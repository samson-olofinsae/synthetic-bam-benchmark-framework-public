#!/usr/bin/env python3
"""P07 strict mate-verification audit for QNAME-grouped SAM records."""

import argparse
import json
import os
import tempfile
import sys
from collections import Counter
from pathlib import Path

PAIRED = 0x1
UNMAPPED = 0x4
MATE_UNMAPPED = 0x8
FIRST = 0x40
LAST = 0x80
SECONDARY = 0x100
SUPPLEMENTARY = 0x800
MAX_GROUP_SIZE = 10000


def primary(flag):
    return not (flag & (SECONDARY | SUPPLEMENTARY))


def segment(flag):
    first = bool(flag & FIRST)
    last = bool(flag & LAST)
    if first == last:
        return None
    return "first" if first else "last"


def parse_record(line):
    fields = line.rstrip("\n").split("\t")
    if len(fields) < 11:
        raise ValueError("SAM record has fewer than 11 fields")
    return {
        "qname": fields[0],
        "flag": int(fields[1]),
        "rname": fields[2],
        "pos": int(fields[3]),
        "mapq": int(fields[4]),
        "cigar": fields[5],
        "rnext": fields[6],
        "pnext": int(fields[7]),
    }


def resolved_mate_reference(record):
    return record["rname"] if record["rnext"] == "=" else record["rnext"]


def structural_candidate(record):
    flag = record["flag"]
    return (
        primary(flag)
        and bool(flag & PAIRED)
        and bool(flag & UNMAPPED)
        and not bool(flag & MATE_UNMAPPED)
        and segment(flag) is not None
        and record["rname"] != "*"
        and record["pos"] > 0
        and record["mapq"] == 0
        and record["cigar"] == "*"
        and resolved_mate_reference(record) != "*"
        and record["pnext"] > 0
    )


def classify(candidate, group):
    flag = candidate["flag"]
    own_segment = segment(flag)
    opposite = "last" if own_segment == "first" else "first"

    same_segment_primaries = [
        record for record in group
        if primary(record["flag"])
        and segment(record["flag"]) == own_segment
    ]

    if len(same_segment_primaries) != 1:
        return "CANDIDATE_PRIMARY_AMBIGUOUS"


    mates = [
        record for record in group
        if primary(record["flag"])
        and record is not candidate
        and segment(record["flag"]) == opposite
    ]

    if not mates:
        return "MATE_ABSENT"
    if len(mates) != 1:
        return "MATE_AMBIGUOUS"

    mate = mates[0]
    mate_flag = mate["flag"]

    if not (mate_flag & PAIRED):
        return "MATE_NOT_PAIRED"
    if mate_flag & UNMAPPED:
        return "MATE_NOT_MAPPED"
    if not (mate_flag & MATE_UNMAPPED):
        return "MATE_FLAG_INCONSISTENT"
    if mate["rname"] == "*" or mate["pos"] <= 0:
        return "MATE_POSITION_INVALID"
    if (
        resolved_mate_reference(candidate) != mate["rname"]
        or candidate["pnext"] != mate["pos"]
    ):
        return "CANDIDATE_MATE_COORDINATES_INCONSISTENT"
    if (
        resolved_mate_reference(mate) != candidate["rname"]
        or mate["pnext"] != candidate["pos"]
    ):
        return "MATE_RECIPROCAL_COORDINATES_INCONSISTENT"

    return "ELIGIBLE"


def audit_group(group, counts):
    counts["qname_groups"] += 1

    for record in group:
        if structural_candidate(record):
            counts["structural_candidates"] += 1
            counts[classify(record, group)] += 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", required=True)
    args = parser.parse_args()

    counts = Counter()
    group = []
    current_qname = None

    for line in sys.stdin:
        if line.startswith("@"):
            continue

        record = parse_record(line)
        counts["alignment_records"] += 1
        qname = record["qname"]

        if current_qname is not None and qname != current_qname:
            audit_group(group, counts)
            group = []

        if len(group) >= MAX_GROUP_SIZE:
            raise RuntimeError(
                f"QNAME group exceeds {MAX_GROUP_SIZE} records: {qname}"
            )

        group.append(record)
        current_qname = qname

    if group:
        audit_group(group, counts)

    counts["ineligible_candidates"] = (
        counts["structural_candidates"] - counts["ELIGIBLE"]
    )

    metadata_keys = {
        "alignment_records",
        "qname_groups",
        "structural_candidates",
        "ineligible_candidates",
    }

    classified = sum(
        value for key, value in counts.items()
        if key not in metadata_keys
    )

    if classified != counts["structural_candidates"]:
        raise RuntimeError(
            "P07 classification reconciliation failed: "
            f"{classified} classifications for "
            f"{counts['structural_candidates']} candidates"
        )

    destination = Path(args.summary)
    if destination.exists():
        raise FileExistsError(
            f"P07 summary destination already exists: {destination}"
        )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            json.dump(dict(sorted(counts.items())), handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        # Exclusive publication: fail if destination already exists.
        os.link(temporary_path, destination)

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    print(json.dumps(dict(sorted(counts.items())), indent=2))


if __name__ == "__main__":
    main()
