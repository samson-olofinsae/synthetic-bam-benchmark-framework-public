#!/usr/bin/env bash
#SBATCH --job-name=p07_inventory_673
#SBATCH --partition=workshop
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=23:00:00
#SBATCH --output=/data/solofinsae/synthetic-bam-benchmark-framework/logs/slurm/p07_inventory_673_%j.out
#SBATCH --error=/data/solofinsae/synthetic-bam-benchmark-framework/logs/slurm/p07_inventory_673_%j.err

set -euo pipefail

echo "P07 production inventory execution is not yet authorised."
echo "This Slurm script is intentionally disabled."
exit 99

# The execution contract will be completed only after
# review and explicit production authorisation.
