
"""P07 controlled production execution.

Requires separate explicit remaining production authorisation.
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
    ROOT / "results/metrics/P07_remaining_authorisation_v0.2.json"
)

FREEZE_SHA256 = (
    "e5f8c8d6938ba37711ed628490d42e9917fff065dfb8fc9943cb957088f27212"
)

CONDITIONS = (('SRR10353687', 1, 38), ('SRR10353710', 1, 34), ('SRR10353673', 2, 241), ('SRR10353687', 2, 384), ('SRR10353710', 2, 343), ('SRR10353673', 3, 2409), ('SRR10353687', 3, 3838), ('SRR10353710', 3, 3428), ('SRR10353673', 4, 12046), ('SRR10353687', 4, 19191), ('SRR10353710', 4, 17138))

RESOURCE_POLICY = {'partition': 'workshop', 'cpus_per_condition': 4, 'memory_gib_per_condition': 48, 'workspace_allowance_bytes': 343597383680, 'minimum_free_bytes': 274877906944, 'wall_time_seconds': 43200, 'worker_timeout_seconds': 39600, 'poll_interval_seconds': 5, 'maximum_concurrent_conditions': 3, 'array': '0-10%3'}

PILOT_MARKER_SHA256 = 'ddcd2039cda9afab959cd67d3b66438b85f96ae59cfb253f693b44cc70ffec50'
CANDIDATE = ROOT / "results/metrics/P07_remaining_execution_candidate_v0.2.json"
def condition_for_index(index):
    require(
        type(index) is int and 0 <= index < len(CONDITIONS),
        "INVALID_ARRAY_INDEX",
    )
    return CONDITIONS[index]


def target_count_for(sample, level):
    require(type(level) is int, "INVALID_LEVEL_TYPE")
    matching = [
        count for s, lev, count in CONDITIONS
        if s == sample and lev == level
    ]
    require(len(matching) == 1, "CONDITION_OUTSIDE_SCOPE")
    return matching[0]


def routed_condition():
    raw = os.environ.get("SLURM_ARRAY_TASK_ID", "")
    require(raw.isdigit(), "SLURM_ARRAY_TASK_ID_REQUIRED")
    require(
        str(int(raw)) == raw,
        "NONCANONICAL_ARRAY_INDEX",
    )
    return condition_for_index(int(raw))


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
    count = target_count_for(sample, level)

    require(
        payload.get("status") == "REMAINING_PRODUCTION_AUTHORISED",
        "INVALID_AUTHORISATION_STATUS",
    )

    require(
        payload.get("approval") == "EXPLICIT_USER_APPROVAL",
        "EXPLICIT_USER_APPROVAL_REQUIRED",
    )

    require(
        payload.get("production_bam_perturbation_authorised") is True
        and payload.get("remaining_conditions_authorised") is True,
        "PRODUCTION_NOT_AUTHORISED",
    )

    require(
        payload.get("target_reselection") is False
        and payload.get("pilot_repetition_authorised") is False,
        "INVALID_PRODUCTION_SCOPE",
    )

    require(
        payload.get("conditions") ==
        [list(item) for item in CONDITIONS],
        "AUTHORISATION_CONDITION_SET_MISMATCH",
    )

    require(
        payload.get("resource_policy") == RESOURCE_POLICY,
        "RESOURCE_POLICY_MISMATCH",
    )

    require(
        payload.get("expectation_freeze_sha256") == FREEZE_SHA256,
        "AUTHORISATION_FREEZE_MISMATCH",
    )

    require(
        payload.get("pilot_marker_sha256") == PILOT_MARKER_SHA256,
        "AUTHORISATION_PILOT_MISMATCH",
    )

    return count


def load_authorisation(sample, level):

    require(
        AUTHORISATION.is_file()
        and not AUTHORISATION.is_symlink(),
        "EXPLICIT_AUTHORISATION_REQUIRED",
    )

    payload = json.loads(AUTHORISATION.read_text())

    validate_authorisation(payload, sample, level)

    require(
        CANDIDATE.is_file() and not CANDIDATE.is_symlink(),
        "EXECUTION_CANDIDATE_REQUIRED",
    )

    require(
        digest(CANDIDATE) == payload.get("candidate_sha256"),
        "EXECUTION_CANDIDATE_CHANGED",
    )

    candidate = json.loads(CANDIDATE.read_text())

    require(
        candidate["resource_policy"] == RESOURCE_POLICY
        and candidate["conditions"] ==
            [list(item) for item in CONDITIONS],
        "EXECUTION_CANDIDATE_SCOPE_MISMATCH",
    )

    pilot_marker = (
        PRODUCTION / "accepted/SRR10353673/level_1/"
        "production.complete.json"
    )

    require(
        digest(pilot_marker) == PILOT_MARKER_SHA256,
        "ACCEPTED_PILOT_CHANGED",
    )

    for relative, expected in COMPONENTS.items():
        require(
            digest(ROOT / relative) == expected,
            "QUALIFIED_COMPONENT_CHANGED:" + relative,
        )

    required = {
        "scripts/p07_production_controller_v0_2.py",
        "scripts/p07_production_supervisor_v0_2.py",
        "scripts/slurm_p07_production_remaining_v0_2.sbatch",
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

    require(
        routed_condition()[:2] == (sample, level),
        "ARRAY_CONDITION_ROUTING_MISMATCH",
    )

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
        len(targets) == target_count_for(sample, level),
        "TARGET_COUNT_MISMATCH",
    )

    candidate = json.loads(CANDIDATE.read_text())
    record = candidate["condition_records"][
        int(os.environ["SLURM_ARRAY_TASK_ID"])
    ]

    require(
        record["sample"] == sample
        and record["level"] == level
        and record["target_count"] == len(targets)
        and record["alignment_records"] ==
            provenance["alignment_records"]
        and record["accepted_marker_sha256"] ==
            provenance["accepted_marker_sha256"]
        and record["accepted_manifest_sha256"] ==
            provenance["accepted_manifest_sha256"]
        and record["source_sha256"] ==
            provenance["source_sha256"],
        "CONDITION_PROVENANCE_MISMATCH",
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
