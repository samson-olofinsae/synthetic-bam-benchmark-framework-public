#!/bin/bash
#SBATCH --job-name=p05_m4_pilot
#SBATCH --partition=workshop
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --output=/data/solofinsae/synthetic-bam-benchmark-framework/logs/slurm/p05_m4_pilot_%j.out
#SBATCH --error=/data/solofinsae/synthetic-bam-benchmark-framework/logs/slurm/p05_m4_pilot_%j.err

set -euo pipefail

cd "$HOME/synthetic-bam-benchmark-framework"

source "$HOME/.bashrc" || true
eval "$(conda shell.bash hook)"
conda activate synthetic-bam

python scripts/extract_p05_condition.py \
    --sample SRR10353673 \
    --condition P05_L001 \
    --threads "${SLURM_CPUS_PER_TASK}"
