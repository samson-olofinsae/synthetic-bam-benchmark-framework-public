#!/usr/bin/env python3
"""Parse P05 observed SAMtools evidence without interpreting agreement."""

import argparse
import csv
import os
import tempfile
from pathlib import Path

from build_p05_baseline_metrics import parse_flagstat, parse_stats
from validate_p05_baseline_evidence import (
    read_flagstat,
    read_idxstats,
    read_stats,
    validate_contract,
)


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "config/p05_metric_expectations.tsv"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Parse and validate 25 observed P05 metrics."
    )
    parser.add_argument("--sample", required=True)
    parser.add_argument("--condition", required=True)
    parser.add_argument("--flagstat", type=Path, required=True)
    parser.add_argument("--idxstats", type=Path, required=True)
    parser.add_argument("--stats", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def collect_metrics(flagstat_path, idxstats_path, stats_path):
    """Collect observed metrics from validated SAMtools reports."""
    parts = (
        read_flagstat(flagstat_path),
        read_idxstats(idxstats_path),
        read_stats(stats_path),
        parse_flagstat(flagstat_path),
        parse_stats(stats_path),
    )

    observed = {}
    for part in parts:
        overlap = set(observed).intersection(part)
        if overlap:
            raise ValueError(
                f"Duplicate metric ownership: {sorted(overlap)}"
            )
        observed.update(part)

    with CONTRACT.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        contract_rows = list(reader)
        validate_contract(contract_rows, reader.fieldnames)

    expected = {row["metric"] for row in contract_rows}
    if set(observed) != expected:
        raise ValueError(
            f"P05 observed metric mismatch: "
            f"missing={sorted(expected - set(observed))}; "
            f"unexpected={sorted(set(observed) - expected)}"
        )

    return observed, [row["metric"] for row in contract_rows]


def publish_observed(output, sample, condition, observed, metric_order):
    """Publish a complete observed TSV without overwriting."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Refusing to overwrite: {output}")

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            newline="",
            dir=output.parent,
            prefix=f".{output.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            writer = csv.writer(handle, delimiter="\t")
            writer.writerow(
                ["sample", "condition_id", "metric", "observed_value"]
            )
            for metric in metric_order:
                writer.writerow(
                    [sample, condition, metric, observed[metric]]
                )
            handle.flush()
            os.fsync(handle.fileno())

        os.link(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    args = parse_args()

    try:
        observed, metric_order = collect_metrics(
            args.flagstat,
            args.idxstats,
            args.stats,
        )

        publish_observed(
            args.output,
            args.sample,
            args.condition,
            observed,
            metric_order,
        )
    except (OSError, ValueError) as exc:
        raise SystemExit(f"ERROR: {exc}")

    print("P05 observed-metric extraction complete")
    print(f"sample={args.sample}")
    print(f"condition_id={args.condition}")
    print(f"observed_metrics={len(metric_order)}")
    print(f"observed_table={args.output}")


if __name__ == "__main__":
    main()
