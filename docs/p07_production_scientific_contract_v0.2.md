# P07 Production Scientific Contract — v0.2

**Checkpoint:** P07-PE-05E-01  
**Status:** PROVENANCE_ARCHITECTURE_RECONCILED  
**Production BAM perturbation authorised:** NO

## 1. Scientific objective

Evaluate the response of BAM-derived alignment metrics to controlled
removal of reference placement from existing eligible placed-unmapped
alignment records.

The intervention changes alignment representation, not the underlying
mapped/unmapped FLAG classification.

## 2. Governing decisions

- P07-LC-01: scientific intervention and perturbation levels.
- P07-SC-01: deterministic original-source-order selection.
- Accepted production selection manifests are authoritative.
- P08–P13 are outside the approved Paper 2 experimental scope.

## 3. Production samples and target counts

| Sample | Eligible | 0.01% | 0.1% | 1% | 5% |
|---|---:|---:|---:|---:|---:|
| SRR10353673 | 240927 | 24 | 241 | 2409 | 12046 |
| SRR10353687 | 383813 | 38 | 384 | 3838 | 19191 |
| SRR10353710 | 342761 | 34 | 343 | 3428 | 17138 |

Each level uses the accepted nested target manifest for that sample.

## 4. Source identity

The source stream must reproduce the selection representation:

    samtools view -h SOURCE_BAM

For every selected alignment, validate:

1. Source alignment ordinal.
2. QNAME.
3. First/last segment identity.
4. SHA-256 of the complete original SAM alignment line,
   including its newline character.

A mismatch is fatal. Do not reselect targets.

## 5. Pre-transformation eligibility

The selected record must satisfy the approved P07 placed-unmapped
eligibility contract, including primary paired status, unmapped
segment status, mapped mate status, valid reference placement,
MAPQ 0, CIGAR *, valid mate reference and mate position.

The accepted production selection derives from a combined
candidate inventory and structural candidate ledger.

The eligibility audit establishes reciprocal mate consistency,
including unique primary segments, mapped mate status and
bidirectional mate-coordinate agreement.

The integrated selector reconciles that eligibility evidence
against the original source stream and selects accepted targets
in original alignment order.

The production perturbation runner must verify the accepted
selection provenance before consuming its target manifests.

The runner must also check the selected source record against
the approved structural eligibility predicate.

These defensive checks do not replace reciprocal mate
eligibility established by the accepted selection evidence.

If accepted provenance cannot be verified, transformation
must fail closed. Target reselection is prohibited.

## 6. Transformation

For each accepted selected record:

- RNAME becomes *.
- POS becomes 0.
- RNEXT becomes the original resolved mate reference if originally =.
- An already explicit valid RNEXT is preserved.
- FLAG, MAPQ, CIGAR, PNEXT, TLEN, SEQ, QUAL and auxiliary
  fields remain unchanged.
- The mapped mate remains unchanged.
- Every unselected alignment remains unchanged.
- No alignment is added or deleted.

The original source-record identity must be verified before
applying the transformation.

## 7. Independent validation

### 7.1 Before sorting

Compare the complete original and transformed alignment streams
in source order.

Verify all accepted target identities, exact permitted changes,
preservation of unselected records, and complete target consumption.

### 7.2 After sorting

Verify:

- Coordinate sorting and successful indexing.
- BAM integrity.
- Alignment-count preservation.
- Mapped/unmapped classification preservation.
- Expected reference-specific attribution changes.
- Preservation of record content apart from authorised fields.

Sorting may change alignment order; source ordinals must not
be interpreted as post-sort ordinals.

## 8. Metric expectations

The expected intervention-specific response is redistribution of
unmapped records from reference-associated idxstats categories
to the unplaced * category.

Total mapped and unmapped counts should remain unchanged.

Reference-specific effects depend on the original distribution
of selected records. Proportionality is not assumed.

Observed effects must be reported from measured outputs.

## 9. Production safeguards

- Accepted source BAMs are immutable.
- Accepted target manifests are immutable.
- No target reselection.
- No replacement of existing production outputs.
- Failed outputs must not be published as accepted evidence.
- Output publication requires completed independent validation.
- Production execution requires separate explicit authorisation.
- This document does not grant production execution authority.

## 9A. Accepted selection provenance contract

The production runner must verify the accepted selection
directory and its `production.accepted.json` marker.

Required acceptance conditions:

1. Status is `PRODUCTION_SELECTION_ACCEPTED`.
2. Selection policy is `P07-SC-01`.
3. Accepted sample identity and target counts agree.
4. Source BAM path and approved source SHA-256 agree.
5. Accepted inventory path and SHA-256 agree.
6. Target configuration SHA-256 agrees.
7. All four target manifest hashes agree with the marker.
8. Manifest headers, counts and nested prefixes agree.
9. The selection marker explicitly records that BAM
   perturbation was not authorised by target selection.

The accepted selection's historical execution-authorisation
field refers only to the completed selection operation.

It must never be interpreted as authorisation for production
BAM perturbation.

The production runner must use the same source-stream
representation as the accepted selector:

    samtools view -h SOURCE_BAM

For selected records, the runner must verify source ordinal,
QNAME, segment and complete SAM-line SHA-256 before
transformation.

The accepted manifest is an immutable target specification.

No new target selection or eligibility census is permitted
during production perturbation.

## 9B. Independent transformation evidence

The independent validator must not rely solely on the
generator's assertions.

Before sorting, it must verify complete target consumption,
the exact authorised transformation and preservation of all
unselected alignment records.

After sorting, it must independently verify BAM integrity,
alignment counts, mapped/unmapped classification, and
reference-specific attribution.

Output publication is conditional on successful validation.

## 9C. Authorisation boundary

Development and synthetic qualification are authorised.

Production BAM perturbation is NOT authorised.

Production execution requires a separate explicit approval
after final readiness adjudication.

## 10. Readiness requirements

Before requesting production execution authorisation:

1. Verify the reconciled eligibility and selection provenance contract.
2. Implement and qualify the production-scale streaming workflow.
3. Independently validate the pre-sort transformed stream.
4. Qualify sorting, indexing and post-sort metrics.
5. Establish immutable input/output provenance and fail-closed
   publication behaviour.
6. Present a documented production-readiness adjudication.

## 11. Evidence limitations

Synthetic SAM, BAM, sorting, indexing and independent-validator
qualifications have passed within their bounded test conditions.

These results do not demonstrate production-scale correctness
or establish measured production metric effects.

**Final decision:** PRODUCTION_NOT_YET_AUTHORISED
