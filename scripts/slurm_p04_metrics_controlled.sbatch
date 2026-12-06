#!/bin/bash
#SBATCH --job-name=p04_metrics
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=12:00:00

# Redacted historical reference; not qualified for execution.
printf "%s\n" "REFERENCE_ONLY: configure and independently qualify before execution" >&2
exit 78

set -euo pipefail

cd /REPLACE_WITH_REPOSITORY_ROOT

export PATH=/REPLACE_WITH_ENVIRONMENT_BIN:"$PATH"
export PYTHONDONTWRITEBYTECODE=1

PYTHON=/REPLACE_WITH_ENVIRONMENT_BIN/python3.12
MODE="${1:?Missing execution mode}"

"$PYTHON" -B scripts/compare_p04_metrics.py --mode preflight

case "$MODE" in
    pilot)
        "$PYTHON" -B scripts/extract_p04_condition.py \
            --sample SRR10353673 \
            --condition P04_L001 \
            --threads 3

        "$PYTHON" -B scripts/compare_p04_metrics.py \
            --mode pilot
        ;;

    array)
        read -r SAMPLE CONDITION < <(
            "$PYTHON" -B -c '
import json
import os

with open("config/p04_metrics_production_v0.1.json") as f:
    control = json.load(f)

index = int(os.environ["SLURM_ARRAY_TASK_ID"])
sample, condition = control["remaining_conditions"][index]
print(sample, condition)
'
        )

        "$PYTHON" -B scripts/extract_p04_condition.py \
            --sample "$SAMPLE" \
            --condition "$CONDITION" \
            --threads 3
        ;;

    final)
        "$PYTHON" -B scripts/compare_p04_metrics.py \
            --mode final
        ;;

    *)
        echo "Invalid execution mode: $MODE" >&2
        exit 1
        ;;
esac
