#!/usr/bin/env python3
"""Extract observed P04 metrics from one validated production BAM.

Measurement and expectation comparison remain separate.
Existing outputs are never intentionally overwritten.
"""

import argparse
import fcntl
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from parse_p04_observed_metrics import (
    collect_metrics,
    publish_observed,
)

DATA_ROOT = (
    Path("/data") / Path.home().name
    / "synthetic-bam-benchmark-framework"
)
TRUTH = ROOT / "data/truth/p04_ground_truth.tsv"
METRICS_ROOT = ROOT / "results/metrics/P04"


def load_condition(sample, condition):
    with TRUTH.open(newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))

    matches = [
        row for row in rows
        if row["sample"] == sample
        and row["condition_id"] == condition
    ]

    if len(matches) != 1:
        raise ValueError("P04 condition not uniquely specified")

    return matches[0]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024), b""
        ):
            digest.update(chunk)
    return digest.hexdigest()


def publish_no_clobber(source, destination):
    destination.parent.mkdir(
        parents=True, exist_ok=True
    )

    if destination.exists() or destination.is_symlink():
        raise FileExistsError(
            f"Refusing to overwrite: {destination}"
        )

    os.link(source, destination)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", required=True)
    parser.add_argument("--condition", required=True)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()

    if args.threads < 1:
        raise ValueError("threads must be positive")

    truth_row = load_condition(args.sample, args.condition)

    prefix = f"{args.sample}.{args.condition}"
    bam = (
        DATA_ROOT / "perturbed" / args.sample
        / f"{prefix}.bam"
    )
    bai = Path(str(bam) + ".bai")
    construction_marker = (
        bam.parent / f"{prefix}.complete.json"
    )

    for path in (bam, bai, construction_marker):
        if not path.is_file():
            raise FileNotFoundError(path)

    construction = json.loads(
        construction_marker.read_text()
    )

    expected_marker = {
        "schema_version": 1,
        "perturbation_id": "P04",
        "sample": args.sample,
        "condition_id": args.condition,
        "baseline_eligible_records": int(
            truth_row["baseline_eligible_records"]
        ),
        "expected_qcfail_records_modified": int(
            truth_row["expected_qcfail_records_modified"]
        ),
        "output_bam": bam.name,
        "output_bai": bai.name,
        "source_bam": str(
            DATA_ROOT / "source_bams"
            / f"{args.sample}.bam"
        ),
        "stream_validation": "PASS",
        "bam_index": "PASS",
        "final_quickcheck": "PASS",
    }

    for field, expected in expected_marker.items():
        actual = construction.get(field)
        if type(actual) is not type(expected) or actual != expected:
            raise ValueError(
                f"Construction marker mismatch: {field}"
            )

    if truth_row["perturbation_id"] != "P04":
        raise ValueError("Invalid perturbation identity")

    for path in (bam, bai, construction_marker):
        if path.stat().st_size <= 0:
            raise ValueError(f"Empty input: {path}")

    raw_dir = METRICS_ROOT / "raw"
    observed_dir = METRICS_ROOT / "observed"
    completed_dir = METRICS_ROOT / "completed"

    destinations = {
        "flagstat": raw_dir / f"{prefix}.flagstat.txt",
        "idxstats": raw_dir / f"{prefix}.idxstats.tsv",
        "stats": raw_dir / f"{prefix}.stats.txt",
    }

    observed_path = (
        observed_dir / f"{prefix}.observed.tsv"
    )
    marker_path = (
        completed_dir / f"{prefix}.complete.json"
    )

    all_destinations = [
        *destinations.values(),
        observed_path,
        marker_path,
    ]

    lock_dir = METRICS_ROOT / ".locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_path = lock_dir / f"{prefix}.lock"

    with lock_path.open("a+") as lock:
        try:
            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
        except BlockingIOError:
            raise RuntimeError(
                f"Condition already locked: {prefix}"
            )

        if any(
            path.exists() or path.is_symlink()
            for path in all_destinations
        ):
            raise FileExistsError(
                "Existing P04 metric evidence detected"
            )

        METRICS_ROOT.mkdir(
            parents=True, exist_ok=True
        )

        with tempfile.TemporaryDirectory(
            prefix=f".{prefix}.",
            dir=METRICS_ROOT,
        ) as directory:
            work = Path(directory)

            reports = {
                "flagstat": work / "flagstat.txt",
                "idxstats": work / "idxstats.tsv",
                "stats": work / "stats.txt",
            }

            commands = {
                "flagstat": [
                    "samtools", "flagstat",
                    "-@", str(args.threads), str(bam)
                ],
                "idxstats": [
                    "samtools", "idxstats", str(bam)
                ],
                "stats": [
                    "samtools", "stats",
                    "-@", str(args.threads), str(bam)
                ],
            }

            subprocess.run(
                ["samtools", "quickcheck", "-v", str(bam)],
                check=True,
            )

            for name, command in commands.items():
                with reports[name].open("wb") as handle:
                    subprocess.run(
                        command, stdout=handle, check=True
                    )

            observed, names = collect_metrics(
                reports["flagstat"],
                reports["idxstats"],
                reports["stats"],
            )

            if len(names) != 22:
                raise ValueError(
                    "P04 observation count mismatch"
                )

            staged_observed = work / "observed.tsv"

            publish_observed(
                staged_observed,
                args.sample,
                args.condition,
                observed,
                names,
            )

            evidence = {
                "schema_version": 1,
                "perturbation_id": "P04",
                "sample": args.sample,
                "condition_id": args.condition,
                "metric_count": len(names),
                "runner_sha256": sha256(Path(__file__)),
                "parser_sha256": sha256(
                    ROOT / "scripts/parse_p04_observed_metrics.py"
                ),
                "truth_sha256": sha256(TRUTH),
                "contract_sha256": sha256(
                    ROOT / "config/p04_metric_expectations.tsv"
                ),
                "construction_marker_sha256": sha256(
                    construction_marker
                ),
                "input_bam": str(bam),
                "input_bam_size": bam.stat().st_size,
                "input_bai_size": bai.stat().st_size,
                "input_bai_sha256": sha256(bai),
                "samtools_version": subprocess.check_output(
                    ["samtools", "--version"],
                    text=True,
                ).splitlines()[0],
                "commands": commands,
                "construction_marker": str(
                    construction_marker
                ),
                "raw_reports": {
                    name: {
                        "path": str(path.relative_to(ROOT)),
                        "sha256": sha256(reports[name]),
                    }
                    for name, path in destinations.items()
                },
                "observed": {
                    "path": str(
                        observed_path.relative_to(ROOT)
                    ),
                    "sha256": sha256(staged_observed),
                },
            }

            marker_temp = work / "completion.json"
            marker_temp.write_text(
                json.dumps(evidence, indent=2) + "\n"
            )

            publication = [
                (reports[name], destination)
                for name, destination in destinations.items()
            ]
            publication.append((staged_observed, observed_path))
            publication.append((marker_temp, marker_path))

            published = []

            try:
                for source, destination in publication:
                    publish_no_clobber(source, destination)
                    published.append(destination)
            except BaseException:
                for destination in reversed(published):
                    destination.unlink(missing_ok=True)
                raise

        print(
            "PASS: P04 metric extraction complete: "
            + prefix
        )
        print("observed_metrics=22")
        print("completion_marker=" + str(marker_path))

if __name__ == "__main__":
    main()
