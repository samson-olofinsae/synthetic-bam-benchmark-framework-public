#!/bin/bash
#SBATCH --job-name=p05_m4_pilot
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --output=/REPLACE_WITH_DATA_ROOT/logs/slurm/p05_m4_pilot_%j.out
#SBATCH --error=/REPLACE_WITH_DATA_ROOT/logs/slurm/p05_m4_pilot_%j.err

# Redacted historical reference; not qualified for execution.
printf "%s\n" "REFERENCE_ONLY: configure and independently qualify before execution" >&2
exit 78

set -euo pipefail

cd "$HOME/synthetic-bam-benchmark-framework"

source "$HOME/.bashrc" || true
eval "$(conda shell.bash hook)"
conda activate synthetic-bam

python scripts/extract_p05_condition.py \
    --sample SRR10353673 \
    --condition P05_L001 \
    --threads "${SLURM_CPUS_PER_TASK}"
