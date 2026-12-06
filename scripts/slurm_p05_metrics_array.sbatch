#!/bin/bash
#SBATCH --job-name=p05_m4_array
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --array=0-10%4
#SBATCH --output=/REPLACE_WITH_DATA_ROOT/logs/slurm/p05_m4_array_%A_%a.out
#SBATCH --error=/REPLACE_WITH_DATA_ROOT/logs/slurm/p05_m4_array_%A_%a.err

# Redacted historical reference; not qualified for execution.
printf "%s\n" "REFERENCE_ONLY: configure and independently qualify before execution" >&2
exit 78

set -euo pipefail

cd "$HOME/synthetic-bam-benchmark-framework"

source "/REPLACE_WITH_CONDA_ROOT/etc/profile.d/conda.sh"
conda activate synthetic-bam

MANIFEST="data/truth/p05_m4_pending_tasks.tsv"
EXPECTED_SHA256="c45ab4fd1f66838cc0df52807958614a8d68a44f1fdf2abc8ac146d2934de877"

echo "${EXPECTED_SHA256}  ${MANIFEST}" | sha256sum -c -

TASK_ID="${SLURM_ARRAY_TASK_ID:?Missing SLURM array task ID}"

TASK_ASSIGNMENT=$(
    python - "$MANIFEST" "$TASK_ID" <<'TASKMAP'
import csv
import sys

manifest, task_id = sys.argv[1], sys.argv[2]

with open(manifest, newline="") as handle:
    rows = list(csv.DictReader(handle, delimiter="\t"))

if len(rows) != 11:
    raise SystemExit("ERROR: expected exactly 11 M4 tasks")

indices = [row["array_index"] for row in rows]
if indices != [str(i) for i in range(11)]:
    raise SystemExit("ERROR: invalid M4 task indices")

matches = [row for row in rows if row["array_index"] == task_id]
if len(matches) != 1:
    raise SystemExit("ERROR: invalid or duplicate array index")

row = matches[0]
print(row["sample"], row["condition_id"])
TASKMAP
)

read -r SAMPLE CONDITION <<< "$TASK_ASSIGNMENT"

if [[ -z "$SAMPLE" || -z "$CONDITION" ]]; then
    echo "ERROR: missing sample or condition" >&2
    exit 1
fi

echo "P05 M4 MEASUREMENT TASK START"
echo "job_id=${SLURM_JOB_ID}"
echo "array_task_id=${TASK_ID}"
echo "sample=${SAMPLE}"
echo "condition=${CONDITION}"
echo "hostname=$(hostname)"
echo "start_time=$(date -Is)"

python scripts/extract_p05_condition.py \
    --sample "$SAMPLE" \
    --condition "$CONDITION" \
    --threads "${SLURM_CPUS_PER_TASK}"

echo "end_time=$(date -Is)"
echo "P05 M4 MEASUREMENT TASK COMPLETE"
