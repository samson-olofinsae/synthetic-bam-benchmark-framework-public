from pathlib import Path
from collections import Counter
from decimal import Decimal
import csv
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch
from PIL import Image
import xml.etree.ElementTree as ET

source = Path(sys.argv[1])
out = Path(sys.argv[2])

with source.open(newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f, delimiter="\t"))

assert len(rows) == 48

NAVY = "#29465B"
TEAL = "#237E75"
BLUE = "#356F9F"
GOLD = "#F5E8CF"
GREY = "#62717D"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
    "savefig.facecolor": "white",
    "figure.facecolor": "white"
})

fig, axes = plt.subplots(
    2, 2, figsize=(13, 9.4)
)

focus = {
    "A": "Soft clipping",
    "B": "Reference placement",
    "C": "SA annotation",
    "D": "Combined supplementary alignment"
}

expected_changes = {
    "A": 1, "B": 2, "C": 0, "D": 3
}

def bar(ax, x, y, width, colour, label):
    ax.add_patch(Rectangle(
        (x, y), width, 0.38,
        facecolor=colour,
        edgecolor=NAVY,
        linewidth=0.6
    ))
    ax.text(
        x + width/2, y + 0.19,
        label, ha="center", va="center",
        fontsize=8.2,
        color=NAVY if colour == GOLD else "white"
    )

def note(ax, y, value):
    ax.text(
        0.35, y, value,
        fontsize=8, color=GREY
    )

for ax, comparison in zip(
    axes.flat, ("A", "B", "C", "D")
):
    panel = [
        r for r in rows
        if r["comparison"] == comparison
    ]
    assert len(panel) == 12

    changed = [
        r for r in panel
        if Decimal(r["contract_control"]) !=
           Decimal(r["contract_treatment"])
    ]

    assert len(changed) == expected_changes[comparison]

    for r in panel:
        assert r[
            "observed_values_independently_recovered"
        ] == "NO"
        assert r["evidence_scope"] == (
            "SYNTHETIC_CALIBRATION"
        )

    ax.set_xlim(0, 10)
    ax.set_ylim(0, 8)
    ax.axis("off")

    ax.add_patch(FancyBboxPatch(
        (0.05, 0.08), 9.9, 7.75,
        boxstyle="round,pad=0.02,rounding_size=0.15",
        facecolor="#F9FBFC",
        edgecolor="#C6D3DB",
        linewidth=0.9
    ))

    ax.text(
        0.35, 7.42,
        comparison + "  " + focus[comparison],
        fontsize=11, fontweight="bold", color=NAVY
    )

    note(
        ax, 6.85,
        f"{len(changed)}/12 contract endpoints "
        "specified to change"
    )

    ax.text(
        0.35, 5.76, "Control",
        fontsize=9, color=NAVY
    )
    ax.text(
        0.35, 4.76, "Treatment",
        fontsize=9, color=NAVY
    )

    if comparison == "A":
        bar(ax, 2.7, 5.6, 6.4, TEAL, "20M")
        bar(ax, 2.7, 4.6, 3.2, TEAL, "10M")
        bar(ax, 5.9, 4.6, 3.2, GOLD, "10S")
        note(ax, 4.05, "CIGAR-only change")

    elif comparison == "B":
        bar(
            ax, 2.7, 5.6, 6.4, TEAL,
            "chrSynA : 31"
        )
        bar(
            ax, 2.7, 4.6, 6.4, BLUE,
            "chrSynB : 51"
        )
        note(
            ax, 4.05,
            "RNAME and POS changed; 10S10M retained"
        )

    elif comparison == "C":
        bar(
            ax, 2.7, 5.6, 6.4, TEAL,
            "Primary alignment"
        )
        bar(
            ax, 2.7, 4.6, 6.4, TEAL,
            "Primary alignment + SA"
        )
        note(
            ax, 4.05,
            "No supplementary record added"
        )

    else:
        ax.text(
            4.2, 6.25, "Primary",
            ha="center", fontsize=8, color=NAVY
        )
        ax.text(
            7.5, 6.25, "Supplementary",
            ha="center", fontsize=8, color=NAVY
        )

        bar(
            ax, 2.7, 5.6, 3.0, TEAL,
            "20M | A:21"
        )
        bar(
            ax, 6.0, 5.6, 3.0, TEAL,
            "20M | A:21"
        )
        bar(
            ax, 2.7, 4.6, 3.0, TEAL,
            "10M10S | A:21"
        )
        bar(
            ax, 6.0, 4.6, 3.0, BLUE,
            "10S10M | B:51"
        )

        note(
            ax, 4.05,
            "Reciprocal SA tags in treatment"
        )

    ax.text(
        0.35, 3.35,
        "Contract-defined responses",
        fontsize=9, fontweight="bold", color=NAVY
    )

    if not changed:
        ax.text(
            0.35, 2.55,
            "All 12 endpoints specified as unchanged.",
            fontsize=9.5, color=TEAL
        )

    for j, r in enumerate(changed):
        y = 2.7 - j * 0.65

        metric = r["metric"].replace("_", " ")

        ax.text(
            0.35, y, metric,
            fontsize=8.3, color=NAVY
        )
        ax.text(
            9.55, y,
            r["contract_control"] + " → " +
            r["contract_treatment"],
            fontsize=10,
            fontweight="bold",
            ha="right", color=TEAL
        )

    if comparison == "D":
        note(
            ax, 0.45,
            "Combined, non-factorial calibration"
        )

fig.suptitle(
    "P06: contract-defined synthetic calibration",
    fontsize=15, fontweight="bold", color=NAVY
)

fig.text(
    0.5, 0.105,
    "Panels B and D: teal = chrSynA; blue = chrSynB. "
    "Panel A: pale segment = soft clipping.",
    ha="center", fontsize=8.5, color=NAVY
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

fig.tight_layout(
    rect=(0, 0.145, 1, 0.94), pad=1.5
)

for ext in ("pdf", "svg", "png"):
    path = out / (
        "Figure_05_P06_synthetic_calibration." + ext
    )
    fig.savefig(
        path, dpi=350,
        bbox_inches="tight", pad_inches=0.15
    )
    assert path.stat().st_size > 1000

plt.close(fig)

with Image.open(
    out / "Figure_05_P06_synthetic_calibration.png"
) as image:
    image.verify()

ET.parse(
    out / "Figure_05_P06_synthetic_calibration.svg"
)

assert (
    out / "Figure_05_P06_synthetic_calibration.pdf"
).read_bytes().startswith(b"%PDF-")

print("P06_CONTRACT_ENDPOINTS=48")
print("P06_CHANGING_ENDPOINTS=1_2_0_3")
print("P06_PDF_SVG_PNG=PASS")
