#!/usr/bin/env python3
"""Validate all P05 metric observations against prespecified expectations."""

import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRUTH = ROOT / "data/truth/p05_ground_truth.tsv"
BASELINE = ROOT / "results/metrics/baseline/p05_baseline_metrics.tsv"
CONTRACT = ROOT / "config/p05_metric_expectations.tsv"
OBSERVED_DIR = ROOT / "results/metrics/P05/observed"
OUTPUT_DIR = ROOT / "results/metrics/P05/comparison"

RULES = {"unchanged", "baseline_plus_N", "baseline_minus_N"}

COMPARISON_FIELDS = [
    "sample", "condition_id", "expected_mapq_records_modified",
    "metric", "comparison_role", "expectation_rule", "baseline_metric",
    "baseline_value", "expected_delta", "expected_value",
    "observed_value", "observed_delta", "comparison_status",
]

SUMMARY_FIELDS = [
    "sample", "condition_id", "metrics_compared",
    "matches", "deviations", "comparison_status",
]


def read_tsv(path, required):
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"missing or symlinked input: {path}")
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if reader.fieldnames is None:
            raise ValueError(f"missing header: {path}")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"duplicate header columns: {path}")
        missing = set(required) - set(reader.fieldnames)
        if missing:
            raise ValueError(f"{path}: missing columns {sorted(missing)}")
        rows = list(reader)
    if not rows:
        raise ValueError(f"empty table: {path}")
    if any(None in row or any(v is None for v in row.values()) for row in rows):
        raise ValueError(f"malformed TSV rows: {path}")
    return reader.fieldnames, rows


def nonnegative(value, label):
    try:
        result = int(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{label}: invalid integer {value!r}") from exc
    if result < 0:
        raise ValueError(f"{label}: negative value")
    return result


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_tsv(path, fields, rows):
    with path.open("x", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=fields, delimiter="\t", lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def main():
    truth_fields, truth = read_tsv(
        TRUTH, ["perturbation_id", "sample", "condition_id",
                "expected_mapq_records_modified"]
    )
    baseline_fields, baseline = read_tsv(BASELINE, ["sample"])
    _, contract = read_tsv(
        CONTRACT, ["metric", "baseline_metric", "expectation_rule",
                   "comparison_role"]
    )

    if len(truth) != 12 or len(baseline) != 3 or len(contract) != 25:
        raise ValueError("expected 12 truth rows, 3 baseline rows and 25 metrics")

    samples = [r["sample"] for r in baseline]
    if len(set(samples)) != 3:
        raise ValueError("duplicate baseline samples")

    keys = [(r["sample"], r["condition_id"]) for r in truth]
    if len(set(keys)) != 12:
        raise ValueError("duplicate truth conditions")
    if any(r["perturbation_id"] != "P05" for r in truth):
        raise ValueError("non-P05 truth row")
    if set(r["sample"] for r in truth) != set(samples):
        raise ValueError("truth/baseline sample mismatch")
    if Counter(r["sample"] for r in truth) != Counter({s: 4 for s in samples}):
        raise ValueError("expected four conditions per sample")

    names = [r["metric"] for r in contract]
    if len(set(names)) != 25:
        raise ValueError("duplicate contract metrics")
    for r in contract:
        if r["expectation_rule"] not in RULES:
            raise ValueError(f"unsupported rule: {r['expectation_rule']}")
        if r["comparison_role"] != "PRESPECIFIED":
            raise ValueError("P05 contract requires PRESPECIFIED role")
        if r["baseline_metric"] not in baseline_fields:
            raise ValueError(f"unknown baseline metric: {r['baseline_metric']}")

    baseline_map = {r["sample"]: r for r in baseline}
    comparison_rows = []
    summary_rows = []
    inputs = [TRUTH, BASELINE, CONTRACT]

    for truth_row in truth:
        sample = truth_row["sample"]
        condition = truth_row["condition_id"]
        n = nonnegative(
            truth_row["expected_mapq_records_modified"],
            f"{sample}/{condition}:N",
        )
        observed_path = OBSERVED_DIR / f"{sample}.{condition}.observed.tsv"
        _, observations = read_tsv(
            observed_path,
            ["sample", "condition_id", "metric", "observed_value"],
        )
        inputs.append(observed_path)

        if len(observations) != 25:
            raise ValueError(f"{sample}/{condition}: expected 25 observations")
        if any(r["sample"] != sample or r["condition_id"] != condition
               for r in observations):
            raise ValueError(f"{sample}/{condition}: observation identity mismatch")
        if Counter(r["metric"] for r in observations) != Counter(names):
            raise ValueError(f"{sample}/{condition}: observed metric set mismatch")

        observed_map = {
            r["metric"]: nonnegative(r["observed_value"], r["metric"])
            for r in observations
        }
        matches = 0
        deviations = 0

        for spec in contract:
            metric = spec["metric"]
            rule = spec["expectation_rule"]
            baseline_metric = spec["baseline_metric"]
            b = nonnegative(
                baseline_map[sample][baseline_metric],
                f"{sample}:{baseline_metric}",
            )
            delta = (
                n if rule == "baseline_plus_N"
                else -n if rule == "baseline_minus_N"
                else 0
            )
            expected = b + delta
            if expected < 0:
                raise ValueError(f"{sample}/{condition}/{metric}: negative expectation")
            actual = observed_map[metric]
            status = "MATCH" if actual == expected else "DEVIATION"
            matches += status == "MATCH"
            deviations += status == "DEVIATION"

            comparison_rows.append({
                "sample": sample,
                "condition_id": condition,
                "expected_mapq_records_modified": n,
                "metric": metric,
                "comparison_role": "PRESPECIFIED",
                "expectation_rule": rule,
                "baseline_metric": baseline_metric,
                "baseline_value": b,
                "expected_delta": delta,
                "expected_value": expected,
                "observed_value": actual,
                "observed_delta": actual - b,
                "comparison_status": status,
            })

        summary_rows.append({
            "sample": sample,
            "condition_id": condition,
            "metrics_compared": 25,
            "matches": matches,
            "deviations": deviations,
            "comparison_status": "PASS" if deviations == 0 else "DEVIATION",
        })

    if len(comparison_rows) != 300 or len(summary_rows) != 12:
        raise ValueError("incomplete comparison results")

    outputs = [
        OUTPUT_DIR / "p05_m4_comparisons.tsv",
        OUTPUT_DIR / "p05_m4_summary.tsv",
        OUTPUT_DIR / "p05_m4_provenance.json",
    ]
    if any(p.exists() or p.is_symlink() for p in outputs):
        raise ValueError("refusing to overwrite existing comparison artifact")

    provenance = {
        "schema_version": 1,
        "perturbation_id": "P05",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "conditions": 12,
        "metric_comparisons": 300,
        "matches": sum(r["matches"] for r in summary_rows),
        "deviations": sum(r["deviations"] for r in summary_rows),
        "inputs_sha256": {
            str(p.relative_to(ROOT)): digest(p) for p in inputs
        },
    }

    import tempfile

    parent = OUTPUT_DIR.parent
    parent.mkdir(parents=True, exist_ok=True)

    if OUTPUT_DIR.exists() or OUTPUT_DIR.is_symlink():
        raise ValueError(f"refusing to overwrite comparison directory: {OUTPUT_DIR}")

    with tempfile.TemporaryDirectory(
        prefix=".p05_m4_staging_", dir=parent
    ) as temporary:
        staging = Path(temporary)

        write_tsv(
            staging / outputs[0].name,
            COMPARISON_FIELDS,
            comparison_rows,
        )
        write_tsv(
            staging / outputs[1].name,
            SUMMARY_FIELDS,
            summary_rows,
        )
        with (staging / outputs[2].name).open("x") as handle:
            json.dump(provenance, handle, indent=2, sort_keys=True)
            handle.write("\n")

        if OUTPUT_DIR.exists() or OUTPUT_DIR.is_symlink():
            raise ValueError(
                f"refusing to overwrite comparison directory: {OUTPUT_DIR}"
            )

        staging.rename(OUTPUT_DIR)

    print("P05 M4 comparison complete")
    print(f"conditions={len(summary_rows)}")
    print(f"metrics_compared={len(comparison_rows)}")
    print(f"matches={provenance['matches']}")
    print(f"deviations={provenance['deviations']}")
    print(f"comparison_table={outputs[0]}")
    print(f"summary_table={outputs[1]}")
    print(f"provenance={outputs[2]}")
    if provenance["deviations"]:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
