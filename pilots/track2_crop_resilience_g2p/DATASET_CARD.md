# AIDaR-BD Dataset Card: Pilot 2 — Bangladesh Crop Resilience Genotype-to-Phenotype (`BD-CropResilience-G2P`)

## 1. Summary

- **Dataset ID:** `aidar-bd-pilot2-crop-g2p-v1`
- **Track:** Track 2 — Climate-Resilient Crops & Agriculture (DeepBio BioFM Wave 1)
- **Version:** `v1.0`
- **Release Date:** `2026-12-09`
- **AIDaR-BD Readiness Level:** **L4 — Benchmark & Discovery Ready** (`100.0 / 100` automated score via `scripts/validate_and_score.py`)
- **Primary Schema:** `schemas/crop_g2p_v1.schema.json`
- **Records / Source Papers:** **337** provenance-verified QTL and GWAS genetic association records across **3** CC BY 4.0 open-access publications covering Bangladeshi coastal salinity-tolerant rice landraces (*Capsule* and *Horkuch*) and Jashore, Bangladesh wheat blast GWAS evaluations

## 2. Scientific Purpose & BioFM Use Cases

Designed specifically for **DeepBio's Biological Foundation Models for Biology for Bangladesh**, this pilot pairs literature-extracted quantitative crop stress traits (`LOD`, `PVE %`, `p-value`, `additive_effect`) with **genomic bridge fields** (`genome_assembly`, `chromosome`, `position_cm`, `physical_pos_mb`, `marker_name`, `locus_or_qtl_name`, `ncbi_taxon_id`, Plant Trait Ontology `TO:` IDs) to power:
- Fine-tuning and benchmarking plant genomic foundation models on Bangladesh salinity tolerance and wheat blast resistance
- Cross-species synteny and candidate-gene prioritization for climate-resilient breeding (CRISPR / MAS)
- Double-curated SUSL-style gold benchmark creation with Bangladeshi agronomy/biotech fellows

## 3. Source Corpus & Open-Access Licensing

> Discovered via **OpenAlex** (https://developers.openalex.org/) and retrieved via **`paper-finder`** (PMC S3 + OpenAlex). Users are responsible for complying with the terms of use of all external services and the CC BY 4.0 licenses of all original publications below.

| Paper ID | DOI | Title | Year | License | URL | Source Modality | Verified Records |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- | :---: |
| `PMC6692794` | `10.1186/s12284-019-0319-5` | Assessing trait contribution and mapping novel QTL for salinity tolerance using the Bangladeshi rice landrace Capsule | 2019 | CC BY 4.0 | https://doi.org/10.1186/s12284-019-0319-5 | `main.pdf` Table 3 (pp. 9–10) | 27 |
| `PMC9569374` | `10.1038/s41598-022-21737-9` | Salt tolerance QTLs of an endemic rice landrace, Horkuch at seedling and reproductive stages | 2022 | CC BY 4.0 | https://doi.org/10.1038/s41598-022-21737-9 | `MOESM2_ESM.xlsx` (`Table S2` + `Table S5`) + `main.pdf` | 14 |
| `PMC7532450` | `10.1038/s41598-020-72735-8` | Genome-wide association mapping for wheat blast resistance in CIMMYT’s international screening nurseries evaluated in Bolivia and Bangladesh | 2020 | CC BY 4.0 | https://doi.org/10.1038/s41598-020-72735-8 | `MOESM8_ESM.xlsx` (`Table S6`, Jashore 2019) + `main.pdf` | 296 |

## 4. Curation & Provenance Verification Audit

- **Discovery Manifest:** `pilots/track2_crop_resilience_g2p/discovered_sources.json`
- **Retrieval & Decomposition:** DeepMind Science `paper-finder` (`get_papers.py`) + `paper-processing` (`process_paper.py` & `file_parsers.py`)
- **Taxonomic & Trait Ontology Standardization:** EMBL-EBI OLS (`embl-ebi-ols` skill: `NCBITaxon` and Plant Trait Ontology `TO`)
- **Deterministic Provenance Verification:** DeepMind Science `dataset-curator` (`verify_provenance.py`)
  - **Verified Records:** `337 / 337` (`100%`)
  - **Rejected Records:** `0`
  - **Anti-Over-Inclusion Discipline:** Unvetted genome-wide QTL interval gene dumps (`PMC9569374` `MOESM3_ESM.xlsx`, ~6,000 background genes) were intentionally excluded per Willmore et al. (2026) Appendix B rules.

## 5. Files & Reproduction

- **Merged Verified Dataset (JSON + `provenance`):** `curation_outputs/aidar_bd_pilot2_crop_g2p.json`
- **Aggregated Verification Summary:** `curation_outputs/aidar_bd_pilot2_crop_g2p.verification_summary.json`
- **Automated Readiness Report:** `pilots/track2_crop_resilience_g2p/readiness_report.json`
- **Tabular Exports:** `pilots/track2_crop_resilience_g2p/dataset.csv`, `pilots/track2_crop_resilience_g2p/dataset.jsonl`
