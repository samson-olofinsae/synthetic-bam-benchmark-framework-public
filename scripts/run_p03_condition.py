#!/usr/bin/env python3

"""
Manifest-driven execution of one full-scale P03 condition.

The ground-truth manifest is the authoritative source for:
    - sample
    - condition
    - perturbation level
    - baseline eligible-record count
    - exact expected number of duplicate-flag modifications

A condition is published to its canonical BAM/BAI paths only after:
    1. generation succeeds;
    2. streaming construction validation succeeds;
    3. BAM indexing succeeds; and
    4. final samtools quickcheck succeeds.

Dry-run mode resolves and reports the execution plan without generating
or modifying BAM files.
"""

import argparse
import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
TRUTH_MANIFEST = REPO_ROOT / "data" / "truth" / "p03_ground_truth.tsv"
GENERATION_WRAPPER = REPO_ROOT / "scripts" / "run_p03_generation.sh"
STREAM_VALIDATOR = REPO_ROOT / "scripts" / "validate_p03_stream.py"

DEFAULT_SOURCE_DIR = (
    Path("/data") / Path.home().name
    / "synthetic-bam-benchmark-framework" / "source_bams"
)
DEFAULT_OUTPUT_ROOT = Path("/data") / Path.home().name / "synthetic-bam-benchmark-framework" / "perturbed"
DEFAULT_LOG_ROOT = Path("/data") / Path.home().name / "synthetic-bam-benchmark-framework" / "logs"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run one manifest-defined P03 condition."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=TRUTH_MANIFEST,
        help="Ground-truth manifest (default: production P03 manifest).",
    )
    parser.add_argument(
        "--validator",
        type=Path,
        default=STREAM_VALIDATOR,
        help="Streaming validator (default: production P03 validator).",
    )
    parser.add_argument(
        "--sample",
        required=True,
        help="Sample identifier, e.g. SRR10353673.",
    )
    parser.add_argument(
        "--condition",
        required=True,
        help="P03 condition identifier, e.g. P03_L001.",
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=DEFAULT_SOURCE_DIR,
        help="Directory containing source BAMs.",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=DEFAULT_OUTPUT_ROOT,
        help="Root directory for generated P03 BAMs.",
    )
    parser.add_argument(
        "--log-root",
        type=Path,
        default=DEFAULT_LOG_ROOT,
        help="Root directory for P03 logs.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Resolve and print the execution plan only.",
    )
    return parser.parse_args()


def load_condition(manifest, sample, condition):
    matches = []

    if not manifest.is_file():
        raise SystemExit(
            f"ERROR: ground-truth manifest not found: {manifest}"
        )

    with manifest.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")

        required = {
            "perturbation_id",
            "condition_id",
            "sample",
            "level_percent",
            "fraction",
            "baseline_eligible_records",
            "expected_duplicate_records_modified",
        }

        if reader.fieldnames is None:
            raise SystemExit("ERROR: ground-truth manifest has no header")

        missing = required - set(reader.fieldnames)

        if missing:
            raise SystemExit(
                "ERROR: ground-truth manifest missing required columns: "
                + ", ".join(sorted(missing))
            )

        for row in reader:
            if (
                row["perturbation_id"] == "P03"
                and row["sample"] == sample
                and row["condition_id"] == condition
            ):
                matches.append(row)

    if not matches:
        raise SystemExit(
            f"ERROR: no P03 manifest row for sample={sample} "
            f"condition={condition}"
        )

    if len(matches) != 1:
        raise SystemExit(
            f"ERROR: expected exactly one manifest row for "
            f"sample={sample} condition={condition}; "
            f"found {len(matches)}"
        )

    return matches[0]


def run_logged(command, log_path):
    log_path.parent.mkdir(parents=True, exist_ok=True)

    with log_path.open("w") as log_handle:
        result = subprocess.run(
            command,
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            text=True,
        )

    if result.returncode != 0:
        raise RuntimeError(
            f"command failed with exit status "
            f"{result.returncode}; see {log_path}"
        )


def run_checked(command, label):
    result = subprocess.run(command)

    if result.returncode != 0:
        raise RuntimeError(
            f"{label} failed with exit status {result.returncode}"
        )


def main():
    args = parse_args()

    row = load_condition(args.manifest, args.sample, args.condition)

    try:
        n_duplicate = int(row["expected_duplicate_records_modified"])
        baseline_eligible_records = int(row["baseline_eligible_records"])
    except ValueError as exc:
        raise SystemExit(
            f"ERROR: invalid integer in manifest row: {exc}"
        )

    if n_duplicate < 0 or baseline_eligible_records < 0:
        raise SystemExit("ERROR: manifest counts must be non-negative")

    source_bam = args.source_dir / f"{args.sample}.bam"

    sample_output_dir = args.output_root / args.sample
    output_bam = (
        sample_output_dir
        / f"{args.sample}.{args.condition}.bam"
    )
    output_bai = Path(str(output_bam) + ".bai")

    generation_log = (
        args.log_root
        / "generation"
        / f"{args.sample}.{args.condition}.log"
    )
    validation_log = (
        args.log_root
        / "validation"
        / f"{args.sample}.{args.condition}.log"
    )

    print("P03 CONDITION PLAN")
    print(f"perturbation_id={row['perturbation_id']}")
    print(f"sample={args.sample}")
    print(f"condition_id={args.condition}")
    print(f"level_percent={row['level_percent']}")
    print(f"fraction={row['fraction']}")
    print(f"baseline_eligible_records={baseline_eligible_records}")
    print(f"expected_duplicate_records_modified={n_duplicate}")
    print(f"source_bam={source_bam}")
    print(f"output_bam={output_bam}")
    print(f"output_bai={output_bai}")
    print(f"generation_log={generation_log}")
    print(f"validation_log={validation_log}")

    if not source_bam.is_file():
        raise SystemExit(f"ERROR: source BAM not found: {source_bam}")

    if output_bam.exists() or output_bai.exists():
        raise SystemExit(
            "ERROR: output BAM or index already exists; "
            "refusing to overwrite"
        )

    if args.dry_run:
        print("dry_run=yes")
        print("generation_performed=no")
        return

    sample_output_dir.mkdir(parents=True, exist_ok=True)

    work_dir = Path(
        tempfile.mkdtemp(
            prefix=f".{args.sample}.{args.condition}.work.",
            dir=sample_output_dir,
        )
    )

    work_bam = work_dir / output_bam.name
    work_bai = Path(str(work_bam) + ".bai")

    try:
        run_logged(
            [
                str(GENERATION_WRAPPER),
                str(source_bam),
                str(work_bam),
                str(n_duplicate),
            ],
            generation_log,
        )

        run_logged(
            [
                sys.executable,
                str(args.validator),
                str(source_bam),
                str(work_bam),
                "--n-duplicate",
                str(n_duplicate),
            ],
            validation_log,
        )

        run_checked(
            ["samtools", "index", str(work_bam)],
            "samtools index",
        )

        if not work_bai.is_file():
            raise RuntimeError(
                f"expected BAM index was not created: {work_bai}"
            )

        run_checked(
            ["samtools", "quickcheck", "-v", str(work_bam)],
            "final samtools quickcheck",
        )

        # Publish only after the complete condition lifecycle has passed.
        work_bam.replace(output_bam)
        work_bai.replace(output_bai)

    except BaseException as exc:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise SystemExit(f"ERROR: condition failed: {exc}")

    shutil.rmtree(work_dir, ignore_errors=True)

    print("generation_performed=yes")
    print("stream_validation=PASS")
    print("bam_index=PASS")
    print("final_quickcheck=PASS")
    print("condition_publication=PASS")
    print("condition_status=PASS")


if __name__ == "__main__":
    main()
