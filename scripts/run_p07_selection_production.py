#!/usr/bin/env python3
"""P07 production target selection; P07-SC-01 original-order policy."""

# Redacted historical reference; not an executable production workflow.
raise RuntimeError("REFERENCE_ONLY: configure and independently qualify before execution")

import argparse
import csv
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from p07_selection_runner import (
    fsync_directory,
    publish_no_replace,
    write_tsv,
)
from p07_streaming_adapter import select_stream
from p07_production_selection_validator import validate as validate_recovery
from p07_verify_source_provenance import verify
from run_p07_inventory_production import source_identity

PRODUCTION_EXECUTION_AUTHORISED = False

ROOT = Path(
    "/REPLACE_WITH_DATA_ROOT"
)

SAMPLES = (
    "SRR10353673",
    "SRR10353687",
    "SRR10353710",
)

LEVELS = ("0.01%", "0.1%", "1%", "5%")

TARGET_CONFIG_SHA256 = (
    "bb169482c7f1309c8276b633945ae19ae903ecd1a5244277c4ca0f6454768e80"
)

INVENTORY_SHA256 = {
    "SRR10353673":
        "4be9e2fe4c17512a393acb7ebe22227ce2dfa97f83bc0d2bd541c91072812414",
    "SRR10353687":
        "e8ea847b94588a6693ea98e07f2b1845b6841190e43c5f43969947363fd95c11",
    "SRR10353710":
        "dda017d0d8d1a1932ae83acebb932a4ae52f6aee149a3f5237bdb4dbf0693e76",
}


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def expected_source_digest(root, sample):
    manifest = (
        root / "p07/provenance/source_bam_sha256_479.tsv"
    )
    with manifest.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    matches = [row for row in rows if row["sample"] == sample]
    if len(matches) != 1:
        raise ValueError("SOURCE_PROVENANCE_ROW_MISMATCH")
    return matches[0]["sha256"]


def load_counts(config, sample):
    with config.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        expected = [
            "perturbation_id", "sample", "level",
            "eligible_candidates", "target_count",
            "selection_policy", "decision_id",
        ]
        if reader.fieldnames != expected:
            raise ValueError("TARGET_CONFIG_SCHEMA_MISMATCH")
        rows = list(reader)

    if len(rows) != 12:
        raise ValueError("TARGET_CONFIG_ROW_COUNT_MISMATCH")

    counts = []
    for level in LEVELS:
        matches = [
            row for row in rows
            if row["sample"] == sample and row["level"] == level
        ]
        if len(matches) != 1:
            raise ValueError("TARGET_CONFIG_LEVEL_MISMATCH")
        row = matches[0]
        if (
            row["perturbation_id"] != "P07"
            or row["selection_policy"] != "P07-SC-01"
            or row["decision_id"] != "P07-LC-01"
        ):
            raise ValueError("TARGET_CONFIG_POLICY_MISMATCH")
        counts.append(int(row["target_count"]))

    if counts != sorted(set(counts)) or counts[0] <= 0:
        raise ValueError("INVALID_TARGET_COUNTS")

    return counts


def publish_production(output, sample, source, inventory,
                       counts, result, source_digest,
                       inventory_digest, config_digest,
                       evidence_root=None):
    if not output.parent.is_dir() or output.parent.is_symlink():
        raise ValueError("OUTPUT_PARENT_INVALID")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)

    staging = Path(tempfile.mkdtemp(
        prefix=f".{output.name}.staging.",
        dir=output.parent,
    ))
    published = False

    try:
        artefacts = {}
        previous = None

        for index, count in enumerate(counts, start=1):
            name = f"level_{index}.targets.tsv"
            target = staging / name
            write_tsv(target, result["selected"][:count])
            artefacts[name] = sha256_file(target)

            with target.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle, delimiter="\t"))
            if len(rows) != count:
                raise ValueError("TARGET_COUNT_MISMATCH")
            if previous is not None and rows[:len(previous)] != previous:
                raise ValueError("NESTED_PREFIX_MISMATCH")
            previous = rows

        payload = {
            "status": "PRODUCTION_SELECTION_ACCEPTED",
            "sample": sample,
            "selection_policy": "P07-SC-01",
            "source": str(source),
            "source_sha256": source_digest,
            "inventory": str(inventory),
            "inventory_sha256": inventory_digest,
            "target_config_sha256": config_digest,
            "alignment_records": result["alignment_records"],
            "structural_occurrences": result["structural_occurrences"],
            "eligible_occurrences": result["eligible_occurrences"],
            "target_counts": counts,
            "artefacts": artefacts,
            "production_execution_authorised": True,
            "bam_perturbation_authorised": False,
        }

        marker = staging / "production.accepted.json"
        with marker.open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        if json.loads(marker.read_text(encoding="utf-8")) != payload:
            raise ValueError("PRODUCTION_MARKER_MISMATCH")

        expected = {
            *(f"level_{i}.targets.tsv" for i in range(1, 5)),
            "production.accepted.json",
        }
        if {p.name for p in staging.iterdir()} != expected:
            raise ValueError("UNEXPECTED_STAGING_ARTEFACT")

        fsync_directory(staging)

        if evidence_root is None:
            raise ValueError("AUTHORITATIVE_EVIDENCE_ROOT_REQUIRED")

        recovery = validate_recovery(
            staging,
            evidence_root=evidence_root,
        )
        if recovery["status"] != "PASS":
            raise ValueError("STAGING_RECOVERY_VALIDATION_FAILED")

        publish_no_replace(staging, output)
        published = True
        fsync_directory(output.parent)
    finally:
        if not published and staging.exists():
            shutil.rmtree(staging)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", required=True, choices=SAMPLES)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()

    if not args.execute or not PRODUCTION_EXECUTION_AUTHORISED:
        raise SystemExit("P07_PRODUCTION_SELECTION_NOT_AUTHORISED")

    sample = args.sample
    source = ROOT / "source_bams" / f"{sample}.bam"
    inventory = (
        ROOT / "p07/inventory/accepted"
        / f"{sample}.inventory.sqlite"
    )
    config = Path("config/p07_target_counts.tsv")
    output = ROOT / "p07/selection/accepted" / sample

    config_digest = sha256_file(config)
    if config_digest != TARGET_CONFIG_SHA256:
        raise ValueError("TARGET_CONFIG_SHA256_MISMATCH")
    counts = load_counts(config, sample)

    if not inventory.is_file() or inventory.is_symlink():
        raise ValueError("ACCEPTED_INVENTORY_INVALID")
    inventory_before = source_identity(inventory)
    inventory_digest = sha256_file(inventory)
    if inventory_digest != INVENTORY_SHA256[sample]:
        raise ValueError("ACCEPTED_INVENTORY_SHA256_MISMATCH")
    if source_identity(inventory) != inventory_before:
        raise ValueError("INVENTORY_CHANGED_DURING_PREFLIGHT")

    if source.is_symlink():
        raise ValueError("SOURCE_SYMLINK_REJECTED")

    before = source_identity(source)
    verify(ROOT, sample, cryptographic=True)

    if source_identity(source) != before:
        raise ValueError("SOURCE_CHANGED_DURING_PREFLIGHT")

    result = select_stream(
        ["samtools", "view", "-h", str(source)],
        inventory,
        max(counts),
    )

    after = source_identity(source)
    if before != after:
        raise ValueError("SOURCE_CHANGED_DURING_SELECTION")

    verify(ROOT, sample, cryptographic=True)

    if source_identity(source) != after:
        raise ValueError("SOURCE_CHANGED_AFTER_VERIFICATION")

    if source_identity(inventory) != inventory_before:
        raise ValueError("INVENTORY_CHANGED_DURING_SELECTION")
    if sha256_file(inventory) != inventory_digest:
        raise ValueError("INVENTORY_CHANGED_AFTER_SELECTION")
    if source_identity(inventory) != inventory_before:
        raise ValueError("INVENTORY_CHANGED_DURING_FINAL_VERIFICATION")

    publish_production(
        output, sample, source, inventory,
        counts, result, expected_source_digest(ROOT, sample),
        inventory_digest, config_digest,
        evidence_root=ROOT,
    )

    recovery = validate_recovery(
        output,
        evidence_root=ROOT,
    )
    if recovery["status"] != "PASS":
        raise ValueError("PRODUCTION_RECOVERY_VALIDATION_FAILED")

    print("P07_PRODUCTION_RECOVERY=PASS")
    print("P07_PRODUCTION_SELECTION=PASS")
    print(f"SAMPLE={sample}")
    print("TARGET_MANIFESTS=4")
    print("BAM_PERTURBATION_AUTHORISED=NO")


if __name__ == "__main__":
    main()
