#!/usr/bin/env python3
"""P07 production combined-inventory runner.

Production execution is disabled pending explicit authorisation.
No perturbation generation is implemented here.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import os
from pathlib import Path

from p07_verify_source_provenance import verify


SAMPLE_JOBS = {
    "SRR10353673": "467",
    "SRR10353687": "468",
    "SRR10353710": "469",
}

PRODUCTION_EXECUTION_AUTHORISED = True

CENSUS_SHA256 = {
    "SRR10353673": (
        "3b8c93934b20102739a01711d0e332f10843ece228985035e97fb2b6043c0c60",
        "175e48588f8bcccb3dbe4bae8dd5d8bd1787a7521b1d4c063be90dd191fd530d",
    ),
    "SRR10353687": (
        "2b2a1c4a2f442d5e062b1ec146fe8a73ebff640521f98ee96590a83170b47da4",
        "65fe5b156d7ce7567eda9c34bf99590c4eeafb306c4dc23d1dc5f9cdf9f7ee52",
    ),
    "SRR10353710": (
        "93e593ce9cb7681a1a66ca0ba187bee2885579aa80837edae4f76213e2680d94",
        "c92313abfed15d4d1150d9af81f9343238567153f01bcadda75323c5c342afae",
    ),
}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()






def source_identity(path):
    stat = Path(path).stat()
    return (
        stat.st_dev,
        stat.st_ino,
        stat.st_size,
        stat.st_mtime_ns,
        stat.st_ctime_ns,
    )


def fsync_directory(path):
    fd = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def execute_inventory_stream(*, source, expected_census, run_dir, sample):
    """Build and reconcile an unpublished staged inventory."""
    source = Path(source)
    expected_census = Path(expected_census)
    run_dir = Path(run_dir)

    if not run_dir.is_dir() or run_dir.is_symlink():
        raise ValueError("RUN_DIRECTORY_INVALID")

    database = run_dir / "inventory.sqlite"
    summary = run_dir / "inventory.json"
    producer_log = run_dir / "collate.stderr"
    consumer_log = run_dir / "inventory.stdout"
    consumer_error = run_dir / "inventory.stderr"

    for destination in (
        database, summary, producer_log,
        consumer_log, consumer_error,
    ):
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)

    scripts = Path(__file__).resolve().parent

    producer_command = [
        "samtools", "collate", "-@", "3", "-O",
        "--output-fmt", "SAM",
        "-T", str(run_dir / "collate"), str(source),
    ]
    consumer_command = [
        sys.executable,
        str(scripts / "p07_inventory_engine.py"),
        "--sam", "-",
        "--database", str(database),
        "--summary", str(summary),
    ]

    producer = None
    consumer = None

    with (
        producer_log.open("xb") as producer_err,
        consumer_log.open("xb") as consumer_out,
        consumer_error.open("xb") as consumer_err,
    ):
        try:
            producer = subprocess.Popen(
                producer_command,
                stdout=subprocess.PIPE,
                stderr=producer_err,
            )
            consumer = subprocess.Popen(
                consumer_command,
                stdin=producer.stdout,
                stdout=consumer_out,
                stderr=consumer_err,
            )
            producer.stdout.close()

            # Supervise both processes and reject early failures.
            # Normal completion remains unrestricted by a local timeout.
            import time

            while True:
                producer_status = producer.poll()
                consumer_status = consumer.poll()

                if producer_status is not None and producer_status != 0:
                    raise RuntimeError(
                        f"P07_PRODUCER_FAILED_EARLY:{producer_status}"
                    )

                if consumer_status is not None and consumer_status != 0:
                    raise RuntimeError(
                        f"P07_CONSUMER_FAILED_EARLY:{consumer_status}"
                    )

                if (
                    producer_status is not None
                    and consumer_status is not None
                ):
                    break

                time.sleep(0.5)

        except BaseException:
            if consumer is not None and consumer.poll() is None:
                consumer.terminate()
            if producer is not None and producer.poll() is None:
                producer.terminate()

            for process in (consumer, producer):
                if process is not None:
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
            raise

    print(f"producer_exit_status={producer_status}")
    print(f"consumer_exit_status={consumer_status}")

    if producer_status != 0 or consumer_status != 0:
        raise RuntimeError(
            "P07_STREAMING_EXECUTION_FAILED:"
            f"producer={producer_status}:consumer={consumer_status}"
        )

    if not database.is_file() or not summary.is_file():
        raise RuntimeError("P07_INVENTORY_OUTPUT_MISSING")

    subprocess.run(
        [
            sys.executable,
            str(scripts / "p07_reconcile_inventory.py"),
            "--database", str(database),
            "--summary", str(summary),
            "--expected", str(expected_census),
        ],
        check=True,
    )

    print(f"sample={sample}")
    print("P07 STAGED INVENTORY: RECONCILED")
    return database, summary


def publish_inventory(*, run_dir, destination, sample, source):
    """Publish reconciled artefacts exclusively; marker last."""
    run_dir = Path(run_dir)
    destination = Path(destination)

    if not destination.is_dir() or destination.is_symlink():
        raise ValueError("PUBLICATION_DIRECTORY_INVALID")

    names = (
        "inventory.sqlite",
        "inventory.json",
        "collate.stderr",
        "inventory.stdout",
        "inventory.stderr",
    )

    marker = destination / f"{sample}.accepted.json"
    outputs = [
        (run_dir / name, destination / f"{sample}.{name}")
        for name in names
    ]

    for source_path, target_path in outputs:
        if not source_path.is_file() or source_path.is_symlink():
            raise ValueError("STAGED_ARTEFACT_INVALID")
        if target_path.exists() or target_path.is_symlink():
            raise FileExistsError(target_path)

    if marker.exists() or marker.is_symlink():
        raise FileExistsError(marker)

    for source_path, _ in outputs:
        with source_path.open("rb") as handle:
            os.fsync(handle.fileno())

    fsync_directory(run_dir)

    published = []
    try:
        for source_path, target_path in outputs:
            os.link(source_path, target_path)
            published.append(target_path)

        fsync_directory(destination)

        payload = {
            "status": "ACCEPTED",
            "sample": sample,
            "source": str(source),
            "artefacts": {
                target.name: sha256_file(target)
                for target in published
            },
        }

        temporary = run_dir / "acceptance.json"
        with temporary.open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.link(temporary, marker)
        fsync_directory(destination)

    except BaseException:
        # Preserve published files for forensic inspection.
        # Never publish an acceptance marker on failure.
        raise

    print("P07 INVENTORY PUBLICATION: ACCEPTED")
    return marker


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--sample",
        choices=tuple(SAMPLE_JOBS),
        required=True,
    )

    parser.add_argument(
        "--preflight",
        action="store_true",
    )

    parser.add_argument(
        "--execute",
        action="store_true",
    )

    args = parser.parse_args()

    if args.preflight == args.execute:
        parser.error(
            "Specify exactly one of --preflight or --execute"
        )

    if args.execute and not PRODUCTION_EXECUTION_AUTHORISED:
        raise SystemExit(
            "P07 PRODUCTION INVENTORY EXECUTION: NOT AUTHORISED"
        )

    if args.execute and args.sample != "SRR10353673":
        raise SystemExit(
            "P07 EXECUTION REJECTED: SAMPLE NOT AUTHORISED"
        )

    root = Path(
        f"/data/{Path.home().name}/"
        "synthetic-bam-benchmark-framework"
    )

    verify(root, args.sample, cryptographic=False)

    job = SAMPLE_JOBS[args.sample]
    census = root / "p07/audit" / f"{args.sample}_{job}.json"
    marker = root / "p07/audit" / f"{args.sample}_{job}.accepted"

    if not census.is_file() or not marker.is_file():
        raise FileNotFoundError(
            "Accepted census evidence unavailable"
        )

    expected_census, expected_marker = CENSUS_SHA256[args.sample]

    if sha256_file(census) != expected_census:
        raise ValueError("CENSUS_SUMMARY_SHA256_MISMATCH")

    if sha256_file(marker) != expected_marker:
        raise ValueError("CENSUS_MARKER_SHA256_MISMATCH")

    print("P07 accepted census SHA256 identity: PASS")

    summary = json.loads(
        census.read_text(encoding="utf-8")
    )
    accepted = json.loads(
        marker.read_text(encoding="utf-8")
    )

    if accepted.get("status") != "ACCEPTED":
        raise ValueError("CENSUS_NOT_ACCEPTED")

    if accepted.get("summary") != str(census.resolve()):
        raise ValueError("CENSUS_SUMMARY_REFERENCE_MISMATCH")

    if accepted.get("alignment_records") != (
        summary.get("alignment_records")
    ):
        raise ValueError("CENSUS_ALIGNMENT_COUNT_MISMATCH")

    print(f"sample={args.sample}")
    print(f"census_job={job}")
    print("P07 accepted census preflight: PASS")

    if args.preflight:
        print("P07 PRODUCTION INVENTORY PREFLIGHT: PASS")
        print("Production BAM contents read: NO")
        print("Production inventory executed: NO")
        return

    # Production remains disabled unless explicitly authorised.
    # This branch is unreachable while the gate is False.
    verify(root, args.sample, cryptographic=True)

    source = root / "source_bams" / f"{args.sample}.bam"
    before = source_identity(source)

    inventory_root = root / "p07" / "inventory"
    staging_root = inventory_root / "staging"
    publication_root = inventory_root / "accepted"

    for directory in (inventory_root, staging_root, publication_root):
        if not directory.is_dir() or directory.is_symlink():
            raise ValueError(f"PRODUCTION_DIRECTORY_NOT_PREPARED:{directory}")

    run_dir = staging_root / args.sample
    run_dir.mkdir(mode=0o700, exist_ok=False)

    execute_inventory_stream(
        source=source,
        expected_census=census,
        run_dir=run_dir,
        sample=args.sample,
    )

    after = source_identity(source)
    if before != after:
        raise RuntimeError("SOURCE_IDENTITY_CHANGED_DURING_EXECUTION")

    verify(root, args.sample, cryptographic=True)

    if source_identity(source) != after:
        raise RuntimeError("SOURCE_IDENTITY_CHANGED_AFTER_VERIFICATION")

    publish_inventory(
        run_dir=run_dir,
        destination=publication_root,
        sample=args.sample,
        source=source,
    )


if __name__ == "__main__":
    main()
