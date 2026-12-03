#!/usr/bin/env python3
"""P07 transformation core.

No production entry point. No target selection. No file publication.
Operates on caller-supplied SAM lines and accepted target identities.
"""

import hashlib

PAIRED = 0x1
UNMAPPED = 0x4
MATE_UNMAPPED = 0x8
FIRST = 0x40
LAST = 0x80
SECONDARY = 0x100
SUPPLEMENTARY = 0x800


def segment(flag):
    first = bool(flag & FIRST)
    last = bool(flag & LAST)
    if first == last:
        raise ValueError("INVALID_SEGMENT_FLAGS")
    return "first" if first else "last"


def transform_selected(line, target):
    """Transform one verified selected SAM alignment record.

    target = (source_ordinal, qname, segment, source_sha256)
    The caller must independently enforce source ordinal.
    """
    if not line.endswith("\n"):
        raise ValueError("SOURCE_LINE_NEWLINE_MISSING")

    fields = line.rstrip("\n").split("\t")
    if len(fields) < 11:
        raise ValueError("INVALID_SAM_RECORD")

    flag = int(fields[1])
    digest = hashlib.sha256(line.encode("utf-8")).hexdigest()

    if (
        fields[0] != target[1]
        or segment(flag) != target[2]
        or digest != target[3]
    ):
        raise ValueError("TARGET_IDENTITY_MISMATCH")

    if not (flag & PAIRED):
        raise ValueError("TARGET_NOT_PAIRED")
    if not (flag & UNMAPPED):
        raise ValueError("TARGET_NOT_UNMAPPED")
    if flag & MATE_UNMAPPED:
        raise ValueError("TARGET_MATE_UNMAPPED")
    if flag & (SECONDARY | SUPPLEMENTARY):
        raise ValueError("TARGET_NOT_PRIMARY")

    if fields[2] == "*" or int(fields[3]) <= 0:
        raise ValueError("TARGET_PLACEMENT_INVALID")
    if int(fields[4]) != 0 or fields[5] != "*":
        raise ValueError("TARGET_UNMAPPED_FIELDS_INVALID")

    mate_reference = (
        fields[2] if fields[6] == "=" else fields[6]
    )
    if mate_reference == "*" or int(fields[7]) <= 0:
        raise ValueError("TARGET_MATE_PLACEMENT_INVALID")

    fields[2] = "*"
    fields[3] = "0"
    fields[6] = mate_reference

    return "\t".join(fields) + "\n"


def transform_stream(lines, targets, output):
    """Apply accepted targets in original source alignment order."""
    target_index = 0
    ordinal = 0
    modified = 0
    in_header = True
    header_types = {"@HD", "@SQ", "@RG", "@PG", "@CO"}

    for line in lines:
        if not line.endswith("\n"):
            raise ValueError("SAM_LINE_NEWLINE_MISSING")

        fields = line[:-1].split("\t")

        is_alignment = (
            len(fields) >= 11
            and fields[1].isdigit()
        )

        is_header = (
            not is_alignment
            and len(fields) >= 2
            and fields[0] in header_types
            and (
                fields[0] == "@CO"
                or all(":" in field for field in fields[1:])
            )
        )

        if is_header:
            if not in_header:
                raise ValueError("LATE_SAM_HEADER")
            output.write(line)
            continue

        if not is_alignment:
            raise ValueError("INVALID_SAM_RECORD")

        in_header = False
        ordinal += 1

        if target_index >= len(targets):
            output.write(line)
            continue

        target = targets[target_index]

        if ordinal < target[0]:
            output.write(line)
            continue

        if ordinal > target[0]:
            raise ValueError("TARGET_ORDINAL_MISSED")

        output.write(transform_selected(line, target))
        target_index += 1
        modified += 1

    if target_index != len(targets):
        raise ValueError("TARGETS_NOT_EXHAUSTED")

    return {
        "alignment_records": ordinal,
        "targets_modified": modified,
    }
