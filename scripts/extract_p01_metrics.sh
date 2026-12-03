#!/usr/bin/env bash

set -euo pipefail

# ============================================================
# Synthetic BAM Benchmark Framework
# P01 metric extraction
#
# Purpose:
#   Extract observed SAMtools metrics from one structurally
#   validated canonical P01 BAM.
#
# Scientific boundary:
#   This script measures observed values only. It does not
#   calculate expected values or classify agreement with the
#   prespecified P01 metric expectations.
# ============================================================

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

THREADS="${THREADS:-4}"

if [[ "$#" -ne 3 ]]; then
    echo "Usage: $0 SAMPLE CONDITION BAM" >&2
    exit 2
fi

SAMPLE="$1"
CONDITION="$2"
BAM="$3"
BAI="${BAM}.bai"

OUTPUT_ROOT="${P01_METRICS_OUTPUT_ROOT:-${PROJECT_DIR}/results/metrics/P01}"
RAW_DIR="${OUTPUT_ROOT}/raw"
OBSERVED_DIR="${OUTPUT_ROOT}/observed"

PREFIX="${SAMPLE}.${CONDITION}"

FLAGSTAT_OUT="${RAW_DIR}/${PREFIX}.flagstat.txt"
IDXSTATS_OUT="${RAW_DIR}/${PREFIX}.idxstats.tsv"
STATS_OUT="${RAW_DIR}/${PREFIX}.stats.txt"
OBSERVED_OUT="${OBSERVED_DIR}/${PREFIX}.observed.tsv"

if ! command -v samtools >/dev/null 2>&1; then
    echo "ERROR: samtools is not available in PATH." >&2
    exit 1
fi

if ! command -v awk >/dev/null 2>&1; then
    echo "ERROR: awk is not available in PATH." >&2
    exit 1
fi

if [[ ! -f "${BAM}" ]]; then
    echo "ERROR: BAM not found: ${BAM}" >&2
    exit 1
fi

if [[ ! -f "${BAI}" ]]; then
    echo "ERROR: BAM index not found: ${BAI}" >&2
    exit 1
fi

for path in \
    "${FLAGSTAT_OUT}" \
    "${IDXSTATS_OUT}" \
    "${STATS_OUT}" \
    "${OBSERVED_OUT}"
do
    if [[ -e "${path}" ]]; then
        echo "ERROR: refusing to overwrite existing output: ${path}" >&2
        exit 1
    fi
done

mkdir -p "${RAW_DIR}" "${OBSERVED_DIR}"

if ! samtools quickcheck -v "${BAM}"; then
    echo "ERROR: samtools quickcheck failed: ${BAM}" >&2
    exit 1
fi

stats_sn_value() {
    local file="$1"
    local label="$2"

    awk -F'\t' -v label="$label" '
        $1 == "SN" && $2 == label {
            print $3
            exit
        }
    ' "${file}"
}

require_value() {
    local name="$1"
    local value="$2"

    if [[ -z "${value}" ]]; then
        echo "ERROR: failed to parse metric: ${name}" >&2
        exit 1
    fi

    if [[ ! "${value}" =~ ^[0-9]+$ ]]; then
        echo "ERROR: non-integer metric ${name}: ${value}" >&2
        exit 1
    fi
}

# ------------------------------------------------------------
# Generate raw SAMtools evidence.
#
# Temporary files are used so failed commands do not publish
# incomplete raw outputs under canonical names.
# ------------------------------------------------------------

TMP_FLAGSTAT="${FLAGSTAT_OUT}.tmp.$$"
TMP_IDXSTATS="${IDXSTATS_OUT}.tmp.$$"
TMP_STATS="${STATS_OUT}.tmp.$$"

cleanup() {
    rm -f \
        "${TMP_FLAGSTAT}" \
        "${TMP_IDXSTATS}" \
        "${TMP_STATS}"
}

trap cleanup EXIT

samtools flagstat \
    -@ "${THREADS}" \
    "${BAM}" \
    > "${TMP_FLAGSTAT}"

samtools idxstats \
    "${BAM}" \
    > "${TMP_IDXSTATS}"

samtools stats \
    -@ "${THREADS}" \
    "${BAM}" \
    > "${TMP_STATS}"

# ------------------------------------------------------------
# Parse flagstat using the same field semantics as the
# completed baseline-characterization workflow.
# ------------------------------------------------------------

FLAGSTAT_TOTAL="$(
    awk '
        $4 == "in" && $5 == "total" {
            print $1 + $3
            exit
        }
    ' "${TMP_FLAGSTAT}"
)"

FLAGSTAT_PRIMARY="$(
    awk '
        NF == 4 && $4 == "primary" {
            print $1 + $3
            exit
        }
    ' "${TMP_FLAGSTAT}"
)"

FLAGSTAT_SECONDARY="$(
    awk '
        NF == 4 && $4 == "secondary" {
            print $1 + $3
            exit
        }
    ' "${TMP_FLAGSTAT}"
)"

FLAGSTAT_SUPPLEMENTARY="$(
    awk '
        NF == 4 && $4 == "supplementary" {
            print $1 + $3
            exit
        }
    ' "${TMP_FLAGSTAT}"
)"

FLAGSTAT_DUPLICATES="$(
    awk '
        NF == 4 && $4 == "duplicates" {
            print $1 + $3
            exit
        }
    ' "${TMP_FLAGSTAT}"
)"

FLAGSTAT_MAPPED="$(
    awk '
        $4 == "mapped" {
            print $1 + $3
            exit
        }
    ' "${TMP_FLAGSTAT}"
)"

FLAGSTAT_PRIMARY_MAPPED="$(
    awk '
        $4 == "primary" && $5 == "mapped" {
            print $1 + $3
            exit
        }
    ' "${TMP_FLAGSTAT}"
)"

# ------------------------------------------------------------
# Parse idxstats.
# ------------------------------------------------------------

IDXSTATS_MAPPED="$(
    awk -F'\t' '
        { total += $3 }
        END { printf "%.0f\n", total }
    ' "${TMP_IDXSTATS}"
)"

IDXSTATS_UNMAPPED="$(
    awk -F'\t' '
        { total += $4 }
        END { printf "%.0f\n", total }
    ' "${TMP_IDXSTATS}"
)"

# ------------------------------------------------------------
# Parse stats SN fields.
# ------------------------------------------------------------

STATS_RAW_TOTAL="$(
    stats_sn_value \
        "${TMP_STATS}" \
        "raw total sequences:"
)"

STATS_MAPPED="$(
    stats_sn_value \
        "${TMP_STATS}" \
        "reads mapped:"
)"

STATS_DUPLICATED="$(
    stats_sn_value \
        "${TMP_STATS}" \
        "reads duplicated:"
)"

STATS_MQ0="$(
    stats_sn_value \
        "${TMP_STATS}" \
        "reads MQ0:"
)"

STATS_NON_PRIMARY="$(
    stats_sn_value \
        "${TMP_STATS}" \
        "non-primary alignments:"
)"

STATS_SUPPLEMENTARY="$(
    stats_sn_value \
        "${TMP_STATS}" \
        "supplementary alignments:"
)"

# ------------------------------------------------------------
# Require complete integer observations.
# ------------------------------------------------------------

require_value "flagstat_total" "${FLAGSTAT_TOTAL}"
require_value "flagstat_primary" "${FLAGSTAT_PRIMARY}"
require_value "flagstat_secondary" "${FLAGSTAT_SECONDARY}"
require_value "flagstat_supplementary" "${FLAGSTAT_SUPPLEMENTARY}"
require_value "flagstat_duplicates" "${FLAGSTAT_DUPLICATES}"
require_value "flagstat_mapped" "${FLAGSTAT_MAPPED}"
require_value "flagstat_primary_mapped" "${FLAGSTAT_PRIMARY_MAPPED}"
require_value "idxstats_mapped" "${IDXSTATS_MAPPED}"
require_value "idxstats_unmapped" "${IDXSTATS_UNMAPPED}"
require_value "stats_raw_total_sequences" "${STATS_RAW_TOTAL}"
require_value "stats_reads_mapped" "${STATS_MAPPED}"
require_value "stats_reads_duplicated" "${STATS_DUPLICATED}"
require_value "stats_reads_MQ0" "${STATS_MQ0}"
require_value "stats_non_primary_alignments" "${STATS_NON_PRIMARY}"
require_value "stats_supplementary_alignments" "${STATS_SUPPLEMENTARY}"

# ------------------------------------------------------------
# Publish raw evidence only after successful extraction/parsing.
# ------------------------------------------------------------

mv "${TMP_FLAGSTAT}" "${FLAGSTAT_OUT}"
mv "${TMP_IDXSTATS}" "${IDXSTATS_OUT}"
mv "${TMP_STATS}" "${STATS_OUT}"

trap - EXIT

# ------------------------------------------------------------
# Write compact observed-metric table.
# ------------------------------------------------------------

printf '%s\t%s\t%s\t%s\n' \
    "sample" \
    "condition_id" \
    "metric" \
    "observed_value" \
    > "${OBSERVED_OUT}"

printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "flagstat_total" "${FLAGSTAT_TOTAL}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "flagstat_primary" "${FLAGSTAT_PRIMARY}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "flagstat_secondary" "${FLAGSTAT_SECONDARY}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "flagstat_supplementary" "${FLAGSTAT_SUPPLEMENTARY}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "flagstat_duplicates" "${FLAGSTAT_DUPLICATES}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "flagstat_mapped" "${FLAGSTAT_MAPPED}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "flagstat_primary_mapped" "${FLAGSTAT_PRIMARY_MAPPED}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "idxstats_mapped" "${IDXSTATS_MAPPED}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "idxstats_unmapped" "${IDXSTATS_UNMAPPED}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "stats_raw_total_sequences" "${STATS_RAW_TOTAL}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "stats_reads_mapped" "${STATS_MAPPED}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "stats_reads_duplicated" "${STATS_DUPLICATED}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "stats_reads_MQ0" "${STATS_MQ0}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "stats_non_primary_alignments" "${STATS_NON_PRIMARY}" >> "${OBSERVED_OUT}"
printf '%s\t%s\t%s\t%s\n' "${SAMPLE}" "${CONDITION}" "stats_supplementary_alignments" "${STATS_SUPPLEMENTARY}" >> "${OBSERVED_OUT}"

echo "P01 metric extraction complete"
echo "sample=${SAMPLE}"
echo "condition_id=${CONDITION}"
echo "bam=${BAM}"
echo "observed_metrics=15"
echo "raw_flagstat=${FLAGSTAT_OUT}"
echo "raw_idxstats=${IDXSTATS_OUT}"
echo "raw_stats=${STATS_OUT}"
echo "observed_table=${OBSERVED_OUT}"
