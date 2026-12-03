#!/usr/bin/env python3
"""Build a validated 25-metric P05 baseline table from preserved evidence."""

import csv
import os
import re
import tempfile
from pathlib import Path

from validate_p05_baseline_evidence import (
    validate_contract,
    validate_baseline,
)

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "results/metrics/baseline"
SOURCE = BASE / "baseline_characterization.tsv"
RAW = BASE / "raw"
CONTRACT = ROOT / "config/p05_metric_expectations.tsv"
OUTPUT = BASE / "p05_baseline_metrics.tsv"

FLAGSTAT_ROWS = {
    "in total": "total",
    "mapped": "mapped",
    "primary mapped": "primary_mapped",
}
STATS_QC_LABEL = "reads QC failed:"
HISTOGRAM_DEFINITION = (
    "# Mapping qualities for reads "
    "!(UNMAP|SECOND|SUPPL|QCFAIL|DUP)."
)
HISTOGRAM_BINS = (29, 30, 255)


def read_tsv(path):
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if not reader.fieldnames:
            raise ValueError(f"Missing TSV header: {path}")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"Duplicate TSV header: {path}")
        return reader.fieldnames, list(reader)


def nonnegative_integer(value, label):
    if not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError(f"{label}: invalid non-negative integer {value!r}")
    return int(value)


def parse_flagstat(path):
    values = {}
    with path.open() as handle:
        for line in handle:
            match = re.match(r"^(\d+) \+ (\d+) (.+)$", line.strip())
            if not match:
                continue
            passed, failed, description = match.groups()
            description = re.sub(r"\s+\(.*$", "", description)
            if description in FLAGSTAT_ROWS:
                key = FLAGSTAT_ROWS[description]
                if key in values:
                    raise ValueError(f"{path}: duplicate flagstat row {key}")
                values[key] = (
                    nonnegative_integer(passed, key),
                    nonnegative_integer(failed, key),
                )

    if set(values) != set(FLAGSTAT_ROWS.values()):
        raise ValueError(f"{path}: missing required flagstat rows")

    result = {}
    for key, (passed, failed) in values.items():
        result[f"flagstat_{key}_qc_passed"] = passed
        result[f"flagstat_{key}_qc_failed"] = failed
    return result


def parse_stats(path):
    qc_values = []
    bins = {}
    histogram_definition_count = 0
    histogram_rows = 0

    with path.open() as handle:
        for raw_line in handle:
            line = raw_line.rstrip("\r\n")
            if line.startswith(HISTOGRAM_DEFINITION):
                histogram_definition_count += 1

            fields = line.split("\t")
            if fields[0] == "SN" and len(fields) >= 3:
                if fields[1] == STATS_QC_LABEL:
                    qc_values.append(
                        nonnegative_integer(fields[2], f"{path}:QC failed")
                    )

            if fields[0] == "MAPQ":
                histogram_rows += 1
                if len(fields) != 3:
                    raise ValueError(f"{path}: malformed MAPQ row")
                mq = nonnegative_integer(fields[1], f"{path}:MAPQ")
                count = nonnegative_integer(fields[2], f"{path}:MAPQ count")
                if mq > 255 or mq in bins:
                    raise ValueError(f"{path}: invalid or duplicate MAPQ bin {mq}")
                bins[mq] = count

    if len(qc_values) != 1:
        raise ValueError(f"{path}: expected one QC-failed SN field")
    if histogram_definition_count != 1 or histogram_rows == 0:
        raise ValueError(f"{path}: missing valid MAPQ histogram")

    result = {"stats_reads_QC_failed": qc_values[0]}
    for mq in HISTOGRAM_BINS:
        result[f"stats_mapq_{mq}"] = bins.get(mq, 0)
    return result


def main():
    contract_fields, contract_rows = read_tsv(CONTRACT)
    validate_contract(contract_rows, contract_fields)

    metrics = [row["metric"] for row in contract_rows]
    if len(metrics) != len(set(metrics)):
        raise ValueError("Duplicate metrics in P05 contract")

    baseline_fields, baseline_rows = read_tsv(SOURCE)
    if "sample" not in baseline_fields or len(baseline_rows) != 3:
        raise ValueError("Expected three baseline samples")

    output_rows = []
    seen_samples = set()

    for row in baseline_rows:
        sample = row["sample"]
        if sample in seen_samples:
            raise ValueError(f"Duplicate baseline sample: {sample}")
        if not re.fullmatch(r"SRR[0-9]+", sample):
            raise ValueError(f"Invalid sample identifier: {sample}")
        seen_samples.add(sample)

        validate_baseline(row, RAW)

        additions = {}
        additions.update(parse_flagstat(RAW / f"{sample}.flagstat.txt"))
        additions.update(parse_stats(RAW / f"{sample}.stats.txt"))

        for category in ('total', 'mapped', 'primary_mapped'):
            aggregate = nonnegative_integer(
                row[f'flagstat_{category}'],
                f'{sample}:flagstat_{category}',
            )
            stratified = (
                additions[f'flagstat_{category}_qc_passed']
                + additions[f'flagstat_{category}_qc_failed']
            )
            if aggregate != stratified:
                raise ValueError(
                    f'{sample}:flagstat_{category}: '
                    f'aggregate={aggregate}, stratified={stratified}'
                )

        combined = {}
        for metric in metrics:
            if metric in additions:
                value = additions[metric]
            elif metric in baseline_fields:
                value = nonnegative_integer(row[metric], f"{sample}:{metric}")
            else:
                raise ValueError(f"Missing baseline metric: {sample}:{metric}")
            combined[metric] = value

        output_rows.append({"sample": sample, **combined})

    if OUTPUT.exists() or OUTPUT.is_symlink():
        raise ValueError(f"Refusing to overwrite: {OUTPUT}")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", newline="", dir=BASE, prefix=".p05_baseline.",
            suffix=".tmp", delete=False
        ) as handle:
            temp_path = Path(handle.name)
            writer = csv.DictWriter(
                handle, fieldnames=["sample", *metrics],
                delimiter="\t", lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(output_rows)
            handle.flush()
            os.fsync(handle.fileno())

        os.link(temp_path, OUTPUT)
        print(f"P05 baseline extension complete: {OUTPUT}")
        print(f"samples={len(output_rows)} metrics={len(metrics)}")
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
