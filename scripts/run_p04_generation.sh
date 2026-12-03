#!/usr/bin/env bash

set -euo pipefail

if [[ $# -ne 3 ]]; then
    echo "Usage: $0 INPUT.bam OUTPUT.bam N_QCFAIL" >&2
    exit 2
fi

INPUT=$1
OUTPUT=$2
N_QCFAIL=$3

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GENERATOR="${SCRIPT_DIR}/generate_p04_qcfail.py"

if [[ ! -f "$INPUT" ]]; then
    echo "ERROR: input BAM not found: $INPUT" >&2
    exit 1
fi

if [[ ! -f "$GENERATOR" ]]; then
    echo "ERROR: P04 generator not found: $GENERATOR" >&2
    exit 1
fi

if [[ ! "$N_QCFAIL" =~ ^[0-9]+$ ]]; then
    echo "ERROR: N_QCFAIL must be a non-negative integer" >&2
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
    | python "$GENERATOR" --n-qcfail "$N_QCFAIL" \
    | samtools view -b -o "$TMP" -

samtools quickcheck -v "$TMP"

mv -n -- "$TMP" "$OUTPUT"

if [[ ! -f "$OUTPUT" || -e "$TMP" ]]; then
    echo "ERROR: P04 output finalization failed" >&2
    exit 1
fi

trap - EXIT

echo "P04 output integrity-checked and finalized: $OUTPUT" >&2
