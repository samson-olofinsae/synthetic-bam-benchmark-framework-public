#!/usr/bin/env python3
"""P07 accepted-target execution adapter.

Preserves accepted selection manifests.
Returns an ordinal-sorted execution representation.
No BAM processing or production authorisation.
"""

import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATA_ROOT = (
    Path("/data")
    / Path.home().name
    / "synthetic-bam-benchmark-framework"
)

COLUMNS = (
    "source_ordinal",
    "qname",
    "segment",
    "source_sha256",
)

ACCEPTED = {
    "SRR10353673": (
        "abeff37724695141fb6f43ebb5fbabfe42d002c3c456e42adc73414a3070a345",
        (24, 241, 2409, 12046),
    ),
    "SRR10353687": (
        "ce916b6942dc88cb41c74f6e24801aa34063a28fc7e5f5e4359552b5f052ed20",
        (38, 384, 3838, 19191),
    ),
    "SRR10353710": (
        "ca15e94c9441aec36b3be34df74d6911484fa4ac1c0f8bef8e5a25dfb6d8f42c",
        (34, 343, 3428, 17138),
    ),
}


def digest_bytes(content):
    return hashlib.sha256(content).hexdigest()


def read_regular(path):
    path = Path(path)

    if path.is_symlink() or not path.is_file():
        raise ValueError("UNSAFE_INPUT_FILE")

    return path.read_bytes()


def parse_targets(content, expected_count):
    reader = csv.DictReader(
        io.StringIO(content.decode("utf-8"), newline=""),
        delimiter="\t",
    )

    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError("INVALID_MANIFEST_SCHEMA")

    targets = []
    ordinals = set()
    identities = set()

    for row in reader:
        if set(row) != set(COLUMNS):
            raise ValueError("INVALID_MANIFEST_ROW")

        if any(value is None for value in row.values()):
            raise ValueError("INCOMPLETE_MANIFEST_ROW")

        ordinal_text = row["source_ordinal"]

        if not ordinal_text.isascii() or not ordinal_text.isdigit():
            raise ValueError("INVALID_SOURCE_ORDINAL")

        ordinal = int(ordinal_text)

        if ordinal <= 0 or str(ordinal) != ordinal_text:
            raise ValueError("INVALID_SOURCE_ORDINAL")

        qname = row["qname"]
        segment = row["segment"]
        digest = row["source_sha256"]

        if not qname or qname == "*" or any(
            char.isspace() for char in qname
        ):
            raise ValueError("INVALID_QNAME")

        if segment not in ("first", "last"):
            raise ValueError("INVALID_SEGMENT")

        if len(digest) != 64 or any(
            char not in "0123456789abcdef"
            for char in digest
        ):
            raise ValueError("INVALID_SOURCE_DIGEST")

        identity = (qname, segment, digest)

        if ordinal in ordinals:
            raise ValueError("DUPLICATE_SOURCE_ORDINAL")

        if identity in identities:
            raise ValueError("DUPLICATE_TARGET_IDENTITY")

        ordinals.add(ordinal)
        identities.add(identity)

        targets.append((ordinal, *identity))

    if len(targets) != expected_count:
        raise ValueError("TARGET_COUNT_MISMATCH")

    if not targets:
        raise ValueError("EMPTY_TARGET_MANIFEST")

    return sorted(targets, key=lambda target: target[0])


def load_accepted_targets(sample, level):
    if sample not in ACCEPTED:
        raise ValueError("UNAPPROVED_SAMPLE")

    if type(level) is not int or not 1 <= level <= 4:
        raise ValueError("UNAPPROVED_LEVEL")

    marker_hash, counts = ACCEPTED[sample]

    directory = DATA_ROOT / "p07/selection/accepted" / sample

    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("INVALID_SELECTION_DIRECTORY")

    marker_path = directory / "production.accepted.json"
    marker_content = read_regular(marker_path)

    if digest_bytes(marker_content) != marker_hash:
        raise ValueError("ACCEPTED_MARKER_DIGEST_MISMATCH")

    marker = json.loads(marker_content)

    if (
        marker.get("sample") != sample
        or marker.get("status") != "PRODUCTION_SELECTION_ACCEPTED"
        or marker.get("selection_policy") != "P07-SC-01"
        or marker.get("target_counts") != list(counts)
        or marker.get("production_execution_authorised") is not True
        or marker.get("bam_perturbation_authorised") is not False
    ):
        raise ValueError("ACCEPTED_MARKER_CONTRACT_MISMATCH")

    name = f"level_{level}.targets.tsv"

    manifest = directory / name
    content = read_regular(manifest)

    manifest_hash = digest_bytes(content)

    if manifest_hash != marker["artefacts"][name]:
        raise ValueError("ACCEPTED_MANIFEST_DIGEST_MISMATCH")

    targets = parse_targets(content, counts[level - 1])

    if targets[-1][0] > marker["alignment_records"]:
        raise ValueError("TARGET_ORDINAL_EXCEEDS_SOURCE")

    expected_source = DATA_ROOT / "source_bams" / f"{sample}.bam"

    if marker.get("source") != str(expected_source):
        raise ValueError("ACCEPTED_SOURCE_PATH_MISMATCH")

    provenance = {
        "sample": sample,
        "level": level,
        "target_count": len(targets),
        "selection_policy": marker["selection_policy"],
        "accepted_marker_sha256": marker_hash,
        "accepted_manifest_sha256": manifest_hash,
        "source": marker["source"],
        "source_sha256": marker["source_sha256"],
        "alignment_records": marker["alignment_records"],
        "execution_order": "increasing_source_ordinal",
        "production_bam_execution_authorised": False,
    }

    return targets, provenance
