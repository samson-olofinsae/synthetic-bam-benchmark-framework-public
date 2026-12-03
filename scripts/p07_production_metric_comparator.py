
"""P07 production metric extraction and independent comparison."""

from pathlib import Path
import csv
import hashlib
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]

FREEZE_SHA256 = (
    "e5f8c8d6938ba37711ed628490d42e9917fff065dfb8fc9943cb957088f27212"
)

FLAGS = {
    "in total", "primary", "secondary",
    "supplementary", "duplicates",
    "primary duplicates", "mapped",
    "primary mapped", "paired in sequencing",
    "read1", "read2", "properly paired",
    "with itself and mate mapped", "singletons",
}

STATS = {
    "raw total sequences", "reads mapped",
    "reads unmapped", "reads duplicated",
    "reads MQ0", "reads QC failed",
    "non-primary alignments",
    "supplementary alignments",
}

IDX = {
    "total_mapped", "total_unmapped",
    "total_alignments", "unplaced_unmapped",
}

LEVELS = {
    "1": 1, "2": 2, "3": 3, "4": 4,
    "0.01%": 1, "0.1%": 2, "1%": 3, "5%": 4,
}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(
            lambda: handle.read(1024 * 1024), b""
        ):
            h.update(block)
    return h.hexdigest()

def read_tsv(path):
    with Path(path).open(
        newline="", encoding="utf-8"
    ) as handle:
        return list(csv.DictReader(handle, delimiter="\t"))

def write_tsv(path, columns, rows):
    with Path(path).open(
        "x", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=columns,
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)
        handle.flush()
        os.fsync(handle.fileno())

def nonnegative_integer(value):
    require(
        re.fullmatch(r"[0-9]+", str(value)) is not None,
        "INVALID_NONNEGATIVE_INTEGER",
    )
    return int(value)

def parse_flagstat(path):
    values = {}

    for line in Path(path).read_text().splitlines():

        match = re.fullmatch(
            r"(\d+) \+ (\d+) (.+)", line
        )

        require(match is not None, "MALFORMED_FLAGSTAT")

        passed, failed, label = match.groups()

        if label.endswith(")"):
            prefix, separator, annotation = label.rpartition(" (")

            if separator and (
                " : " in annotation
                or annotation ==
                    "QC-passed reads + QC-failed reads)"
            ):
                label = prefix

        require(
            label not in values,
            "DUPLICATE_FLAGSTAT_LABEL",
        )

        values[label] = int(passed) + int(failed)

    require(
        FLAGS <= set(values),
        "MISSING_FLAGSTAT_METRIC",
    )

    return {
        label: values[label] for label in FLAGS
    }

def parse_stats(path):
    values = {}

    for line in Path(path).read_text().splitlines():

        if not line.startswith("SN\t"):
            continue

        fields = line.split("\t")

        require(
            len(fields) >= 3,
            "MALFORMED_STATS_SN",
        )

        label = fields[1].rstrip(":")

        if label not in STATS:
            continue

        require(
            label not in values,
            "DUPLICATE_STATS_METRIC",
        )

        values[label] = nonnegative_integer(fields[2])

    require(
        set(values) == STATS,
        "MISSING_STATS_METRIC",
    )

    return values

def parse_idxstats(path):
    refs = {}

    for line in Path(path).read_text().splitlines():

        fields = line.split("\t")

        require(
            len(fields) == 4,
            "MALFORMED_IDXSTATS",
        )

        ref, length, mapped, unmapped = fields

        require(
            ref and ref not in refs,
            "INVALID_OR_DUPLICATE_REFERENCE",
        )

        refs[ref] = tuple(
            nonnegative_integer(value)
            for value in (length, mapped, unmapped)
        )

    require(
        "*" in refs and refs["*"][:2] == (0, 0),
        "INVALID_UNPLACED_REFERENCE",
    )

    mapped = sum(v[1] for v in refs.values())
    unmapped = sum(v[2] for v in refs.values())

    summary = {
        "total_mapped": mapped,
        "total_unmapped": unmapped,
        "total_alignments": mapped + unmapped,
        "unplaced_unmapped": refs["*"][2],
    }

    return refs, summary

def collect_observations(flagstat, idxstats, stats):

    flags = parse_flagstat(flagstat)
    refs, idx = parse_idxstats(idxstats)
    sn = parse_stats(stats)

    summary = {}

    for tool, values in (
        ("flagstat", flags),
        ("idxstats", idx),
        ("stats", sn),
    ):
        for metric, value in values.items():
            summary[(tool, metric)] = value

    require(
        len(summary) == 26,
        "INVALID_SUMMARY_METRIC_COUNT",
    )

    return summary, refs

def load_expectations(sample, level):

    require(
        type(level) is int and 1 <= level <= 4,
        "INVALID_LEVEL",
    )

    freeze = (
        ROOT / "results/metrics/P07_expectation_freeze_v0.2.json"
    )

    require(
        digest(freeze) == FREEZE_SHA256,
        "EXPECTATION_FREEZE_HASH_MISMATCH",
    )

    frozen = json.loads(freeze.read_text())

    require(
        sample in frozen["samples"],
        "UNKNOWN_SAMPLE",
    )

    evidence = frozen["samples"][sample]

    folder = (
        Path(frozen["expectation_directory"]) / sample
    )

    marker = folder / "expectations.complete.json"

    require(
        digest(marker) ==
            evidence["completion_marker_sha256"],
        "EXPECTATION_MARKER_HASH_MISMATCH",
    )

    for name in (
        "expected_summary_metrics.tsv",
        "expected_idxstats.tsv",
    ):
        require(
            digest(folder / name) ==
                evidence["artefacts"][name],
            "EXPECTATION_ARTEFACT_HASH_MISMATCH",
        )

    summary = {}

    for row in read_tsv(
        folder / "expected_summary_metrics.tsv"
    ):

        require(
            row["sample"] == sample,
            "EXPECTATION_SAMPLE_MISMATCH",
        )

        if LEVELS[row["level"]] != level:
            continue

        key = (row["tool"], row["metric"])

        require(
            key not in summary,
            "DUPLICATE_SUMMARY_EXPECTATION",
        )

        summary[key] = nonnegative_integer(
            row["expected_value"]
        )

    refs = {}

    for row in read_tsv(folder / "expected_idxstats.tsv"):

        require(
            row["sample"] == sample,
            "EXPECTATION_SAMPLE_MISMATCH",
        )

        if LEVELS[row["level"]] != level:
            continue

        ref = row["reference"]

        require(
            ref not in refs,
            "DUPLICATE_REFERENCE_EXPECTATION",
        )

        refs[ref] = tuple(
            nonnegative_integer(row[field])
            for field in (
                "reference_length",
                "expected_mapped",
                "expected_unmapped",
            )
        )

    expected_keys = (
        {("flagstat", metric) for metric in FLAGS}
        | {("stats", metric) for metric in STATS}
        | {("idxstats", metric) for metric in IDX}
    )

    require(
        set(summary) == expected_keys,
        "SUMMARY_EXPECTATION_CONTRACT_MISMATCH",
    )

    require(
        len(refs) == evidence["reference_count"],
        "REFERENCE_EXPECTATION_COUNT_MISMATCH",
    )

    return summary, refs

def extract_raw(bam, directory, threads=2):

    bam = Path(bam)
    directory = Path(directory)

    require(
        bam.is_file(),
        "INPUT_BAM_NOT_AVAILABLE",
    )

    require(
        type(threads) is int and threads >= 1,
        "INVALID_THREAD_COUNT",
    )

    directory.mkdir(parents=True, exist_ok=False)

    reports = {
        "flagstat": directory / "flagstat.txt",
        "idxstats": directory / "idxstats.tsv",
        "stats": directory / "stats.txt",
    }

    for tool, path in reports.items():

        command = [
            "samtools", tool,
            "-@", str(threads), str(bam),
        ]

        stderr = directory / (tool + ".err")

        with path.open("xb") as out, stderr.open("xb") as err:

            subprocess.run(
                command,
                stdout=out,
                stderr=err,
                check=True,
                env={**os.environ, "LC_ALL": "C"},
            )

            out.flush()
            os.fsync(out.fileno())

            err.flush()
            os.fsync(err.fileno())

    return reports

def compare_values(
    observed_summary,
    observed_refs,
    expected_summary,
    expected_refs,
):

    summary_rows = []
    reference_rows = []

    for tool, metric in sorted(
        set(observed_summary) | set(expected_summary)
    ):

        key = (tool, metric)

        expected = expected_summary.get(key)
        observed = observed_summary.get(key)

        match = (
            expected is not None
            and observed is not None
            and expected == observed
        )

        summary_rows.append({
            "tool": tool,
            "metric": metric,
            "expected": expected,
            "observed": observed,
            "status": "MATCH" if match else "MISMATCH",
        })

    for ref in sorted(
        set(observed_refs) | set(expected_refs)
    ):

        expected = expected_refs.get(ref)
        observed = observed_refs.get(ref)

        row = {"reference": ref}

        for i, field in enumerate(
            ("length", "mapped", "unmapped")
        ):

            row["expected_" + field] = (
                expected[i] if expected is not None else None
            )

            row["observed_" + field] = (
                observed[i] if observed is not None else None
            )

        row["status"] = (
            "MATCH"
            if expected is not None
            and observed is not None
            and expected == observed
            else "MISMATCH"
        )

        reference_rows.append(row)

    return summary_rows, reference_rows

def compare_reports(sample, level, raw, destination):

    raw = Path(raw)
    destination = Path(destination)

    require(
        not destination.exists(),
        "COMPARISON_DESTINATION_EXISTS",
    )

    observed_summary, observed_refs = collect_observations(
        raw / "flagstat.txt",
        raw / "idxstats.tsv",
        raw / "stats.txt",
    )

    expected_summary, expected_refs = load_expectations(
        sample, level
    )

    destination.mkdir(parents=True, exist_ok=False)

    # Preserve parsed observations independently of comparison.
    write_tsv(
        destination / "observed_summary.tsv",
        ["tool", "metric", "observed"],
        [
            {
                "tool": tool,
                "metric": metric,
                "observed": value,
            }
            for (tool, metric), value
            in sorted(observed_summary.items())
        ],
    )

    write_tsv(
        destination / "observed_idxstats.tsv",
        ["reference", "length", "mapped", "unmapped"],
        [
            {
                "reference": ref,
                "length": values[0],
                "mapped": values[1],
                "unmapped": values[2],
            }
            for ref, values in sorted(observed_refs.items())
        ],
    )

    summary_rows, reference_rows = compare_values(
        observed_summary,
        observed_refs,
        expected_summary,
        expected_refs,
    )

    write_tsv(
        destination / "summary_comparisons.tsv",
        ["tool", "metric", "expected", "observed", "status"],
        summary_rows,
    )

    write_tsv(
        destination / "reference_comparisons.tsv",
        [
            "reference",
            "expected_length", "observed_length",
            "expected_mapped", "observed_mapped",
            "expected_unmapped", "observed_unmapped",
            "status",
        ],
        reference_rows,
    )

    summary_matches = sum(
        row["status"] == "MATCH" for row in summary_rows
    )

    reference_matches = sum(
        row["status"] == "MATCH" for row in reference_rows
    )

    passed = (
        len(summary_rows) == 26
        and summary_matches == 26
        and len(reference_rows) == len(expected_refs)
        and reference_matches == len(expected_refs)
    )

    return {
        "sample": sample,
        "level": level,
        "status": "PASS" if passed else "FAIL",
        "summary_comparisons": len(summary_rows),
        "summary_matches": summary_matches,
        "reference_comparisons": len(reference_rows),
        "reference_matches": reference_matches,
        "summary_discrepancies":
            len(summary_rows) - summary_matches,
        "reference_discrepancies":
            len(reference_rows) - reference_matches,
        "expectation_freeze_sha256": FREEZE_SHA256,
        "raw_report_sha256": {
            path.name: digest(path)
            for path in sorted(raw.iterdir())
            if path.is_file()
        },
        "comparison_artefact_sha256": {
            path.name: digest(path)
            for path in sorted(destination.iterdir())
            if path.is_file()
        },
    }
