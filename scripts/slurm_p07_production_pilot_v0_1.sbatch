#!/usr/bin/env bash
#SBATCH --job-name=P07_pilot
#SBATCH --partition=workshop
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=12:00:00

set -euo pipefail

cd "$HOME/synthetic-bam-benchmark-framework"

export LC_ALL=C
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1

echo "===== P07 CONTROLLED PRODUCTION PILOT ====="
echo "SLURM_JOB_ID=${SLURM_JOB_ID}"
echo "SAMPLE=SRR10353673"
echo "LEVEL=1"
echo "TARGETS=24"

samtools --version

python -B scripts/p07_production_supervisor_v0_1.py
