#!/usr/bin/env python3
"""Validate preserved baseline metrics and the P05 measurement contract."""

import csv
import re
from pathlib import Path

ORIGINAL_FLAGSTAT = {
    "in total": "flagstat_total",
    "primary": "flagstat_primary",
    "secondary": "flagstat_secondary",
    "supplementary": "flagstat_supplementary",
    "duplicates": "flagstat_duplicates",
    "mapped": "flagstat_mapped",
    "primary mapped": "flagstat_primary_mapped",
}
ORIGINAL_STATS = {
    "raw total sequences:": "stats_raw_total_sequences",
    "reads mapped:": "stats_reads_mapped",
    "reads duplicated:": "stats_reads_duplicated",
    "reads MQ0:": "stats_reads_MQ0",
    "non-primary alignments:": "stats_non_primary_alignments",
    "supplementary alignments:": "stats_supplementary_alignments",
}
ADDITIONAL_METRICS = {
    "flagstat_total_qc_passed",
    "flagstat_mapped_qc_passed",
    "flagstat_primary_mapped_qc_passed",
    "flagstat_total_qc_failed",
    "flagstat_mapped_qc_failed",
    "flagstat_primary_mapped_qc_failed",
    "stats_reads_QC_failed",
    "stats_mapq_29",
    "stats_mapq_30",
    "stats_mapq_255",
}
EXPECTED_METRICS = (
    set(ORIGINAL_FLAGSTAT.values())
    | {"idxstats_mapped", "idxstats_unmapped"}
    | set(ORIGINAL_STATS.values())
    | ADDITIONAL_METRICS
)


def integer(value, context):
    if not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError(f"{context}: invalid non-negative integer {value!r}")
    return int(value)


def validate_contract(rows, fields):
    required = {"metric", "baseline_metric", "expectation_rule", "comparison_role"}
    if set(fields) != required:
        raise ValueError("P05 contract header mismatch")
    if len(rows) != 25:
        raise ValueError("P05 contract must have exactly 25 rows")

    names = [row["metric"] for row in rows]
    if len(set(names)) != 25 or set(names) != EXPECTED_METRICS:
        raise ValueError("P05 contract metric set mismatch")

    for row in rows:
        metric = row["metric"]
        rule = (
            "baseline_plus_N" if metric == "stats_mapq_29"
            else "baseline_minus_N" if metric == "stats_mapq_30"
            else "unchanged"
        )
        if (
            row["baseline_metric"] != metric
            or row["expectation_rule"] != rule
            or row["comparison_role"] != "PRESPECIFIED"
        ):
            raise ValueError(f"P05 contract mismatch for {metric}")


def read_flagstat(path):
    values = {}
    with path.open() as handle:
        for line in handle:
            match = re.fullmatch(r"(\d+) \+ (\d+) (.+)", line.strip())
            if not match:
                continue
            passed, failed, description = match.groups()
            description = re.sub(r"\s+\(.*$", "", description)
            if description not in ORIGINAL_FLAGSTAT:
                continue
            metric = ORIGINAL_FLAGSTAT[description]
            if metric in values:
                raise ValueError(f"{path}: duplicate {metric}")
            values[metric] = int(passed) + int(failed)
    if set(values) != set(ORIGINAL_FLAGSTAT.values()):
        raise ValueError(f"{path}: incomplete flagstat evidence")
    return values


def read_idxstats(path):
    mapped = unmapped = 0
    count = 0
    with path.open(newline="") as handle:
        for line in handle:
            fields = line.rstrip("\r\n").split("\t")
            if len(fields) != 4:
                raise ValueError(f"{path}: malformed idxstats row")
            integer(fields[1], f"{path}:reference length")
            mapped += integer(fields[2], f"{path}:mapped")
            unmapped += integer(fields[3], f"{path}:unmapped")
            count += 1
    if count == 0:
        raise ValueError(f"{path}: empty idxstats")
    return {"idxstats_mapped": mapped, "idxstats_unmapped": unmapped}


def read_stats(path):
    values = {}
    with path.open() as handle:
        for line in handle:
            fields = line.rstrip("\r\n").split("\t")
            if len(fields) < 3 or fields[0] != "SN":
                continue
            label = fields[1]
            if label not in ORIGINAL_STATS:
                continue
            metric = ORIGINAL_STATS[label]
            if metric in values:
                raise ValueError(f"{path}: duplicate {metric}")
            values[metric] = integer(fields[2], f"{path}:{label}")
    if set(values) != set(ORIGINAL_STATS.values()):
        raise ValueError(f"{path}: incomplete stats evidence")
    return values


def validate_baseline(row, raw_dir):
    sample = row["sample"]
    measured = {}
    measured.update(read_flagstat(raw_dir / f"{sample}.flagstat.txt"))
    measured.update(read_idxstats(raw_dir / f"{sample}.idxstats.tsv"))
    measured.update(read_stats(raw_dir / f"{sample}.stats.txt"))

    if len(measured) != 15:
        raise ValueError(f"{sample}: expected 15 original metrics")

    for metric, actual in measured.items():
        recorded = integer(row[metric], f"{sample}:{metric}")
        if actual != recorded:
            raise ValueError(
                f"{sample}:{metric}: recorded={recorded}, raw={actual}"
            )
    return measured
