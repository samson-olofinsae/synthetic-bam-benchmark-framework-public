#!/usr/bin/env bash
#SBATCH --job-name=p07_ref_expect
#SBATCH --partition=workshop
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=04:00:00
#SBATCH --array=0-2%3

set -euo pipefail

cd "$HOME/synthetic-bam-benchmark-framework"

samples=(
    SRR10353673
    SRR10353687
    SRR10353710
)

sample="${samples[$SLURM_ARRAY_TASK_ID]}"

export PYTHONDONTWRITEBYTECODE=1

python -B scripts/p07_recover_reference_expectations_retry_v0_2.py \
    --sample "$sample"
