#!/usr/bin/env python3
"""P07 accepted source-provenance verifier.

Read-only. Does not execute inventories or publish results.
Metadata verification is not cryptographic verification.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path


SAMPLES = (
    "SRR10353673",
    "SRR10353687",
    "SRR10353710",
)

EXPECTED_MANIFEST_SHA256 = (
    "94864422a903dbc266272d3b4c1e366a09a35933215bc004309ea513f7fd3399"
)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(root, sample, cryptographic=False):
    root = root.resolve(strict=True)

    provenance = root / "p07" / "provenance"
    manifest = provenance / "source_bam_sha256_479.tsv"
    marker = provenance / "source_bam_sha256_479.accepted.json"

    payload = json.loads(marker.read_text(encoding="utf-8"))

    if (
        payload.get("status") != "ACCEPTED"
        or str(payload.get("slurm_job_id")) != "479"
        or payload.get("sample_count") != 3
        or payload.get("manifest") != str(manifest)
    ):
        raise ValueError("PROVENANCE_MARKER_INVALID")

    digest = sha256_file(manifest)

    if (
        digest != EXPECTED_MANIFEST_SHA256
        or payload.get("manifest_sha256") != digest
    ):
        raise ValueError("PROVENANCE_MANIFEST_DIGEST_MISMATCH")

    with manifest.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle, delimiter="\t")

        if reader.fieldnames != [
            "sample", "sha256", "bytes", "path"
        ]:
            raise ValueError("PROVENANCE_MANIFEST_SCHEMA_INVALID")

        rows = list(reader)

    if [row["sample"] for row in rows] != list(SAMPLES):
        raise ValueError("PROVENANCE_SAMPLE_SET_INVALID")

    records = {row["sample"]: row for row in rows}
    record = records[sample]

    source = root / "source_bams" / f"{sample}.bam"

    if record["path"] != str(source):
        raise ValueError("PROVENANCE_SOURCE_PATH_MISMATCH")

    if not source.is_file():
        raise FileNotFoundError(source)

    expected_bytes = int(record["bytes"])

    if source.stat().st_size != expected_bytes:
        raise ValueError("PROVENANCE_SOURCE_SIZE_MISMATCH")

    expected_hash = record["sha256"]

    if len(expected_hash) != 64 or any(
        char not in "0123456789abcdef"
        for char in expected_hash
    ):
        raise ValueError("PROVENANCE_SOURCE_DIGEST_INVALID")

    print("P07 accepted provenance manifest: PASS")
    print(f"sample={sample}")
    print(f"source_bytes={expected_bytes}")

    if cryptographic:
        observed_hash = sha256_file(source)

        if observed_hash != expected_hash:
            raise ValueError("PROVENANCE_SOURCE_SHA256_MISMATCH")

        print("P07 source cryptographic verification: PASS")
    else:
        print("P07 source metadata verification: PASS")
        print("Cryptographic continuity: NOT VERIFIED")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--sample", choices=SAMPLES, required=True)
    parser.add_argument("--sha256", action="store_true")
    args = parser.parse_args()

    verify(
        Path(args.root),
        args.sample,
        cryptographic=args.sha256,
    )


if __name__ == "__main__":
    main()
