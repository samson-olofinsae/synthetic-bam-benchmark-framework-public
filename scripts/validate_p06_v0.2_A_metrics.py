#!/usr/bin/env python3
"""Validate prespecified P06 v0.2-A CIGAR-only metric expectations."""

import argparse
import csv
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path("results/calibration/p06_v0.2/comparison_A_cigar_only")
CONTRACT = Path("config/p06_v0.2_A_metric_expectations.tsv")

BAMS = {
    "control": ROOT / "A0_control.bam",
    "treatment": ROOT / "A1_treatment.bam",
}

FLAG_FIELDS = {
    "flagstat_total": "total",
    "flagstat_primary": "primary",
    "flagstat_supplementary": "supplementary",
    "flagstat_mapped": "mapped",
}

STAT_FIELDS = {
    "stats_raw_total_sequences": "raw total sequences",
    "stats_reads_mapped": "reads mapped",
    "stats_supplementary_alignments": "supplementary alignments",
    "stats_bases_mapped": "bases mapped",
    "stats_bases_mapped_cigar": "bases mapped (cigar)",
}

IDX_FIELDS = {
    "idxstats_mapped_total",
    "idxstats_chrSynA_mapped",
    "idxstats_chrSynB_mapped",
}

EXPECTED_METRICS = set(FLAG_FIELDS) | set(STAT_FIELDS) | IDX_FIELDS


def run(*args):
    result = subprocess.run(
        args, text=True, capture_output=True, check=True
    )
    return result.stdout


def extract(bam):
    if not bam.is_file():
        raise FileNotFoundError(bam)

    observed = {}

    flag = json.loads(run("samtools", "flagstat", "-O", "json", str(bam)))
    passed = flag["QC-passed reads"]
    failed = flag["QC-failed reads"]

    for metric, field in FLAG_FIELDS.items():
        observed[metric] = int(passed[field]) + int(failed[field])

    idx = {}
    for line in run("samtools", "idxstats", str(bam)).splitlines():
        fields = line.split()
        if len(fields) != 4:
            raise ValueError("Unexpected idxstats row")

        name, length, mapped, unmapped = fields

        if name in idx:
            raise ValueError(f"Duplicate idxstats reference: {name}")

        idx[name] = int(mapped)

    if set(idx) != {"chrSynA", "chrSynB", "*"}:
        raise ValueError(f"Unexpected idxstats references: {sorted(idx)}")

    observed["idxstats_mapped_total"] = sum(idx.values())
    observed["idxstats_chrSynA_mapped"] = idx["chrSynA"]
    observed["idxstats_chrSynB_mapped"] = idx["chrSynB"]

    stats = {}

    for line in run("samtools", "stats", str(bam)).splitlines():
        fields = line.split("\t")

        if len(fields) < 3 or fields[0] != "SN":
            continue

        key = fields[1].rstrip(":")

        if key not in STAT_FIELDS.values():
            continue

        if key in stats:
            raise ValueError(f"Duplicate stats key: {key}")

        value = Decimal(fields[2])

        if not value.is_finite() or value != value.to_integral_value():
            raise ValueError(f"Non-integral stats value: {key}")

        stats[key] = int(value)

    for metric, key in STAT_FIELDS.items():
        if key not in stats:
            raise ValueError(f"Missing stats key: {key}")
        observed[metric] = stats[key]

    if set(observed) != EXPECTED_METRICS:
        raise ValueError("Extracted metric set mismatch")

    return observed


def load_contract(path):
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")

        if reader.fieldnames != ["metric", "control", "treatment"]:
            raise ValueError("Unexpected contract header")

        rows = list(reader)

    names = [row["metric"] for row in rows]

    if len(names) != len(EXPECTED_METRICS):
        raise ValueError("Incorrect contract metric count")

    if len(set(names)) != len(names):
        raise ValueError("Duplicate contract metrics")

    if set(names) != EXPECTED_METRICS:
        raise ValueError("Contract metric set mismatch")

    for row in rows:
        for condition in BAMS:
            value = row[condition]
            if not value.isdecimal():
                raise ValueError(
                    f"Invalid expected value: {row['metric']}={value}"
                )

    return rows


def main():
    parser = argparse.ArgumentParser(
        description="Validate P06 v0.2-A prespecified metrics"
    )
    parser.add_argument("--contract", type=Path, default=CONTRACT)
    args = parser.parse_args()

    rows = load_contract(args.contract)
    observed = {
        condition: extract(bam)
        for condition, bam in BAMS.items()
    }

    failures = 0

    for row in rows:
        metric = row["metric"]

        for condition in BAMS:
            expected = int(row[condition])
            actual = observed[condition][metric]
            status = "PASS" if actual == expected else "FAIL"

            print(
                f"{status}\t{condition}\t{metric}"
                f"\texpected={expected}\tobserved={actual}"
            )

            if actual != expected:
                failures += 1

    total = len(rows) * len(BAMS)

    print(f"SUMMARY: {total - failures}/{total} metric checks passed")

    return 1 if failures else 0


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
