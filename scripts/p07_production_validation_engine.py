#!/usr/bin/env python3
"""P07 integrated transformation and validation engine.

Reusable scientific engine with no production CLI.
Production execution requires a separate authorised controller.

Post-sort preservation uses exact externally sorted SAM records,
including duplicate multiplicity.
"""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess

import p07_transform_core as core
import validate_p07_perturbation as independent

DEPENDENCIES = {'scripts/p07_transform_core.py': 'd9e0b2e24c4789bbdf4b81044e272d060a8693ce73ae11d449169ab39ab9ec10', 'scripts/validate_p07_perturbation.py': '55c02ed01f945848ad32c1d4b059bc4a35752addcafeaa1a06a335a0a26cd110', 'scripts/p07_production_target_adapter.py': '1e88cf22e87b2e33d60824c0bb24708b80c6d75f1a87738a8fee74b0d0a0648d'}


def sha256_file(path):
    result = hashlib.sha256()

    with Path(path).open("rb") as handle:
        for block in iter(
            lambda: handle.read(1024 * 1024), b""
        ):
            result.update(block)

    return result.hexdigest()


def verify_dependencies(root):
    for relative, expected in DEPENDENCIES.items():
        path = Path(root) / relative

        if path.is_symlink() or not path.is_file():
            raise ValueError("UNSAFE_DEPENDENCY")

        if sha256_file(path) != expected:
            raise ValueError(
                "DEPENDENCY_DIGEST_MISMATCH:" + relative
            )


def run(command, stdout=None):
    env = os.environ.copy()
    env["LC_ALL"] = "C"

    subprocess.run(
        [str(item) for item in command],
        stdout=stdout,
        env=env,
        check=True,
    )


def alignment_record(line):
    fields = line.rstrip("\n").split("\t")

    return (
        len(fields) >= 11
        and fields[1].isascii()
        and fields[1].isdigit()
    )


def split_sam(source, records):
    headers = []
    count = 0
    in_header = True

    with (
        Path(source).open(
            encoding="utf-8", newline=""
        ) as incoming,
        Path(records).open(
            "x", encoding="utf-8", newline=""
        ) as outgoing,
    ):
        for line in incoming:
            if not line.endswith("\n"):
                raise ValueError("SAM_NEWLINE_MISSING")

            if alignment_record(line):
                in_header = False
                outgoing.write(line)
                count += 1

            elif in_header and line.startswith(
                ("@HD\t", "@SQ\t", "@RG\t", "@PG\t", "@CO")
            ):
                headers.append(line.rstrip("\n"))

            else:
                raise ValueError("INVALID_SAM_CONTENT")

    return headers, count


def reference_dictionary(headers):
    return [
        line for line in headers
        if line.startswith("@SQ\t")
    ]


def stable_headers(headers):
    return [
        line for line in headers
        if not line.startswith("@HD\t")
    ]


def exact_multiset_compare(
    before, after, workspace, threads=2
):
    workspace = Path(workspace)

    left = workspace / "before.records"
    right = workspace / "after.records"

    left_sorted = workspace / "before.sorted.records"
    right_sorted = workspace / "after.sorted.records"

    left_header, left_count = split_sam(before, left)
    right_header, right_count = split_sam(after, right)

    if left_count != right_count:
        raise ValueError("POSTSORT_RECORD_COUNT_MISMATCH")

    if reference_dictionary(left_header) != (
        reference_dictionary(right_header)
    ):
        raise ValueError("POSTSORT_REFERENCE_DICTIONARY_CHANGED")

    if stable_headers(left_header) != stable_headers(
        right_header
    ):
        raise ValueError("POSTSORT_STABLE_HEADERS_CHANGED")

    for original, ordered in (
        (left, left_sorted),
        (right, right_sorted),
    ):
        run([
            "sort",
            "--parallel=" + str(threads),
            "--buffer-size=512M",
            "--temporary-directory=" + str(workspace),
            "-o", ordered,
            original,
        ])

        original.unlink()

    # Exact byte comparison, not merely hash equality.
    with (
        left_sorted.open("rb") as first,
        right_sorted.open("rb") as second,
    ):
        while True:
            a = first.read(1024 * 1024)
            b = second.read(1024 * 1024)

            if a != b:
                raise ValueError(
                    "POSTSORT_ALIGNMENT_MULTISET_MISMATCH"
                )

            if not a:
                break

    result = {
        "records_before_sort": left_count,
        "records_after_sort": right_count,
        "exact_alignment_multiset_preserved": True,
        "reference_dictionary_preserved": True,
        "stable_headers_preserved": True,
        "sorted_alignment_sha256": sha256_file(left_sorted),
    }

    left_sorted.unlink()
    right_sorted.unlink()

    return result


def transform_and_validate(
    source,
    targets,
    workspace,
    expected_source_sha256,
    expected_alignment_records,
    threads=2,
):
    source = Path(source)
    workspace = Path(workspace)

    if source.is_symlink() or not source.is_file():
        raise ValueError("INVALID_SOURCE_BAM")

    if workspace.is_symlink() or not workspace.is_dir():
        raise ValueError("INVALID_WORKSPACE")

    if any(workspace.iterdir()):
        raise ValueError("WORKSPACE_NOT_EMPTY")

    if type(threads) is not int or threads < 1:
        raise ValueError("INVALID_THREADS")

    if sha256_file(source) != expected_source_sha256:
        raise ValueError("SOURCE_DIGEST_MISMATCH")

    original = workspace / "original.sam"
    transformed = workspace / "transformed.sam"
    decoded = workspace / "sorted.decoded.sam"

    output = workspace / "validated.bam"
    index = workspace / "validated.bam.bai"

    run(["samtools", "quickcheck", "-v", source])

    with original.open("xb") as handle:
        run(
            ["samtools", "view", "--no-PG", "-h", source],
            stdout=handle,
        )

    with (
        original.open(
            encoding="utf-8", newline=""
        ) as incoming,
        transformed.open(
            "x", encoding="utf-8", newline=""
        ) as outgoing,
    ):
        generated = core.transform_stream(
            incoming, targets, outgoing
        )

    total, modified, preserved = independent.validate(
        original, transformed, targets
    )

    if (
        total != expected_alignment_records
        or modified != len(targets)
        or preserved != total - modified
        or generated["alignment_records"] != total
        or generated["targets_modified"] != modified
    ):
        raise ValueError("PRESORT_VALIDATION_COUNT_MISMATCH")

    original.unlink()

    run([
        "samtools", "sort",
        "--no-PG",
        "-@", str(threads),
        "-m", "512M",
        "-T", workspace / "sort_tmp",
        "-O", "BAM",
        "-o", output,
        transformed,
    ])

    run(["samtools", "quickcheck", "-v", output])

    with decoded.open("xb") as handle:
        run(
            ["samtools", "view", "--no-PG", "-h", output],
            stdout=handle,
        )

    comparison = exact_multiset_compare(
        transformed, decoded, workspace, threads
    )

    if comparison["records_after_sort"] != total:
        raise ValueError("POSTSORT_TOTAL_MISMATCH")

    transformed.unlink()
    decoded.unlink()

    run([
        "samtools", "index",
        "-@", str(threads),
        output, index,
    ])

    if not index.is_file() or index.stat().st_size == 0:
        raise ValueError("BAM_INDEX_MISSING")

    if sha256_file(source) != expected_source_sha256:
        raise ValueError("SOURCE_CHANGED_DURING_EXECUTION")

    return {
        "source_sha256": expected_source_sha256,
        "alignment_records": total,
        "targets_modified": modified,
        "unselected_preserved": preserved,
        "independent_presort_validation": True,
        **comparison,
        "bam_quickcheck": "PASS",
        "bam_index": "PASS",
        "output_bam": str(output),
        "output_bai": str(index),
        "output_bam_sha256": sha256_file(output),
        "output_bai_sha256": sha256_file(index),
        "published": False,
    }
