# Synthetic BAM Benchmark Framework

Version 1.0.0

A controlled computational genomics research framework for
investigating how alignment-record perturbations affect
BAM-derived sequencing quality-control metrics.

## Scientific objective

The framework integrates known-truth perturbations,
prespecified expectations, observed measurements and
explicit comparison rules to distinguish expected metric
responses from invariant behaviour.

## Experimental scope and results

P01-P05 and P07 were evaluated using production-scale
alignment datasets. P06 was retained as a qualified
synthetic-calibration investigation. P08-P13 were deferred.

| Family | Production conditions | Summary comparisons | Reference tuple comparisons |
|---|---:|---:|---:|
| P01 | 12 | 168 | 0 |
| P02 | 12 | 180 | 0 |
| P03 | 12 | 180 | 0 |
| P04 | 12 | 264 | 0 |
| P05 | 12 | 300 | 0 |
| P07 | 12 | 312 | 1128 |
| Total | 72 | 1404 | 1128 |

All 2,532 prespecified production comparison units matched
their accepted expectations. Reference-specific comparisons
are counted as tuple-level units rather than separate
scalar comparisons.

Twelve additional historical observational endpoints
were reconciled separately and are excluded from the
prespecified production comparison total.

P06 contributed four synthetic comparisons and 96 metric
checks, separate from the production-scale totals.
Full-scale P06 production remains outside the completed
experimental scope.

## Scientific interpretation

Agreement is conditional on the tested datasets,
perturbations, metric definitions, software implementations
and experimental conditions.

The results do not establish universal BAM metric
equivalence, clinical validity or general performance
across all sequencing technologies.

P06 does not establish production-scale chimeric-alignment
behaviour or biological chimerism.

## Implementation and evidence navigation

- [Reproducibility guide](docs/REPRODUCIBILITY.md)
- [Publication provenance](docs/PUBLICATION_PROVENANCE.md)
- [Core environment](envs/environment.yml)
- [Presentation environment](envs/environment-presentation.yml)
- [Presentation instructions](presentation/README.md)
- [P07 scientific contract](docs/p07_production_scientific_contract_v0.2.md)
- [Integrated evidence summary](results/metrics/integrated_perturbation_evidence_summary.tsv)
- [Qualified P06 calibration summary](results/metrics/P06_qualified_calibration_summary.tsv)

## Qualified presentation reproduction

Separately constructed, version-resolved Linux environments
were installation-qualified. All 177 resolved package
entries (39 core and 138 presentation) were reconciled
against their respective installed environments.

Re-execution using retained derived analytical inputs
reproduced nine numerical presentation tables byte-for-byte
and five PNG figures with exact decoded pixel agreement.

These results were subsequently reproduced from the
adapted public-facing distribution.

PDF and SVG outputs passed bounded structural integrity
checks, rather than full visual equivalence testing.

The environment specifications are prospective qualified
environments, not authenticated historical dependency locks.

These evaluations establish presentation-level
reproducibility rather than complete historical BAM-level
reproduction.

## Distribution and evidence boundaries

This curated distribution contains selected research
implementations, scientific expectation contracts,
derived aggregate results and presentation materials.
It does not transfer the private historical Git history.

Selected historical execution scripts are redacted,
execution-disabled reference derivatives with site-specific
placeholders and execution guards.

Original human sequencing records, record-level target
manifests and restricted historical evidence are excluded.

Historical P06 alignment fixtures and unresolved P07
validation fixtures are retained privately under the
conservative fixture-distribution policy. Documentary
provenance linkage does not independently establish
original sequence origin or unrestricted redistribution
rights.

The original P07 record-level mate-audit exception is
retained privately. A non-identifying aggregate is
provided in
`results/metrics/P07_mate_audit_exception_aggregate.tsv`.

These exclusions do not change the accepted scientific
comparison totals, but limit independent fixture-level
and historical production reproduction.

Some operational prerequisites and historical evidence
remain private. A repository clone alone is not sufficient
to reproduce every historical production execution.

## Source data and attribution

The production-scale experiments used alignment datasets
derived from publicly deposited human whole-exome sequencing
runs SRR10353673, SRR10353687 and SRR10353710, associated
with NCBI BioProject PRJNA577801 (SRA study SRP227162).

The original source study is Charmpi et al. (2020),
*Convergent network effects along the axis of gene expression
during prostate cancer progression*, Genome Biology 21, 302.
DOI: 10.1186/s13059-020-02188-9.

- Source publication: https://doi.org/10.1186/s13059-020-02188-9
- Source BioProject: https://www.ncbi.nlm.nih.gov/bioproject/PRJNA577801

The source publication documents ethical approval and
informed consent for the original study.

## Research status

The experimental evidence within the approved scope has
been adjudicated. Manuscript preparation and publication
are separate activities.

No journal acceptance or published manuscript is implied.

## Citation

Software creator: Samson Ayodeji Olofinsae.

See CITATION.cff for software citation information.

## Licence

The software is provided under the MIT Licence.

The software licence does not automatically extend to
third-party datasets, externally owned materials or
sequencing records, and does not supersede applicable
data rights, participant consent requirements or other
legal and ethical obligations.
