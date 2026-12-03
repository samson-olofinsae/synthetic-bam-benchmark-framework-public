#!/usr/bin/env bash

set -euo pipefail

if [[ $# -ne 3 ]]; then
    echo "Usage: $0 INPUT.bam OUTPUT.bam N_SUPPLEMENTARY" >&2
    exit 2
fi

INPUT=$1
OUTPUT=$2
N_SUPPLEMENTARY=$3

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GENERATOR="${SCRIPT_DIR}/generate_p02_supplementary.py"

if [[ ! -f "$INPUT" ]]; then
    echo "ERROR: input BAM not found: $INPUT" >&2
    exit 1
fi

if [[ -e "$OUTPUT" ]]; then
    echo "ERROR: output already exists: $OUTPUT" >&2
    exit 1
fi

OUTPUT_DIR="$(dirname "$OUTPUT")"
OUTPUT_BASE="$(basename "$OUTPUT")"
TMP="${OUTPUT_DIR}/.${OUTPUT_BASE}.tmp.$$"

cleanup() {
    rm -f "$TMP"
}
trap cleanup EXIT

samtools view -h "$INPUT" \
    | python "$GENERATOR" --n-supplementary "$N_SUPPLEMENTARY" \
    | samtools view -b -o "$TMP" -

samtools quickcheck -v "$TMP"

mv "$TMP" "$OUTPUT"

trap - EXIT

echo "P02 output validated and finalized: $OUTPUT" >&2
