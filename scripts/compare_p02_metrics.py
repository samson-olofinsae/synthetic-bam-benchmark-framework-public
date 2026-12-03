#!/usr/bin/env python3

import argparse
import csv
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]

DEFAULT_BASELINE = (
    PROJECT_DIR
    / "results"
    / "metrics"
    / "baseline"
    / "baseline_characterization.tsv"
)

DEFAULT_TRUTH = (
    PROJECT_DIR
    / "data"
    / "truth"
    / "p02_ground_truth.tsv"
)

DEFAULT_EXPECTATIONS = (
    PROJECT_DIR
    / "config"
    / "p02_metric_expectations.tsv"
)


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Compare observed P02 SAMtools metrics with "
            "prespecified expectations."
        )
    )

    parser.add_argument("--sample", required=True)
    parser.add_argument("--condition", required=True)

    parser.add_argument(
        "--observed",
        type=Path,
        required=True,
        help="Observed long-format metric TSV.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output long-format comparison TSV.",
    )

    parser.add_argument(
        "--baseline",
        type=Path,
        default=DEFAULT_BASELINE,
    )

    parser.add_argument(
        "--truth",
        type=Path,
        default=DEFAULT_TRUTH,
    )

    parser.add_argument(
        "--expectations",
        type=Path,
        default=DEFAULT_EXPECTATIONS,
    )

    return parser.parse_args()


def read_tsv(path):
    if not path.is_file():
        raise ValueError(f"file not found: {path}")

    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")

        if reader.fieldnames is None:
            raise ValueError(f"missing TSV header: {path}")

        return reader.fieldnames, list(reader)


def require_columns(path, fieldnames, required):
    missing = [column for column in required if column not in fieldnames]

    if missing:
        raise ValueError(
            f"{path}: missing required columns: "
            + ", ".join(missing)
        )


def parse_nonnegative_int(value, label):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label}: expected integer, found {value!r}")

    if parsed < 0:
        raise ValueError(f"{label}: expected non-negative integer")

    return parsed


def load_baseline(path, sample):
    fields, rows = read_tsv(path)

    require_columns(
        path,
        fields,
        ["sample"],
    )

    matches = [row for row in rows if row["sample"] == sample]

    if len(matches) != 1:
        raise ValueError(
            f"{path}: expected exactly one baseline row for "
            f"{sample}, found {len(matches)}"
        )

    return fields, matches[0]


def load_truth(path, sample, condition):
    fields, rows = read_tsv(path)

    require_columns(
        path,
        fields,
        [
            "perturbation_id",
            "condition_id",
            "sample",
            "expected_supplementary_added",
            "selected_duplicate_records",
        ],
    )

    matches = [
        row
        for row in rows
        if row["perturbation_id"] == "P02"
        and row["sample"] == sample
        and row["condition_id"] == condition
    ]

    if len(matches) != 1:
        raise ValueError(
            f"{path}: expected exactly one P02 truth row for "
            f"{sample}/{condition}, found {len(matches)}"
        )

    return matches[0]


def load_expectations(path):
    fields, rows = read_tsv(path)

    require_columns(
        path,
        fields,
        [
            "metric",
            "baseline_metric",
            "expectation_rule",
            "comparison_role",
        ],
    )

    if not rows:
        raise ValueError(f"{path}: expectation table is empty")

    seen = set()

    for row in rows:
        metric = row["metric"]

        if metric in seen:
            raise ValueError(
                f"{path}: duplicate expectation metric: {metric}"
            )

        seen.add(metric)

        rule = row["expectation_rule"]
        role = row["comparison_role"]

        if rule not in {
            "baseline_plus_N",
            "baseline_plus_D",
            "unchanged",
            "observe_only",
            "zero",
        }:
            raise ValueError(
                f"{path}: unsupported expectation rule "
                f"{rule!r} for {metric}"
            )

        if role not in {"PRESPECIFIED", "OBSERVATIONAL"}:
            raise ValueError(
                f"{path}: unsupported comparison role "
                f"{role!r} for {metric}"
            )

        if rule == "observe_only" and role != "OBSERVATIONAL":
            raise ValueError(
                f"{path}: observe_only metric {metric} must "
                "have OBSERVATIONAL role"
            )

        if role == "OBSERVATIONAL" and rule != "observe_only":
            raise ValueError(
                f"{path}: OBSERVATIONAL metric {metric} must "
                "use observe_only"
            )

    return rows


def load_observed(path, sample, condition):
    fields, rows = read_tsv(path)

    require_columns(
        path,
        fields,
        [
            "sample",
            "condition_id",
            "metric",
            "observed_value",
        ],
    )

    selected = [
        row
        for row in rows
        if row["sample"] == sample
        and row["condition_id"] == condition
    ]

    if not selected:
        raise ValueError(
            f"{path}: no observations for {sample}/{condition}"
        )

    observed = {}

    for row in selected:
        metric = row["metric"]

        if metric in observed:
            raise ValueError(
                f"{path}: duplicate observed metric: {metric}"
            )

        observed[metric] = parse_nonnegative_int(
            row["observed_value"],
            f"{path}:{metric}",
        )

    return observed


def main():
    args = parse_args()

    baseline_fields, baseline = load_baseline(
        args.baseline,
        args.sample,
    )

    truth = load_truth(
        args.truth,
        args.sample,
        args.condition,
    )

    expectations = load_expectations(args.expectations)

    observed = load_observed(
        args.observed,
        args.sample,
        args.condition,
    )

    n_supplementary = parse_nonnegative_int(
        truth["expected_supplementary_added"],
        "expected_supplementary_added",
    )

    selected_duplicate_records = parse_nonnegative_int(
        truth["selected_duplicate_records"],
        "selected_duplicate_records",
    )

    expected_metric_names = {row["metric"] for row in expectations}
    observed_metric_names = set(observed)

    missing_observed = expected_metric_names - observed_metric_names
    unexpected_observed = observed_metric_names - expected_metric_names

    if missing_observed:
        raise ValueError(
            "missing observed metrics: "
            + ", ".join(sorted(missing_observed))
        )

    if unexpected_observed:
        raise ValueError(
            "unexpected observed metrics: "
            + ", ".join(sorted(unexpected_observed))
        )

    output_rows = []
    prespecified_matches = 0
    prespecified_deviations = 0
    observational_metrics = 0

    for spec in expectations:
        metric = spec["metric"]
        baseline_metric = spec["baseline_metric"]
        rule = spec["expectation_rule"]
        role = spec["comparison_role"]

        observed_value = observed[metric]

        if rule == "observe_only":
            if baseline_metric not in baseline_fields:
                raise ValueError(
                    f"baseline metric not found: {baseline_metric}"
                )

            baseline_value = parse_nonnegative_int(
                baseline[baseline_metric],
                baseline_metric,
            )

            expected_delta = "NA"
            expected_value = "NA"
            observed_delta = observed_value - baseline_value
            comparison_status = "OBSERVED_ONLY"
            observational_metrics += 1

        elif rule == "zero":
            baseline_value = "NA"
            expected_delta = "NA"
            expected_value = 0
            observed_delta = "NA"

            if observed_value == expected_value:
                comparison_status = "MATCH"
                prespecified_matches += 1
            else:
                comparison_status = "DEVIATION"
                prespecified_deviations += 1

        else:
            if baseline_metric not in baseline_fields:
                raise ValueError(
                    f"baseline metric not found: {baseline_metric}"
                )

            baseline_value = parse_nonnegative_int(
                baseline[baseline_metric],
                baseline_metric,
            )

            if rule == "baseline_plus_N":
                expected_delta = n_supplementary
                expected_value = baseline_value + n_supplementary
            elif rule == "baseline_plus_D":
                expected_delta = selected_duplicate_records
                expected_value = baseline_value + selected_duplicate_records
            elif rule == "unchanged":
                expected_delta = 0
                expected_value = baseline_value
            else:
                raise ValueError(
                    f"unhandled expectation rule: {rule}"
                )

            observed_delta = observed_value - baseline_value

            if observed_value == expected_value:
                comparison_status = "MATCH"
                prespecified_matches += 1
            else:
                comparison_status = "DEVIATION"
                prespecified_deviations += 1

        output_rows.append(
            {
                "sample": args.sample,
                "condition_id": args.condition,
                "expected_supplementary_added": n_supplementary,
                "selected_duplicate_records": selected_duplicate_records,
                "metric": metric,
                "comparison_role": role,
                "expectation_rule": rule,
                "baseline_metric": baseline_metric,
                "baseline_value": baseline_value,
                "expected_delta": expected_delta,
                "expected_value": expected_value,
                "observed_value": observed_value,
                "observed_delta": observed_delta,
                "comparison_status": comparison_status,
            }
        )

    if args.output.exists():
        raise ValueError(
            f"refusing to overwrite existing output: {args.output}"
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "sample",
        "condition_id",
        "expected_supplementary_added",
        "selected_duplicate_records",
        "metric",
        "comparison_role",
        "expectation_rule",
        "baseline_metric",
        "baseline_value",
        "expected_delta",
        "expected_value",
        "observed_value",
        "observed_delta",
        "comparison_status",
    ]

    with args.output.open("x", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(output_rows)

    print("P02 metric comparison complete")
    print(f"sample={args.sample}")
    print(f"condition_id={args.condition}")
    print(f"expected_supplementary_added={n_supplementary}")
    print(f"selected_duplicate_records={selected_duplicate_records}")
    print(f"metrics_compared={len(output_rows)}")
    print(f"prespecified_matches={prespecified_matches}")
    print(f"prespecified_deviations={prespecified_deviations}")
    print(f"observational_metrics={observational_metrics}")
    print(f"comparison_table={args.output}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
