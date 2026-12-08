# Pilot 1 Curation Instructions: Bangladesh Biomedical Surveillance (AMR & Arbovirus)

- **Pilot Name:** `track1_biomedical_amr_dengue`
- **Target Schema:** `schemas/biomedical_surveillance_v1.schema.json`
- **Source Papers (3 Open-Access PLOS Articles):**
  - `PMC9477272` (`10.1371/journal.pone.0274423`) — Community-acquired UTI etiology & antibiotic resistance in Dhaka, Bangladesh (PLOS ONE, 2022)
  - `PMC9678309` (`10.1371/journal.pone.0277574`) — 20-year shigellosis AMR surveillance among urban and rural children in Bangladesh (PLOS ONE, 2022)
  - `PMC11813092` (`10.1371/journal.pntd.0012866`) — Concurrent transmission of Zika virus during the 2023 dengue outbreak in Dhaka, Bangladesh (PLOS NTD, 2025)
- **Extraction Rules:**
  - Extract quantitative surveillance metrics (prevalence, antimicrobial resistance rates, pathogen proportions, serotype/virus positivity, case/mortality metrics) directly from full-text PDF tables and results sections.
  - Strictly apply Dual Verbatim + Normalized extraction: normalized values at top-level keys, exact verbatim substrings + page numbers + `row_anchor` in `provenance.fields`.
  - Verify every paper deterministically using `verify_provenance.py` (`<= 10` docs and `<= 100` pages).
  - Never invent missing values; use `null`.
