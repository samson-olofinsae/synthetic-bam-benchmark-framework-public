#!/usr/bin/env python3
"""Independent P07 pre-sort SAM transformation validator.

Validates original versus transformed SAM streams against a
target manifest. Does not import or execute the generator.
"""

# Redacted historical reference; not an executable production workflow.
raise RuntimeError("REFERENCE_ONLY: configure and independently qualify before execution")

import argparse
import csv
import hashlib
import itertools
from pathlib import Path

COLUMNS = (
    "source_ordinal",
    "qname",
    "segment",
    "source_sha256",
)

PRODUCTION_ROOT = Path(
    "/REPLACE_WITH_DATA_ROOT"
)


def safe_path(value):
    path = Path(value).resolve()
    root = PRODUCTION_ROOT.resolve()
    if path == root or root in path.parents:
        raise ValueError("PRODUCTION_PATH_NOT_AUTHORISED")
    return path


def load_manifest(path):
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise ValueError("MANIFEST_SCHEMA_INVALID")

        targets = []
        previous = 0
        identities = set()

        for row in reader:
            ordinal = int(row["source_ordinal"])
            identity = (
                row["qname"],
                row["segment"],
                row["source_sha256"],
            )

            if ordinal <= previous:
                raise ValueError("MANIFEST_ORDER_INVALID")

            if row["segment"] not in ("first", "last"):
                raise ValueError("MANIFEST_SEGMENT_INVALID")

            digest = row["source_sha256"]
            if len(digest) != 64 or any(
                c not in "0123456789abcdef" for c in digest
            ):
                raise ValueError("MANIFEST_DIGEST_INVALID")

            if identity in identities:
                raise ValueError("MANIFEST_DUPLICATE_IDENTITY")

            identities.add(identity)
            targets.append((ordinal, *identity))
            previous = ordinal

    if not targets:
        raise ValueError("EMPTY_MANIFEST")

    return targets


def segment(flag):
    first = bool(flag & 0x40)
    last = bool(flag & 0x80)
    if first == last:
        return None
    return "first" if first else "last"


def expected_record(original):
    fields = original.copy()
    flag = int(fields[1])

    if not flag & 0x1:
        raise ValueError("TARGET_NOT_PAIRED")

    if not flag & 0x4:
        raise ValueError("TARGET_NOT_UNMAPPED")

    if flag & (0x100 | 0x800):
        raise ValueError("TARGET_NOT_PRIMARY")

    if flag & 0x8:
        raise ValueError("TARGET_MATE_UNMAPPED")

    if fields[2] == "*" or int(fields[3]) <= 0:
        raise ValueError("TARGET_NOT_PLACED")

    if int(fields[4]) != 0 or fields[5] != "*":
        raise ValueError("TARGET_STRUCTURE_INVALID")

    mate_reference = (
        fields[2] if fields[6] == "=" else fields[6]
    )

    if mate_reference == "*" or int(fields[7]) <= 0:
        raise ValueError("TARGET_MATE_PLACEMENT_INVALID")

    fields[2] = "*"
    fields[3] = "0"
    fields[6] = mate_reference

    return fields


def validate(original_path, transformed_path, targets):
    target_index = 0
    ordinal = 0
    preserved = 0
    modified = 0

    with (
        original_path.open(encoding="utf-8", newline="") as original,
        transformed_path.open(encoding="utf-8", newline="") as changed,
    ):
        for before, after in itertools.zip_longest(original, changed):
            if before is None or after is None:
                raise ValueError("STREAM_LENGTH_MISMATCH")

            if before.startswith("@") or after.startswith("@"):
                if before != after:
                    raise ValueError("HEADER_MISMATCH")
                continue

            ordinal += 1

            if target_index >= len(targets):
                if before != after:
                    raise ValueError("UNSELECTED_RECORD_CHANGED")
                preserved += 1
                continue

            target = targets[target_index]

            if ordinal != target[0]:
                if ordinal > target[0]:
                    raise ValueError("TARGET_ORDINAL_MISSED")
                if before != after:
                    raise ValueError("UNSELECTED_RECORD_CHANGED")
                preserved += 1
                continue

            original_fields = before.rstrip("\n").split("\t")
            changed_fields = after.rstrip("\n").split("\t")

            if len(original_fields) < 11:
                raise ValueError("ORIGINAL_SAM_INVALID")

            if len(changed_fields) != len(original_fields):
                raise ValueError("FIELD_COUNT_CHANGED")

            flag = int(original_fields[1])

            actual_digest = hashlib.sha256(
                before.encode("utf-8")
            ).hexdigest()

            if (
                original_fields[0] != target[1]
                or segment(flag) != target[2]
                or actual_digest != target[3]
            ):
                raise ValueError("TARGET_IDENTITY_MISMATCH")

            expected = expected_record(original_fields)

            if changed_fields != expected:
                raise ValueError("TARGET_TRANSFORMATION_MISMATCH")

            target_index += 1
            modified += 1

    if target_index != len(targets):
        raise ValueError("TARGETS_NOT_EXHAUSTED")

    return ordinal, modified, preserved


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic-only", action="store_true")
    parser.add_argument("--original", required=True)
    parser.add_argument("--transformed", required=True)
    parser.add_argument("--targets", required=True)
    args = parser.parse_args()

    if not args.synthetic_only:
        raise SystemExit("SYNTHETIC_MODE_REQUIRED")

    original = safe_path(args.original)
    transformed = safe_path(args.transformed)
    manifest = safe_path(args.targets)

    for path in (original, transformed, manifest):
        if not path.is_file() or path.is_symlink():
            raise ValueError("INPUT_FILE_INVALID")

    if original == transformed:
        raise ValueError("IDENTICAL_STREAM_PATHS")

    if original.suffix != ".sam" or transformed.suffix != ".sam":
        raise ValueError("SAM_INPUTS_REQUIRED")

    targets = load_manifest(manifest)

    total, modified, preserved = validate(
        original, transformed, targets
    )

    print("P07_INDEPENDENT_VALIDATION=PASS")
    print(f"ALIGNMENTS={total}")
    print(f"TARGETS_VALIDATED={modified}")
    print(f"UNSELECTED_PRESERVED={preserved}")


if __name__ == "__main__":
    main()
