#!/usr/bin/env bash

#SBATCH --job-name=p02_metrics
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=12:00:00
#SBATCH --output=/REPLACE_WITH_DATA_ROOT/logs/slurm/%x.%j.out
#SBATCH --error=/REPLACE_WITH_DATA_ROOT/logs/slurm/%x.%j.err

# Redacted historical reference; not qualified for execution.
printf "%s\n" "REFERENCE_ONLY: configure and independently qualify before execution" >&2
exit 78

set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "Usage: sbatch $0 SAMPLE CONDITION" >&2
    echo "Example: sbatch $0 SRR10353673 P02_L001" >&2
    exit 2
fi

SAMPLE="$1"
CONDITION="$2"

REPO_ROOT="${HOME}/synthetic-bam-benchmark-framework"
DATA_ROOT="/REPLACE_WITH_DATA_ROOT"

BAM="${DATA_ROOT}/perturbed/${SAMPLE}/${SAMPLE}.${CONDITION}.bam"
METRICS_ROOT="${DATA_ROOT}/metrics/P02"
OBSERVED="${METRICS_ROOT}/observed/${SAMPLE}.${CONDITION}.observed.tsv"
COMPARISON="${METRICS_ROOT}/comparison/${SAMPLE}.${CONDITION}.comparison.tsv"

echo "P02 METRIC VALIDATION SLURM JOB"
echo "job_id=${SLURM_JOB_ID:-NA}"
echo "job_name=${SLURM_JOB_NAME:-NA}"
echo "hostname=$(hostname)"
echo "sample=${SAMPLE}"
echo "condition=${CONDITION}"
echo "repo_root=${REPO_ROOT}"
echo "data_root=${DATA_ROOT}"
echo "bam=${BAM}"
echo "metrics_root=${METRICS_ROOT}"
echo "start_time=$(date --iso-8601=seconds)"

source /REPLACE_WITH_CONDA_ROOT/etc/profile.d/mamba.sh
mamba activate synthetic-bam

cd "${REPO_ROOT}"

echo "git_commit=$(git rev-parse HEAD)"
echo "python=$(python --version 2>&1)"
echo "samtools=$(samtools --version | head -n 1)"

export THREADS="${SLURM_CPUS_PER_TASK:-4}"
export P02_METRICS_OUTPUT_ROOT="${METRICS_ROOT}"

bash scripts/extract_p02_metrics.sh \
    "${SAMPLE}" \
    "${CONDITION}" \
    "${BAM}"

python scripts/compare_p02_metrics.py \
    --sample "${SAMPLE}" \
    --condition "${CONDITION}" \
    --observed "${OBSERVED}" \
    --output "${COMPARISON}"

echo "end_time=$(date --iso-8601=seconds)"
echo "P02_METRIC_VALIDATION_STATUS=PASS"
