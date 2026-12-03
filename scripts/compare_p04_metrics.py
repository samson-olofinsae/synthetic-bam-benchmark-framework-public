
from pathlib import Path
from collections import Counter
import argparse
import csv
import hashlib
import json
import os
import tempfile

ROOT = Path(__file__).resolve().parents[1]

TRUTH = ROOT / "data/truth/p04_ground_truth.tsv"
CONTRACT = ROOT / "config/p04_metric_expectations.tsv"

BASELINE = (
    ROOT / "results/metrics/baseline/"
    "p05_baseline_metrics.tsv"
)

METRICS = ROOT / "results/metrics/P04"
CONTROL = ROOT / "config/p04_metrics_production_v0.1.json"

PILOT = ("SRR10353673", "P04_L001")

EXPECTED_RULES = {
    "flagstat_total": "unchanged",
    "flagstat_primary": "unchanged",
    "flagstat_secondary": "unchanged",
    "flagstat_supplementary": "unchanged",
    "flagstat_duplicates": "unchanged",
    "flagstat_mapped": "unchanged",
    "flagstat_primary_mapped": "unchanged",
    "idxstats_mapped": "unchanged",
    "idxstats_unmapped": "unchanged",
    "stats_raw_total_sequences": "unchanged",
    "stats_reads_mapped": "unchanged",
    "stats_reads_duplicated": "unchanged",
    "stats_reads_MQ0": "unchanged",
    "stats_non_primary_alignments": "unchanged",
    "stats_supplementary_alignments": "unchanged",
    "flagstat_total_qc_passed": "baseline_minus_N",
    "flagstat_mapped_qc_passed": "baseline_minus_N",
    "flagstat_primary_mapped_qc_passed": "baseline_minus_N",
    "flagstat_total_qc_failed": "baseline_plus_N",
    "flagstat_mapped_qc_failed": "baseline_plus_N",
    "flagstat_primary_mapped_qc_failed": "baseline_plus_N",
    "stats_reads_QC_failed": "baseline_plus_N",
}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read_tsv(path):
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fields = reader.fieldnames
        rows = list(reader)

    require(fields is not None, f"Empty TSV: {path}")
    require(
        len(fields) == len(set(fields)),
        f"Duplicate columns: {path}",
    )

    for row in rows:
        require(
            None not in row and all(
                value is not None for value in row.values()
            ),
            f"Malformed TSV row: {path}",
        )

    return fields, rows

def integer(value):
    require(
        isinstance(value, str)
        and value.isascii()
        and value.isdecimal(),
        f"Invalid nonnegative integer: {value!r}",
    )
    return int(value)

def expected_value(baseline, n, rule):
    if rule == "unchanged":
        result = baseline
    elif rule == "baseline_minus_N":
        result = baseline - n
    elif rule == "baseline_plus_N":
        result = baseline + n
    else:
        raise ValueError(f"Unknown expectation: {rule}")

    require(result >= 0, "Negative expected count")
    return result

def load_inputs():
    _, truth_rows = read_tsv(TRUTH)
    fields, contract_rows = read_tsv(CONTRACT)

    require(len(truth_rows) == 12, "Truth row count")
    require(len(contract_rows) == 22, "Contract row count")

    truth = {}

    for row in truth_rows:
        require(
            row["perturbation_id"] == "P04",
            "Unexpected perturbation",
        )

        key = (row["sample"], row["condition_id"])

        require(key not in truth, "Duplicate condition")

        n = integer(row["expected_qcfail_records_modified"])
        eligible = integer(row["baseline_eligible_records"])

        require(0 < n <= eligible, "Invalid truth count")

        truth[key] = n

    samples = {
        "SRR10353673",
        "SRR10353687",
        "SRR10353710",
    }

    levels = {
        "P04_L001", "P04_L01",
        "P04_L1", "P04_L5",
    }

    require(
        set(truth) == {
            (sample, level)
            for sample in samples
            for level in levels
        },
        "Unexpected condition universe",
    )

    require("metric" in fields, "Missing metric column")
    require(
        "baseline_metric" in fields,
        "Missing baseline_metric column",
    )

    # Identify the rule column by its exact frozen vocabulary.
    rule_columns = [
        field for field in fields
        if set(row[field] for row in contract_rows)
        == {
            "unchanged",
            "baseline_minus_N",
            "baseline_plus_N",
        }
    ]

    require(
        len(rule_columns) == 1,
        "Expectation-rule column is ambiguous",
    )

    rule_column = rule_columns[0]
    rules = {}

    for row in contract_rows:
        metric = row["metric"]

        require(metric not in rules, "Duplicate metric")
        require(
            row["baseline_metric"] == metric,
            f"Unexpected baseline mapping: {metric}",
        )

        rules[metric] = row[rule_column]

    require(
        rules == EXPECTED_RULES,
        "Frozen expectation contract mismatch",
    )

    require(
        Counter(rules.values()) == {
            "unchanged": 15,
            "baseline_minus_N": 3,
            "baseline_plus_N": 4,
        },
        "Expectation-rule distribution mismatch",
    )

    fields, rows = read_tsv(BASELINE)

    require("sample" in fields, "Missing baseline sample")

    baseline = {}

    def add(sample, metric, value):
        if sample not in samples or metric not in rules:
            return

        key = (sample, metric)

        require(
            key not in baseline,
            f"Duplicate baseline value: {key}",
        )

        baseline[key] = integer(value)

    # Support explicitly identifiable long or wide TSV layouts.
    if "metric" in fields:
        value_columns = [
            field for field in (
                "baseline_value", "value", "observed_value"
            )
            if field in fields
        ]

        require(
            len(value_columns) == 1,
            "Baseline value column is ambiguous",
        )

        value_column = value_columns[0]

        for row in rows:
            add(
                row["sample"],
                row["metric"],
                row[value_column],
            )

    elif set(rules).issubset(fields):
        for row in rows:
            for metric in rules:
                add(row["sample"], metric, row[metric])

    else:
        raise ValueError("Unsupported baseline TSV layout")

    require(
        set(baseline) == {
            (sample, metric)
            for sample in samples
            for metric in rules
        },
        "Incomplete baseline metric coverage",
    )

    return truth, rules, baseline

def verify_control():
    control = json.loads(CONTROL.read_text())

    require(
        control["production_execution_authorised"] is True,
        "Production not authorised",
    )

    require(
        control["scope"] == "P04_METRIC_EXTRACTION_ONLY",
        "Incorrect production scope",
    )

    for name, expected in control["sha256"].items():
        path = ROOT / name
        require(
            digest(path) == expected,
            f"Frozen input fingerprint mismatch: {name}",
        )

    return control

def compare_values(sample, condition, observed,
                   truth, rules, baseline):

    require(
        set(observed) == set(rules),
        "Observed metric universe mismatch",
    )

    n = truth[(sample, condition)]
    comparisons = []

    for metric, rule in rules.items():
        base = baseline[(sample, metric)]
        expected = expected_value(base, n, rule)
        actual = observed[metric]

        comparisons.append({
            "sample": sample,
            "condition_id": condition,
            "metric": metric,
            "rule": rule,
            "baseline_value": base,
            "N": n,
            "expected_value": expected,
            "observed_value": actual,
            "difference": actual - expected,
            "status": (
                "MATCH" if actual == expected
                else "MISMATCH"
            ),
        })

    return comparisons

def read_observed(sample, condition, control):
    prefix = f"{sample}.{condition}"

    marker_path = (
        METRICS / "completed"
        / f"{prefix}.complete.json"
    )

    marker = json.loads(marker_path.read_text())

    for field, value in {
        "sample": sample,
        "condition_id": condition,
        "perturbation_id": "P04",
        "metric_count": 22,
    }.items():
        require(
            marker.get(field) == value,
            f"Completion marker mismatch: {field}",
        )

    for field, path in {
        "runner_sha256": "scripts/extract_p04_condition.py",
        "parser_sha256": "scripts/parse_p04_observed_metrics.py",
        "truth_sha256": "data/truth/p04_ground_truth.tsv",
        "contract_sha256": "config/p04_metric_expectations.tsv",
    }.items():
        require(
            marker[field] == control["sha256"][path],
            f"Measurement provenance mismatch: {field}",
        )

    construction_marker = Path(marker["construction_marker"])

    require(
        digest(construction_marker)
        == marker["construction_marker_sha256"],
        "Construction marker changed",
    )

    require(
        set(marker["raw_reports"]) == {
            "flagstat", "idxstats", "stats"
        },
        "Incomplete raw report set",
    )

    suffixes = {
        "flagstat": "flagstat.txt",
        "idxstats": "idxstats.tsv",
        "stats": "stats.txt",
    }

    for name, item in marker["raw_reports"].items():
        path = ROOT / item["path"]

        expected_path = (
            METRICS / "raw"
            / f"{prefix}.{suffixes[name]}"
        )

        require(
            path == expected_path,
            f"Unexpected raw report path: {name}",
        )

        require(
            digest(path) == item["sha256"],
            f"Raw report fingerprint mismatch: {name}",
        )

    path = ROOT / marker["observed"]["path"]

    require(
        path == METRICS / "observed"
        / f"{prefix}.observed.tsv",
        "Unexpected observed report path",
    )

    require(
        digest(path) == marker["observed"]["sha256"],
        "Observed report fingerprint mismatch",
    )

    fields, rows = read_tsv(path)

    require(
        fields == [
            "sample", "condition_id",
            "metric", "observed_value",
        ],
        "Observed TSV schema mismatch",
    )

    require(len(rows) == 22, "Observed metric count")

    observed = {}

    for row in rows:
        require(
            row["sample"] == sample
            and row["condition_id"] == condition,
            "Observed condition identity mismatch",
        )

        metric = row["metric"]

        require(
            metric not in observed,
            "Duplicate observed metric",
        )

        observed[metric] = integer(row["observed_value"])

    return observed

def publish_tsv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        mode="w",
        newline="",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as handle:
        temporary = Path(handle.name)

        writer = csv.DictWriter(
            handle,
            fieldnames=list(rows[0]),
            delimiter="\t",
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(rows)
        handle.flush()
        os.fsync(handle.fileno())

    try:
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)

def self_test():
    truth, rules, baseline = load_inputs()

    require(
        expected_value(100, 7, "unchanged") == 100,
        "Unchanged rule failure",
    )

    require(
        expected_value(100, 7, "baseline_minus_N") == 93,
        "Subtraction rule failure",
    )

    require(
        expected_value(100, 7, "baseline_plus_N") == 107,
        "Addition rule failure",
    )

    sample, condition = PILOT

    # Independent hand-specified fixture:
    # baseline=100, N=7, expected=100/93/107.
    fixture_truth = {PILOT: 7}

    fixture_baseline = {
        (sample, metric): 100 for metric in rules
    }

    fixture_observed = {}

    for metric, rule in rules.items():
        fixture_observed[metric] = {
            "unchanged": 100,
            "baseline_minus_N": 93,
            "baseline_plus_N": 107,
        }[rule]

    rows = compare_values(
        sample, condition, fixture_observed,
        fixture_truth, rules, fixture_baseline,
    )

    require(
        len(rows) == 22
        and all(row["status"] == "MATCH" for row in rows),
        "Positive comparator fixture failed",
    )

    fixture_observed["flagstat_total"] = 101

    rows = compare_values(
        sample, condition, fixture_observed,
        fixture_truth, rules, fixture_baseline,
    )

    mismatches = [
        row for row in rows
        if row["status"] == "MISMATCH"
    ]

    require(
        len(mismatches) == 1
        and mismatches[0]["metric"] == "flagstat_total"
        and mismatches[0]["difference"] == 1,
        "Discrepancy detection failed",
    )

    del fixture_observed["flagstat_total"]

    try:
        compare_values(
            sample, condition, fixture_observed,
            fixture_truth, rules, fixture_baseline,
        )
    except ValueError:
        pass
    else:
        raise ValueError("Missing metric was accepted")

    for (sample, condition), n in truth.items():
        for metric, rule in rules.items():
            expected_value(
                baseline[(sample, metric)], n, rule
            )

    print("FROZEN_CONTRACT=22_OF_22")
    print("BASELINE_COVERAGE=66_OF_66")
    print("COMPARATOR_RULE_TESTS=PASS")
    print("POSITIVE_FIXTURE=22_OF_22_MATCH")
    print("DISCREPANCY_DETECTION=PASS")
    print("MISSING_METRIC_REJECTION=PASS")
    print("EXPECTED_VALUE_DOMAIN_CHECK=264_OF_264")
    print("COMPARATOR_QUALIFICATION=PASS")

def main():
    cli = argparse.ArgumentParser()

    cli.add_argument(
        "--mode",
        required=True,
        choices=["self-test", "preflight", "pilot", "final"],
    )

    args = cli.parse_args()

    if args.mode == "self-test":
        self_test()
        return

    control = verify_control()
    truth, rules, baseline = load_inputs()

    if args.mode == "preflight":
        print("FROZEN_PRODUCTION_INPUTS=PASS")
        return

    conditions = (
        [PILOT] if args.mode == "pilot"
        else sorted(truth)
    )

    comparisons = []

    for sample, condition in conditions:
        observed = read_observed(
            sample, condition, control
        )

        rows = compare_values(
            sample, condition, observed,
            truth, rules, baseline,
        )

        comparisons.extend(rows)

        matches = sum(
            row["status"] == "MATCH" for row in rows
        )

        print(
            f"CONDITION={sample}.{condition} "
            f"MATCH={matches}/22 "
            f"MISMATCH={22-matches}"
        )

    required = 22 if args.mode == "pilot" else 264

    require(
        len(comparisons) == required,
        "Comparison count mismatch",
    )

    output = (
        METRICS / "comparison"
        / f"p04_{args.mode}_comparisons.tsv"
    )

    publish_tsv(output, comparisons)

    mismatches = [
        row for row in comparisons
        if row["status"] == "MISMATCH"
    ]

    for row in mismatches:
        print(
            "DISCREPANCY="
            + json.dumps(row, sort_keys=True)
        )

    print("COMPARISONS=" + str(required))
    print("MATCH=" + str(required - len(mismatches)))
    print("MISMATCH=" + str(len(mismatches)))
    print("COMPARISON_OUTPUT=" + str(output))
    print("COMPARISON_SHA256=" + digest(output))

    if mismatches:
        print("SCIENTIFIC_ACCEPTANCE=FAIL")
        raise SystemExit(1)

    print("SCIENTIFIC_ACCEPTANCE=PASS")

if __name__ == "__main__":
    main()
