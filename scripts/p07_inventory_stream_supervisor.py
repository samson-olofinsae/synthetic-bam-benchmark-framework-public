#!/usr/bin/env python3
"""P07 synthetic-only streaming supervisor.

Runs a caller-supplied synthetic producer and the P07 inventory
engine. Never publishes accepted production evidence.
"""

import argparse
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument(
        "--producer-exit",
        type=int,
        choices=(0, 42),
        default=0,
    )
    args = parser.parse_args()

    fixture = Path(args.fixture).resolve()
    engine = Path(__file__).with_name(
        "p07_inventory_engine.py"
    )

    if not fixture.is_file():
        raise FileNotFoundError(fixture)

    for output in (args.database, args.summary):
        path = Path(output)
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)

    # The producer emits synthetic fixture records, then exits
    # with the requested status. No shell interpretation.
    producer_code = (
        "import pathlib,sys\n"
        "with pathlib.Path(sys.argv[1]).open('rb') as f:\n"
        "    while True:\n"
        "        block=f.read(65536)\n"
        "        if not block: break\n"
        "        sys.stdout.buffer.write(block)\n"
        "sys.stdout.buffer.flush()\n"
        "sys.exit(int(sys.argv[2]))\n"
    )

    producer = subprocess.Popen(
        [
            sys.executable,
            "-c",
            producer_code,
            str(fixture),
            str(args.producer_exit),
        ],
        stdout=subprocess.PIPE,
    )

    try:
        consumer = subprocess.run(
            [
                sys.executable,
                str(engine),
                "--sam",
                "-",
                "--database",
                args.database,
                "--summary",
                args.summary,
            ],
            stdin=producer.stdout,
            check=False,
        )
    finally:
        producer.stdout.close()

    producer_status = producer.wait()
    consumer_status = consumer.returncode

    print(
        f"producer_exit_status={producer_status}",
        flush=True,
    )
    print(
        f"consumer_exit_status={consumer_status}",
        flush=True,
    )

    if producer_status != 0 or consumer_status != 0:
        print(
            "P07 STREAMING SUPERVISOR: REJECTED",
            file=sys.stderr,
        )
        raise SystemExit(1)

    print("P07 STREAMING SUPERVISOR: PASS")


if __name__ == "__main__":
    main()
