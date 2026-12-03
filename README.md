# Synthetic BAM Benchmark Framework

A controlled computational genomics research framework for
investigating how alignment-record perturbations affect BAM
quality-control metrics.

## Scientific objective

The framework evaluates metric semantics using known-truth
perturbations, prespecified expectations, observed measurements
and explicit comparison rules.

The experiments are designed to distinguish changes that should
affect particular metrics from changes that should leave those
metrics invariant.

## Experimental scope

The approved Paper 2 scope comprises P01-P07.

P01-P05 and P07 were evaluated using production-scale alignment
datasets. P06 was retained as a qualified synthetic-calibration
study. P08-P13 were deferred outside the Paper 2 scope.

## Accepted experimental results

| Family | Production conditions | Summary comparisons | Reference tuple comparisons |
|---|---:|---:|---:|
| P01 | 12 | 168 | 0 |
| P02 | 12 | 180 | 0 |
| P03 | 12 | 180 | 0 |
| P04 | 12 | 264 | 0 |
| P05 | 12 | 300 | 0 |
| P07 | 12 | 312 | 1128 |
| Total | 72 | 1404 | 1128 |

All 2532 prespecified production comparison units matched their
accepted expectations.

Reference-specific tuple comparisons are counted as tuple-level
units rather than as separate scalar comparisons.

Twelve additional historical observational endpoints were
reconciled separately and are excluded from the prespecified
production comparison total.

P06 contributed four synthetic comparisons and 96 metric checks.
These checks are separate from the production-scale totals.

## Scientific interpretation

Agreement is conditional on the tested datasets, perturbations,
metric definitions, software implementations and experimental
conditions.

The results do not establish universal BAM metric equivalence,
clinical validity or general performance across all sequencing
technologies.

P06 does not establish production-scale chimeric-alignment
behaviour or biological chimerism.

## Implementation and reproducibility

The repository contains research implementations and supporting
scientific contracts. Historical execution scripts may retain
machine-specific paths and resource assumptions.

See:

- [Reproducibility guide](docs/REPRODUCIBILITY.md)
- [Publication provenance](docs/PUBLICATION_PROVENANCE.md)
- [Proposed environment](envs/environment.yml)
- [P07 scientific contract](docs/p07_production_scientific_contract_v0.2.md)

Some operational prerequisites and record-level evidence are
retained privately. A repository clone alone is not sufficient
to reproduce every historical production execution.

## Research status

The experimental evidence within the approved scope has been
adjudicated. Manuscript preparation and publication preparation
are separate activities.

No journal acceptance or published manuscript is implied.

## Citation

See CITATION.cff for software citation information.

## Licence

The software is provided under the MIT Licence.

The software licence does not automatically extend to
third-party datasets, externally owned materials or sequencing
records. Applicable source-data terms must be respected.


## Distribution and evidence boundaries

This curated distribution is prepared separately from the
private historical research repository. It does not transfer
the original Git history.

The original P07 mate-audit exception is retained privately.
A non-identifying aggregate representation is provided in
`results/metrics/P07_mate_audit_exception_aggregate.tsv`.

Historical P07 validation fixtures whose synthetic origin
has not been conclusively established are excluded from
this initial distribution.

The complete historical research evidence is preserved
separately. This distribution does not claim to reproduce
every historical production run from a clone alone.


## Integrated evidence navigation

The aggregate scientific outcomes for P01–P07 are recorded
in [the integrated evidence summary](results/metrics/integrated_perturbation_evidence_summary.tsv).

The separate P06 synthetic calibration outcomes are recorded
in [the qualified calibration summary](results/metrics/P06_qualified_calibration_summary.tsv).

P06 full-scale production is outside the completed
experimental scope. Its 96 synthetic checks are not
included in the 2,532 production comparison units.

The distribution includes selected historical
implementations, scientific contracts and aggregate
observations. Inclusion does not establish that every
historical execution can be reproduced from a clone alone.

The environment declaration records observed software
versions. It is not a tested installation lock.

Historical P06 alignment fixtures are excluded from
the initial distribution under the conservative
fixture-distribution policy. Their omission does not
invalidate the accepted calibration outcomes, but
limits independent fixture-level reproduction.


## Initial distribution boundary

Historical P06 alignment fixtures are retained in the
private research evidence and are excluded from this
initial distribution. Documentary provenance linkage
does not independently establish original sequence
origin or unrestricted redistribution rights.

Unresolved historical P07 validation fixtures and the
original record-level mate-audit exception are also
excluded. Their exclusion does not change the accepted
scientific comparison totals.

This distribution contains selected historical
implementations and aggregate evidence. It is not a
complete archive of the original research repository
and does not establish complete clone-only
reproducibility.


## Source data and attribution

The production-scale experiments used alignment datasets
derived from publicly deposited human whole-exome sequencing
runs SRR10353673, SRR10353687 and SRR10353710, associated with
NCBI BioProject PRJNA577801 (SRA study SRP227162).

The original source study is Charmpi et al. (2020),
*Convergent network effects along the axis of gene expression
during prostate cancer progression*, Genome Biology 21, 302.
DOI: 10.1186/s13059-020-02188-9.

Source publication:
https://doi.org/10.1186/s13059-020-02188-9

Source BioProject:
https://www.ncbi.nlm.nih.gov/bioproject/PRJNA577801

The source publication documents ethical approval and
informed consent for the original study.

This repository distributes research software, scientific
expectation contracts and selected derived aggregate
methodological results. Original human sequencing records,
record-level target manifests and restricted historical
evidence are not distributed.

The MIT software licence does not supersede applicable
third-party data rights, participant consent requirements
or other legal and ethical obligations.
