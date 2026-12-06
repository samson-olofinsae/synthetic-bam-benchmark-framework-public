#!/usr/bin/env bash

#SBATCH --job-name=p02_array
#SBATCH --cpus-per-task=2
#SBATCH --mem=12G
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
MANIFEST="${REPO_ROOT}/data/truth/p02_ground_truth.tsv"

SOURCE_DIR="${DATA_ROOT}/source_bams"
OUTPUT_ROOT="${DATA_ROOT}/perturbed"
LOG_ROOT="${DATA_ROOT}/logs"

PILOT_SAMPLE="SRR10353673"
PILOT_CONDITION="P02_L001"

if [[ -z "${SLURM_ARRAY_TASK_ID:-}" ]]; then
    echo "ERROR: SLURM_ARRAY_TASK_ID is not set; submit this script as a SLURM array." >&2
    exit 2
fi

mapfile -t CONDITIONS < <(
    awk -F $'\t' -v pilot_sample="${PILOT_SAMPLE}" -v pilot_condition="${PILOT_CONDITION}" '
        NR > 1 &&
        $1 == "P02" &&
        !($3 == pilot_sample && $2 == pilot_condition) {
            print $3 "\t" $2
        }
    ' "${MANIFEST}"
)

if [[ "${#CONDITIONS[@]}" -ne 11 ]]; then
    echo "ERROR: expected exactly 11 remaining P02 conditions; found ${#CONDITIONS[@]}" >&2
    exit 2
fi

if (( SLURM_ARRAY_TASK_ID < 0 || SLURM_ARRAY_TASK_ID >= ${#CONDITIONS[@]} )); then
    echo "ERROR: array task ID ${SLURM_ARRAY_TASK_ID} is outside the valid range." >&2
    exit 2
fi

IFS=$'\t' read -r SAMPLE CONDITION <<< "${CONDITIONS[$SLURM_ARRAY_TASK_ID]}"

if [[ -z "${SAMPLE}" || -z "${CONDITION}" ]]; then
    echo "ERROR: failed to resolve sample/condition for array task ${SLURM_ARRAY_TASK_ID}" >&2
    exit 2
fi

echo "P02 ARRAY SLURM JOB"
echo "job_id=${SLURM_JOB_ID:-NA}"
echo "array_job_id=${SLURM_ARRAY_JOB_ID:-NA}"
echo "array_task_id=${SLURM_ARRAY_TASK_ID}"
echo "job_name=${SLURM_JOB_NAME:-NA}"
echo "hostname=$(hostname)"
echo "sample=${SAMPLE}"
echo "condition=${CONDITION}"
echo "repo_root=${REPO_ROOT}"
echo "data_root=${DATA_ROOT}"
echo "manifest=${MANIFEST}"
echo "start_time=$(date --iso-8601=seconds)"

source /REPLACE_WITH_CONDA_ROOT/etc/profile.d/mamba.sh
mamba activate synthetic-bam

cd "${REPO_ROOT}"

echo "git_commit=$(git rev-parse HEAD)"
echo "python=$(python --version 2>&1)"
echo "samtools=$(samtools --version | head -n 1)"

RUNNER_ARGS=(
    --sample "${SAMPLE}"
    --condition "${CONDITION}"
    --source-dir "${SOURCE_DIR}"
    --output-root "${OUTPUT_ROOT}"
    --log-root "${LOG_ROOT}"
)

if [[ "${P02_DRY_RUN:-0}" == "1" ]]; then
    RUNNER_ARGS+=(--dry-run)
    echo "array_dry_run=yes"
else
    echo "array_dry_run=no"
fi

python scripts/run_p02_condition.py "${RUNNER_ARGS[@]}"

echo "end_time=$(date --iso-8601=seconds)"
echo "P02_ARRAY_TASK_STATUS=PASS"
