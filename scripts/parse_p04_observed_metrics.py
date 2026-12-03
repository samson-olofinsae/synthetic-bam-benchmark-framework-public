#!/usr/bin/env python3
"""Parse 22 observed P04 metrics without interpreting agreement."""

import argparse
import csv
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_p05_baseline_evidence import (
    read_flagstat,
    read_idxstats,
    read_stats,
)
from build_p05_baseline_metrics import (
    parse_flagstat,
    parse_stats,
)

CONTRACT = ROOT / "config/p04_metric_expectations.tsv"


def collect_metrics(flagstat, idxstats, stats):
    with CONTRACT.open(newline="") as handle:
        specs = list(csv.DictReader(handle, delimiter="\t"))

    names = [row["metric"] for row in specs]

    if len(names) != 22 or len(set(names)) != 22:
        raise ValueError("Invalid P04 metric contract")

    parts = [
        read_flagstat(flagstat),
        read_idxstats(idxstats),
        read_stats(stats),
        parse_flagstat(flagstat),
        parse_stats(stats),
    ]

    combined = {}

    for part in parts:
        overlap = set(combined).intersection(part)
        if overlap:
            raise ValueError(
                f"Duplicate metric ownership: {sorted(overlap)}"
            )
        combined.update(part)

    missing = set(names) - set(combined)
    if missing:
        raise ValueError(
            f"Missing P04 metrics: {sorted(missing)}"
        )

    observed = {}

    for name in names:
        value = combined[name]

        if isinstance(value, bool):
            raise ValueError(f"Invalid boolean metric: {name}")

        number = int(value)

        if number < 0 or str(value) != str(number):
            raise ValueError(
                f"Invalid nonnegative integer: {name}={value}"
            )

        observed[name] = number

    return observed, names


def publish_observed(output, sample, condition, observed, names):
    if output.exists() or output.is_symlink():
        raise FileExistsError(
            f"Refusing to overwrite: {output}"
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=output.parent,
            prefix=".p04_observed.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            writer = csv.writer(
                handle,
                delimiter="\t",
                lineterminator="\n",
            )
            writer.writerow([
                "sample",
                "condition_id",
                "metric",
                "observed_value",
            ])

            for metric in names:
                writer.writerow([
                    sample,
                    condition,
                    metric,
                    observed[metric],
                ])

            handle.flush()
            os.fsync(handle.fileno())

        os.link(temporary, output)

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", required=True)
    parser.add_argument("--condition", required=True)
    parser.add_argument(
        "--flagstat", type=Path, required=True
    )
    parser.add_argument(
        "--idxstats", type=Path, required=True
    )
    parser.add_argument(
        "--stats", type=Path, required=True
    )
    parser.add_argument(
        "--output", type=Path, required=True
    )

    args = parser.parse_args()

    observed, names = collect_metrics(
        args.flagstat,
        args.idxstats,
        args.stats,
    )

    publish_observed(
        args.output,
        args.sample,
        args.condition,
        observed,
        names,
    )

    print("PASS: P04 observation parsing complete")
    print(f"sample={args.sample}")
    print(f"condition_id={args.condition}")
    print(f"observed_metrics={len(names)}")
    print(f"output={args.output}")


if __name__ == "__main__":
    main()
