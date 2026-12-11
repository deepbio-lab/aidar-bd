# Track 2 Curation Instructions: BD-CropResilience-G2P (Pilot 2)

- **Pilot Name:** `track2_crop_resilience_g2p`
- **Target Schema:** `schemas/crop_g2p_v1.schema.json`
- **Core Wedge:** Bangladesh coastal rice (*Oryza sativa*) salinity/submergence tolerance + Bangladesh wheat blast (*Triticum aestivum* / *Magnaporthe oryzae*) resistance QTL/GWAS & candidate genes.

## Strict Rules (Aligned with Willmore et al., 2026 Appendix B)

1. **Primary Empirical Studies Only:** Include open-access primary QTL mapping, GWAS, or stress-contrast candidate gene studies on Bangladeshi landraces/germplasm or field evaluations conducted in Bangladesh. Exclude review articles and purely agronomic/economic papers lacking genetic markers, QTLs, or gene IDs.
2. **Grouped Multi-Row Table Forward-Filling:** Whenever QTL or GWAS tables omit repeated Trait Name, Chromosome, Environment, or Locus Name on continuation rows, forward-fill all parent columns before emitting records.
3. **Co-Location:** Keep Locus/QTL Name, Peak/Flanking Marker, Gene ID, and statistical metrics (`LOD`, `PVE`, `P-value`, `Additive Effect`) on the SAME row whenever reported together.
4. **Expanded Trait Names & Zero Noise:** Expand bare abbreviations (`SES`, `SIS`, `NaK`, `KNa`, `SL`, `RL`, `DTA`, `PH`, `GY`, `WB`, `BI`) using the paper's table footnotes or methods text. Never emit section headers, ANOVA mean-square tables, or phenotypic correlation matrices.
5. **Verbatim Identifiers:** Preserve exact `locus_or_qtl_name`, `marker_name`, `gene_id`, and `gene_symbol` verbatim from source tables/PDFs/spreadsheets.
6. **Mandatory Deterministic Provenance:** Ground every non-null field via `provenance.fields.<col>.target_text` (plus `page_number` and `row_anchor` for PDF tables, or `table_locator` for `.xlsx`/`.csv` supplements) and verify via `verify_provenance.py`.
