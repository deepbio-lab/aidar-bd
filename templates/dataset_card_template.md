# AIDaR-BD Dataset Card: `<DATASET_NAME>`

## 1. Summary

- **Dataset ID:** `<id>`
- **Track:** `<Track 1: Public Health & Biomedical>`
- **Version:** `v1.0`
- **Release Date:** `<YYYY-MM-DD>`
- **AIDaR-BD Readiness Level:** `<L0–L4>` (Automated Score: `<XX>/100`)
- **Primary Schema:** `<schemas/...schema.json>`
- **Records / Source Papers:** `<N_RECORDS>` records across `<N_PAPERS>` open-access publications

## 2. Scientific Purpose & Intended Use

- **Intended uses:** Epidemiological meta-analysis, antimicrobial resistance / outbreak trend modeling, benchmarking scientific AI assistants, university data-science training in Bangladesh.
- **Out-of-scope uses:** Individual clinical diagnosis or patient-level medical decision-making.

## 3. Source Corpus & Open-Access Licensing

> Users are responsible for complying with the licenses and terms of all original open-access publications listed below.

| Paper ID | DOI | Title | Year | License | URL | Records |
| :--- | :--- | :--- | :---: | :--- | :--- | :---: |
| `<PMCID>` | `<DOI>` | `<Title>` | `<YYYY>` | `<License>` | `<URL>` | `<N>` |

## 4. Curation & Provenance Verification Audit

- **Retrieval Source:** `<Europe PMC / OpenAlex / PubMed Central>`
- **Decomposition Tool:** DeepMind Science `paper-processing` (`process_paper.py`)
- **Verification Tool:** DeepMind Science `dataset-curator` (`verify_provenance.py`)
- **Verified Records:** `<N_VERIFIED>`
- **Rejected Records:** `<N_REJECTED>`
- **Ungrounded Field Count:** `<N_UNGROUNDED>`
- **Human Review Status:** `<Pending domain sign-off / Reviewed by ...>`

## 5. Limitations, Biases & Ethical Considerations

- **Publication & hospital bias:** Literature-derived cohorts may over-represent tertiary urban hospitals (e.g., Dhaka) relative to rural upazilas.
- **Methodological heterogeneity:** Studies may use different breakpoint guidelines (CLSI vs. EUCAST) or diagnostic assays; always stratify by `assay_or_method`.
- **Privacy:** Contains exclusively aggregated, published, de-identified measurements from open-access scientific articles.

## 6. Files & Reproduction

- Verified JSON (with full `provenance`): `<path>`
- Tabular CSV export: `<path>`
- JSONL export: `<path>`
- Automated readiness report: `<path>`
