#!/usr/bin/env python3
"""Extract observed P05 metrics from one validated production BAM.

Scientific boundary:
    Measure observed values only. Do not calculate expected metric
    values or classify agreement with the P05 expectation contract.
"""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from parse_p05_observed_metrics import collect_metrics, publish_observed
from run_p05_condition import load_condition

ROOT = Path(__file__).resolve().parents[1]
TRUTH_MANIFEST = ROOT / "data/truth/p05_ground_truth.tsv"

DATA_ROOT = (
    Path("/data")
    / Path.home().name
    / "synthetic-bam-benchmark-framework"
)

PRODUCTION_ROOT = DATA_ROOT / "perturbed"
METRICS_ROOT = ROOT / "results/metrics/P05"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Extract observed metrics for one P05 condition."
    )
    parser.add_argument("--sample", required=True)
    parser.add_argument("--condition", required=True)
    parser.add_argument("--threads", type=int, default=4)
    return parser.parse_args()


def validate_marker(sample, condition):
    """Validate production marker identity against P05 ground truth."""
    row = load_condition(TRUTH_MANIFEST, sample, condition)

    eligible = int(row["baseline_eligible_records"])
    modified = int(row["expected_mapq_records_modified"])
    if eligible < 0 or modified < 0 or modified > eligible:
        raise ValueError("Invalid P05 ground-truth counts")

    sample_dir = PRODUCTION_ROOT / sample
    prefix = f"{sample}.{condition}"
    marker_path = sample_dir / f"{prefix}.complete.json"

    with marker_path.open() as handle:
        marker = json.load(handle)

    required = {
        "schema_version": 1,
        "perturbation_id": "P05",
        "sample": sample,
        "condition_id": condition,
        "baseline_eligible_records": eligible,
        "expected_mapq_records_modified": modified,
        "source_bam": str(DATA_ROOT / "source_bams" / f"{sample}.bam"),
        "output_bam": f"{prefix}.bam",
        "output_bai": f"{prefix}.bam.bai",
        "stream_validation": "PASS",
        "bam_index": "PASS",
        "final_quickcheck": "PASS",
    }

    for field, expected in required.items():
        if type(marker.get(field)) is not type(expected):
            raise ValueError(f"Marker field has wrong type: {field}")
        if marker[field] != expected:
            raise ValueError(f"Marker mismatch: {field}")

    bam = sample_dir / marker["output_bam"]
    bai = sample_dir / marker["output_bai"]
    return bam, bai, marker_path


def validate_production_files(bam, bai, marker_path):
    """Verify canonical paths, file existence and BAM readability."""
    sample_dir = marker_path.parent.resolve(strict=True)

    for path in (bam, bai):
        if path.is_symlink():
            raise ValueError(f"Symlink not permitted: {path}")
        if path.parent.resolve(strict=True) != sample_dir:
            raise ValueError(f"Unexpected production directory: {path}")
        if not path.is_file():
            raise FileNotFoundError(f"Production file missing: {path}")

    result = subprocess.run(
        ["samtools", "quickcheck", "-v", str(bam)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Fresh BAM quickcheck failed: {bam}\n{result.stderr}"
        )

    return True


def measure_condition(bam, threads, work_dir):
    """Generate raw SAMtools evidence without publishing results."""
    if threads < 1:
        raise ValueError("SAMtools thread count must be positive")

    reports = {
        "flagstat": work_dir / "flagstat.txt",
        "idxstats": work_dir / "idxstats.tsv",
        "stats": work_dir / "stats.txt",
    }

    commands = {
        "flagstat": ["samtools", "flagstat", "-@", str(threads), str(bam)],
        "idxstats": ["samtools", "idxstats", str(bam)],
        "stats": ["samtools", "stats", "-@", str(threads), str(bam)],
    }

    for name, command in commands.items():
        with reports[name].open("w") as handle:
            subprocess.run(command, stdout=handle, check=True)

    observed, metric_order = collect_metrics(
        reports["flagstat"],
        reports["idxstats"],
        reports["stats"],
    )

    return reports, observed, metric_order


def publish_file_no_clobber(source, destination):
    """Publish a complete evidence file atomically without overwriting."""
    source = Path(source)
    destination = Path(destination)

    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError(f"Missing or empty evidence file: {source}")

    destination.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        mode="wb",
        dir=destination.parent,
        prefix=f".{destination.name}.",
        suffix=".tmp",
        delete=False,
    ) as handle:
        temporary = Path(handle.name)
        try:
            with source.open("rb") as input_handle:
                while True:
                    chunk = input_handle.read(1024 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
            handle.flush()
            import os
            os.fsync(handle.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise

    try:
        import os
        os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)

    return destination


def publish_measurements(sample, condition, reports, observed, metric_order):
    """Publish raw evidence and observed metrics without interpretation."""
    prefix = f"{sample}.{condition}"
    raw_dir = METRICS_ROOT / "raw"
    observed_dir = METRICS_ROOT / "observed"

    raw_destinations = {
        "flagstat": raw_dir / f"{prefix}.flagstat.txt",
        "idxstats": raw_dir / f"{prefix}.idxstats.tsv",
        "stats": raw_dir / f"{prefix}.stats.txt",
    }
    observed_destination = (
        observed_dir / f"{prefix}.observed.tsv"
    )

    destinations = list(raw_destinations.values()) + [
        observed_destination
    ]

    existing = [path for path in destinations if path.exists()]
    if existing:
        raise FileExistsError(
            "P05 measurement evidence already exists: "
            + ", ".join(map(str, existing))
        )

    for name, destination in raw_destinations.items():
        publish_file_no_clobber(reports[name], destination)

    publish_observed(
        observed_destination,
        sample,
        condition,
        observed,
        metric_order,
    )

    return raw_destinations, observed_destination


def publish_extraction_marker(sample, condition, raw_paths, observed_path):
    """Publish completion evidence only after all measurements exist."""
    import os

    prefix = f"{sample}.{condition}"
    marker_dir = METRICS_ROOT / "completed"
    marker_path = marker_dir / f"{prefix}.complete.json"

    evidence = {
        "flagstat": raw_paths["flagstat"],
        "idxstats": raw_paths["idxstats"],
        "stats": raw_paths["stats"],
        "observed": observed_path,
    }

    for name, path in evidence.items():
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"Missing published {name} evidence: {path}")

    marker = {
        "schema_version": 1,
        "perturbation_id": "P05",
        "sample": sample,
        "condition_id": condition,
        "measurement_status": "COMPLETE",
        "raw_reports": {
            name: str(path.relative_to(ROOT))
            for name, path in raw_paths.items()
        },
        "observed_metrics": str(observed_path.relative_to(ROOT)),
        "metric_count": 25,
    }

    marker_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=marker_dir,
        prefix=f".{prefix}.",
        suffix=".tmp",
        delete=False,
    ) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(marker, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise

    try:
        os.link(temporary, marker_path)
    finally:
        temporary.unlink(missing_ok=True)

    return marker_path



def main():
    args = parse_args()
    if args.threads < 1:
        raise ValueError("--threads must be at least 1")

    bam, bai, production_marker = validate_marker(
        args.sample, args.condition
    )
    validate_production_files(bam, bai, production_marker)

    prefix = f"{args.sample}.{args.condition}"
    METRICS_ROOT.mkdir(parents=True, exist_ok=True)

    lock_path = METRICS_ROOT / "locks" / f"{prefix}.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        lock_path.mkdir()
    except FileExistsError:
        raise RuntimeError(
            f"P05 extraction lock already exists: {lock_path}"
        ) from None

    try:
        evidence_paths = [
            METRICS_ROOT / "completed" / f"{prefix}.complete.json",
            METRICS_ROOT / "raw" / f"{prefix}.flagstat.txt",
            METRICS_ROOT / "raw" / f"{prefix}.idxstats.tsv",
            METRICS_ROOT / "raw" / f"{prefix}.stats.txt",
            METRICS_ROOT / "observed" / f"{prefix}.observed.tsv",
        ]
        existing = [p for p in evidence_paths if p.exists()]
        if existing:
            raise FileExistsError(
                "Existing P05 measurement evidence requires review: "
                + ", ".join(map(str, existing))
            )

        with tempfile.TemporaryDirectory(
            prefix=f".{prefix}.",
            dir=METRICS_ROOT,
        ) as directory:
            reports, observed, metric_order = measure_condition(
                bam, args.threads, Path(directory)
            )
            raw_paths, observed_path = publish_measurements(
                args.sample, args.condition,
                reports, observed, metric_order
            )
            completion = publish_extraction_marker(
                args.sample, args.condition,
                raw_paths, observed_path
            )
    finally:
        lock_path.rmdir()

    print(f"PASS: P05 measurement extraction completed: {prefix}")
    print(f"Observed metrics: {observed_path}")
    print(f"Completion marker: {completion}")


if __name__ == "__main__":
    main()
