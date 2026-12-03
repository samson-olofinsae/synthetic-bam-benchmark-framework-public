#!/usr/bin/env python3
"""Recover P07 original reference assignments.

Read-only source BAM traversal.
No eligibility census, target reselection or BAM perturbation.
"""

from collections import Counter
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile

from p07_production_target_adapter import load_accepted_targets

ROOT = Path(__file__).resolve().parents[1]
DATA = Path("/data") / Path.home().name / ROOT.name

OUTPUT = DATA / "p07/reference_expectations/v0.2"

SAMPLES = (
    "SRR10353673",
    "SRR10353687",
    "SRR10353710",
)

BASELINE_HASHES = {
    "SRR10353673": (
        "7e1d0e44dd6e48446425d98eb4c1482c5e6237e3599b1cca581158421714df12",
        "688d99c85871af176ea2f830b5f0e220eeb35fb5768f108016e44ae51b740f26",
        "860df3316d77040e66e033d86bfb6198603643d7bfe69c9bf2e9e403aa89b412",
    ),
    "SRR10353687": (
        "e19c341adc64d8726e33250aa176c09f2a239df5fe20ac41d6f27ce30557d703",
        "235b230bc8f17ca8033b9e56539caf7bac642cf915d4ce51fb4a7adc6f300bb4",
        "04ef5c022f6a4f9886cbd7fe8fe5f52f85f14bf5198a005c6a83393b3d154f48",
    ),
}


def digest(path):
    h = hashlib.sha256()

    with Path(path).open("rb") as handle:
        for block in iter(
            lambda: handle.read(1024 * 1024), b""
        ):
            h.update(block)

    return h.hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_tsv(path, columns, rows):
    with path.open(
        "x", encoding="utf-8", newline=""
    ) as handle:

        writer = csv.writer(
            handle,
            delimiter="\t",
            lineterminator="\n",
        )

        writer.writerow(columns)
        writer.writerows(rows)

        handle.flush()
        os.fsync(handle.fileno())


def write_json(path, payload):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def baseline(sample, expected_total, frozen_hashes):
    folder = ROOT / "results/metrics/baseline/raw"

    paths = [
        folder / f"{sample}.flagstat.txt",
        folder / f"{sample}.idxstats.tsv",
        folder / f"{sample}.stats.txt",
    ]

    hashes = {
        str(path.relative_to(ROOT)): digest(path)
        for path in paths
    }

    require(
        list(hashes.values()) == frozen_hashes,
        "BASELINE_REPORT_DIGEST_MISMATCH",
    )

    if sample in BASELINE_HASHES:
        require(
            tuple(hashes.values()) == BASELINE_HASHES[sample],
            "HISTORICAL_BASELINE_DIGEST_MISMATCH",
        )

    refs = {}

    with paths[1].open(newline="") as handle:
        for row in csv.reader(handle, delimiter="\t"):
            require(len(row) == 4, "IDXSTATS_SCHEMA")

            reference, length, mapped, unmapped = row
            values = tuple(map(int, (length, mapped, unmapped)))

            require(
                reference not in refs,
                "DUPLICATE_REFERENCE",
            )

            require(min(values) >= 0, "NEGATIVE_BASELINE")

            refs[reference] = values

    require("*" in refs, "UNPLACED_CATEGORY_MISSING")
    require(refs["*"][:2] == (0, 0), "INVALID_UNPLACED_ROW")

    mapped = sum(v[1] for v in refs.values())
    unmapped = sum(v[2] for v in refs.values())

    require(
        mapped + unmapped == expected_total,
        "BASELINE_ALIGNMENT_TOTAL_MISMATCH",
    )

    flagstat = {}

    for line in paths[0].read_text().splitlines():
        match = re.match(
            r"^(\d+) \+ (\d+) (.+)$", line
        )

        require(match is not None, "FLAGSTAT_SCHEMA")

        passed, failed, description = match.groups()
        label = re.sub(
            r" \((?:[0-9]+(?:\.[0-9]+)?%|N/A) : (?:[0-9]+(?:\.[0-9]+)?%|N/A)\)$",
            "",
            description,
        )

        if label == "in total (QC-passed reads + QC-failed reads)":
            label = "in total"

        require(
            label not in flagstat,
            "DUPLICATE_FLAGSTAT_LABEL",
        )

        flagstat[label] = int(passed) + int(failed)

    require(
        flagstat["in total"] == expected_total,
        "FLAGSTAT_TOTAL_MISMATCH",
    )

    require(
        flagstat["mapped"] == mapped,
        "FLAGSTAT_IDXSTATS_MAPPED_MISMATCH",
    )

    stats = {}

    with paths[2].open() as handle:
        for line in handle:
            if not line.startswith("SN\t"):
                continue

            fields = line.rstrip("\n").split("\t")

            if len(fields) >= 3:
                stats[fields[1].rstrip(":")] = fields[2]

    require(
        int(stats["reads mapped"]) == mapped,
        "STATS_MAPPED_MISMATCH",
    )

    require(
        int(stats["reads unmapped"]) == unmapped,
        "STATS_UNMAPPED_MISMATCH",
    )

    return refs, flagstat, stats, hashes


def recover(source, targets, expected_total):
    recovered = {}
    ordinal = 0
    sam_bytes = 0
    alignment_bytes = 0
    maximum_line_bytes = 0
    position = 0
    in_header = True

    command = [
        "samtools", "view", "-h", str(source)
    ]

    with subprocess.Popen(
        command, stdout=subprocess.PIPE
    ) as process:

        try:
            for line in process.stdout:
                sam_bytes += len(line)

                require(
                    line.endswith(b"\n"),
                    "SOURCE_LINE_NEWLINE_MISSING",
                )

                if in_header and line.startswith(b"@"):
                    continue

                in_header = False
                ordinal += 1
                alignment_bytes += len(line)

                maximum_line_bytes = max(
                    maximum_line_bytes, len(line)
                )

                if position >= len(targets):
                    continue

                target = targets[position]

                if ordinal < target[0]:
                    continue

                require(
                    ordinal == target[0],
                    "TARGET_ORDINAL_MISSED",
                )

                fields = line.rstrip(b"\n").split(b"\t")

                require(len(fields) >= 11, "SAM_SCHEMA")

                qname = fields[0].decode("utf-8")
                flag = int(fields[1])
                reference = fields[2].decode("utf-8")

                first = bool(flag & 0x40)
                last = bool(flag & 0x80)

                require(first != last, "INVALID_SEGMENT")

                segment = "first" if first else "last"

                fingerprint = hashlib.sha256(line).hexdigest()

                require(qname == target[1], "QNAME_MISMATCH")
                require(segment == target[2], "SEGMENT_MISMATCH")

                require(
                    fingerprint == target[3],
                    "TARGET_SOURCE_DIGEST_MISMATCH",
                )

                require(
                    reference != "*" and int(fields[3]) > 0,
                    "TARGET_NOT_REFERENCE_PLACED",
                )

                require(
                    bool(flag & 0x4),
                    "TARGET_NOT_UNMAPPED",
                )

                recovered[ordinal] = (
                    qname, segment, fingerprint, reference
                )

                position += 1

            returncode = process.wait()

            require(
                returncode == 0,
                "SAMTOOLS_SOURCE_STREAM_FAILED",
            )

        except BaseException:
            if process.poll() is None:
                process.kill()

            process.wait()
            raise

    require(
        position == len(targets),
        "INCOMPLETE_TARGET_RECOVERY",
    )

    require(
        ordinal == expected_total,
        "SOURCE_ALIGNMENT_COUNT_MISMATCH",
    )

    return recovered, {
        "alignment_records": ordinal,
        "sam_stream_bytes": sam_bytes,
        "sam_alignment_bytes": alignment_bytes,
        "maximum_alignment_line_bytes": maximum_line_bytes,
    }


def execute(sample):
    final = OUTPUT / sample

    require(
        not final.exists() and not final.is_symlink(),
        "EXISTING_EXPECTATION_OUTPUT",
    )

    control = json.loads(
        (OUTPUT / "input_control.json").read_text()
    )

    require(
        control["production_bam_perturbation_authorised"] is False,
        "INVALID_AUTHORISATION_BOUNDARY",
    )

    for relative, expected in control["components"].items():
        require(
            digest(ROOT / relative) == expected,
            "COMPONENT_DIGEST_MISMATCH:" + relative,
        )

    marker = (
        DATA / "p07/selection/accepted"
        / sample / "production.accepted.json"
    )

    accepted = json.loads(marker.read_text())

    levels = {}
    provenance = {}

    for level in range(1, 5):
        targets, evidence = load_accepted_targets(
            sample, level
        )

        levels[level] = targets
        provenance[str(level)] = evidence

    maximum = levels[4]

    for level in range(1, 4):
        require(
            set(levels[level]).issubset(set(levels[level + 1])),
            "NESTED_MEMBERSHIP_MISMATCH",
        )

    source = Path(accepted["source"])
    inventory = Path(accepted["inventory"])

    require(
        source == DATA / "source_bams" / f"{sample}.bam",
        "SOURCE_PATH_MISMATCH",
    )

    require(
        inventory == (
            DATA / "p07/inventory/accepted"
            / f"{sample}.inventory.sqlite"
        ),
        "INVENTORY_PATH_MISMATCH",
    )

    require(
        digest(inventory) == accepted["inventory_sha256"],
        "INVENTORY_DIGEST_MISMATCH",
    )

    require(
        digest(ROOT / "config/p07_target_counts.tsv")
        == accepted["target_config_sha256"],
        "TARGET_CONFIG_DIGEST_MISMATCH",
    )

    require(
        digest(source) == accepted["source_sha256"],
        "SOURCE_DIGEST_MISMATCH",
    )

    refs, flags, stats, baseline_hashes = baseline(
        sample,
        accepted["alignment_records"],
        control["baseline_hashes"][sample],
    )

    print("SAMPLE=" + sample, flush=True)
    print("INPUT_PROVENANCE=PASS", flush=True)

    recovered, resources = recover(
        source,
        maximum,
        accepted["alignment_records"],
    )

    require(
        digest(source) == accepted["source_sha256"],
        "SOURCE_CHANGED_DURING_RECOVERY",
    )

    require(
        len(recovered) == len(maximum),
        "RECOVERY_COUNT_MISMATCH",
    )

    print(
        f"MAXIMUM_TARGETS_RECOVERED={len(recovered)}",
        flush=True,
    )

    reference_rows = []
    expectation_rows = []
    metric_rows = []

    total_mapped = sum(v[1] for v in refs.values())
    total_unmapped = sum(v[2] for v in refs.values())

    flagstat_labels = (
        "in total",
        "primary",
        "secondary",
        "supplementary",
        "duplicates",
        "primary duplicates",
        "mapped",
        "primary mapped",
        "paired in sequencing",
        "read1",
        "read2",
        "properly paired",
        "with itself and mate mapped",
        "singletons",
    )

    stats_labels = (
        "raw total sequences",
        "reads mapped",
        "reads unmapped",
        "reads duplicated",
        "reads MQ0",
        "reads QC failed",
        "non-primary alignments",
        "supplementary alignments",
    )

    for level, targets in levels.items():
        counts = Counter()

        for target in targets:
            ordinal, qname, segment, fingerprint = target

            actual = recovered[ordinal]

            require(
                actual[:3] == (qname, segment, fingerprint),
                "RECOVERED_IDENTITY_MISMATCH",
            )

            reference = actual[3]

            require(
                reference in refs and reference != "*",
                "REFERENCE_NOT_IN_BASELINE",
            )

            counts[reference] += 1

        n = len(targets)

        require(
            sum(counts.values()) == n,
            "REFERENCE_DISTRIBUTION_COUNT_MISMATCH",
        )

        expected_unmapped_total = 0

        for reference, values in refs.items():
            length, mapped, unmapped = values

            selected = counts.get(reference, 0)

            expected_unmapped = (
                unmapped + n
                if reference == "*"
                else unmapped - selected
            )

            require(
                expected_unmapped >= 0,
                "NEGATIVE_EXPECTED_UNMAPPED_COUNT",
            )

            expected_unmapped_total += expected_unmapped

            reference_rows.append((
                sample, level, reference, selected
            ))

            expectation_rows.append((
                sample, level, reference, length,
                mapped, unmapped, selected,
                mapped, expected_unmapped,
            ))

        require(
            expected_unmapped_total == total_unmapped,
            "EXPECTED_UNMAPPED_CONSERVATION_FAILURE",
        )

        for label in flagstat_labels:
            metric_rows.append((
                sample, level, "flagstat", label,
                flags[label], flags[label], "unchanged",
            ))

        for label in stats_labels:
            value = int(stats[label])

            metric_rows.append((
                sample, level, "stats", label,
                value, value, "unchanged",
            ))

        for label, value in (
            ("total_mapped", total_mapped),
            ("total_unmapped", total_unmapped),
            ("total_alignments", total_mapped + total_unmapped),
        ):
            metric_rows.append((
                sample, level, "idxstats", label,
                value, value, "unchanged",
            ))

        metric_rows.append((
            sample, level, "idxstats", "unplaced_unmapped",
            refs["*"][2], refs["*"][2] + n,
            "baseline_plus_N",
        ))

        print(
            f"LEVEL={level} TARGETS={n} "
            f"EXPECTED_UNPLACED={refs['*'][2] + n} "
            "CONSERVATION=PASS",
            flush=True,
        )

    with tempfile.TemporaryDirectory(
        prefix=f".{sample}.",
        dir=OUTPUT,
    ) as temporary:

        stage = Path(temporary)

        write_tsv(
            stage / "recovered_target_references.tsv",
            (
                "source_ordinal", "qname", "segment",
                "source_sha256", "original_reference",
            ),
            (
                (ordinal, *record)
                for ordinal, record in sorted(recovered.items())
            ),
        )

        write_tsv(
            stage / "selected_reference_counts.tsv",
            ("sample", "level", "reference", "selected_count"),
            reference_rows,
        )

        write_tsv(
            stage / "expected_idxstats.tsv",
            (
                "sample", "level", "reference",
                "reference_length",
                "baseline_mapped", "baseline_unmapped",
                "selected_count",
                "expected_mapped", "expected_unmapped",
            ),
            expectation_rows,
        )

        write_tsv(
            stage / "expected_summary_metrics.tsv",
            (
                "sample", "level", "tool", "metric",
                "baseline_value", "expected_value", "rule",
            ),
            metric_rows,
        )

        artefacts = {
            path.name: digest(path)
            for path in sorted(stage.iterdir())
        }

        report = {
            "status": "EXPECTATION_PREPARATION_PASS",
            "sample": sample,
            "source": str(source),
            "source_sha256": accepted["source_sha256"],
            "inventory_sha256": accepted["inventory_sha256"],
            "selection_marker_sha256": digest(marker),
            "baseline_report_sha256": baseline_hashes,
            "input_control_sha256": digest(
                OUTPUT / "input_control.json"
            ),
            "target_provenance": provenance,
            "maximum_targets_recovered": len(recovered),
            "target_occurrences": sum(map(len, levels.values())),
            "conditions": 4,
            "baseline_mapped": total_mapped,
            "baseline_unmapped": total_unmapped,
            "baseline_unplaced_unmapped": refs["*"][2],
            "resource_measurements": resources,
            "artefacts": artefacts,
            "target_reselection": False,
            "production_bam_perturbation_authorised": False,
            "production_bam_perturbation_performed": False,
            "production_metric_observations": False,
        }

        write_json(
            stage / "expectations.complete.json",
            report,
        )

        # Exclusive directory creation prevents replacement.
        final.mkdir(exist_ok=False)

        published = []

        try:
            for name in sorted(artefacts):
                destination = final / name
                os.link(stage / name, destination)
                published.append(destination)

            marker_name = "expectations.complete.json"

            os.link(
                stage / marker_name,
                final / marker_name,
            )

            published.append(final / marker_name)

        except BaseException:
            for path in reversed(published):
                path.unlink()

            final.rmdir()
            raise

    print(
        "SAM_STREAM_GIB="
        + f"{resources['sam_stream_bytes'] / 1024**3:.3f}"
    )

    print("EXPECTATION_OUTPUT=" + str(final))
    print("SOURCE_REFERENCE_RECOVERY=PASS")
    print("PRODUCTION_BAM_PERTURBATION=NO")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--sample", required=True, choices=SAMPLES
    )

    arguments = parser.parse_args()
    execute(arguments.sample)
