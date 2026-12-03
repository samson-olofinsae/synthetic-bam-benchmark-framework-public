from pathlib import Path
import csv
import re

root = Path(
    "results/calibration/p06_v0.2/"
    "comparison_B_reference_placement"
)
contract = Path("config/p06_v0.2_B_metric_expectations.tsv")

def parse_flagstat(path):
    result = {}
    patterns = {
        "flagstat_total": r"^\d+ \+ \d+ in total ",
        "flagstat_primary": r"^\d+ \+ \d+ primary$",
        "flagstat_supplementary": r"^\d+ \+ \d+ supplementary$",
        "flagstat_mapped": r"^\d+ \+ \d+ mapped ",
    }
    for line in path.read_text().splitlines():
        for key, pattern in patterns.items():
            if re.search(pattern, line):
                if key in result:
                    raise ValueError(f"Duplicate flagstat metric: {key}")
                counts = re.match(r"^(\d+) \+ (\d+)", line)
                result[key] = sum(map(int, counts.groups()))
    return result

def parse_idxstats(path):
    counts = {}
    for line in path.read_text().splitlines():
        fields = line.split()
        if len(fields) != 4:
            raise ValueError(f"Malformed idxstats line: {line}")
        if fields[0] in counts:
            raise ValueError(f"Duplicate reference: {fields[0]}")
        counts[fields[0]] = int(fields[2])

    for contig in ("chrSynA", "chrSynB"):
        if contig not in counts:
            raise ValueError(f"Missing reference: {contig}")

    return {
        "idxstats_mapped_total": sum(counts.values()),
        "idxstats_chrSynA_mapped": counts["chrSynA"],
        "idxstats_chrSynB_mapped": counts["chrSynB"],
    }

def parse_stats(path):
    names = {
        "raw total sequences:": "stats_raw_total_sequences",
        "reads mapped:": "stats_reads_mapped",
        "supplementary alignments:": "stats_supplementary_alignments",
        "bases mapped:": "stats_bases_mapped",
        "bases mapped (cigar):": "stats_bases_mapped_cigar",
    }
    result = {}
    for line in path.read_text().splitlines():
        fields = line.split("\t")
        if len(fields) >= 3 and fields[0] == "SN":
            if fields[1] in names:
                key = names[fields[1]]
                if key in result:
                    raise ValueError(f"Duplicate stats metric: {key}")
                result[key] = int(fields[2].strip())
    return result

observed = {}

for condition, label in (
    ("control", "B0_control"),
    ("treatment", "B1_treatment"),
):
    metrics = {}
    for kind, parser in (
        ("flagstat", parse_flagstat),
        ("idxstats", parse_idxstats),
        ("stats", parse_stats),
    ):
        path = root / f"{label}.{kind}.txt"
        parsed = parser(path)
        if set(metrics).intersection(parsed):
            raise ValueError("Duplicate metric across parsers")
        metrics.update(parsed)

    observed[condition] = metrics

with contract.open(newline="") as handle:
    reader = csv.DictReader(handle, delimiter="\t")
    if reader.fieldnames != ["metric", "control", "treatment"]:
        raise ValueError("Unexpected contract header")
    expected_rows = list(reader)

expected_names = [row["metric"] for row in expected_rows]
if len(expected_names) != 12 or len(set(expected_names)) != 12:
    raise ValueError("Contract must contain 12 unique metrics")

print("=== P06-B PRESPECIFIED METRIC VALIDATION ===")

passed = 0
total = 0

for row in expected_rows:
    metric = row["metric"]
    for condition in ("control", "treatment"):
        total += 1
        expected = int(row[condition])
        actual = observed[condition].get(metric)
        ok = actual == expected
        passed += int(ok)
        print(
            f"{condition.upper():9} {metric:34} "
            f"expected={expected:<3} observed={actual!s:<3} "
            f"{'PASS' if ok else 'FAIL'}"
        )

for condition in ("control", "treatment"):
    extras = set(observed[condition]) - set(expected_names)
    if extras:
        raise ValueError(
            f"Unexpected metrics in {condition}: {sorted(extras)}"
        )

print(f"\nSUMMARY: {passed}/{total} PASS")

if total != 24 or passed != total:
    print("P06_V0.2_B_METRIC_VALIDATION: FAIL")
    raise SystemExit(1)

print("P06_V0.2_B_METRIC_VALIDATION: PASS")
