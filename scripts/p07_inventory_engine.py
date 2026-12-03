#!/usr/bin/env python3
"""P07 combined inventory engine.

Synthetic and staged-input use only.
Not a production runner and does not publish accepted results.
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from p07_combined_inventory import build_combined_inventory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sam", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--summary", required=True)
    args = parser.parse_args()

    source = None if args.sam == "-" else Path(args.sam)
    database = Path(args.database)
    summary = Path(args.summary)

    if source is not None and not source.is_file():
        raise FileNotFoundError(source)

    for destination in (database, summary):
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)

    if database.resolve() == summary.resolve():
        raise ValueError("DATABASE_AND_SUMMARY_PATH_COLLISION")

    connection = sqlite3.connect(str(database))

    try:
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("PRAGMA synchronous=FULL")

        if source is None:
            result = build_combined_inventory(sys.stdin, connection)
        else:
            with source.open("r", encoding="utf-8") as handle:
                result = build_combined_inventory(handle, connection)

        integrity = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        if integrity != "ok":
            raise RuntimeError("SQLITE_INTEGRITY_CHECK_FAILED")

    finally:
        connection.close()

    summary.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print("P07 INVENTORY ENGINE: PASS")
    print(f"database={database}")
    print(f"summary={summary}")


if __name__ == "__main__":
    main()
