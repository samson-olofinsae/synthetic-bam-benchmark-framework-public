#!/bin/bash
#SBATCH --job-name=p05_pilot
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --output=/REPLACE_WITH_DATA_ROOT/logs/slurm/p05_pilot_%j.out
#SBATCH --error=/REPLACE_WITH_DATA_ROOT/logs/slurm/p05_pilot_%j.err

# Redacted historical reference; not qualified for execution.
printf "%s\n" "REFERENCE_ONLY: configure and independently qualify before execution" >&2
exit 78

set -euo pipefail

cd "$HOME/synthetic-bam-benchmark-framework"

source "/REPLACE_WITH_CONDA_ROOT/etc/profile.d/conda.sh"
conda activate synthetic-bam

echo "P05 PILOT START"
echo "job_id=${SLURM_JOB_ID}"
echo "hostname=$(hostname)"
echo "start_time=$(date -Is)"

python scripts/run_p05_condition.py \
    --sample SRR10353673 \
    --condition P05_L001

echo "end_time=$(date -Is)"
echo "P05 PILOT COMPLETE"
