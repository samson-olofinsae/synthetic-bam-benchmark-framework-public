#!/bin/bash
#SBATCH --job-name=p04_pilot
#SBATCH --partition=workshop
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --output=/data/solofinsae/synthetic-bam-benchmark-framework/logs/slurm/p04_pilot_%j.out
#SBATCH --error=/data/solofinsae/synthetic-bam-benchmark-framework/logs/slurm/p04_pilot_%j.err

set -euo pipefail

cd "$HOME/synthetic-bam-benchmark-framework"

source "/opt/mamba/etc/profile.d/conda.sh"
conda activate synthetic-bam

echo "P04 PILOT START"
echo "job_id=${SLURM_JOB_ID}"
echo "hostname=$(hostname)"
echo "start_time=$(date -Is)"

python scripts/run_p04_condition.py \
    --sample SRR10353673 \
    --condition P04_L001

echo "end_time=$(date -Is)"
echo "P04 PILOT COMPLETE"
