
"""P07 controlled production execution.

Requires a separate explicit pilot authorisation.
No target reselection is performed.
"""

from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil

ROOT = Path(__file__).resolve().parents[1]
DATA = Path("/data") / Path.home().name / ROOT.name
PRODUCTION = DATA / "p07/production/v0.1"

AUTHORISATION = (
    ROOT / "results/metrics/P07_pilot_authorisation_v0.1.json"
)

FREEZE_SHA256 = (
    "e5f8c8d6938ba37711ed628490d42e9917fff065dfb8fc9943cb957088f27212"
)

PILOT_SAMPLE = "SRR10353673"
PILOT_LEVEL = 1
PILOT_TARGETS = 24

COMPONENTS = {'scripts/p07_production_validation_engine.py': 'cff1fa7b4c625d23178f0a689219be5f5b99df8f0e7a5c5199a77e20b7cb6dd0', 'scripts/p07_production_target_adapter.py': '1e88cf22e87b2e33d60824c0bb24708b80c6d75f1a87738a8fee74b0d0a0648d', 'scripts/p07_production_metric_comparator.py': '2446ef7fcb37327e9bc87e3552671156b27aab3df1925a25157788766358838a', 'results/metrics/P07_expectation_freeze_v0.2.json': 'e5f8c8d6938ba37711ed628490d42e9917fff065dfb8fc9943cb957088f27212', 'docs/p07_production_scientific_contract_v0.2.md': 'ea0e4dc48e31385ab2e9164ea176c80b25e9e0618537f256930bd38b36b9ef55'}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(path):
    h = hashlib.sha256()

    with Path(path).open("rb") as handle:
        for block in iter(
            lambda: handle.read(1024 * 1024), b""
        ):
            h.update(block)

    return h.hexdigest()

def write_json(path, payload):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())

def validate_authorisation(payload, sample, level):

    require(
        payload.get("status") ==
            "PILOT_PRODUCTION_AUTHORISED",
        "INVALID_AUTHORISATION_STATUS",
    )

    require(
        payload.get("production_bam_perturbation_authorised")
            is True,
        "PRODUCTION_NOT_AUTHORISED",
    )

    require(
        payload.get("remaining_conditions_authorised")
            is False,
        "INVALID_PILOT_SCOPE",
    )

    require(
        payload.get("target_reselection") is False,
        "TARGET_RESELECTION_PROHIBITED",
    )

    require(
        sample == PILOT_SAMPLE
        and level == PILOT_LEVEL
        and payload.get("sample") == sample
        and payload.get("level") == level
        and payload.get("target_count") == PILOT_TARGETS,
        "CONDITION_OUTSIDE_AUTHORISED_SCOPE",
    )

    require(
        payload.get("expectation_freeze_sha256") ==
            FREEZE_SHA256,
        "AUTHORISATION_FREEZE_MISMATCH",
    )

    require(
        payload.get("workspace_allowance_bytes") ==
            256 * 1024**3,
        "INVALID_WORKSPACE_ALLOWANCE",
    )

def load_authorisation(sample, level):

    require(
        AUTHORISATION.is_file()
        and not AUTHORISATION.is_symlink(),
        "EXPLICIT_AUTHORISATION_REQUIRED",
    )

    payload = json.loads(AUTHORISATION.read_text())

    validate_authorisation(payload, sample, level)

    for relative, expected in COMPONENTS.items():
        require(
            digest(ROOT / relative) == expected,
            "QUALIFIED_COMPONENT_CHANGED:" + relative,
        )

    required = {
        "scripts/p07_production_controller_v0_1.py",
        "scripts/p07_production_supervisor_v0_1.py",
        "scripts/slurm_p07_production_pilot_v0_1.sbatch",
    }

    require(
        set(payload["execution_components"]) == required,
        "AUTHORISATION_COMPONENT_SET_MISMATCH",
    )

    for relative, expected in (
        payload["execution_components"].items()
    ):
        require(
            digest(ROOT / relative) == expected,
            "EXECUTION_COMPONENT_CHANGED:" + relative,
        )

    return payload

def execute(sample, level, workspace, threads):

    authorisation = load_authorisation(sample, level)
    authorisation_hash = digest(AUTHORISATION)

    require(
        os.environ.get("SLURM_JOB_ID"),
        "SLURM_EXECUTION_REQUIRED",
    )

    require(
        type(threads) is int and 1 <= threads <= 3,
        "INVALID_PRODUCTION_THREADS",
    )

    require(
        int(os.environ.get("SLURM_CPUS_PER_TASK", "0"))
            >= threads + 1,
        "INSUFFICIENT_ALLOCATED_CPUS",
    )

    import p07_production_validation_engine as engine
    import p07_production_target_adapter as adapter
    import p07_production_metric_comparator as metrics

    engine.verify_dependencies(ROOT)

    workspace = Path(workspace).resolve()

    expected_workspace = (
        PRODUCTION / "workspaces" /
        f"{sample}.L{level}.job{os.environ['SLURM_JOB_ID']}"
    )

    require(
        workspace == expected_workspace,
        "UNAPPROVED_WORKSPACE",
    )

    require(
        workspace.is_dir()
        and not any(workspace.iterdir()),
        "WORKSPACE_NOT_EMPTY",
    )

    destination = (
        PRODUCTION / "accepted" / sample / f"level_{level}"
    )

    require(
        not destination.exists()
        and not destination.is_symlink(),
        "PRODUCTION_DESTINATION_EXISTS",
    )

    targets, provenance = adapter.load_accepted_targets(
        sample, level
    )

    require(
        len(targets) == PILOT_TARGETS,
        "TARGET_COUNT_MISMATCH",
    )

    frozen = json.loads(
        (
            ROOT /
            "results/metrics/P07_expectation_freeze_v0.2.json"
        ).read_text()
    )

    require(
        provenance["accepted_marker_sha256"] ==
        frozen["samples"][sample][
            "accepted_selection_marker_sha256"
        ],
        "FROZEN_SELECTION_MISMATCH",
    )

    expected_summary, expected_refs = (
        metrics.load_expectations(sample, level)
    )

    require(
        len(expected_summary) == 26
        and len(expected_refs) == 94,
        "FROZEN_EXPECTATION_CONTRACT_MISMATCH",
    )

    print("INPUT_PROVENANCE=PASS", flush=True)
    print("TARGET_COUNT=" + str(len(targets)), flush=True)

    engine_workspace = workspace / "engine"
    engine_workspace.mkdir()

    validation = engine.transform_and_validate(
        source=provenance["source"],
        targets=targets,
        workspace=engine_workspace,
        expected_source_sha256=provenance["source_sha256"],
        expected_alignment_records=provenance["alignment_records"],
        threads=threads,
    )

    write_json(
        workspace / "validation.json", validation
    )

    require(
        validation["independent_presort_validation"] is True
        and validation["exact_alignment_multiset_preserved"]
            is True
        and validation["reference_dictionary_preserved"]
            is True
        and validation["stable_headers_preserved"] is True
        and validation["bam_quickcheck"] == "PASS"
        and validation["bam_index"] == "PASS",
        "SCIENTIFIC_VALIDATION_FAILED",
    )

    require(
        validation["alignment_records"] ==
            provenance["alignment_records"]
        and validation["targets_modified"] == len(targets)
        and validation["unselected_preserved"] ==
            provenance["alignment_records"] - len(targets),
        "VALIDATION_COUNT_MISMATCH",
    )

    print("RECORD_VALIDATION=PASS", flush=True)

    bam = Path(validation["output_bam"])
    bai = Path(validation["output_bai"])

    require(
        bam == engine_workspace / "validated.bam"
        and bai == engine_workspace / "validated.bam.bai",
        "UNEXPECTED_ENGINE_OUTPUT",
    )

    raw = workspace / "raw"
    comparison = workspace / "comparison"

    metrics.extract_raw(bam, raw, threads=threads)

    print("RAW_METRIC_EXTRACTION=PASS", flush=True)

    result = metrics.compare_reports(
        sample, level, raw, comparison
    )

    write_json(
        workspace / "comparison_result.json", result
    )

    print(
        "METRIC_COMPARISON=" + result["status"],
        flush=True,
    )

    require(
        result["status"] == "PASS"
        and result["summary_matches"] == 26
        and result["reference_matches"] == 94
        and result["summary_discrepancies"] == 0
        and result["reference_discrepancies"] == 0,
        "SCIENTIFIC_METRIC_DISCREPANCY",
    )

    require(
        digest(bam) == validation["output_bam_sha256"]
        and digest(bai) == validation["output_bai_sha256"],
        "VALIDATED_OUTPUT_CHANGED",
    )

    require(
        digest(AUTHORISATION) == authorisation_hash,
        "AUTHORISATION_CHANGED_DURING_EXECUTION",
    )

    # Prepare publication manifest. The supervisor
    # publishes only after successful worker termination.
    files = {
        "validated.bam": bam,
        "validated.bam.bai": bai,
        "validation.json": workspace / "validation.json",
        "comparison_result.json":
            workspace / "comparison_result.json",
    }

    for directory in (raw, comparison):
        for path in sorted(directory.iterdir()):
            require(
                path.is_file() and not path.is_symlink(),
                "UNSAFE_PUBLICATION_ARTEFACT",
            )
            files[directory.name + "/" + path.name] = path

    artefacts = {}

    for name, path in files.items():
        with path.open("rb") as handle:
            os.fsync(handle.fileno())

        artefacts[name] = {
            "workspace_relative": str(
                path.relative_to(workspace)
            ),
            "sha256": digest(path),
            "bytes": path.stat().st_size,
        }

    write_json(
        workspace / "publication_candidate.json",
        {
            "status": "VALIDATED_AWAITING_PUBLICATION",
            "sample": sample,
            "level": level,
            "target_count": len(targets),
            "job_id": os.environ["SLURM_JOB_ID"],
            "authorisation_sha256": authorisation_hash,
            "expectation_freeze_sha256": FREEZE_SHA256,
            "target_provenance": provenance,
            "validation": validation,
            "metric_comparison": result,
            "artefacts": artefacts,
            "target_reselection": False,
        },
    )

    print("WORKER_VALIDATION=PASS", flush=True)

if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--sample", required=True)
    parser.add_argument("--level", type=int, required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--threads", type=int, default=3)

    args = parser.parse_args()

    execute(
        args.sample,
        args.level,
        args.workspace,
        args.threads,
    )
