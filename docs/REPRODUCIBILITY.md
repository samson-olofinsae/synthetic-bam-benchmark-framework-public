# Reproducibility guide

## Environment evidence

The environment observed on 2 December 2026 comprised:

- Linux
- Python 3.12.14
- samtools 1.22.1
- HTSlib 1.24
- SQLite 3.53.4

The proposed Conda specification is based on these observations.
It is not an authenticated historical environment lock.

Prospective Linux-64 resolution and isolated installation were qualified for both core (39 package entries) and presentation (138 package entries) environments. The resolved specifications are in envs/.

## Experimental evidence architecture

The framework separates:

1. Source alignment data and baseline characterisation.
2. Perturbation eligibility and target selection.
3. Ground-truth definitions and scientific contracts.
4. Prespecified metric expectations.
5. Perturbed alignment validation.
6. Raw metric extraction.
7. Observed-versus-expected comparisons.
8. Scientific adjudication.

Prespecified expectations must not be replaced retrospectively
by observed results.

## P07 workflow

The accepted selection policy is P07-SC-01.

The workflow uses source-order-based deterministic selection,
not the superseded hash-ranking development approach.

The historical workflow comprises:

1. Source identity and census verification.
2. Structural inventory construction.
3. Inventory reconciliation against the expected census.
4. Eligibility assessment and target selection.
5. Reference-specific expectation preparation.
6. Controlled perturbation and independent validation.
7. Coordinate sorting, indexing and metric extraction.
8. Summary and reference-specific comparison.

The inventory reconciliation implementation is an operational
dependency of the inventory production runner.

The reference-expectation scheduler references the retry
implementation, which differs from the original implementation
by its output-directory setting in the inspected source diff.

## Operational prerequisites

Historical production execution requires the appropriate source
BAMs, source fingerprints, independently established census
records, accepted census markers, selection manifests,
expectation controls and execution authorisation records.

Some of these prerequisites contain record-level information
or internal operational metadata and are not intended for
unrestricted public distribution.

Independent execution requires access to suitable inputs and
the construction or authorised provision of equivalent
operational controls.

This repository does not establish that every historical
production run can be reproduced from a clone alone.

## Resource and storage requirements

Historical production execution used SLURM on a Linux HPC
system and substantial temporary storage.

The remaining P07 production jobs used allocations of four CPUs,
48 GiB RAM and a 12-hour scheduler wall-time limit.

The historical workspace allowance was 320 GiB per condition.
These values describe historical execution settings, not
universally validated minimum resource requirements.

Review storage capacity, scheduler settings, temporary
directories and input paths before attempting execution.

Historical scripts may contain machine-specific paths.
Preserve historical implementations and identify any portable
adaptations separately.

Do not run historical scheduler scripts without inspecting
their input, output and resource assumptions.

## Evidence boundaries

The accepted scientific evidence includes 72 production
conditions and 2532 prespecified production comparison units.

The 96 P06 synthetic-calibration checks are separate.

Historical evidence recovery and adjudication do not establish
uninterrupted byte-level immutability between all operations.

Some implementation identities are supported by registered
fingerprints or current dependency relationships rather than
independently authenticated execution-time byte identities.

See PUBLICATION_PROVENANCE.md for these qualifications.


## Historical execution and distribution boundaries

Selected historical implementation scripts are redacted reference-only derivatives with placeholders and execution guards. They are supplied for
methodological inspection and are not asserted to be
portable, directly executable workflows.

Selected numerical summaries derived from historical
samtools stats reports contain only accepted numerical
SN-format fields. They are not complete raw reports.
Original reports are retained separately in the private
research evidence.

The supplied ground-truth tables, where included, are
selected aggregate representations. Record-level target
manifests are outside this distribution.

Historical P06 alignment fixtures and the unresolved
P07 validation fixtures are not distributed in this
candidate. The original P07 mate-audit exception table
is also excluded.

The historical repository and its Git history are
separate from this curated distribution.

Isolated installation and runtime checks passed. Presentation reproduction from retained derived inputs yielded nine byte-identical tables and five pixel-identical PNGs. Full historical BAM-to-output and clone-only reproduction have not been established.
