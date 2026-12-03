
"""P07 remaining condition supervision and controlled publication."""

from pathlib import Path
import hashlib
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import time

import p07_production_controller_v0_2 as controller

LIMIT = 320 * 1024**3
MIN_FREE = 256 * 1024**3
POLL_SECONDS = 5

def require(condition, message):
    if not condition:
        raise ValueError(message)

def workspace_bytes(workspace):
    total = 0

    for path in Path(workspace).rglob("*"):
        try:
            metadata = path.lstat()
        except FileNotFoundError:
            # A temporary sort file may disappear during scanning.
            continue

        require(
            not stat.S_ISLNK(metadata.st_mode),
            "UNSAFE_WORKSPACE_SYMLINK",
        )

        if stat.S_ISREG(metadata.st_mode):
            total += metadata.st_size
        elif not stat.S_ISDIR(metadata.st_mode):
            raise ValueError("UNSAFE_WORKSPACE_ENTRY")

    return total


def check_budget(workspace, limit):

    measured = workspace_bytes(workspace)

    require(
        measured <= limit,
        "WORKSPACE_BUDGET_EXCEEDED",
    )

    return measured

def terminate_group(process):

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass

    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        pass

    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass

    process.wait()

def supervise(
    command,
    workspace,
    limit,
    poll_seconds=5,
    timeout_seconds=39600,
    minimum_free=0,
):

    started = time.monotonic()
    peak = 0

    process = subprocess.Popen(
        command,
        start_new_session=True,
    )

    try:

        while True:

            measured = check_budget(workspace, limit)
            peak = max(peak, measured)

            require(
                shutil.disk_usage(workspace).free >= minimum_free,
                "FILESYSTEM_FREE_SPACE_FLOOR_BREACHED",
            )

            elapsed = time.monotonic() - started

            require(
                elapsed <= timeout_seconds,
                "WORKER_TIMEOUT",
            )

            status = process.poll()

            if status is not None:

                require(
                    status == 0,
                    "WORKER_NONZERO_EXIT:" + str(status),
                )

                break

            time.sleep(poll_seconds)

    except BaseException:

        terminate_group(process)
        raise

    return {
        "sampled_peak_workspace_bytes": peak,
        "workspace_limit_bytes": limit,
        "poll_interval_seconds": poll_seconds,
        "worker_elapsed_seconds":
            round(time.monotonic() - started, 3),
        "hard_filesystem_quota": False,
    }

def publish(workspace, destination, resources):

    workspace = Path(workspace)
    destination = Path(destination)

    candidate = json.loads(
        (
            workspace / "publication_candidate.json"
        ).read_text()
    )

    require(
        candidate["status"] ==
            "VALIDATED_AWAITING_PUBLICATION",
        "INVALID_PUBLICATION_CANDIDATE",
    )

    require(
        candidate["metric_comparison"]["status"] == "PASS"
        and candidate["metric_comparison"]["summary_matches"] == 26
        and candidate["metric_comparison"]["reference_matches"] == 94,
        "PUBLICATION_METRIC_GATE_FAILED",
    )

    require(
        candidate["validation"]["independent_presort_validation"]
            is True
        and candidate["validation"][
            "exact_alignment_multiset_preserved"
        ] is True,
        "PUBLICATION_VALIDATION_GATE_FAILED",
    )

    require(
        controller.digest(controller.AUTHORISATION) ==
            candidate["authorisation_sha256"],
        "PUBLICATION_AUTHORISATION_CHANGED",
    )

    sample, level, count = controller.routed_condition()

    controller.load_authorisation(sample, level)

    require(
        candidate["sample"] == sample
        and candidate["level"] == level
        and candidate["target_count"] == count
        and candidate["job_id"] == os.environ.get("SLURM_JOB_ID")
        and candidate["target_reselection"] is False
        and candidate["expectation_freeze_sha256"] ==
            controller.FREEZE_SHA256,
        "PUBLICATION_SCOPE_MISMATCH",
    )

    require(
        destination == controller.PRODUCTION / "accepted" /
            sample / f"level_{level}",
        "PUBLICATION_DESTINATION_MISMATCH",
    )

    require(
        workspace == controller.PRODUCTION / "workspaces" /
            f"{sample}.L{level}.job{candidate['job_id']}",
        "PUBLICATION_WORKSPACE_MISMATCH",
    )

    required_artefacts = {
        "validated.bam",
        "validated.bam.bai",
        "validation.json",
        "comparison_result.json",
        "raw/flagstat.txt",
        "raw/idxstats.tsv",
        "raw/stats.txt",
        "raw/flagstat.err",
        "raw/idxstats.err",
        "raw/stats.err",
        "comparison/observed_summary.tsv",
        "comparison/observed_idxstats.tsv",
        "comparison/summary_comparisons.tsv",
        "comparison/reference_comparisons.tsv",
    }

    require(
        set(candidate["artefacts"]) == required_artefacts,
        "PUBLICATION_ARTEFACT_SET_MISMATCH",
    )

    require(
        candidate["metric_comparison"]["summary_discrepancies"] == 0
        and candidate["metric_comparison"]["reference_discrepancies"] == 0,
        "PUBLICATION_DISCREPANCY",
    )

    require(
        candidate["validation"]["targets_modified"] == count
        and candidate["validation"]["unselected_preserved"] + count ==
            candidate["validation"]["alignment_records"],
        "PUBLICATION_RECORD_COUNT_MISMATCH",
    )

    require(
        not destination.exists()
        and not destination.is_symlink(),
        "PUBLICATION_DESTINATION_EXISTS",
    )

    # Validate all files before creating the destination.
    for name, evidence in candidate["artefacts"].items():

        relative = Path(name)

        require(
            not relative.is_absolute()
            and ".." not in relative.parts,
            "INVALID_PUBLICATION_PATH",
        )

        source = workspace / evidence["workspace_relative"]

        require(
            source.resolve().is_relative_to(workspace.resolve())
            and source.is_file()
            and not source.is_symlink(),
            "UNSAFE_PUBLICATION_SOURCE",
        )

        require(
            controller.digest(source) == evidence["sha256"]
            and source.stat().st_size == evidence["bytes"],
            "PUBLICATION_ARTEFACT_HASH_MISMATCH",
        )

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.mkdir(exist_ok=False)

    try:

        for name, evidence in candidate["artefacts"].items():

            source = workspace / evidence["workspace_relative"]
            target = destination / name

            target.parent.mkdir(parents=True, exist_ok=True)

            os.link(source, target)

        candidate["status"] = "PRODUCTION_VALIDATION_PASS"
        candidate["production_bam_perturbation_performed"] = True
        candidate["production_metric_observations"] = True
        candidate["resource_measurements"] = resources

        # Completion marker is created only after every
        # required artefact has been published.
        marker = destination / "production.complete.json"

        controller.write_json(marker, candidate)

    except BaseException:

        # Remove only the destination created by this call.
        # Original workspace evidence remains available.
        shutil.rmtree(destination)
        raise

    print("PUBLICATION=PASS", flush=True)
    print("COMPLETION_MARKER=" + str(marker), flush=True)

    print(
        "COMPLETION_MARKER_SHA256=" +
        controller.digest(marker),
        flush=True,
    )

def main():

    sample, level, count = controller.routed_condition()

    controller.load_authorisation(sample, level)

    job = os.environ.get("SLURM_JOB_ID", "")

    require(
        job.isdigit(),
        "SLURM_JOB_ID_REQUIRED",
    )

    production = controller.PRODUCTION

    destination = (
        production / "accepted" / sample / f"level_{level}"
    )

    require(
        not destination.exists(),
        "CONDITION_ALREADY_PUBLISHED",
    )

    require(
        shutil.disk_usage(controller.DATA).free >=
            3 * LIMIT + MIN_FREE,
        "INSUFFICIENT_DATA_FILESYSTEM_SPACE",
    )

    workspace = (
        production / "workspaces" /
        f"{sample}.L{level}.job{job}"
    )

    workspace.mkdir(parents=True, exist_ok=False)

    try:

        resources = supervise(
            [
                sys.executable,
                "-B",
                str(
                    controller.ROOT /
                    "scripts/p07_production_controller_v0_2.py"
                ),
                "--sample", sample,
                "--level", str(level),
                "--workspace", str(workspace),
                "--threads", "3",
            ],
            workspace,
            LIMIT,
            poll_seconds=POLL_SECONDS,
            timeout_seconds=39600,
            minimum_free=MIN_FREE,
        )

        controller.write_json(
            workspace / "resource_measurements.json",
            resources,
        )

        publish(workspace, destination, resources)

    except BaseException as exc:

        failure = workspace / "failure.json"

        if not failure.exists():
            controller.write_json(
                failure,
                {
                    "status": "PRODUCTION_FAILED",
                    "job_id": job,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "workspace_retained": True,
                },
            )

        print(
            "FAILURE_WORKSPACE_RETAINED=" + str(workspace),
            flush=True,
        )

        raise

    # Published hard links preserve the accepted files.
    shutil.rmtree(workspace)

    print("SUCCESSFUL_WORKSPACE_CLEANUP=PASS", flush=True)
    print("P07_REMAINING_CONDITION_PRODUCTION=PASS", flush=True)

if __name__ == "__main__":
    main()
