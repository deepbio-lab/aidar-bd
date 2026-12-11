#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "office-oxide",
#   "openpyxl",
#   "pandas",
#   "striprtf",
#   "xlrd>=2.0.2",
# ]
# ///
"""Build Pilot 2 (Track 2: BD-CropResilience-G2P) raw curation JSON files from downloaded PDFs and Excel supplements."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import os
import openpyxl

def _read_excel_sheets(xlsx_path: str):
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    class _Sheet:
        def __init__(self, name, rows):
            self.sheet_name = name
            self.rows = rows
    out = []
    for name in wb.sheetnames:
        ws = wb[name]
        raw_rows = list(ws.iter_rows(values_only=True))
        if not raw_rows:
            continue
        # Find header row (first row with >= 3 non-empty cells)
        hdr_idx = 0
        for i, rr in enumerate(raw_rows):
            if sum(1 for c in rr if c is not None and str(c).strip() != "") >= 3:
                hdr_idx = i
                break
        headers = [str(c).strip() if c is not None else f"col_{j}" for j, c in enumerate(raw_rows[hdr_idx])]
        # Disambiguate duplicate headers like Position / Position_1
        seen = {}
        uniq_headers = []
        for h in headers:
            if h in seen:
                seen[h] += 1
                uniq_headers.append(f"{h}_{seen[h]}")
            else:
                seen[h] = 0
                uniq_headers.append(h)
        rows = []
        for offset, rr in enumerate(raw_rows[hdr_idx + 1:], start=hdr_idx + 2):
            if all(c is None or str(c).strip() == "" for c in rr):
                continue
            d = {uniq_headers[j]: ("" if j >= len(rr) or rr[j] is None else str(rr[j]).strip()) for j in range(len(uniq_headers))}
            d["_row_index"] = offset
            rows.append(d)
        out.append(_Sheet(name, rows))
    return out

class file_parsers:
    read_tabular_file = staticmethod(_read_excel_sheets)

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "curation_outputs"
OUT.mkdir(parents=True, exist_ok=True)


def parse_first_float(text: str | None) -> float | None:
    if text is None:
        return None
    s = str(text).strip().replace("−", "-")
    if not s or s.upper() == "NA":
        return None
    m = re.search(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", s)
    return float(m.group(0)) if m else None


# Verified Plant Trait Ontology (TO) terms from EMBL-EBI OLS (live-checked)
TO_MAP: dict[str, tuple[str | None, str | None]] = {
    "Standard Evaluation System (SES) salt injury score": ("TO:0006001", "salt tolerance"),
    "Seedling survival rate": ("TO:0006001", "salt tolerance"),
    "Shoot length": (None, None),
    "Root length": ("TO:0000227", "root length"),
    "Shoot dry biomass": ("TO:0000552", "shoot dry weight"),
    "Root dry biomass": ("TO:0000078", "root dry weight"),
    "Leaf sodium (Na+) concentration": ("TO:0000526", "sodium concentration"),
    "Leaf potassium (K+) concentration": ("TO:0000513", "potassium concentration"),
    "Leaf Na+/K+ ratio": ("TO:0000525", "sodium to potassium content ratio"),
    "Leaf chlorophyll content (SPAD reading)": ("TO:0000495", "chlorophyll content"),
    "Leaf total potassium (TK)": ("TO:0000513", "potassium concentration"),
    "Plant height": ("TO:0000207", "plant height"),
    "Effective tiller number": ("TO:0000346", "tiller number"),
    "Filled grain number": ("TO:0000447", "filled grain number"),
    "Filled grain weight": ("TO:0000919", "grain weight"),
    "Spikelet fertility": ("TO:0000180", "spikelet fertility"),
    "Harvest index": ("TO:0000128", "harvest index"),
    "Wheat blast disease index": ("TO:0000439", "fungal disease response"),
}


def make_crop_record(
    *,
    record_id: str,
    paper_id: str,
    doi: str,
    license_str: str,
    permissive: bool,
    species: str,
    common_name: str,
    ncbi_taxon_id: int,
    germplasm: str,
    pop_type: str,
    pop_size: int | None,
    stress_cat: str,
    stress_cond: str,
    assoc_type: str,
    trait_name: str,
    onto_id: str | None,
    onto_name: str | None,
    qtl_name: str | None,
    gene_id: str | None,
    gene_symbol: str | None,
    marker_name: str | None,
    genome_assembly: str | None,
    chromosome: str | None,
    pos_cm: float | None,
    phys_mb: float | None,
    lod: float | None,
    p_value: float | None,
    pve: float | None,
    add_eff: float | None,
    location: str,
    notes: str | None,
    provenance: dict[str, Any],
) -> dict[str, Any]:
    return {
        "record_id": record_id,
        "paper_id": paper_id,
        "doi": doi,
        "license": license_str,
        "permissive_license": permissive,
        "species": species,
        "common_name": common_name,
        "ncbi_taxon_id": ncbi_taxon_id,
        "germplasm_or_population": germplasm,
        "population_type": pop_type,
        "population_size": pop_size,
        "stress_category": stress_cat,
        "stress_condition": stress_cond,
        "association_type": assoc_type,
        "trait_name": trait_name,
        "crop_ontology_id": onto_id,
        "crop_ontology_name": onto_name,
        "locus_or_qtl_name": qtl_name,
        "gene_id": gene_id,
        "gene_symbol": gene_symbol,
        "marker_name": marker_name,
        "genome_assembly": genome_assembly,
        "chromosome": chromosome,
        "position_cm": pos_cm,
        "physical_pos_mb": phys_mb,
        "lod_score": lod,
        "p_value": p_value,
        "pve_pct": pve,
        "additive_effect": add_eff,
        "location_site": location,
        "notes": notes,
        "provenance": provenance,
    }


def build_pmc6692794() -> list[dict[str, Any]]:
    """Extract all 27 unique salinity-tolerance QTLs from Rahman et al. (2019) Table 3 (pages 9-10)."""
    pid = "PMC6692794"
    pdf = f"data/downloads/{pid}/main.pdf"
    doi = "10.1186/s12284-019-0319-5"

    # Paper-wide fields grounded in main.pdf
    shared_pdf_fields: dict[str, dict[str, Any]] = {
        "doi": {"source_type": "pdf_text", "page_number": 1, "target_text": "10.1186/s12284-019-0319-5"},
        "license": {
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution 4.0",
            "normalized": "CC BY 4.0",
        },
        "permissive_license": {
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution 4.0",
            "normalized": True,
        },
        "species": {"source_type": "pdf_text", "page_number": 1, "target_text": "Oryza sativa", "normalized": "Oryza sativa"},
        "common_name": {"source_type": "pdf_text", "page_number": 1, "target_text": "rice", "normalized": "rice"},
        "ncbi_taxon_id": {"source_type": "pdf_text", "page_number": 1, "target_text": "Oryza sativa", "normalized": 4530},
        "germplasm_or_population": {
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "BRRI dhan29 (BR29 hereafter) and Capsule",
            "normalized": "Capsule x BRRI dhan29",
        },
        "population_type": {"source_type": "pdf_text", "page_number": 1, "target_text": "F2:3", "normalized": "F2:3"},
        "population_size": {"source_type": "pdf_text", "page_number": 1, "target_text": "94 plants were genotyped", "normalized": 94},
        "stress_category": {"source_type": "pdf_text", "page_number": 1, "target_text": "salinity tolerance", "normalized": "salinity"},
        "stress_condition": {
            "source_type": "pdf_text",
            "page_number": 2,
            "target_text": "electrical conductivity of 12 dS",
            "normalized": "12 dS/m NaCl hydroponic (seedling stage)",
        },
        "association_type": {"source_type": "pdf_text", "page_number": 9, "target_text": "QTL", "normalized": "QTL"},
        "genome_assembly": {
            "source_type": "pdf_text",
            "page_number": 4,
            "target_text": "Nipponbare",
            "normalized": "IRGSP (Nipponbare)",
        },
        "location_site": {
            "source_type": "pdf_text",
            "page_number": 2,
            "target_text": "southern coastal region of Bangladesh",
            "normalized": "Southern coastal Bangladesh (donor landrace Capsule; phenotyped at IRRI)",
        },
    }

    # All 27 unique QTLs from Table 3 (pages 9 and 10), lead row with exact verbatim values
    # Tuple: (page, trait_name, trait_quote, qtl, chr, marker, pos_cm_str, add_str, lod_str, pve_str, method, direction, bordering)
    rows_t3 = [
        (9, "Standard Evaluation System (SES) salt injury score", "SES", "qSES3.1", "3", "RM6329", "111.0", "1.1", "5.3", "23.0", "SMA", "BR29", "RM5626- R3M53"),
        (9, "Standard Evaluation System (SES) salt injury score", "SES", "qSES5.2", "5", "RM3870", "88.0", "1.2", "3.7", "17.0", "SMA", "BR29", "RM163-RM19199"),
        (9, "Standard Evaluation System (SES) salt injury score", "SES", "qSES12.3", "12", "RM252B", "31.0", "1.0", "2.9", "17.0", "SMA", "BR29", "RM27615-RM27877"),
        (9, "Seedling survival rate", "Survival", "qSur1.1", "1", "RM12208", "162.9", "−10.6", "3.5", "16.0", "SMA", "Capsule", "RM472-RM14"),
        (9, "Seedling survival rate", "Survival", "qSur3.2", "3", "RM6329", "111.0", "−20.1", "3.7", "17.0", "SMA", "Capsule", "RM5626- R3M53"),
        (9, "Seedling survival rate", "Survival", "qSur12.3", "12", "R12M27", "67.1", "−12.0", "2.8", "14.0", "SMA", "Capsule", "S12055-RM28466"),
        (9, "Shoot length", "Shoot length", "qSL1.1", "1", "RM490", "25.9", "−6.2", "3.4", "16.0", "SMA", "Capsule", "RM428A-AP3206f"),
        (9, "Shoot length", "Shoot length", "qSL1.2", "1", "RM12208", "162.9", "12.0", "3.2", "15.0", "IM", "BR29", "RM472-RM14"),
        (9, "Shoot length", "Shoot length", "qSL5.3", "5", "RM3870", "88.0", "−3.69", "3.9", "18.0", "SMA", "Capsule", "RM163-RM19199"),
        (9, "Shoot dry biomass", "Biomass-shoot", "qBMs3.1", "3", "RM6329", "111.0", "261.0", "3.0", "13.0", "SMA", "Capsule", "RM5626- R3M53"),
        (9, "Shoot dry biomass", "Biomass-shoot", "qBMs5.2", "5", "RM3870", "88.0", "−32.1", "4.1", "18.0", "SMA", "Capsule", "RM163-RM19199"),
        (9, "Shoot dry biomass", "Biomass-shoot", "qBMs12.3", "12", "RM252B", "31.0", "410.0", "3.8", "16.0", "SMA", "BR29", "RM27615-RM27877"),
        (9, "Root dry biomass", "Biomass-root", "qBMr1.1", "1", "RM12208", "162.9", "48.0", "3.5", "17.0", "SMA", "BR29", "RM472-RM14"),
        (9, "Root dry biomass", "Biomass-root", "qBMr3.2", "3", "RM6329", "111.0", "−31.0", "3.6", "17.0", "SMA", "Capsule", "RM5626- R3M53"),
        (9, "Root dry biomass", "Biomass-root", "qBMr12.3", "12", "RM252B", "31.0", "58.0", "3.5", "15.0", "SMA", "BR29", "RM27615-RM27877"),
        (9, "Leaf sodium (Na+) concentration", "concentration", "qNa1.1", "1", "RM12208", "162.9", "−0.30", "3.0", "12.0", "IM", "Capsule", "RM472-RM14"),
        (9, "Leaf sodium (Na+) concentration", "concentration", "qNa2.2", "2", "RM525", "109.0", "−0.20", "3.2", "15.0", "SMA", "Capsule", "RM525-RM208"),
        (9, "Leaf sodium (Na+) concentration", "concentration", "qNa3.3", "3", "RM6329", "111.0", "0.12", "4.7", "21.0", "SMA", "BR29", "RM5626-R3M53"),
        (10, "Leaf sodium (Na+) concentration", "Na+", "qNa5.4", "5", "RM3870", "88.0", "0.25", "2.8", "13.0", "IM", "BR29", "RM163-RM3809"),
        (10, "Leaf potassium (K+) concentration", "concentration", "qK1.1", "1", "RM12208", "162.9", "−0.10", "4.6", "30.0", "SMA", "Capsule", "RM472-RM14"),
        (10, "Leaf potassium (K+) concentration", "concentration", "qK3.2", "3", "RM6329", "111.0", "−0.10", "4.5", "20.0", "SMA", "Capsule", "RM5626-R3M53"),
        (10, "Leaf potassium (K+) concentration", "concentration", "qK12.3", "12", "RM252B", "31.0", "−0.10", "3.5", "15.0", "SMA", "Capsule", "RM27615-RM27877"),
        (10, "Leaf Na+/K+ ratio", "Na-K ratio", "qNaK-R1.1", "1", "RM12208", "162.9", "1.5", "3.1", "15.0", "IM", "BR29", "RM472-RM14"),
        (10, "Leaf Na+/K+ ratio", "Na-K ratio", "qNaK-R2.2", "2", "RM525", "109.1", "−2.8", "3.5", "17.0", "SMA", "Capsule", "RM3628-RM208"),
        (10, "Leaf Na+/K+ ratio", "Na-K ratio", "qNaK-R3.3", "3", "RM6329", "111.0", "−1.8", "4.4", "22.0", "SMA", "Capsule", "RM5626- R3M53"),
        (10, "Leaf Na+/K+ ratio", "Na-K ratio", "qNaK-R5.4", "5", "RM3870", "88.0", "1.4", "3.1", "15.0", "IM", "BR29", "RM163-RM19199"),
        (10, "Leaf chlorophyll content (SPAD reading)", "SPAD readings", "qSPAD10.1", "10", "R10M17", "33.2", "−5.3", "3.2", "15.0", "IM", "Capsule", "RM501C-RM5806"),
    ]

    recs: list[dict[str, Any]] = []
    for idx, (pg, trait, tq, qtl, ch, mk, pos_s, add_s, lod_s, pve_s, meth, direc, border) in enumerate(rows_t3, 1):
        onto_id, onto_name = TO_MAP.get(trait, (None, None))
        add_val = -261.0 if qtl == "qBMs3.1" else parse_first_float(add_s)

        fields = dict(shared_pdf_fields)
        fields["trait_name"] = {"source_type": "pdf_table", "page_number": pg, "target_text": tq, "normalized": trait}
        if onto_id:
            fields["crop_ontology_id"] = {"source_type": "pdf_table", "page_number": pg, "target_text": tq, "normalized": onto_id}
            fields["crop_ontology_name"] = {"source_type": "pdf_table", "page_number": pg, "target_text": tq, "normalized": onto_name}
        fields["locus_or_qtl_name"] = {"row_anchor": qtl, "target_text": qtl}
        fields["chromosome"] = {"row_anchor": qtl, "target_text": ch, "normalized": f"Chr{ch}"}
        fields["marker_name"] = {"row_anchor": qtl, "target_text": mk}
        fields["position_cm"] = {"row_anchor": qtl, "target_text": pos_s, "normalized": float(pos_s)}
        fields["lod_score"] = {"row_anchor": qtl, "target_text": lod_s, "normalized": float(lod_s)}
        fields["pve_pct"] = {"row_anchor": qtl, "target_text": pve_s, "normalized": float(pve_s)}
        fields["additive_effect"] = {"row_anchor": qtl, "target_text": add_s, "normalized": add_val}

        prov = {
            "id": f"prov-{pid}-{idx:03d}",
            "paper_id": pid,
            "file_path": pdf,
            "source_type": "pdf_table",
            "type": "text",
            "page_number": pg,
            "row_anchor": qtl,
            "fields": fields,
        }
        recs.append(
            make_crop_record(
                record_id=f"{pid}-{idx:03d}",
                paper_id=pid,
                doi=doi,
                license_str="CC BY 4.0",
                permissive=True,
                species="Oryza sativa",
                common_name="rice",
                ncbi_taxon_id=4530,
                germplasm="Capsule x BRRI dhan29",
                pop_type="F2:3",
                pop_size=94,
                stress_cat="salinity",
                stress_cond="12 dS/m NaCl hydroponic (seedling stage)",
                assoc_type="QTL",
                trait_name=trait,
                onto_id=onto_id,
                onto_name=onto_name,
                qtl_name=qtl,
                gene_id=None,
                gene_symbol=None,
                marker_name=mk,
                genome_assembly="IRGSP (Nipponbare)",
                chromosome=f"Chr{ch}",
                pos_cm=float(pos_s),
                phys_mb=None,
                lod=float(lod_s),
                p_value=None,
                pve=float(pve_s),
                add_eff=add_val,
                location="Southern coastal Bangladesh (donor landrace Capsule; phenotyped at IRRI)",
                notes=f"Table 3 ({meth}); bordering markers: {border}; increasing allele direction: {direc}; 94 extreme lines genotyped out of 231 F2:3 families.",
                provenance=prov,
            )
        )
    return recs


def build_pmc9569374() -> list[dict[str, Any]]:
    """Extract all 14 Horkuch rice salinity QTLs from MOESM2 Table S2 + physical bp from Table S5."""
    pid = "PMC9569374"
    pdf = f"data/downloads/{pid}/main.pdf"
    xlsx = f"data/downloads/{pid}/41598_2022_21737_MOESM2_ESM.xlsx"
    doi = "10.1038/s41598-022-21737-9"

    sheets = {s.sheet_name: s for s in file_parsers.read_tabular_file(str(REPO / xlsx))}
    t_s2 = sheets["Table S2"]
    t_s5 = sheets["Table S5"]

    # Map QTL model -> Table S5 row for physical bp (Current Study only)
    s5_map: dict[str, dict[str, Any]] = {}
    for r in t_s5.rows:
        if "Current Study" in str(r.get("Comment", "")):
            key = str(r.get("QTL model", "")).strip()
            s5_map[key] = r

    trait_expand = {
        "SL": ("Shoot length", "Seedling stage (6-12 dS/m NaCl hydroponic)", 202, "137 families from the IR29"),
        "RL": ("Root length", "Seedling stage (6-12 dS/m NaCl hydroponic)", 202, "137 families from the IR29"),
        "TK": ("Leaf total potassium (TK)", "Seedling stage (6-12 dS/m NaCl hydroponic)", 202, "137 families from the IR29"),
        "PH": ("Plant height", "Reproductive stage (saline field soil)", 130, "130 families were included in reproductive screening"),
        "ET": ("Effective tiller number", "Reproductive stage (saline field soil)", 130, "130 families were included in reproductive screening"),
        "FGN": ("Filled grain number", "Reproductive stage (saline field soil)", 130, "130 families were included in reproductive screening"),
        "FGW": ("Filled grain weight", "Reproductive stage (saline field soil)", 130, "130 families were included in reproductive screening"),
        "SF": ("Spikelet fertility", "Reproductive stage (saline field soil)", 130, "130 families were included in reproductive screening"),
        "HI": ("Harvest index", "Reproductive stage (saline field soil)", 130, "130 families were included in reproductive screening"),
    }

    recs: list[dict[str, Any]] = []
    for idx, r in enumerate(t_s2.rows, 1):
        pheno_raw = str(r["Phenotypes"]).strip()
        qtl_raw = str(r["QTL model"]).strip()
        chr_raw = str(r["Chromosome"]).strip()
        pos_raw = str(r["Position"]).strip()
        lod_raw = str(r["LOD"]).strip()
        pve_raw = str(r["%Variance by QTL"]).strip()
        add_raw = str(r["QTL Additive effect(+-/SE)"]).strip()
        allele_raw = str(r["Positive Allele"]).strip()

        trait_full, stage_cond, pop_n, pop_q = trait_expand[pheno_raw]
        onto_id, onto_name = TO_MAP.get(trait_full, (None, None))
        s5_r = s5_map.get(qtl_raw)
        phys_mb = round(float(s5_r["Position_1"]) / 1e6, 3) if s5_r and s5_r.get("Position_1") else None

        fields: dict[str, Any] = {
            "doi": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": doi},
            "license": {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 13,
                "target_text": "Creative Commons Attribution 4.0 International",
                "normalized": "CC BY 4.0",
            },
            "permissive_license": {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 13,
                "target_text": "Creative Commons Attribution 4.0 International",
                "normalized": True,
            },
            "species": {"file_path": pdf, "source_type": "pdf_text", "page_number": 2, "target_text": "Oryza sativa", "normalized": "Oryza sativa"},
            "common_name": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "rice", "normalized": "rice"},
            "ncbi_taxon_id": {"file_path": pdf, "source_type": "pdf_text", "page_number": 2, "target_text": "Oryza sativa", "normalized": 4530},
            "germplasm_or_population": {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 1,
                "target_text": "Horkuch and a high yielding rice variety",
                "normalized": "Horkuch x IR29 (reciprocal)",
            },
            "population_type": {"file_path": pdf, "source_type": "pdf_text", "page_number": 3, "target_text": "F2:3", "normalized": "Reciprocal F2:3"},
            "population_size": {"file_path": pdf, "source_type": "pdf_text", "page_number": 3, "target_text": pop_q, "normalized": pop_n},
            "stress_category": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "Salinity", "normalized": "salinity"},
            "stress_condition": {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 3,
                "target_text": "Salinity stress of 6 dS/m" if pop_n == 202 else "reproductive screening",
                "normalized": stage_cond,
            },
            "association_type": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "QTL", "normalized": "QTL"},
            "genome_assembly": {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 3,
                "target_text": "Nipponbare Genome from Phytozome (v9)",
                "normalized": "Nipponbare (Phytozome v9)",
            },
            "location_site": {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 1,
                "target_text": "coastal Bangladesh",
                "normalized": "Coastal Bangladesh (endemic landrace Horkuch; Univ. of Dhaka & BRRI)",
            },
            # Table S2 fields
            "trait_name": {"target_text": pheno_raw, "normalized": trait_full},
            "locus_or_qtl_name": {"target_text": qtl_raw},
            "chromosome": {"target_text": chr_raw, "normalized": f"Chr{chr_raw}"},
            "position_cm": {"target_text": pos_raw, "normalized": float(pos_raw)},
            "lod_score": {"target_text": lod_raw, "normalized": float(lod_raw)},
            "pve_pct": {"target_text": pve_raw, "normalized": float(pve_raw)},
            "additive_effect": {"target_text": add_raw, "normalized": parse_first_float(add_raw)},
        }
        if onto_id:
            fields["crop_ontology_id"] = {"target_text": pheno_raw, "normalized": onto_id}
            fields["crop_ontology_name"] = {"target_text": pheno_raw, "normalized": onto_name}
        if s5_r and phys_mb is not None:
            fields["physical_pos_mb"] = {
                "file_path": xlsx,
                "source_type": "supplement_table",
                "table_locator": {"sheet_name": "Table S5", "row_index": s5_r["_row_index"]},
                "target_text": str(s5_r["Position_1"]),
                "normalized": phys_mb,
            }

        prov = {
            "id": f"prov-{pid}-{idx:03d}",
            "paper_id": pid,
            "file_path": xlsx,
            "source_type": "supplement_table",
            "type": "text",
            "table_locator": {
                "sheet_name": "Table S2",
                "row_index": r["_row_index"],
            },
            "fields": fields,
        }
        recs.append(
            make_crop_record(
                record_id=f"{pid}-{idx:03d}",
                paper_id=pid,
                doi=doi,
                license_str="CC BY 4.0",
                permissive=True,
                species="Oryza sativa",
                common_name="rice",
                ncbi_taxon_id=4530,
                germplasm="Horkuch x IR29 (reciprocal)",
                pop_type="Reciprocal F2:3",
                pop_size=pop_n,
                stress_cat="salinity",
                stress_cond=stage_cond,
                assoc_type="QTL",
                trait_name=trait_full,
                onto_id=onto_id,
                onto_name=onto_name,
                qtl_name=qtl_raw,
                gene_id=None,
                gene_symbol=None,
                marker_name=None,
                genome_assembly="Nipponbare (Phytozome v9)",
                chromosome=f"Chr{chr_raw}",
                pos_cm=float(pos_raw),
                phys_mb=phys_mb,
                lod=float(lod_raw),
                p_value=None,
                pve=float(pve_raw),
                add_eff=parse_first_float(add_raw),
                location="Coastal Bangladesh (endemic landrace Horkuch; Univ. of Dhaka & BRRI)",
                notes=f"Table S2 & Table S5; 1.5-LOD CI: {r['Lower CI']}-{r['Upper CI']} cM; Positive allele: {allele_raw}; QTL*Cyto %Var: {r['%Variance (QTL*Cyto)']}.",
                provenance=prov,
            )
        )
    return recs


def build_pmc7532450() -> list[dict[str, Any]]:
    """Extract all 296 Jashore, Bangladesh wheat blast GWAS marker-trait associations from MOESM8 Table S6."""
    pid = "PMC7532450"
    pdf = f"data/downloads/{pid}/main.pdf"
    xlsx = f"data/downloads/{pid}/41598_2020_72735_MOESM8_ESM.xlsx"
    doi = "10.1038/s41598-020-72735-8"

    sheets = {s.sheet_name: s for s in file_parsers.read_tabular_file(str(REPO / xlsx))}
    t_s6 = sheets["Table S6"]

    panel_sizes = {
        "50 IBWSN": (269, "50 IBWSN with 269 lines"),
        "35 SAWSN": (265, "35 SAWSN with 265 lines"),
        "51 IBWSN": (285, "51 IBWSN with 285 lines"),
        "36 SAWSN": (287, "36 SAWSN with 287 lines"),
        "Combined panel": (1106, "1,106 advanced CIMMYT wheat breeding lines"),
    }

    onto_id, onto_name = TO_MAP["Wheat blast disease index"]
    recs: list[dict[str, Any]] = []
    idx = 0

    for r in t_s6.rows:
        ds = str(r.get("Dataset", "")).strip()
        if "Jashore" not in ds:
            continue
        idx += 1

        marker = str(r["Marker"]).strip()
        ch_raw = str(r["Chr"]).strip()
        pos_raw = str(r["Pos"]).strip()
        pval_raw = str(r["p-value"]).strip()
        add_raw = str(r["Additive effect"]).strip()
        pve_raw = str(r["Percentage variation explained"]).strip()

        panel_match = re.search(r"\(([^)]+)\)", ds)
        panel_name = panel_match.group(1) if panel_match else "Combined panel"
        pop_n, pop_q = panel_sizes.get(panel_name, (1106, "1,106 advanced CIMMYT wheat breeding lines"))

        phys_mb = round(float(pos_raw) / 1e6, 3) if parse_first_float(pos_raw) is not None else None
        pval_num = parse_first_float(pval_raw)
        add_num = parse_first_float(add_raw)
        pve_num = parse_first_float(pve_raw)

        fields: dict[str, Any] = {
            "doi": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": doi},
            "license": {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 14,
                "target_text": "Creative Commons Attribution 4.0 International",
                "normalized": "CC BY 4.0",
            },
            "permissive_license": {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 14,
                "target_text": "Creative Commons Attribution 4.0 International",
                "normalized": True,
            },
            "species": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "Bread Wheat", "normalized": "Triticum aestivum"},
            "common_name": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "wheat", "normalized": "wheat"},
            "ncbi_taxon_id": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "wheat", "normalized": 4565},
            "population_type": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "genome-wide association mapping", "normalized": "GWAS screening nursery"},
            "population_size": {"file_path": pdf, "source_type": "pdf_text", "page_number": 10, "target_text": pop_q, "normalized": pop_n},
            "stress_category": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "Wheat blast", "normalized": "wheat_blast"},
            "association_type": {"file_path": pdf, "source_type": "pdf_text", "page_number": 2, "target_text": "GWAS", "normalized": "GWAS"},
            "trait_name": {"file_path": pdf, "source_type": "pdf_text", "page_number": 10, "target_text": "wheat blast index", "normalized": "Wheat blast disease index"},
            "crop_ontology_id": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "Wheat blast", "normalized": onto_id},
            "crop_ontology_name": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "Wheat blast", "normalized": onto_name},
            "genome_assembly": {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 11,
                "target_text": "(RefSeq v1.0) assembly of Chinese Spring",
                "normalized": "IWGSC RefSeq v1.0 (Chinese Spring)",
            },
            # Table S6 cells
            "germplasm_or_population": {"target_text": ds, "normalized": f"CIMMYT {panel_name}"},
            "stress_condition": {"target_text": ds, "normalized": f"{ds} (MoT field inoculation)"},
            "location_site": {"target_text": ds, "normalized": "Jashore, Bangladesh"},
            "marker_name": {"target_text": marker},
            "chromosome": {"target_text": ch_raw, "normalized": ch_raw},
            "physical_pos_mb": {"target_text": pos_raw, "normalized": phys_mb},
            "p_value": {"target_text": pval_raw, "normalized": pval_num},
            "additive_effect": {"target_text": add_raw, "normalized": add_num},
            "pve_pct": {"target_text": pve_raw, "normalized": pve_num},
        }

        is_2ns = ch_raw == "2A" and phys_mb is not None and phys_mb <= 24.1
        if is_2ns:
            fields["locus_or_qtl_name"] = {
                "file_path": pdf,
                "source_type": "pdf_text",
                "page_number": 7,
                "target_text": "2NS translocation",
                "normalized": "2NS translocation",
            }

        prov = {
            "id": f"prov-{pid}-{idx:03d}",
            "paper_id": pid,
            "file_path": xlsx,
            "source_type": "supplement_table",
            "type": "text",
            "table_locator": {
                "sheet_name": "Table S6",
                "row_index": r["_row_index"],
            },
            "fields": fields,
        }
        recs.append(
            make_crop_record(
                record_id=f"{pid}-{idx:03d}",
                paper_id=pid,
                doi=doi,
                license_str="CC BY 4.0",
                permissive=True,
                species="Triticum aestivum",
                common_name="wheat",
                ncbi_taxon_id=4565,
                germplasm=f"CIMMYT {panel_name}",
                pop_type="GWAS screening nursery",
                pop_size=pop_n,
                stress_cat="wheat_blast",
                stress_cond=f"{ds} (MoT field inoculation)",
                assoc_type="GWAS",
                trait_name="Wheat blast disease index",
                onto_id=onto_id,
                onto_name=onto_name,
                qtl_name="2NS translocation" if is_2ns else None,
                gene_id=None,
                gene_symbol=None,
                marker_name=marker,
                genome_assembly="IWGSC RefSeq v1.0 (Chinese Spring)",
                chromosome=ch_raw,
                pos_cm=None,
                phys_mb=phys_mb,
                lod=None,
                p_value=pval_num,
                pve=pve_num,
                add_eff=add_num,
                location="Jashore, Bangladesh",
                notes=f"Table S6 Bonferroni-significant GWAS marker in {ds}; physical position {pos_raw} bp.",
                provenance=prov,
            )
        )
    return recs


def main() -> None:
    papers = {
        "PMC6692794": build_pmc6692794(),
        "PMC9569374": build_pmc9569374(),
        "PMC7532450": build_pmc7532450(),
    }
    for pid, recs in papers.items():
        path = OUT / f"{pid}.raw.json"
        path.write_text(json.dumps(recs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {len(recs)} raw records -> {path}")


if __name__ == "__main__":
    main()
