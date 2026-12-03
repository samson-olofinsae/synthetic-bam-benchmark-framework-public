#!/usr/bin/env python3

"""
Manifest-driven execution of one full-scale P04 condition.

The ground-truth manifest is the authoritative source for:
    - sample
    - condition
    - perturbation level
    - baseline eligible-record count
    - exact expected number of qcfail-flag modifications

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
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
TRUTH_MANIFEST = REPO_ROOT / "data" / "truth" / "p04_ground_truth.tsv"
GENERATION_WRAPPER = REPO_ROOT / "scripts" / "run_p04_generation.sh"
STREAM_VALIDATOR = REPO_ROOT / "scripts" / "validate_p04_stream.py"

DEFAULT_SOURCE_DIR = (
    Path("/data") / Path.home().name
    / "synthetic-bam-benchmark-framework" / "source_bams"
)
DEFAULT_OUTPUT_ROOT = Path("/data") / Path.home().name / "synthetic-bam-benchmark-framework" / "perturbed"
DEFAULT_LOG_ROOT = Path("/data") / Path.home().name / "synthetic-bam-benchmark-framework" / "logs"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run one manifest-defined P04 condition."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=TRUTH_MANIFEST,
        help="Ground-truth manifest (default: production P04 manifest).",
    )
    parser.add_argument(
        "--validator",
        type=Path,
        default=STREAM_VALIDATOR,
        help="Streaming validator (default: production P04 validator).",
    )
    parser.add_argument(
        "--sample",
        required=True,
        help="Sample identifier, e.g. SRR10353673.",
    )
    parser.add_argument(
        "--condition",
        required=True,
        help="P04 condition identifier, e.g. P04_L001.",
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
        help="Root directory for generated P04 BAMs.",
    )
    parser.add_argument(
        "--log-root",
        type=Path,
        default=DEFAULT_LOG_ROOT,
        help="Root directory for P04 logs.",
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
            "expected_qcfail_records_modified",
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
                row["perturbation_id"] == "P04"
                and row["sample"] == sample
                and row["condition_id"] == condition
            ):
                matches.append(row)

    if not matches:
        raise SystemExit(
            f"ERROR: no P04 manifest row for sample={sample} "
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



def acquire_condition_lock(lock_dir):
    """Atomically acquire a condition-specific execution lock."""
    try:
        lock_dir.mkdir()
    except FileExistsError:
        raise RuntimeError(
            f"condition lock already exists: {lock_dir}; "
            "inspect the condition before retrying"
        )
    return lock_dir


def main():
    args = parse_args()

    row = load_condition(args.manifest, args.sample, args.condition)

    try:
        n_qcfail = int(row["expected_qcfail_records_modified"])
        baseline_eligible_records = int(row["baseline_eligible_records"])
    except ValueError as exc:
        raise SystemExit(
            f"ERROR: invalid integer in manifest row: {exc}"
        )

    if n_qcfail < 0 or baseline_eligible_records < 0:
        raise SystemExit("ERROR: manifest counts must be non-negative")

    source_bam = args.source_dir / f"{args.sample}.bam"

    sample_output_dir = args.output_root / args.sample
    output_bam = (
        sample_output_dir
        / f"{args.sample}.{args.condition}.bam"
    )
    output_bai = Path(str(output_bam) + ".bai")
    completion_marker = sample_output_dir / (
        f"{args.sample}.{args.condition}.complete.json"
    )
    condition_lock = sample_output_dir / (
        f".{args.sample}.{args.condition}.lock"
    )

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

    print("P04 CONDITION PLAN")
    print(f"perturbation_id={row['perturbation_id']}")
    print(f"sample={args.sample}")
    print(f"condition_id={args.condition}")
    print(f"level_percent={row['level_percent']}")
    print(f"fraction={row['fraction']}")
    print(f"baseline_eligible_records={baseline_eligible_records}")
    print(f"expected_qcfail_records_modified={n_qcfail}")
    print(f"source_bam={source_bam}")
    print(f"output_bam={output_bam}")
    print(f"output_bai={output_bai}")
    print(f"completion_marker={completion_marker}")
    print(f"condition_lock={condition_lock}")
    print(f"generation_log={generation_log}")
    print(f"validation_log={validation_log}")

    if not source_bam.is_file():
        raise SystemExit(f"ERROR: source BAM not found: {source_bam}")

    if any(
        path.exists() or path.is_symlink()
        for path in (output_bam, output_bai, completion_marker)
    ):
        raise SystemExit(
            "ERROR: output BAM, index, or completion marker already exists; "
            "refusing to overwrite or resume incomplete publication"
        )

    if args.dry_run:
        print("dry_run=yes")
        print("generation_performed=no")
        return

    sample_output_dir.mkdir(parents=True, exist_ok=True)

    try:
        acquire_condition_lock(condition_lock)
    except RuntimeError as exc:
        raise SystemExit(f"ERROR: {exc}")

    work_dir = None

    try:
        if any(
            path.exists() or path.is_symlink()
            for path in (output_bam, output_bai, completion_marker)
        ):
            raise RuntimeError(
                "output BAM, index, or completion marker already exists "
                "after lock acquisition; refusing to overwrite"
            )

        work_dir = Path(
            tempfile.mkdtemp(
                prefix=f".{args.sample}.{args.condition}.work.",
                dir=sample_output_dir,
            )
        )

        work_bam = work_dir / output_bam.name
        work_bai = Path(str(work_bam) + ".bai")
        run_logged(
            [
                str(GENERATION_WRAPPER),
                str(source_bam),
                str(work_bam),
                str(n_qcfail),
            ],
            generation_log,
        )

        run_logged(
            [
                sys.executable,
                str(args.validator),
                str(source_bam),
                str(work_bam),
                "--n-qcfail",
                str(n_qcfail),
                "--expected-eligible",
                str(baseline_eligible_records),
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

        # Publish artifacts only after validation and integrity checks.
        # The completion marker is the final publication signal.
        marker_payload = {
            "schema_version": 1,
            "perturbation_id": "P04",
            "sample": args.sample,
            "condition_id": args.condition,
            "baseline_eligible_records": baseline_eligible_records,
            "expected_qcfail_records_modified": n_qcfail,
            "source_bam": str(source_bam),
            "output_bam": output_bam.name,
            "output_bai": output_bai.name,
            "stream_validation": "PASS",
            "bam_index": "PASS",
            "final_quickcheck": "PASS",
        }

        marker_temp = work_dir / completion_marker.name
        marker_temp.write_text(
            json.dumps(marker_payload, indent=2, sort_keys=True) + "\n"
        )

        # Atomic no-clobber publication on a hard-link-capable filesystem.
        # All paths reside beneath the same sample output directory.
        # The completion marker is published last.
        output_bam.hardlink_to(work_bam)
        output_bai.hardlink_to(work_bai)
        completion_marker.hardlink_to(marker_temp)

    except BaseException as exc:
        raise SystemExit(f"ERROR: condition failed: {exc}")
    finally:
        cleanup_errors = []

        if work_dir is not None:
            try:
                shutil.rmtree(work_dir)
            except OSError as exc:
                cleanup_errors.append(
                    f"temporary directory cleanup failed: {exc}"
                )

        try:
            condition_lock.rmdir()
        except OSError as exc:
            cleanup_errors.append(
                f"condition lock cleanup failed: {exc}"
            )

        if cleanup_errors:
            print(
                "ERROR: cleanup incomplete; manual inspection required: "
                + "; ".join(cleanup_errors),
                file=sys.stderr,
            )
            if sys.exc_info()[0] is None:
                raise SystemExit(
                    "ERROR: condition cleanup failed; "
                    "manual inspection required"
                )

    print("generation_performed=yes")
    print("stream_validation=PASS")
    print("bam_index=PASS")
    print("final_quickcheck=PASS")
    print("condition_publication=PASS")
    print("condition_status=PASS")


if __name__ == "__main__":
    main()
