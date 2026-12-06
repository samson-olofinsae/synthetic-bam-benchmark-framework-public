#!/usr/bin/env bash

#SBATCH --job-name=p01_metrics_array
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=12:00:00
#SBATCH --array=0-10%3
#SBATCH --output=/REPLACE_WITH_DATA_ROOT/logs/slurm/%x.%A_%a.out
#SBATCH --error=/REPLACE_WITH_DATA_ROOT/logs/slurm/%x.%A_%a.err

# Redacted historical reference; not qualified for execution.
printf "%s\n" "REFERENCE_ONLY: configure and independently qualify before execution" >&2
exit 78

set -euo pipefail

REPO_ROOT="${HOME}/synthetic-bam-benchmark-framework"
DATA_ROOT="/REPLACE_WITH_DATA_ROOT"
MANIFEST="${REPO_ROOT}/data/truth/p01_ground_truth.tsv"

PILOT_SAMPLE="SRR10353673"
PILOT_CONDITION="P01_L001"

if [[ -z "${SLURM_ARRAY_TASK_ID:-}" ]]; then
    echo "ERROR: SLURM_ARRAY_TASK_ID is not set." >&2
    exit 2
fi

mapfile -t CONDITIONS < <(
    awk -F $'\t' \
        -v pilot_sample="${PILOT_SAMPLE}" \
        -v pilot_condition="${PILOT_CONDITION}" '
        NR > 1 &&
        $1 == "P01" &&
        !($3 == pilot_sample && $2 == pilot_condition) {
            print $3 "\t" $2
        }
    ' "${MANIFEST}"
)

if [[ "${#CONDITIONS[@]}" -ne 11 ]]; then
    echo "ERROR: expected 11 conditions; found ${#CONDITIONS[@]}" >&2
    exit 2
fi

if (( SLURM_ARRAY_TASK_ID < 0 ||
      SLURM_ARRAY_TASK_ID >= ${#CONDITIONS[@]} )); then
    echo "ERROR: invalid array task ID." >&2
    exit 2
fi

IFS=$'\t' read -r SAMPLE CONDITION \
    <<< "${CONDITIONS[$SLURM_ARRAY_TASK_ID]}"

if [[ -z "${SAMPLE}" || -z "${CONDITION}" ]]; then
    echo "ERROR: empty sample or condition." >&2
    exit 2
fi

BAM="${DATA_ROOT}/perturbed/${SAMPLE}/${SAMPLE}.${CONDITION}.bam"
METRICS_ROOT="${DATA_ROOT}/metrics/P01"
OBSERVED="${METRICS_ROOT}/observed/${SAMPLE}.${CONDITION}.observed.tsv"
COMPARISON="${METRICS_ROOT}/comparison/${SAMPLE}.${CONDITION}.comparison.tsv"

echo "P01 METRIC ARRAY SLURM JOB"
echo "array_job_id=${SLURM_ARRAY_JOB_ID:-NA}"
echo "array_task_id=${SLURM_ARRAY_TASK_ID}"
echo "sample=${SAMPLE}"
echo "condition=${CONDITION}"
echo "bam=${BAM}"
echo "start_time=$(date --iso-8601=seconds)"

cd "${REPO_ROOT}"

echo "git_commit=$(git rev-parse HEAD)"

if [[ ! -s "${BAM}" ]]; then
    echo "ERROR: BAM missing or empty: ${BAM}" >&2
    exit 1
fi

if [[ "${P01_METRICS_DRY_RUN:-0}" == "1" ]]; then
    echo "array_dry_run=yes"
    echo "observed=${OBSERVED}"
    echo "comparison=${COMPARISON}"
    echo "P01_METRIC_ARRAY_TASK_STATUS=DRY_RUN_PASS"
    exit 0
fi

echo "array_dry_run=no"

source /REPLACE_WITH_CONDA_ROOT/etc/profile.d/mamba.sh
mamba activate synthetic-bam

echo "python=$(python --version 2>&1)"
echo "samtools=$(samtools --version | head -n 1)"

export THREADS="${SLURM_CPUS_PER_TASK:-4}"
export P01_METRICS_OUTPUT_ROOT="${METRICS_ROOT}"

bash scripts/extract_p01_metrics.sh \
    "${SAMPLE}" \
    "${CONDITION}" \
    "${BAM}"

python scripts/compare_p01_metrics.py \
    --sample "${SAMPLE}" \
    --condition "${CONDITION}" \
    --observed "${OBSERVED}" \
    --output "${COMPARISON}"

echo "end_time=$(date --iso-8601=seconds)"
echo "P01_METRIC_ARRAY_TASK_STATUS=PASS"
