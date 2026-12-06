
from pathlib import Path
from collections import Counter
from decimal import Decimal
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch, FancyBboxPatch
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import csv
import json
import sys
import xml.etree.ElementTree as ET

source = Path(sys.argv[1])
output = Path(sys.argv[2])

figdir = output / "figures"
tabdir = output / "tables"
figdir.mkdir(exist_ok=False)
tabdir.mkdir(exist_ok=False)

families = ["P01", "P02", "P03", "P04", "P05", "P07"]

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def read(name):
    with (source / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))

def write(name, rows):
    require(bool(rows), "EMPTY_TABLE:" + name)
    with (tabdir / name).open(
        "w", newline="", encoding="utf-8"
    ) as f:
        w = csv.DictWriter(
            f, fieldnames=list(rows[0]), delimiter="\t"
        )
        w.writeheader()
        w.writerows(rows)

def number(value):
    d = Decimal(str(value).rstrip("%"))
    require(d.is_finite(), "NONFINITE_VALUE")
    return d

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.labelsize": 9,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
    "savefig.facecolor": "white",
    "figure.facecolor": "white",
})

palette = {
    "INCREASE": "#D18A32",
    "DECREASE": "#3976A8",
    "INVARIANT": "#DCE6E4",
    "NOT_EVALUATED": "#F0F0F0",
    "OBSERVATIONAL": "#9467BD",
    "ABSOLUTE_ZERO_MATCH": "#278678",
}

symbols = {
    "INCREASE": "+",
    "DECREASE": "\u2212",
    "INVARIANT": "=",
    "NOT_EVALUATED": "\u00b7",
    "OBSERVATIONAL": "O",
    "ABSOLUTE_ZERO_MATCH": "0",
}

figure_inventory = []

def save(fig, stem):
    for extension in ("pdf", "svg", "png"):
        path = figdir / (stem + "." + extension)
        fig.savefig(
            path,
            dpi=300,
            bbox_inches="tight",
            pad_inches=0.16
        )
        require(path.stat().st_size > 1000, "SMALL_FIGURE")
        if extension == "pdf":
            require(
                path.read_bytes().startswith(b"%PDF-"),
                "INVALID_PDF"
            )
        elif extension == "svg":
            require(
                ET.parse(path).getroot().tag.endswith("svg"),
                "INVALID_SVG"
            )
        else:
            with Image.open(path) as im:
                im.verify()
        figure_inventory.append(path.name)
    plt.close(fig)
    print("FIGURE=" + stem + "|PDF_SVG_PNG=PASS", flush=True)

atlas = read("production_harmonised_response_atlas.tsv")
historical = read("P01_P05_condition_responses.tsv")
p07 = read("P07_authenticated_condition_responses.tsv")
redistribution = read("P07_reference_redistribution.tsv")
tuples = read("P07_reference_tuple_comparisons.tsv")
p06 = read("P06_qualified_calibration_panel.tsv")
p06_summary = read("P06_historical_acceptance_summary.tsv")
crosswalk = read("adjudicated_semantic_crosswalk.tsv")

require(len(atlas) == 35, "ATLAS_ROWS")
require(len(historical) == 1104, "P01_P05_ROWS")
require(len(p07) == 312, "P07_SUMMARY_ROWS")
require(len(redistribution) == 12, "P07_REDISTRIBUTION_ROWS")
require(len(tuples) == 1128, "P07_TUPLE_ROWS")
require(len(p06) == 48, "P06_CONTRACT_ROWS")
require(len(crosswalk) == 16, "CROSSWALK_ROWS")

classes = Counter(
    r[f] for r in atlas for f in families
)

require(classes == Counter({
    "INCREASE": 18,
    "DECREASE": 4,
    "INVARIANT": 94,
    "NOT_EVALUATED": 92,
    "OBSERVATIONAL": 1,
    "ABSOLUTE_ZERO_MATCH": 1,
}), "ATLAS_CLASS_COUNTS")

prespecified = [
    r for r in historical
    if r["comparison_role"] == "PRESPECIFIED"
]

observational = [
    r for r in historical
    if r["comparison_role"] == "OBSERVATIONAL"
]

require(len(prespecified) == 1092, "PRESPECIFIED_COUNT")
require(len(observational) == 12, "OBSERVATIONAL_COUNT")

require(
    all(r["comparison_status"] == "MATCH"
        for r in prespecified + p07),
    "SUMMARY_AGREEMENT"
)

require(
    all(number(r["residual"]) == 0
        for r in prespecified + p07),
    "SUMMARY_RESIDUAL"
)

require(
    all(r["status"] == "MATCH" for r in tuples),
    "REFERENCE_TUPLE_AGREEMENT"
)

require(
    sum(int(r["accepted_checks"]) for r in p06_summary) == 96,
    "P06_HISTORICAL_DENOMINATOR"
)

print("FIGURE_INPUT_PRESENTATION_CHECKS=PASS", flush=True)


from matplotlib.lines import Line2D
from matplotlib.gridspec import GridSpec
from matplotlib.ticker import MaxNLocator
from matplotlib.patches import Rectangle

plt.rcParams.update({
    "font.size": 10,
    "axes.labelsize": 10,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.linewidth": 0.8,
    "legend.fontsize": 8,
})

NAVY = "#29465B"
TEAL = "#237E75"
BLUE = "#356F9F"
GOLD = "#CB862B"
GREY = "#62717D"
PALE_BLUE = "#E7EFF5"
PALE_TEAL = "#E0EFEB"
PALE_GOLD = "#F7EBD5"

# --------------------------------------------------
# FIGURE 1
# Independent expectation and observation pathways.
# --------------------------------------------------

fig, ax = plt.subplots(figsize=(11, 7.2))
ax.set_xlim(0, 12)
ax.set_ylim(0, 9)
ax.axis("off")

def node(x, y, w, h, label, colour, size=10):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.06,rounding_size=0.13",
        facecolor=colour,
        edgecolor=NAVY,
        linewidth=1.1
    ))
    ax.text(
        x+w/2, y+h/2, label,
        ha="center", va="center",
        fontsize=size, color=NAVY,
        linespacing=1.4
    )

def arrow(x1, y1, x2, y2, colour=NAVY):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops={
            "arrowstyle": "->",
            "color": colour,
            "lw": 1.4,
            "shrinkA": 2,
            "shrinkB": 2
        }
    )

node(
    0.3, 7.2, 5.1, 1.1,
    "Three source BAMs\nBaseline characterisation",
    PALE_BLUE
)

node(
    6.6, 7.2, 5.1, 1.1,
    "Perturbation design and known truth\n"
    "Six families × four levels",
    PALE_BLUE
)

node(
    0.3, 4.9, 5.1, 1.2,
    "Expectation pathway\n"
    "Baseline, truth and metric contracts",
    PALE_GOLD
)

node(
    6.6, 4.9, 5.1, 1.2,
    "Observation pathway\n"
    "72 production conditions",
    PALE_TEAL
)

arrow(2.85, 7.2, 2.85, 6.1)
arrow(8.0, 7.2, 4.5, 6.1)
arrow(9.15, 7.2, 9.15, 6.1)
arrow(4.8, 7.2, 7.5, 6.1)

node(
    0.3, 2.9, 5.1, 1.1,
    "Prespecified expected values",
    PALE_GOLD
)

node(
    6.6, 2.9, 5.1, 1.1,
    "Observed metric values\n"
    "flagstat · idxstats · stats",
    PALE_TEAL
)

arrow(2.85, 4.9, 2.85, 4.0, GOLD)
arrow(9.15, 4.9, 9.15, 4.0, TEAL)

node(
    2.1, 0.9, 7.8, 1.15,
    "Expectation adjudication\n"
    "1,404 summary + 1,128 reference-tuple units\n"
    "2,532 production comparison units",
    PALE_BLUE
)

arrow(2.85, 2.9, 4.3, 2.05, GOLD)
arrow(9.15, 2.9, 7.7, 2.05, TEAL)

ax.text(
    6, 0.2,
    "Separate evidence: 96 historical P06 synthetic checks; "
    "12 observational endpoints",
    ha="center", fontsize=9, color=GREY
)

ax.set_title(
    "Known-truth experimental framework",
    fontsize=15, color=NAVY, pad=12
)

save(fig, "Figure_01_experimental_framework")

# --------------------------------------------------
# FIGURE 2
# Complete harmonised response atlas.
# --------------------------------------------------

order = [
    "INCREASE", "DECREASE", "INVARIANT",
    "NOT_EVALUATED", "OBSERVATIONAL",
    "ABSOLUTE_ZERO_MATCH"
]

palette.update({
    "INCREASE": GOLD,
    "DECREASE": BLUE,
    "INVARIANT": "#D5E7E2",
    "NOT_EVALUATED": "#FAFAFA",
    "OBSERVATIONAL": "#8758A8",
    "ABSOLUTE_ZERO_MATCH": TEAL,
})

codes = {v: i for i, v in enumerate(order)}

matrix = np.array([
    [codes[r[f]] for f in families] for r in atlas
])

family_labels = [
    "P01\nSecondary",
    "P02\nSupplementary",
    "P03\nDuplicate",
    "P04\nQC failure",
    "P05\nMAPQ",
    "P07\nUnmapped\nplacement",
]

def readable_metric(row):
    tool = row["tool"]
    raw = row["canonical_metric"]

    if raw.startswith(tool + "_"):
        raw = raw[len(tool)+1:]

    label = raw.replace("_", " ")

    for old, new in [
        ("qc failed", "QC-failed"),
        ("qc passed", "QC-passed"),
        ("QC failed", "QC-failed"),
        ("QC passed", "QC-passed"),
        ("mapq", "MAPQ"),
        ("MQ0", "MQ0"),
        ("non primary", "non-primary"),
        ("read1", "read 1"),
        ("read2", "read 2"),
    ]:
        label = label.replace(old, new)

    return tool + " · " + label

labels = [readable_metric(r) for r in atlas]

require(
    len(set(labels)) == 35,
    "DISPLAY_LABEL_COLLISION"
)

fig, ax = plt.subplots(figsize=(10, 13))

ax.imshow(
    matrix,
    cmap=ListedColormap([palette[c] for c in order]),
    norm=BoundaryNorm(
        np.arange(-0.5, len(order)+0.5), len(order)
    ),
    aspect="auto"
)

ax.set_xticks(range(6), family_labels, fontsize=9)
ax.xaxis.tick_top()
ax.set_yticks(range(35), labels, fontsize=9)

for i, row in enumerate(atlas):
    for j, family in enumerate(families):
        category = row[family]

        colour = (
            NAVY
            if category in ("INVARIANT", "NOT_EVALUATED")
            else "white"
        )

        if category == "NOT_EVALUATED":
            ax.add_patch(Rectangle(
                (j-0.5, i-0.5), 1, 1,
                fill=False,
                hatch="///",
                edgecolor="#D8D8D8",
                linewidth=0
            ))

        ax.text(
            j, i, symbols[category],
            ha="center", va="center",
            fontsize=10, fontweight="bold",
            color=colour
        )

ax.set_xticks(np.arange(-0.5, 6, 1), minor=True)
ax.set_yticks(np.arange(-0.5, 35, 1), minor=True)

ax.grid(which="minor", color="white", linewidth=0.9)
ax.tick_params(which="minor", bottom=False, left=False)
ax.tick_params(axis="both", which="major", length=0)

for i in range(1, len(atlas)):
    if atlas[i]["tool"] != atlas[i-1]["tool"]:
        ax.axhline(i-0.5, color=NAVY, lw=1.6)

for spine in ax.spines.values():
    spine.set_visible(False)

ax.set_title(
    "Perturbation–metric response atlas",
    fontsize=15, color=NAVY, pad=22
)

legend_labels = {
    "INCREASE": "Increase (+)",
    "DECREASE": "Decrease (−)",
    "INVARIANT": "Invariant (=)",
    "NOT_EVALUATED": "Not evaluated (·)",
    "OBSERVATIONAL": "Observational (O)",
    "ABSOLUTE_ZERO_MATCH": "Absolute-zero match (0)"
}

handles = []

for category in order:
    handles.append(Patch(
        facecolor=palette[category],
        edgecolor="#A9B1B5",
        hatch="///" if category == "NOT_EVALUATED" else None,
        label=legend_labels[category]
    ))

ax.legend(
    handles=handles,
    loc="upper center",
    bbox_to_anchor=(0.5, -0.025),
    ncol=2, frameon=False, fontsize=9
)

write(
    "Figure_02_metric_display_labels.tsv",
    [{
        "canonical_metric": r["canonical_metric"],
        "tool": r["tool"],
        "display_label": label,
    } for r, label in zip(atlas, labels)]
)

save(fig, "Figure_02_harmonised_response_atlas")

# --------------------------------------------------
# FIGURE 3
# Endpoint-specific quantitative responses.
# --------------------------------------------------

counts = [
    sum(r["family"] == f for r in prespecified)
    if f != "P07" else len(p07)
    for f in families
]

selected = [
    ("P01", "flagstat_secondary", "Secondary alignments"),
    ("P03", "flagstat_duplicates", "Duplicate records"),
    ("P05", "stats_mapq_29", "MAPQ 29"),
    ("P05", "stats_mapq_30", "MAPQ 30"),
]

dose_rows = []

for family, metric, label in selected:
    rows = [
        r for r in prespecified
        if r["family"] == family and r["metric"] == metric
    ]

    require(len(rows) == 12, "DOSE_ENDPOINT:" + metric)

    for r in rows:
        dose_rows.append({
            "family": family,
            "metric": metric,
            "sample": r["sample"],
            "level_percent": r["level_percent"],
            "target_count": r["target_count"],
            "observed_delta": r["observed_delta"],
            "expected_delta": r["expected_delta"],
        })

for r in p07:
    if r["native_key"] == "idxstats_unplaced_unmapped":
        dose_rows.append({
            "family": "P07",
            "metric": r["native_key"],
            "sample": r["sample"],
            "level_percent": r["level_percent"],
            "target_count": r["target_count"],
            "observed_delta": r["observed_delta"],
            "expected_delta": r["expected_delta"],
        })

require(len(dose_rows) == 60, "DOSE_ROW_COUNT")

dose_series = selected + [
    ("P07", "idxstats_unplaced_unmapped", "Unplaced unmapped")
]

fig, axes = plt.subplots(2, 3, figsize=(13, 8.5))

ax = axes.flat[0]

ax.bar(families, counts, color=BLUE, width=0.65)

for i, n in enumerate(counts):
    ax.text(i, n+5, f"{n}/{n}", ha="center", fontsize=8)

ax.set_ylim(0, max(counts)*1.27)
ax.set_ylabel("Prespecified summary comparisons")
ax.set_title("A  Expectation agreement", loc="left")

ax.text(
    0.03, 0.96,
    "1,404/1,404 matches\nAll residuals = 0",
    transform=ax.transAxes,
    va="top", fontsize=9, color=NAVY
)

coincidence_rows = []

for i, (family, metric, label) in enumerate(dose_series):
    ax = axes.flat[i+1]

    rows = [
        r for r in dose_rows
        if r["family"] == family and r["metric"] == metric
    ]

    require(len(rows) == 12, "SMALL_MULTIPLE_ROWS")

    groups = {}

    for r in rows:
        x = number(r["target_count"])
        y = number(r["observed_delta"])
        expected = number(r["expected_delta"])

        require(x > 0, "NONPOSITIVE_TARGET_COUNT")
        require(y == expected, "DOSE_EXPECTATION_MISMATCH")

        groups.setdefault((x, y), []).append(r)

    ordered = sorted(groups)

    xvals = [float(x) for x, y in ordered]
    yvals = [float(y) for x, y in ordered]

    # Dashed expectation guide connects only the
    # evaluated target values, not extrapolated doses.

    ax.plot(
        xvals, yvals,
        color=GREY, linestyle="--", lw=1.1,
        zorder=1
    )

    for (x, y), group in sorted(groups.items()):
        n = len(group)

        ax.scatter(
            float(x), float(y),
            s=32+12*(n-1),
            facecolor="white",
            edgecolor=TEAL,
            linewidth=1.5,
            zorder=3
        )

        if n > 1:
            ax.annotate(
                "×" + str(n),
                (float(x), float(y)),
                xytext=(5, 5),
                textcoords="offset points",
                fontsize=8,
                color=NAVY
            )

        coincidence_rows.append({
            "family": family,
            "metric": metric,
            "target_count": str(x),
            "observed_delta": str(y),
            "coincident_observations": n,
            "sample_level_members": json.dumps([
                {
                    "sample": r["sample"],
                    "level_percent": r["level_percent"]
                }
                for r in group
            ], sort_keys=True)
        })

    ax.set_xscale("log")
    ax.set_yscale("symlog", linthresh=10)
    ax.margins(x=0.16, y=0.18)
    ax.set_xlabel("Target record occurrences")
    ax.set_ylabel("Observed change from baseline")

    ax.set_title(
        "BCDEF"[i] + "  " + family + " · " + label,
        loc="left", fontsize=10
    )

    ax.grid(
        axis="y", which="major",
        color="#DDE3E6", linewidth=0.6
    )

    ax.text(
        0.03, 0.95,
        "12 conditions",
        transform=ax.transAxes,
        va="top", fontsize=8, color=GREY
    )

require(
    sum(r["coincident_observations"] for r in coincidence_rows)
    == 60,
    "COINCIDENT_OBSERVATION_PRESERVATION"
)

fig.suptitle(
    "Quantitative agreement and selected endpoint responses",
    fontsize=15, color=NAVY, fontweight="bold"
)

fig.legend(
    handles=[
        Line2D(
            [0], [0], marker="o",
            markerfacecolor="white",
            markeredgecolor=TEAL,
            linestyle="none",
            label="Observed response"
        ),
        Line2D(
            [0], [0], color=GREY, linestyle="--",
            label="Expected response at evaluated targets"
        )
    ],
    loc="lower center", ncol=2, frameon=False,
    bbox_to_anchor=(0.5, 0.025)
)

fig.text(
    0.5, 0.012,
    "×n denotes coincident observations. "
    "Endpoint-specific scales; no cross-endpoint ranking.",
    ha="center", fontsize=9, color=GREY
)

fig.tight_layout(rect=(0, 0.10, 1, 0.94), pad=2.0)

write("Figure_03_selected_dose_response_data.tsv", dose_rows)
write("Figure_03_coincident_observations.tsv", coincidence_rows)

save(fig, "Figure_03_quantitative_agreement")

# --------------------------------------------------
# FIGURE 4
# Absolute and target-normalised P07 responses.
# --------------------------------------------------

fig = plt.figure(figsize=(12, 8.4))

gs = GridSpec(
    2, 3, figure=fig,
    height_ratios=[1.3, 1.0],
    hspace=0.55, wspace=0.18
)

samples = sorted({r["sample"] for r in redistribution})
require(len(samples) == 3, "P07_SAMPLE_COUNT")

normalised_rows = []
absolute_axes = []

for i, sample in enumerate(samples):
    ax = fig.add_subplot(
        gs[0, i],
        sharey=absolute_axes[0] if absolute_axes else None
    )

    absolute_axes.append(ax)

    rows = sorted(
        [r for r in redistribution if r["sample"] == sample],
        key=lambda r: number(r["level_percent"])
    )

    require(len(rows) == 4, "P07_LEVEL_COUNT")

    for r in rows:
        target = number(r["target_count"])
        up = number(r["unplaced_delta"])
        down = number(r["reference_associated_delta"])

        require(target > 0, "P07_ZERO_TARGET")
        require(up == target, "P07_UNPLACED_RESPONSE")
        require(down == -target, "P07_ASSOCIATED_RESPONSE")

        normalised_rows.append({
            "sample": sample,
            "level_percent": str(number(r["level_percent"])),
            "target_count": str(target),
            "unplaced_delta": str(up),
            "reference_associated_delta": str(down),
            "unplaced_delta_per_target": str(up/target),
            "reference_associated_delta_per_target": str(down/target),
            "net_unmapped_delta_per_target": str((up+down)/target),
        })

    x = np.arange(4)

    ax.bar(
        x,
        [float(number(r["unplaced_delta"])) for r in rows],
        color=GOLD, width=0.63
    )

    ax.bar(
        x,
        [
            float(number(r["reference_associated_delta"]))
            for r in rows
        ],
        color=BLUE, width=0.63
    )

    ax.axhline(0, color=NAVY, lw=0.9)
    ax.set_xticks(x, ["0.01", "0.1", "1", "5"])
    ax.set_xlabel("Perturbation level (%)")
    ax.set_title("ABC"[i] + "  " + sample, loc="left")

    ax.ticklabel_format(
        axis="y", style="plain", useOffset=False
    )

    if i:
        ax.tick_params(labelleft=False)
    else:
        ax.set_ylabel("Change in unmapped records")

ax = fig.add_subplot(gs[1, :])

levels = ["0.01", "0.1", "1", "5"]

normalised_series = [
    ("unplaced_delta_per_target", GOLD, "o"),
    ("reference_associated_delta_per_target", BLUE, "s"),
    ("net_unmapped_delta_per_target", GREY, "D"),
]

for field, colour, marker in normalised_series:
    values = []

    for level in levels:
        group = [
            r for r in normalised_rows
            if number(r["level_percent"]) == number(level)
        ]

        require(len(group) == 3, "NORMALISED_LEVEL_COUNT")

        unique = {number(r[field]) for r in group}

        require(
            len(unique) == 1,
            "NORMALISED_SAMPLE_DISAGREEMENT"
        )

        values.append(float(next(iter(unique))))

    ax.plot(
        range(4), values,
        marker=marker, color=colour,
        lw=1.8, markersize=6
    )

    for x, y in enumerate(values):
        ax.annotate(
            "×3", (x, y),
            xytext=(6, 5),
            textcoords="offset points",
            fontsize=8, color=colour
        )

ax.set_xticks(range(4), levels)
ax.set_xlabel("Perturbation level (%)")
ax.set_ylabel("Change per target occurrence")
ax.set_yticks([-1, 0, 1])
ax.set_ylim(-1.35, 1.35)
ax.set_xlim(-0.2, 3.3)

ax.grid(
    axis="y", color="#DDE3E6",
    linestyle="--", linewidth=0.8
)

ax.set_title(
    "D  Target-normalised redistribution",
    loc="left"
)

fig.suptitle(
    "P07: reference redistribution with conserved global counts",
    fontsize=15, color=NAVY, fontweight="bold"
)

fig.legend(
    handles=[
        Patch(color=GOLD, label="Unplaced unmapped"),
        Patch(color=BLUE, label="Reference-associated unmapped"),
        Line2D(
            [0], [0], color=GREY, marker="D",
            label="Net unmapped change"
        ),
    ],
    loc="lower center",
    bbox_to_anchor=(0.5, 0.035),
    ncol=3, frameon=False
)

fig.text(
    0.5, 0.015,
    "×3 denotes coincident responses from three samples. "
    "Nested target occurrences are not distinct reads.",
    ha="center", fontsize=9, color=GREY
)

fig.subplots_adjust(
    left=0.10, right=0.97,
    top=0.89, bottom=0.15
)

write(
    "Figure_04_P07_target_normalised_data.tsv",
    normalised_rows
)

save(fig, "Figure_04_P07_reference_redistribution")

# --------------------------------------------------
# FIGURE 5
# Mechanistic calibration schematic and contract values.
# No mixed-unit numerical axis.
# --------------------------------------------------

focus = {
    "A": "Soft clipping",
    "B": "Reference placement",
    "C": "SA annotation",
    "D": "Combined supplementary alignment"
}

fig, axes = plt.subplots(2, 2, figsize=(13, 9))

p06_display_rows = []

def metric_description(metric):
    return metric.replace("_", " ")

def alignment_bar(ax, x, y, width, colour, label):
    ax.add_patch(Rectangle(
        (x, y), width, 0.34,
        facecolor=colour,
        edgecolor=NAVY,
        linewidth=0.7
    ))

    ax.text(
        x+width/2, y+0.17,
        label, ha="center", va="center",
        fontsize=8,
        color="white" if colour == TEAL else NAVY
    )

for ax, comparison in zip(axes.flat, "ABCD"):
    rows = [
        r for r in p06 if r["comparison"] == comparison
    ]

    require(len(rows) == 12, "P06_PANEL_COUNT")

    changed = []

    for r in rows:
        contract = json.loads(r["contract_fields_json"])
        control = contract["control"]
        treatment = contract["treatment"]

        is_changed = number(control) != number(treatment)

        p06_display_rows.append({
            "comparison": comparison,
            "metric": r["metric"],
            "contract_control": control,
            "contract_treatment": treatment,
            "contract_change": "YES" if is_changed else "NO",
            "observed_values_independently_recovered": "NO",
            "evidence_scope": "SYNTHETIC_CALIBRATION",
        })

        if is_changed:
            changed.append((
                r["metric"], control, treatment
            ))

    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7)
    ax.axis("off")

    ax.add_patch(FancyBboxPatch(
        (0.05, 0.08), 9.9, 6.78,
        boxstyle="round,pad=0.02,rounding_size=0.15",
        facecolor="#F9FBFC",
        edgecolor="#C6D3DB",
        linewidth=0.9
    ))

    ax.text(
        0.35, 6.48,
        comparison + "  " + focus[comparison],
        fontsize=11, fontweight="bold", color=NAVY
    )

    ax.text(
        0.35, 5.96,
        f"{len(changed)}/12 contract endpoints specified to change",
        fontsize=9, color=GREY
    )

    ax.text(0.35, 5.05, "Control", fontsize=9, color=NAVY)
    ax.text(0.35, 4.18, "Treatment", fontsize=9, color=NAVY)

    if comparison == "A":
        alignment_bar(ax, 2.7, 4.91, 5.8, TEAL, "20M")
        alignment_bar(ax, 2.7, 4.04, 2.9, TEAL, "10M")
        alignment_bar(ax, 5.6, 4.04, 2.9, PALE_GOLD, "10S")

    elif comparison == "B":
        alignment_bar(ax, 2.7, 4.91, 5.8, TEAL, "chrSynA")
        alignment_bar(ax, 2.7, 4.04, 5.8, BLUE, "chrSynB")

    elif comparison == "C":
        alignment_bar(ax, 2.7, 4.91, 5.8, TEAL, "Alignment")
        alignment_bar(ax, 2.7, 4.04, 5.8, TEAL, "Alignment + SA")

    else:
        alignment_bar(ax, 2.7, 4.91, 2.8, TEAL, "20M")
        alignment_bar(ax, 5.7, 4.91, 2.8, TEAL, "20M")

        alignment_bar(
            ax, 2.7, 4.04, 2.8, TEAL, "10M10S"
        )

        alignment_bar(
            ax, 5.7, 4.04, 2.8, BLUE, "10S10M"
        )

    ax.text(
        0.35, 3.25,
        "Contract-defined responses",
        fontsize=9, fontweight="bold", color=NAVY
    )

    if not changed:
        ax.text(
            0.35, 2.45,
            "All 12 endpoints specified as unchanged.",
            fontsize=10, color=TEAL
        )
    else:
        for j, (metric, control, treatment) in enumerate(changed):
            y = 2.7-j*0.58

            ax.text(
                0.35, y,
                metric_description(metric),
                fontsize=8.5, color=NAVY
            )

            ax.text(
                9.5, y,
                f"{control} → {treatment}",
                fontsize=10, fontweight="bold",
                ha="right", color=TEAL
            )

    if comparison == "D":
        ax.text(
            0.35, 0.45,
            "Combined, non-factorial calibration",
            fontsize=8, color=GREY
        )

fig.suptitle(
    "P06: contract-defined synthetic calibration",
    fontsize=15, color=NAVY, fontweight="bold"
)

fig.text(
    0.5, 0.045,
    "Schematic alignment representations; not to scale.\n"
    "Historical qualified acceptance: 96 checks. "
    "Observed values not independently recovered here.\n"
    "Full-scale production deferred.",
    ha="center", fontsize=9, color=GREY,
    linespacing=1.4
)

fig.tight_layout(rect=(0, 0.13, 1, 0.94), pad=1.5)

write("Figure_05_P06_contract_data.tsv", p06_display_rows)

save(fig, "Figure_05_P06_synthetic_calibration")


# TABLE 1: denominators.

table1 = []

for f, n in zip(families, counts):
    reference = 1128 if f == "P07" else 0
    table1.append({
        "family": f,
        "production_conditions": 12,
        "prespecified_summary_matches": n,
        "reference_tuple_matches": reference,
        "production_comparison_units": n + reference,
        "separate_observational_endpoints": 12 if f == "P01" else 0,
        "separate_synthetic_historical_checks": 0,
    })

table1.append({
    "family": "P06",
    "production_conditions": 0,
    "prespecified_summary_matches": 0,
    "reference_tuple_matches": 0,
    "production_comparison_units": 0,
    "separate_observational_endpoints": 0,
    "separate_synthetic_historical_checks": 96,
})

require(
    sum(r["production_comparison_units"] for r in table1)
    == 2532,
    "TABLE_1_DENOMINATOR"
)

write("Table_01_experimental_evidence.tsv", table1)

# TABLE 2: response profiles.

table2 = []

for f in families:
    c = Counter(r[f] for r in atlas)
    table2.append({
        "family": f,
        "evaluated_metric_groups": 35-c["NOT_EVALUATED"],
        **{k.lower(): c[k] for k in order}
    })

require(
    sum(r["evaluated_metric_groups"] for r in table2) == 118,
    "TABLE_2_EVALUATED_GROUPS"
)

write("Table_02_family_response_profiles.tsv", table2)

# TABLE 3: semantic decisions and qualifications.

table3 = [{
    "canonical_metric": r["canonical_metric"],
    "historical_native_metric": r["p01_p05_native_metric"],
    "p07_native_metric": r["p07_native_metric"],
    "decision": r["decision"],
    "scope": r["scope"],
    "scientific_basis": r["scientific_basis"],
    "qualification": r["qualification"],
} for r in crosswalk]

write("Table_03_semantic_correspondences.tsv", table3)

# Complete atlas as a supplementary table.

write("Supplementary_harmonised_response_atlas.tsv", atlas)

print("FIGURE_FILES_VERIFIED=" + str(len(figure_inventory)))
print("FIGURE_CANDIDATES=5")
print("PRINCIPAL_TABLE_CANDIDATES=3")
print("SCIENTIFIC_PRESENTATION_CONSTRUCTION=PASS")
