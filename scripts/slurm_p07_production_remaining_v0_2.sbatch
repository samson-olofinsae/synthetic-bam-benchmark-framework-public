#!/usr/bin/env bash
#SBATCH --job-name=P07_remaining
#SBATCH --partition=workshop
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=12:00:00
#SBATCH --array=0-10%3

set -euo pipefail

cd "$HOME/synthetic-bam-benchmark-framework"

export LC_ALL=C
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1

echo "===== P07 REMAINING CONTROLLED PRODUCTION ====="
echo "SLURM_JOB_ID=${SLURM_JOB_ID}"
echo "SLURM_ARRAY_JOB_ID=${SLURM_ARRAY_JOB_ID}"
echo "SLURM_ARRAY_TASK_ID=${SLURM_ARRAY_TASK_ID}"

samtools --version

python -B scripts/p07_production_supervisor_v0_2.py
