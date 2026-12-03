#!/usr/bin/env bash

set -euo pipefail

if [[ $# -ne 3 ]]; then
    echo "Usage: $0 INPUT.bam OUTPUT.bam N_MAPQ" >&2
    exit 2
fi

INPUT=$1
OUTPUT=$2
N_MAPQ=$3

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GENERATOR="${SCRIPT_DIR}/generate_p05_mapq.py"

if [[ ! -f "$INPUT" ]]; then
    echo "ERROR: input BAM not found: $INPUT" >&2
    exit 1
fi

if [[ ! -f "$GENERATOR" ]]; then
    echo "ERROR: P05 generator not found: $GENERATOR" >&2
    exit 1
fi

if [[ ! "$N_MAPQ" =~ ^[0-9]+$ ]]; then
    echo "ERROR: N_MAPQ must be a non-negative integer" >&2
    exit 2
fi

if [[ -e "$OUTPUT" ]]; then
    echo "ERROR: output already exists: $OUTPUT" >&2
    exit 1
fi

OUTPUT_DIR="$(dirname "$OUTPUT")"

if [[ ! -d "$OUTPUT_DIR" ]]; then
    echo "ERROR: output directory not found: $OUTPUT_DIR" >&2
    exit 1
fi

OUTPUT_BASE="$(basename "$OUTPUT")"
TMP="$(mktemp "${OUTPUT_DIR}/.${OUTPUT_BASE}.tmp.XXXXXXXX")"

cleanup() {
    rm -f -- "$TMP"
}
trap cleanup EXIT

samtools view -h "$INPUT" \
    | python "$GENERATOR" --n-mapq "$N_MAPQ" \
    | samtools view -b -o "$TMP" -

samtools quickcheck -v "$TMP"

mv -n -- "$TMP" "$OUTPUT"

if [[ ! -f "$OUTPUT" || -e "$TMP" ]]; then
    echo "ERROR: P05 output finalization failed" >&2
    exit 1
fi

trap - EXIT

echo "P05 output integrity-checked and finalized: $OUTPUT" >&2
