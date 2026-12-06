#!/usr/bin/env bash

#SBATCH --job-name=p01_condition
#SBATCH --cpus-per-task=2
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
    echo "Example: sbatch $0 SRR10353673 P01_L001" >&2
    exit 2
fi

SAMPLE=$1
CONDITION=$2

REPO_ROOT="${HOME}/synthetic-bam-benchmark-framework"
DATA_ROOT="/REPLACE_WITH_DATA_ROOT"

SOURCE_DIR="${DATA_ROOT}/source_bams"
OUTPUT_ROOT="${DATA_ROOT}/perturbed"
LOG_ROOT="${DATA_ROOT}/logs"

echo "P01 SLURM JOB"
echo "job_id=${SLURM_JOB_ID:-NA}"
echo "job_name=${SLURM_JOB_NAME:-NA}"
echo "hostname=$(hostname)"
echo "sample=${SAMPLE}"
echo "condition=${CONDITION}"
echo "repo_root=${REPO_ROOT}"
echo "data_root=${DATA_ROOT}"
echo "start_time=$(date --iso-8601=seconds)"

source /REPLACE_WITH_CONDA_ROOT/etc/profile.d/mamba.sh
mamba activate synthetic-bam

cd "${REPO_ROOT}"

echo "git_commit=$(git rev-parse HEAD)"
echo "python=$(python --version 2>&1)"
echo "samtools=$(samtools --version | head -n 1)"

python scripts/run_p01_condition.py \
    --sample "${SAMPLE}" \
    --condition "${CONDITION}" \
    --source-dir "${SOURCE_DIR}" \
    --output-root "${OUTPUT_ROOT}" \
    --log-root "${LOG_ROOT}"

echo "end_time=$(date --iso-8601=seconds)"
echo "P01_SLURM_STATUS=PASS"
