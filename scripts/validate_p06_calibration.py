#!/usr/bin/env python3
import argparse
import csv
import json
from decimal import Decimal
import subprocess
import sys
from pathlib import Path

ROOT = Path("results/calibration/p06_chimeric_semantics")
CONTRACT = Path("config/p06_metric_expectations_v0.1.tsv")
BAMS = {
    "control": ROOT / "flag_only_control.bam",
    "treatment": ROOT / "split_read_treatment.bam",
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
    "stats_bases_mapped_cigar": "bases mapped (cigar)",
}

EXPECTED_METRICS = set(FLAG_FIELDS) | set(STAT_FIELDS) | {
    "idxstats_mapped_total",
    "idxstats_chrSynA_mapped",
    "idxstats_chrSynB_mapped",
}

def run(*args):
    result = subprocess.run(
        args, text=True, capture_output=True, check=True
    )
    return result.stdout

def extract(bam):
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
            raise ValueError("Duplicate idxstats reference")
        idx[name] = int(mapped)
    if not {"chrSynA", "chrSynB", "*"}.issubset(idx):
        raise ValueError("Missing expected idxstats references")
    observed["idxstats_mapped_total"] = sum(idx.values())
    observed["idxstats_chrSynA_mapped"] = idx["chrSynA"]
    observed["idxstats_chrSynB_mapped"] = idx["chrSynB"]

    stats = {}
    for line in run("samtools", "stats", str(bam)).splitlines():
        fields = line.split("\t")
        if len(fields) >= 3 and fields[0] == "SN":
            key = fields[1].rstrip(":")
            if key not in STAT_FIELDS.values():
                continue
            if key in stats:
                raise ValueError("Duplicate stats summary key")
            value = Decimal(fields[2])
            if not value.is_finite() or value != value.to_integral_value():
                raise ValueError(f"Non-integral stats value: {key}={fields[2]}")
            stats[key] = int(value)
    for metric, key in STAT_FIELDS.items():
        observed[metric] = stats[key]

    return observed

def main():
    parser = argparse.ArgumentParser(description="Validate P06 calibration metrics")
    parser.add_argument("--contract", type=Path, default=CONTRACT)
    args = parser.parse_args()
    with args.contract.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if reader.fieldnames != ["metric", "control", "treatment"]:
            raise ValueError("Unexpected contract header")
        rows = list(reader)

    names = [row["metric"] for row in rows]
    if len(names) != len(EXPECTED_METRICS) or set(names) != EXPECTED_METRICS:
        raise ValueError("Contract metric names or count mismatch")

    observed = {name: extract(bam) for name, bam in BAMS.items()}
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
            failures += actual != expected

    print(
        f"SUMMARY: {len(rows) * len(BAMS) - failures}/"
        f"{len(rows) * len(BAMS)} metric checks passed"
    )
    return 1 if failures else 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
