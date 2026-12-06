# Presentation reproduction

Use the qualified prospective Linux-64 presentation environment from the repository root:

```bash
conda env create --name synthetic-bam-presentation --file envs/presentation_resolved_linux64.yml
conda activate synthetic-bam-presentation
export MPLBACKEND=Agg
mkdir reproduction_main reproduction_p06
python presentation/generate_publication_candidates.py presentation/source_data reproduction_main
python presentation/render_final_P06_supplementary.py reproduction_main/tables/Figure_05_P06_contract_data.tsv reproduction_p06
```

The output directories must be new. The final P06 renderer consumes the generated 48-row contract table, not the original calibration panel. Compare the nine tables in reproduction_main/tables and the four principal PNGs in reproduction_main/figures to the retained counterparts under presentation/. Compare the final P06 PNG in reproduction_p06 to the retained Figure_05 PNG. The principal renderer's intermediate P06 figure is not the final supplementary figure. File identifiers follow the historical presentation package, not necessarily manuscript numbering.

The original qualification reproduced nine TSVs byte-for-byte and five PNGs pixel-for-pixel. PDF/SVG byte identity and full visual equivalence were not established. P06 endpoints are contract-defined, not newly recovered observations. The 96 historical checks and 12 observational endpoints remain separate from 2,532 production comparison units. P06 production is deferred; comparison C has a header provenance qualification and D is non-factorial and historically informed. No biological chimerism is inferred. The 16 semantic correspondences are bounded; unevaluated cells are not invariant. The P07 historical baseline linkage holds were subsequently resolved, without establishing uninterrupted immutability. The prospective environment is not a historical dependency lock. The release derivative must be separately verified before publication.
