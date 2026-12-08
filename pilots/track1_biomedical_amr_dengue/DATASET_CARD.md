# AIDaR-BD Dataset Card: Pilot 1 — Bangladesh Biomedical & Public Health Surveillance (AMR & Arbovirus)

## 1. Summary

- **Dataset ID:** `aidar-bd-pilot1-biomedical-v1`
- **Track:** Track 1 — Public Health & Biomedical Sciences
- **Version:** `v1.1`
- **Release Date:** `2026-12-09`
- **AIDaR-BD Readiness Level:** **L4 — Benchmark & Discovery Ready** (`100.0 / 100` automated score via `scripts/validate_and_score.py`)
- **Primary Schema:** `schemas/biomedical_surveillance_v1.schema.json` (v1.1 with per-record `license`, `permissive_license`, `ncbi_taxon_id`, `ontology_id`, and `ontology_name`)
- **Records / Source Papers:** **60** provenance-verified surveillance records across **3** open-access publications from Bangladesh (covering Dhaka and Chattogram divisions, 2001–2023)

## 2. Scientific Purpose & Intended Use

This flagship pilot demonstrates the end-to-end **AIDaR-BD** pipeline—transforming unstructured open-access biomedical literature from Bangladesh into schema-normalized, deterministically verified, AI-ready datasets for:
- Antimicrobial resistance (AMR) trend analysis across urban and rural Bangladesh
- Arbovirus (Dengue & Zika) co-transmission surveillance benchmarking
- Hands-on university and laboratory training in reproducible scientific data curation

**Out-of-scope uses:** Individual clinical diagnosis, prescription decisions, or patient-level medical inference.

## 3. Source Corpus & Open-Access Licensing

> Retrieved via **Europe PMC** (https://europepmc.org/). Users are responsible for complying with the terms of use at Europe PMC and the CC BY 4.0 licenses of all original open-access publications listed below.

| Paper ID | DOI | Title | Year | License | Europe PMC URL | Verified Records |
| :--- | :--- | :--- | :---: | :--- | :--- | :---: |
| `PMC9477272` | `10.1371/journal.pone.0274423` | Prevalence, etiology and antibiotic resistance patterns of community-acquired urinary tract infections in Dhaka, Bangladesh | 2022 | CC BY 4.0 | https://europepmc.org/articles/PMC9477272 | 25 |
| `PMC9678309` | `10.1371/journal.pone.0277574` | Antimicrobial resistance in shigellosis: A surveillance study among urban and rural children over 20 years in Bangladesh | 2022 | CC BY 4.0 | https://europepmc.org/articles/PMC9678309 | 30 |
| `PMC11813092` | `10.1371/journal.pntd.0012866` | Concurrent transmission of Zika virus during the 2023 dengue outbreak in Dhaka, Bangladesh | 2025 | CC BY 4.0 | https://europepmc.org/articles/PMC11813092 | 5 |

## 4. Curation & Provenance Verification Audit

- **Literature Search & Full-Text Retrieval:** DeepMind Science `literature-search-europepmc` (`europepmc_api.py search` + `get_fulltext --format xml`), logged in `pilots/track1_biomedical_amr_dengue/discovered_sources.json`
- **Taxonomic & Ontology Standardization:** EMBL-EBI Ontology Lookup Service (`embl-ebi-ols` skill: `NCBITaxon` and `DOID` exact lookups)
- **Document Decomposition:** DeepMind Science `paper-processing` (`process_paper.py`)
- **Deterministic Provenance Verification:** DeepMind Science `dataset-curator` (`verify_provenance.py`)
- **Verified Records:** `60 / 60` (`100%`)
- **Rejected Records:** `0`
- **Verification Note:** Initial verification of `PMC9678309` flagged 8 Table 1 species rows where inline JATS `<italic>` tags split `S.` from the species epithet; after Repair Round 1 targeting exact verbatim species tokens in `main.xml`, all `30 / 30` records verified cleanly.
- **Unmapped Metadata Keys:** `record_id` (synthesized primary key) and `notes` (human-readable contextual summary) are not source-quoted columns and appear in verifier `ungrounded_field_counts` by design.

## 5. Limitations, Biases & Ethical Considerations

- **Facility & Geographic Coverage:** All three pilot studies originate from icddr,b surveillance facilities in Dhaka (urban) and Matlab/Chandpur (rural, Chattogram Division); scaling to additional divisions and medical college hospitals is planned in Phase 2.
- **Methodological Heterogeneity:** Breakpoint standards and susceptibility testing methods vary across studies and periods (e.g., CLSI disk diffusion, VITEK-2, WHO interpretive criteria for azithromycin prior to 2019). Downstream users should stratify by `assay_or_method` and `study_period_*`.
- **Privacy & Ethics:** Contains exclusively aggregated, published, de-identified epidemiological and microbiological measurements from open-access articles. No patient-identifiable data is included.

## 6. Files & Reproduction

- **Merged Verified Dataset (JSON + `provenance`):** `curation_outputs/aidar_bd_pilot1_biomedical.json`
- **Aggregated Verification Summary:** `curation_outputs/aidar_bd_pilot1_biomedical.verification_summary.json`
- **Automated Readiness Report:** `pilots/track1_biomedical_amr_dengue/readiness_report.json`
- **Tabular Exports:** `pilots/track1_biomedical_amr_dengue/dataset.csv`, `pilots/track1_biomedical_amr_dengue/dataset.jsonl`
