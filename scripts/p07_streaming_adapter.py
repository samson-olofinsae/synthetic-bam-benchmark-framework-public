#!/usr/bin/env python3
"""Supervised P07 streaming selection; no production entry point."""

import sqlite3
import subprocess
import tempfile
import queue
import threading
from pathlib import Path

from p07_integrated_target_selection import select_integrated


PRODUCTION_EXECUTION_AUTHORISED = False


def open_inventory(inventory_path):
    """Attach accepted inventory read-only to working memory."""
    supplied = Path(inventory_path)

    if supplied.is_symlink():
        raise ValueError("INVALID_INVENTORY_PATH")

    inventory = supplied.resolve(strict=True)

    if not inventory.is_file():
        raise ValueError("INVALID_INVENTORY_PATH")

    connection = sqlite3.connect(":memory:")

    try:
        connection.execute("PRAGMA temp_store=FILE")

        uri = inventory.as_uri() + "?mode=ro"

        connection.execute(
            "ATTACH DATABASE ? AS accepted",
            (uri,),
        )

        for table in (
            "candidate_inventory",
            "structural_candidate_ledger",
        ):
            connection.execute(
                f"CREATE TEMP VIEW {table} "
                f"AS SELECT * FROM accepted.{table}"
            )

        return connection

    except BaseException:
        connection.close()
        raise



def supervised_lines(stream, inactivity_seconds):
    """Yield source lines, rejecting prolonged producer inactivity."""
    if inactivity_seconds <= 0:
        raise ValueError("INVALID_INACTIVITY_TIMEOUT")

    messages = queue.Queue(maxsize=64)
    finished = object()

    def reader():
        try:
            for line in stream:
                messages.put(line)
        except BaseException as exc:
            messages.put(exc)
        finally:
            messages.put(finished)

    thread = threading.Thread(
        target=reader,
        daemon=True,
    )
    thread.start()

    while True:
        try:
            item = messages.get(timeout=inactivity_seconds)
        except queue.Empty as exc:
            raise RuntimeError(
                "P07_STREAM_INACTIVITY_TIMEOUT"
            ) from exc

        if item is finished:
            return

        if isinstance(item, BaseException):
            raise RuntimeError(
                "P07_STREAM_READER_FAILED"
            ) from item

        yield item

def select_stream(
    producer_command, inventory_path, target_count,
    inactivity_seconds=300,
):
    """Select only after consumer and producer both succeed."""
    if (
        not isinstance(producer_command, (list, tuple))
        or not producer_command
        or not all(
            isinstance(item, str) and item
            for item in producer_command
        )
    ):
        raise ValueError("INVALID_PRODUCER_COMMAND")

    connection = open_inventory(inventory_path)

    process = None

    try:
        with tempfile.TemporaryFile(mode="w+t") as stderr_file:
            return _select_with_stderr_file(
                producer_command,
                connection,
                stderr_file,
                target_count,
                inactivity_seconds,
            )
    finally:
        connection.close()


def _select_with_stderr_file(
    producer_command, connection, stderr_file,
    target_count, inactivity_seconds
):
    process = None

    try:
        process = subprocess.Popen(
            producer_command,
            stdout=subprocess.PIPE,
            stderr=stderr_file,
            text=True,
            bufsize=1,
        )

        result = None
        consumer_error = None

        try:
            result = select_integrated(
                supervised_lines(
                    process.stdout,
                    inactivity_seconds,
                ),
                connection,
                target_count,
            )
        except BaseException as exc:
            consumer_error = exc

            if process.poll() is None:
                process.terminate()

        finally:
            process.stdout.close()

        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise RuntimeError("PRODUCER_TIMEOUT")

        stderr_file.flush()
        stderr_file.seek(0)
        stderr = stderr_file.read()[-1000:]

        if consumer_error is not None:
            raise RuntimeError(
                "P07_CONSUMER_FAILED"
            ) from consumer_error

        if process.returncode != 0:
            raise RuntimeError(
                f"P07_PRODUCER_FAILED:{process.returncode}:"
                f"{stderr[-1000:]}"
            )

        return result

    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait()

