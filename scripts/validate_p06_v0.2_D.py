#!/usr/bin/env python3
"""Validate frozen P06 v0.2-D combined-representation metrics."""

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(
    "results/calibration/p06_v0.2/"
    "comparison_D_combined_representation"
)
SOURCE = Path("results/calibration/p06_chimeric_semantics")
CONTRACT = Path("config/p06_v0.2_D_metric_expectations.tsv")

EXPECTED_CONTRACT_SHA = (
    "ffa2a5341504392572122cc3ba857aa5adf8937901dadbc24b7815b2ea21e37e"
)

BAMS = {
    "control": SOURCE / "flag_only_control.bam",
    "treatment": SOURCE / "split_read_treatment.bam",
}

BAM_HASHES = {
    "control": "07a40e769ae313c830c2af16a5971762abba15a216da70034fd9c06cf0600cd7",
    "treatment": "36b843969313d13c1880b08375812c4417f4311e718e7fc72f4642ac5b45b7db",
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


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    return subprocess.run(
        args, capture_output=True, text=True, check=True
    ).stdout


def integer(value):
    number = Decimal(str(value))
    if not number.is_finite() or number != number.to_integral_value():
        raise ValueError(f"Non-integral metric value: {value}")
    return int(number)


def parse_flagstat_json(text):
    data = json.loads(text)
    passed = data["QC-passed reads"]
    failed = data["QC-failed reads"]

    return {
        metric: integer(passed[field]) + integer(failed[field])
        for metric, field in FLAG_FIELDS.items()
    }


def parse_idxstats(text):
    counts = {}

    for line in text.splitlines():
        fields = line.split("\t")
        if len(fields) != 4:
            raise ValueError("Malformed idxstats row")

        name, length, mapped, unmapped = fields

        if name in counts:
            raise ValueError(f"Duplicate reference: {name}")

        counts[name] = integer(mapped)

    if set(counts) != {"chrSynA", "chrSynB", "*"}:
        raise ValueError("Unexpected idxstats reference set")

    return {
        "idxstats_mapped_total": sum(counts.values()),
        "idxstats_chrSynA_mapped": counts["chrSynA"],
        "idxstats_chrSynB_mapped": counts["chrSynB"],
    }


def parse_stats(text):
    found = {}

    for line in text.splitlines():
        fields = line.split("\t")

        if len(fields) < 3 or fields[0] != "SN":
            continue

        key = fields[1].rstrip(":")

        if key not in STAT_FIELDS.values():
            continue

        if key in found:
            raise ValueError(f"Duplicate stats metric: {key}")

        found[key] = integer(fields[2].strip())

    if set(found) != set(STAT_FIELDS.values()):
        raise ValueError("Incomplete stats metric set")

    return {
        metric: found[name]
        for metric, name in STAT_FIELDS.items()
    }


def parse_raw_flagstat(text):
    patterns = {
        "flagstat_total": r"^(\d+) \+ (\d+) in total ",
        "flagstat_primary": r"^(\d+) \+ (\d+) primary$",
        "flagstat_supplementary": r"^(\d+) \+ (\d+) supplementary$",
        "flagstat_mapped": r"^(\d+) \+ (\d+) mapped \(",
    }

    result = {}

    for line in text.splitlines():
        for metric, pattern in patterns.items():
            match = re.search(pattern, line)
            if match:
                if metric in result:
                    raise ValueError(f"Duplicate flagstat metric: {metric}")
                result[metric] = sum(map(int, match.groups()))

    if set(result) != set(patterns):
        raise ValueError("Incomplete raw flagstat metrics")

    return result


def combine(parts):
    result = {}

    for part in parts:
        if set(result) & set(part):
            raise ValueError("Duplicate metric across parsers")
        result.update(part)

    if set(result) != EXPECTED_METRICS:
        raise ValueError("Unexpected metric set")

    return result


def fresh_metrics(bam):
    return combine([
        parse_flagstat_json(
            run("samtools", "flagstat", "-O", "json", str(bam))
        ),
        parse_idxstats(
            run("samtools", "idxstats", str(bam))
        ),
        parse_stats(
            run("samtools", "stats", str(bam))
        ),
    ])


def preserved_metrics(condition):
    return combine([
        parse_raw_flagstat(
            (ROOT / f"{condition}.flagstat.txt").read_text()
        ),
        parse_idxstats(
            (ROOT / f"{condition}.idxstats.txt").read_text()
        ),
        parse_stats(
            (ROOT / f"{condition}.stats.txt").read_text()
        ),
    ])


def load_contract(path):
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")

        if reader.fieldnames != ["metric", "control", "treatment"]:
            raise ValueError("Unexpected contract header")

        rows = list(reader)

    names = [row["metric"] for row in rows]

    if len(names) != 12 or set(names) != EXPECTED_METRICS:
        raise ValueError("Incorrect contract metric set")

    if len(names) != len(set(names)):
        raise ValueError("Duplicate contract metrics")

    for row in rows:
        for condition in BAMS:
            value = row[condition]
            if not value.isdecimal():
                raise ValueError("Invalid expected metric value")

    return rows


def verify_raw_manifest():
    manifest = ROOT / "raw_metric_manifest.tsv"

    with manifest.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        rows = list(reader)

    if reader.fieldnames != ["filename", "sha256"]:
        raise ValueError("Unexpected raw manifest header")

    expected = {
        f"{condition}.{kind}.txt"
        for condition in BAMS
        for kind in ("flagstat", "idxstats", "stats")
    }

    names = [row["filename"] for row in rows]

    if len(names) != 6 or set(names) != expected:
        raise ValueError("Unexpected raw metric inventory")

    for row in rows:
        path = ROOT / row["filename"]
        if sha256(path) != row["sha256"]:
            raise ValueError(f"Raw checksum mismatch: {path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", type=Path, default=CONTRACT)
    args = parser.parse_args()

    if sha256(CONTRACT) != EXPECTED_CONTRACT_SHA:
        raise ValueError("Frozen contract checksum mismatch")

    for condition, bam in BAMS.items():
        if sha256(bam) != BAM_HASHES[condition]:
            raise ValueError(f"{condition} BAM checksum mismatch")

    verify_raw_manifest()

    rows = load_contract(args.contract)

    fresh = {
        condition: fresh_metrics(bam)
        for condition, bam in BAMS.items()
    }

    preserved = {
        condition: preserved_metrics(condition)
        for condition in BAMS
    }

    for condition in BAMS:
        if fresh[condition] != preserved[condition]:
            raise ValueError(
                f"Fresh/preserved metric disagreement: {condition}"
            )

    print("RAW_FILE_INTEGRITY: 6/6 PASS")
    print("FRESH_PRESERVED_METRIC_EQUIVALENCE: PASS")

    passed = 0

    for row in rows:
        metric = row["metric"]

        for condition in BAMS:
            expected = int(row[condition])
            observed = fresh[condition][metric]
            ok = expected == observed
            passed += int(ok)

            print(
                f"{'PASS' if ok else 'FAIL'}\t{condition}\t"
                f"{metric}\texpected={expected}\tobserved={observed}"
            )

    print(f"SUMMARY: {passed}/24 metric checks passed")

    if passed != 24:
        print("P06_V0.2_D_METRIC_VALIDATION: FAIL")
        return 1

    print("P06_V0.2_D_METRIC_VALIDATION: PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        ValueError,
        KeyError,
        ArithmeticError,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
