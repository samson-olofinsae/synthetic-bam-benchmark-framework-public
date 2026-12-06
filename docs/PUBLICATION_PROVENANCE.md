# Publication provenance

## Scope and interpretation

This document describes recovered implementation identities
and documentary linkage for the P07 research workflow.

A matching fingerprint in a historical control record is
not, by itself, proof that the corresponding bytes were
executed during every historical operation.

Current dependency identities must not be represented as
independently authenticated historical execution identities.

## Implementation inventory

| Component | SHA256 | Provenance classification |
|---|---|---|
| `scripts/p07_candidate_inventory.py` | `459dcc0982d20e1b418f7602276bd92bd94d6ff27f26d3bd546895a55f789877` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/p07_combined_inventory.py` | `dcfc1e22c3d337b6c1a549a61c47ff0ac4733986e81fd54b38cfd5867a7be4e7` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/p07_integrated_target_selection.py` | `f9de013d63d7149b7dc1219328b3bf3b31a123217ecde1144ddb3222638e3dd4` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/p07_inventory_engine.py` | `1ad0b8183a8a084d331dc336ad3394895897d81017e35ce69b4c0dda4f89ad06` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/p07_inventory_stream_supervisor.py` | `63b988a942baaf7c6f243b04d3c2f0d9a0a741ef57dc68a50082bd935a24453d` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/p07_mate_eligibility.py` | `5880de6dc4b95aadbcbcd9e7c182b11e305590064042e6febe284eb1656ae384` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/p07_production_controller_v0_1.py` | `078d083e0008cdb844fcedcb48e0ba91dc9768971e0705503d1a42b19a86b61b` | MATCHING_HISTORICAL_CONTROL_FINGERPRINT_REFERENCE |
| `scripts/p07_production_controller_v0_2.py` | `430957a70443ff397a7d77998ddf230d0be0919445d36c48a6f20b2cd124e1d6` | MATCHING_HISTORICAL_CONTROL_FINGERPRINT_REFERENCE |
| `scripts/p07_production_metric_comparator.py` | `2446ef7fcb37327e9bc87e3552671156b27aab3df1925a25157788766358838a` | REGISTERED_IDENTITY_EXECUTION_LINKAGE_QUALIFIED |
| `scripts/p07_production_selection_validator.py` | `fb1ae97d5e4a4fe25cd0d43bc4bf6bdd5acc2e298b3bf747cc303f0745640f5d` | REGISTERED_IDENTITY_EXECUTION_LINKAGE_QUALIFIED |
| `scripts/p07_production_supervisor_v0_1.py` | `7fb3362dc11ac744c1477dbd1d6d1671a8053cae1541ec0ba097ba6547e2a817` | MATCHING_HISTORICAL_CONTROL_FINGERPRINT_REFERENCE |
| `scripts/p07_production_supervisor_v0_2.py` | `47187133c3f15207ed8cc6872f5851232f4453a674beea2207fbf5a3b08d0bb5` | MATCHING_HISTORICAL_CONTROL_FINGERPRINT_REFERENCE |
| `scripts/p07_production_target_adapter.py` | `1e88cf22e87b2e33d60824c0bb24708b80c6d75f1a87738a8fee74b0d0a0648d` | REGISTERED_IDENTITY_EXECUTION_LINKAGE_QUALIFIED |
| `scripts/p07_production_validation_engine.py` | `cff1fa7b4c625d23178f0a689219be5f5b99df8f0e7a5c5199a77e20b7cb6dd0` | REGISTERED_IDENTITY_EXECUTION_LINKAGE_QUALIFIED |
| `scripts/p07_reconcile_inventory.py` | `04327ad6e9f766c040af672c1c4773a153f5ab70be708998948fa2cd82cb2861` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/p07_recover_reference_expectations_retry_v0_2.py` | `64ed42b60ef88fca2177a9eade137c5f167467fc087cc7f25a6116fb9c21901f` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/p07_recover_reference_expectations_v0_2.py` | `5136160eecd0a9b25a61f720ae23ed25a281ce38990877a1d4cd0126f55c73ca` | REGISTERED_IDENTITY_EXECUTION_LINKAGE_QUALIFIED |
| `scripts/p07_selection_runner.py` | `2546589dffa49494f3a262be1f4316cb6e97e5ead0f7044325f73f7733fd6713` | REGISTERED_IDENTITY_EXECUTION_LINKAGE_QUALIFIED |
| `scripts/p07_streaming_adapter.py` | `8586708997a9e2eea5f02a76df2b293ccbb3996f2f16fd285cbd56e44d6fcd9f` | REGISTERED_IDENTITY_EXECUTION_LINKAGE_QUALIFIED |
| `scripts/p07_structural_candidate_ledger.py` | `7fd0793e8db54b1a8da9f65f2dff3bc8651479467fd90f43e013dd5f804fe078` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/p07_transform_core.py` | `d9e0b2e24c4789bbdf4b81044e272d060a8693ce73ae11d449169ab39ab9ec10` | MATCHING_HISTORICAL_CONTROL_FINGERPRINT_REFERENCE |
| `scripts/p07_verify_source_provenance.py` | `a0e53418b3c11a04b584bf07b6601858fa9dd16ad3c4b9b8b865c496a1813ab3` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/run_p07_inventory_production.py` | `c940cfcf4fcd24f8f419f89ce99408e0b4f7d61abcd4cbe94739620c251c8f82` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/run_p07_selection_production.py` | `d568da0b1d321223be39fb88a41b9df22fe546ca33ea6bbc30f05b8961d9871f` | REGISTERED_IDENTITY_EXECUTION_LINKAGE_QUALIFIED |
| `scripts/slurm_p07_inventory_first.sbatch` | `d0fb3ffcc3ade18205a274bca4e46ecce12bc2a70900c928496abb401823b26f` | CURRENT_DEPENDENCY_IDENTITY_HISTORICAL_LINKAGE_QUALIFIED |
| `scripts/slurm_p07_production_pilot_v0_1.sbatch` | `c62683986eba25291b119c09c77cac4d535534597164574e6d22acadeba517bd` | MATCHING_HISTORICAL_CONTROL_FINGERPRINT_REFERENCE |
| `scripts/slurm_p07_production_remaining_v0_2.sbatch` | `6293b5277e0afe74deae35357810602361bc851a72783fa6839958795abd17b0` | MATCHING_HISTORICAL_CONTROL_FINGERPRINT_REFERENCE |
| `scripts/slurm_p07_reference_expectations_v0_2.sbatch` | `2a82ed1dd7654da4e25ad7a56d60e09c5f0acba4256a7d3301e51a7dcca4f54f` | REGISTERED_IDENTITY_EXECUTION_LINKAGE_QUALIFIED |
| `scripts/validate_p07_perturbation.py` | `55c02ed01f945848ad32c1d4b059bc4a35752addcafeaa1a06a335a0a26cd110` | MATCHING_HISTORICAL_CONTROL_FINGERPRINT_REFERENCE |

## Additional operational dependency

`scripts/p07_reconcile_inventory.py` is invoked by the
inventory production runner as a required reconciliation
step. Its current identity is registered; its exact
historical execution-time identity remains qualified.

## Reference-expectation implementations

The original and retry implementations are distinct files.
The inspected unified diff identified an output-directory
change from v0.1 to v0.2.

The recovered scheduler references the retry implementation.
The original implementation is retained as historical evidence.

## Scientific evidence qualifications

P01-P03 historical numerical adjudication recovered
36 conditions and 528 prespecified comparisons, together
with 12 separately reconciled observational endpoints.

P06 is a qualified synthetic-calibration closure and does
not constitute production-scale validation.

P07 production evidence includes 312 summary comparisons
and 1128 reference-specific tuple comparisons.

Some previously completed evidence-member verifications
were carried forward rather than repeated during subsequent
private package consolidation.

## Distribution boundaries

Record-level target manifests, inventory databases and
private operational records are not included in the
proposed public distribution.

Software licensing does not override third-party data terms.


## Historical authorisation and distribution status

The P07 scientific contract preserves its original design
checkpoint status, including the statement
`PRODUCTION_NOT_YET_AUTHORISED`. This describes the
historical design stage, not the subsequently accepted
production outcomes.

The original mate-audit exception record remains in the
private historical evidence. Its publication-facing
representation is aggregate only.

The public-facing distribution is separately curated and
does not inherit the private repository's Git history.


## Earlier perturbation evidence

P01–P03 numerical outcomes were independently reconciled
against recovered historical reports and prespecified
expectations. The aggregate summary carries forward the
accepted family-level results without claiming a new
baseline BAM extraction.

Selected P01–P06 historical support files are preserved
byte-for-byte from the registered private repository
commit. Their inclusion does not establish uninterrupted
historical byte-level immutability or exact execution
linkage for every implementation.

P06 remains a qualified synthetic calibration study.
Comparison D is non-factorial, and the historical
expectation and provenance qualifications remain applicable.

The original record-level P07 mate-audit exception and
unresolved P07 validation fixtures remain excluded.


## Historical inventory versus public distribution

The implementation fingerprint inventory above is a
historical provenance record, not the file inventory
of the public distribution.

The original P07 reference-expectation implementation,
`scripts/p07_recover_reference_expectations_v0_2.py`,
is retained privately and is not distributed.

The selected retry implementation is included
separately. Historical implementation identities do
not imply that every listed historical component is
present in this distribution.

The public distribution has an independent Git history.
The original private research repository and its
historical commits are preserved separately.

## Public adaptations

Selected historical scripts are redacted, execution-disabled reference derivatives. Historical fingerprints above refer to the original evidence, not these derivatives. P07 aggregate summaries omit scheduler task and internal acceptance labels; scientific values are retained. The original records remain privately preserved.
