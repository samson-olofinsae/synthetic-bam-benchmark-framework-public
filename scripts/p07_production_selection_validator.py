#!/usr/bin/env python3
"""Independent recovery validation for P07 production target manifests."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

EXPECTED_HEADER = [
    "source_ordinal",
    "qname",
    "segment",
    "source_sha256",
]

EXPECTED_LEVELS = 4


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()



APPROVED_CONFIG_SHA256 = (
    "bb169482c7f1309c8276b633945ae19ae903ecd1a5244277c4ca0f6454768e80"
)

APPROVED_INVENTORIES = {
    "SRR10353673": "4be9e2fe4c17512a393acb7ebe22227ce2dfa97f83bc0d2bd541c91072812414",
    "SRR10353687": "e8ea847b94588a6693ea98e07f2b1845b6841190e43c5f43969947363fd95c11",
    "SRR10353710": "dda017d0d8d1a1932ae83acebb932a4ae52f6aee149a3f5237bdb4dbf0693e76",
}

APPROVED_COUNTS = {
    "SRR10353673": (240927, [24, 241, 2409, 12046]),
    "SRR10353687": (383813, [38, 384, 3838, 19191]),
    "SRR10353710": (342761, [34, 343, 3428, 17138]),
}


def validate_authoritative_evidence(payload, root):
    root = Path(root)
    sample = payload.get("sample")

    if sample not in APPROVED_COUNTS:
        raise ValueError("UNAPPROVED_SAMPLE")

    expected_source = root / "source_bams" / f"{sample}.bam"
    expected_inventory = (
        root / "p07/inventory/accepted"
        / f"{sample}.inventory.sqlite"
    )

    if payload.get("source") != str(expected_source):
        raise ValueError("SOURCE_PATH_MISMATCH")

    if payload.get("inventory") != str(expected_inventory):
        raise ValueError("INVENTORY_PATH_MISMATCH")

    if payload.get("inventory_sha256") != APPROVED_INVENTORIES[sample]:
        raise ValueError("INVENTORY_PROVENANCE_MISMATCH")

    if payload.get("target_config_sha256") != APPROVED_CONFIG_SHA256:
        raise ValueError("TARGET_CONFIG_PROVENANCE_MISMATCH")

    eligible, counts = APPROVED_COUNTS[sample]

    if payload.get("eligible_occurrences") != eligible:
        raise ValueError("ELIGIBLE_CENSUS_MISMATCH")

    if payload.get("target_counts") != counts:
        raise ValueError("APPROVED_TARGET_COUNTS_MISMATCH")

    manifest = root / "p07/provenance/source_bam_sha256_479.tsv"

    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError("SOURCE_MANIFEST_INVALID")

    with manifest.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))

    matches = [row for row in rows if row.get("sample") == sample]

    if len(matches) != 1:
        raise ValueError("SOURCE_MANIFEST_SAMPLE_MISMATCH")

    if payload.get("source_sha256") != matches[0].get("sha256"):
        raise ValueError("SOURCE_PROVENANCE_MISMATCH")

    return True


def validate(directory, evidence_root=None):
    directory = Path(directory)

    if not directory.is_dir() or directory.is_symlink():
        raise ValueError("INVALID_PRODUCTION_SELECTION_DIRECTORY")

    marker = directory / "production.accepted.json"

    if not marker.is_file() or marker.is_symlink():
        raise ValueError("PRODUCTION_MARKER_MISSING")

    payload = json.loads(marker.read_text(encoding="utf-8"))

    if payload.get("status") != "PRODUCTION_SELECTION_ACCEPTED":
        raise ValueError("INVALID_PRODUCTION_STATUS")

    if payload.get("selection_policy") != "P07-SC-01":
        raise ValueError("INVALID_SELECTION_POLICY")

    if payload.get("production_execution_authorised") is not True:
        raise ValueError("PRODUCTION_EXECUTION_MARKER_INVALID")

    if payload.get("bam_perturbation_authorised") is not False:
        raise ValueError("BAM_PERTURBATION_GATE_INVALID")

    counts = payload.get("target_counts")

    if (
        not isinstance(counts, list)
        or len(counts) != EXPECTED_LEVELS
        or any(type(n) is not int or n <= 0 for n in counts)
        or counts != sorted(set(counts))
    ):
        raise ValueError("INVALID_PRODUCTION_TARGET_COUNTS")

    expected_files = {
        *(f"level_{i}.targets.tsv"
          for i in range(1, EXPECTED_LEVELS + 1)),
        "production.accepted.json",
    }

    if {p.name for p in directory.iterdir()} != expected_files:
        raise ValueError("UNEXPECTED_PRODUCTION_ARTEFACTS")

    hashes = payload.get("artefacts")

    if (
        not isinstance(hashes, dict)
        or set(hashes) != expected_files - {"production.accepted.json"}
    ):
        raise ValueError("PRODUCTION_HASH_LEDGER_INVALID")

    for field in (
        "source_sha256",
        "inventory_sha256",
        "target_config_sha256",
    ):
        digest = payload.get(field)

        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)
        ):
            raise ValueError(f"INVALID_DIGEST:{field}")

    for field in (
        "alignment_records",
        "structural_occurrences",
        "eligible_occurrences",
    ):
        value = payload.get(field)

        if type(value) is not int or value < 0:
            raise ValueError(f"INVALID_COUNT:{field}")

    if counts[-1] > payload["eligible_occurrences"]:
        raise ValueError("TARGET_EXCEEDS_ELIGIBLE")

    previous = []

    for index, count in enumerate(counts, start=1):
        name = f"level_{index}.targets.tsv"
        target = directory / name

        if not target.is_file() or target.is_symlink():
            raise ValueError("INVALID_PRODUCTION_TARGET_FILE")

        if sha256_file(target) != hashes[name]:
            raise ValueError("PRODUCTION_TARGET_SHA256_MISMATCH")

        with target.open(
            encoding="utf-8", newline=""
        ) as handle:
            reader = csv.DictReader(handle, delimiter="\t")

            if reader.fieldnames != EXPECTED_HEADER:
                raise ValueError("PRODUCTION_TARGET_HEADER_MISMATCH")

            rows = list(reader)

        if len(rows) != count:
            raise ValueError("PRODUCTION_TARGET_COUNT_MISMATCH")

        if index > 1 and rows[:len(previous)] != previous:
            raise ValueError("PRODUCTION_NESTED_PREFIX_MISMATCH")

        previous = rows

    if evidence_root is not None:
        validate_authoritative_evidence(payload, evidence_root)

    return {
        "status": "PASS",
        "sample": payload.get("sample"),
        "target_counts": counts,
        "manifests": EXPECTED_LEVELS,
        "content_validation": "PASS",
        "publication_durability": "NOT_ESTABLISHED",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", required=True)
    parser.add_argument("--evidence-root")
    args = parser.parse_args()

    result = validate(
        args.directory,
        evidence_root=args.evidence_root,
    )

    print("P07_PRODUCTION_SELECTION_RECOVERY=PASS")
    print("SAMPLE=" + str(result["sample"]))
    print("TARGET_MANIFESTS=4")
    print("CONTENT_VALIDATION=PASS")
    print("PUBLICATION_DURABILITY=NOT_ESTABLISHED")
    print("BAM_PERTURBATION_AUTHORISED=NO")


if __name__ == "__main__":
    main()
