#!/usr/bin/env python3
"""P07 synthetic-only nested target-selection runner.

Production execution is not implemented or authorised.
"""

import argparse
import csv
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import shutil
import sys

from p07_combined_inventory import build_combined_inventory
from p07_integrated_target_selection import select_integrated


PRODUCTION_EXECUTION_AUTHORISED = False




def fsync_directory(path):
    """Synchronise directory metadata before or after publication."""
    descriptor = os.open(
        path,
        os.O_RDONLY | os.O_DIRECTORY,
    )
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def publish_no_replace(source, destination):
    """Atomically publish without replacing an existing path."""
    libc = ctypes.CDLL(None, use_errno=True)

    try:
        renameat2 = libc.renameat2
    except AttributeError as exc:
        raise RuntimeError(
            "RENAMEAT2_UNAVAILABLE"
        ) from exc

    renameat2.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]
    renameat2.restype = ctypes.c_int

    result = renameat2(
        -100,
        os.fsencode(source),
        -100,
        os.fsencode(destination),
        1,
    )

    if result != 0:
        error = ctypes.get_errno()
        raise OSError(
            error,
            os.strerror(error),
            str(destination),
        )


def write_tsv(path, selected):
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(
            handle, delimiter="\t", lineterminator="\n"
        )
        writer.writerow([
            "source_ordinal",
            "qname",
            "segment",
            "source_sha256",
        ])
        for item in selected:
            writer.writerow([
                item["source_ordinal"],
                item["qname"],
                item["segment"],
                item["source_sha256"],
            ])
        handle.flush()
        os.fsync(handle.fileno())


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()



def publish_selection(source, output, counts, result):
    """Publish verified synthetic selection artefacts."""
    staging = Path(tempfile.mkdtemp(
        prefix=f".{output.name}.staging.",
        dir=output.parent,
    ))

    published = False

    try:
        artefacts = {}

        for index, count in enumerate(counts, start=1):
            name = f"level_{index}.targets.tsv"
            target = staging / name

            write_tsv(target, result["selected"][:count])
            artefacts[name] = sha256_file(target)

        payload = {
            "status": "SYNTHETIC_QUALIFIED",
            "source": str(source.resolve()),
            "source_sha256": sha256_file(source),
            "alignment_records": result["alignment_records"],
            "structural_occurrences": result[
                "structural_occurrences"
            ],
            "eligible_occurrences": result[
                "eligible_occurrences"
            ],
            "target_counts": counts,
            "artefacts": artefacts,
            "production_execution_authorised": False,
        }

        marker = staging / "synthetic.accepted.json"

        with marker.open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        verified = json.loads(
            marker.read_text(encoding="utf-8")
        )
        if verified != payload:
            raise RuntimeError("ACCEPTANCE_MARKER_MISMATCH")

        previous = []

        for index, count in enumerate(counts, start=1):
            name = f"level_{index}.targets.tsv"
            target = staging / name

            if sha256_file(target) != artefacts[name]:
                raise RuntimeError("MANIFEST_SHA256_MISMATCH")

            with target.open(
                encoding="utf-8", newline=""
            ) as handle:
                rows = list(csv.DictReader(
                    handle, delimiter="\t"
                ))

            if len(rows) != count:
                raise RuntimeError("TARGET_COUNT_MISMATCH")

            if index > 1 and previous != rows[:len(previous)]:
                raise RuntimeError("NESTED_PREFIX_MISMATCH")

            previous = rows

        expected = {
            *(f"level_{i}.targets.tsv" for i in range(1, 5)),
            "synthetic.accepted.json",
        }

        if {p.name for p in staging.iterdir()} != expected:
            raise RuntimeError("UNEXPECTED_STAGING_ARTEFACT")

        if output.exists() or output.is_symlink():
            raise RuntimeError("OUTPUT_DESTINATION_EXISTS")

        # Publication hardening will be further qualified
        # against destination races and interrupted writes.
        fsync_directory(staging)
        publish_no_replace(staging, output)
        published = True
        fsync_directory(output.parent)

    finally:
        if not published and staging.exists():
            shutil.rmtree(staging)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic-sam", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument(
        "--counts", nargs=4, type=int, required=True
    )
    args = parser.parse_args()

    source = Path(args.synthetic_sam)
    output = Path(args.output_dir)

    if not source.is_file() or source.is_symlink():
        raise SystemExit("SYNTHETIC_SOURCE_INVALID")

    counts = args.counts
    if sorted(counts) != counts:
        raise SystemExit("TARGET_COUNTS_NOT_ASCENDING")
    if len(set(counts)) != 4 or counts[0] <= 0:
        raise SystemExit("TARGET_COUNTS_INVALID")

    if output.exists() or output.is_symlink():
        raise SystemExit("OUTPUT_DIRECTORY_ALREADY_EXISTS")

    lines = source.read_text(
        encoding="utf-8"
    ).splitlines(keepends=True)

    connection = sqlite3.connect(":memory:")

    try:
        build_combined_inventory(lines, connection)
        result = select_integrated(
            lines, connection, max(counts)
        )
    finally:
        connection.close()


    if not output.parent.is_dir():
        raise SystemExit("OUTPUT_PARENT_NOT_FOUND")

    publish_selection(source, output, counts, result)

    print("P07_SYNTHETIC_SELECTION_RUNNER=PASS")
    print("TARGET_MANIFESTS=4")
    print("ACCEPTANCE_MARKER:", output / "synthetic.accepted.json")
    print("PRODUCTION_EXECUTION_AUTHORISED=NO")


if __name__ == "__main__":
    main()
