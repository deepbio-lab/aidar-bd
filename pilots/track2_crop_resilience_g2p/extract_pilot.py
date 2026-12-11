#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "openpyxl",
#   "pandas",
#   "pymupdf",
# ]
# ///
"""Build Pilot 2 (Track 2: BD-CropResilience-G2P) raw curation JSON files from downloaded PDFs and Excel supplements."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import argparse
import os
import openpyxl
import pymupdf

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
    "Wheat spot blotch disease severity": ("TO:0020053", "wheat spot blotch disease response"),
    "Grain arsenic concentration": ("TO:0006054", "arsenic content trait"),
    "Shoot arsenic concentration": ("TO:1000052", "shoot system arsenic content"),
    "Grain yield": ("TO:0000396", "grain yield trait"),
    "Flowering time": ("TO:0002616", "flowering time trait"),
    "Chlorophyll a content": ("TO:0000293", "chlorophyll a content"),
    "Chlorophyll b content": ("TO:0000295", "chlorophyll b content"),
    "Shoot weight": ("TO:0000568", "shoot axis weight"),
    "Root weight": ("TO:0000279", "root weight"),
    "Root thickness": ("TO:0000306", "root thickness"),
    "Shoot thickness": ("TO:0000339", "stem thickness"),
    "Unfilled spikelet number": ("TO:0000028", "unfilled grain number"),
    "Percent filled spikelets": ("TO:0000180", "spikelet fertility"),
    "Relative shoot biomass": ("TO:0000552", "shoot dry weight"),
    "Relative root biomass": ("TO:0000078", "root dry weight"),
    "Relative total biomass": ("TO:0000457", "biomass yield"),
    "Relative shoot length": (None, None),
    "Relative root length": ("TO:0000227", "root length"),
    "Relative tiller number": ("TO:0000346", "tiller number"),
    "Root potassium (K+) concentration": ("TO:0000513", "potassium concentration"),
    "Root sodium (Na+) concentration": ("TO:0000526", "sodium concentration"),
    "Shoot potassium (K+) concentration": ("TO:0000513", "potassium concentration"),
    "Shoot sodium (Na+) concentration": ("TO:0000526", "sodium concentration"),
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


def build_pmc8570475() -> list[dict[str, Any]]:
    """Extract all gene-mapped salinity GWAS associations from Alam et al. (2021) Supplementary Table 8 (pone.0259456.s016.xlsx)."""
    pid = "PMC8570475"
    pdf = f"data/downloads/{pid}/main.pdf"
    xlsx = f"data/downloads/{pid}/pone.0259456.s016.xlsx"
    doi = "10.1371/journal.pone.0259456"

    sheets = {s.sheet_name: s for s in file_parsers.read_tabular_file(str(REPO / xlsx))}
    ws = sheets["Sheet1"]

    trait_map = {
        "Chlorophyll_A": "Chlorophyll a content",
        "Chlorophyll_B": "Chlorophyll b content",
        "Lost_Chlorophyll_B": "Chlorophyll b content",
        "Stress_Chlorophyll_A": "Chlorophyll a content",
        "Stress_Chlorophyll_B": "Chlorophyll b content",
        "Lost_Shoot_length": "Shoot length",
        "Stress_Shoot_length": "Shoot length",
        "Lost_Root_length": "Root length",
        "Stress_Root_length": "Root length",
        "Lost_Root_thickness": "Root thickness",
        "Root_thickness": "Root thickness",
        "Stress_Root_thickness": "Root thickness",
        "Lost_Shoot_thickness": "Shoot thickness",
        "Shoot_thickness": "Shoot thickness",
        "Stress_Shoot_thickness": "Shoot thickness",
        "Lost_Root_weight": "Root weight",
        "Root_weight": "Root weight",
        "Lost_Shoot_weight": "Shoot weight",
        "Stress_Shoot_weight": "Shoot weight",
        "Shoot_K..": "Shoot potassium (K+) concentration",
        "Stress_Shoot_K..": "Shoot potassium (K+) concentration",
        "Root_K..": "Root potassium (K+) concentration",
        "Stress_Root_K..": "Root potassium (K+) concentration",
        "Shoot_Na..": "Shoot sodium (Na+) concentration",
        "Stress_Root_Na..": "Root sodium (Na+) concentration",
        "SES": "Standard Evaluation System (SES) salt injury score",
    }

    shared_pdf: dict[str, Any] = {
        "doi": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": doi},
        "license": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution License",
            "normalized": "CC BY 4.0",
        },
        "permissive_license": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution License",
            "normalized": True,
        },
        "species": {"file_path": pdf, "source_type": "pdf_text", "page_number": 4, "target_text": "Oryza sativa", "normalized": "Oryza sativa"},
        "common_name": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "rice", "normalized": "rice"},
        "ncbi_taxon_id": {"file_path": pdf, "source_type": "pdf_text", "page_number": 4, "target_text": "Oryza sativa", "normalized": 4530},
        "population_type": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "genome-wide association studies", "normalized": "Landrace GWAS panel"},
        "population_size": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "176 rice landraces from Bangladesh", "normalized": 176},
        "stress_category": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "salinity tolerance", "normalized": "salinity"},
        "stress_condition": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 3,
            "target_text": "starting from 4dS/m up to 12dS/m",
            "normalized": "4 to 12 dS/m NaCl hydroponic (seedling stage)",
        },
        "association_type": {"file_path": pdf, "source_type": "pdf_text", "page_number": 4, "target_text": "GWAS", "normalized": "GWAS"},
        "genome_assembly": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 4,
            "target_text": "IRGSP 1.0",
            "normalized": "IRGSP-1.0",
        },
        "location_site": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "University of Dhaka, Dhaka, Bangladesh",
            "normalized": "Dhaka, Bangladesh (176 Bangladeshi rice landraces; Univ. of Dhaka)",
        },
    }

    recs: list[dict[str, Any]] = []
    idx = 0
    for r in ws.rows:
        ch_raw = str(r.get("Chromosome", "")).strip()
        pos_raw = str(r.get("Position", "")).strip()
        locus_id = str(r.get("Locus_ID", "")).strip()
        gwas_file = str(r.get("GWAS file", "")).strip()
        pval_raw = str(r.get("P value", "")).strip()
        pop_raw = str(r.get("Population", "")).strip()
        desig_raw = str(r.get("Designation", "")).strip()
        if not ch_raw or not pos_raw or not locus_id or not gwas_file:
            continue
        pos_num = parse_first_float(pos_raw)
        pval_num = parse_first_float(pval_raw)
        if pos_num is None or pval_num is None:
            continue

        idx += 1
        m_trait = re.sub(r"^GAPIT\.Blink\.", "", gwas_file)
        m_trait = re.sub(r"\.GWAS\.Results\.csv$", "", m_trait)
        trait_full = trait_map.get(m_trait, m_trait.replace("_", " "))
        onto_id, onto_name = TO_MAP.get(trait_full, (None, None))
        phys_mb = round(pos_num / 1e6, 6)
        ch_clean = str(int(float(ch_raw))) if ch_raw.replace(".", "", 1).isdigit() else ch_raw
        marker = f"Chr{ch_clean}_{int(pos_num)}"

        sym_raw = str(r.get("CGSNL Gene Symbol", "") or "").strip()
        if not sym_raw or sym_raw == "_":
            sym_raw = str(r.get("RAP-DB Gene Symbol Synonym(s)", "") or "").strip()
        sym_clean = sym_raw.split(",")[0].strip() if sym_raw and sym_raw != "_" else None
        desc = str(r.get("Description", "") or "").strip()

        fields = dict(shared_pdf)
        fields["germplasm_or_population"] = {
            "target_text": pop_raw,
            "normalized": f"176 Bangladesh rice landraces ({pop_raw} panel)",
        }
        fields["trait_name"] = {"target_text": gwas_file, "normalized": trait_full}
        if onto_id:
            fields["crop_ontology_id"] = {"target_text": gwas_file, "normalized": onto_id}
            fields["crop_ontology_name"] = {"target_text": gwas_file, "normalized": onto_name}
        fields["gene_id"] = {"target_text": locus_id}
        if sym_clean:
            fields["gene_symbol"] = {"target_text": sym_raw, "normalized": sym_clean}
        fields["chromosome"] = {"target_text": ch_raw, "normalized": f"Chr{ch_clean}"}
        fields["physical_pos_mb"] = {"target_text": pos_raw, "normalized": phys_mb}
        fields["marker_name"] = {"target_text": pos_raw, "normalized": marker}
        fields["p_value"] = {"target_text": pval_raw, "normalized": pval_num}

        prov = {
            "id": f"prov-{pid}-{idx:03d}",
            "paper_id": pid,
            "file_path": xlsx,
            "source_type": "supplement_table",
            "type": "text",
            "table_locator": {"sheet_name": "Sheet1", "row_index": r["_row_index"]},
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
                germplasm=f"176 Bangladesh rice landraces ({pop_raw} panel)",
                pop_type="Landrace GWAS panel",
                pop_size=176,
                stress_cat="salinity",
                stress_cond="4 to 12 dS/m NaCl hydroponic (seedling stage)",
                assoc_type="GWAS",
                trait_name=trait_full,
                onto_id=onto_id,
                onto_name=onto_name,
                qtl_name=None,
                gene_id=locus_id,
                gene_symbol=sym_clean,
                marker_name=marker,
                genome_assembly="IRGSP-1.0",
                chromosome=f"Chr{ch_clean}",
                pos_cm=None,
                phys_mb=phys_mb,
                lod=None,
                p_value=pval_num,
                pve=None,
                add_eff=None,
                location="Dhaka, Bangladesh (176 Bangladeshi rice landraces; Univ. of Dhaka)",
                notes=f"S8 Table ({desig_raw}, GAPIT Blink, {m_trait}); RAP-DB transcript {r.get('RAP-DB Transcript', '')}; {desc[:120]}".strip(),
                provenance=prov,
            )
        )
    return recs


def build_pmc6646650() -> list[dict[str, Any]]:
    """Extract all 74 flooded (CF) and AWD grain/shoot arsenic GWAS loci from Norton et al. (2019) MOESM2_ESM.xlsx."""
    pid = "PMC6646650"
    pdf = f"data/downloads/{pid}/main.pdf"
    xlsx = f"data/downloads/{pid}/12284_2019_307_MOESM2_ESM.xlsx"
    doi = "10.1186/s12284-019-0307-9"

    sheets = {s.sheet_name: s for s in file_parsers.read_tabular_file(str(REPO / xlsx))}
    ws = sheets["Supplmentary table 1"]

    shared_pdf: dict[str, Any] = {
        "doi": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": doi},
        "license": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution 4.0 International License",
            "normalized": "CC BY 4.0",
        },
        "permissive_license": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution 4.0 International License",
            "normalized": True,
        },
        "species": {"file_path": pdf, "source_type": "pdf_text", "page_number": 2, "target_text": "Oryza sativa", "normalized": "Oryza sativa"},
        "common_name": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "Rice", "normalized": "rice"},
        "ncbi_taxon_id": {"file_path": pdf, "source_type": "pdf_text", "page_number": 2, "target_text": "Oryza sativa", "normalized": 4530},
        "germplasm_or_population": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Bengal and Assam Aus Panel",
            "normalized": "Bengal and Assam Aus Panel (BAAP)",
        },
        "population_type": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "genome wide association", "normalized": "Aus landrace GWAS panel"},
        "population_size": {"file_path": pdf, "source_type": "pdf_text", "page_number": 2, "target_text": "Bengal and Assam Aus Panel", "normalized": 266},
        "association_type": {"file_path": pdf, "source_type": "pdf_text", "page_number": 1, "target_text": "GWA", "normalized": "GWAS"},
        "genome_assembly": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 12,
            "target_text": "reference genome of Nipponbare",
            "normalized": "IRGSP-1.0",
        },
        "location_site": {
            "file_path": pdf,
            "source_type": "pdf_text",
            "page_number": 13,
            "target_text": "Mymensingh, Bangladesh",
            "normalized": "Mymensingh, Bangladesh (BAU Boro field trials 2013-2014)",
        },
    }

    recs: list[dict[str, Any]] = []
    idx = 0
    for r in ws.rows:
        trt = str(r.get("Treatment", "")).strip()
        mat = str(r.get("Material", "")).strip()
        yr = str(r.get("year", "")).strip()
        ch_raw = str(r.get("CHR", "")).strip()
        snp = str(r.get("most significant SNP", "")).strip()
        pos_raw = str(r.get("Position of most significant SNP (Mbp)", "")).strip()
        pval_raw = str(r.get("P-value of most significant SNP", "")).strip()
        if not trt or not ch_raw or not snp or not pos_raw:
            continue

        pos_mb = parse_first_float(pos_raw)
        pval_num = parse_first_float(pval_raw)
        if pos_mb is None or pval_num is None:
            continue

        idx += 1
        stress_cat = "submergence" if trt == "CF" else "drought"
        stress_cond = f"Continuously flooded (CF) paddy, Year {yr}" if trt == "CF" else f"Alternate wetting and drying (AWD) water-saving irrigation, Year {yr}"
        trait_full = "Grain arsenic concentration" if mat == "Grain" else "Shoot arsenic concentration"
        onto_id, onto_name = TO_MAP[trait_full]
        ch_clean = str(int(float(ch_raw))) if ch_raw.replace(".", "", 1).isdigit() else ch_raw

        fields = dict(shared_pdf)
        fields["stress_category"] = {"target_text": trt, "normalized": stress_cat}
        fields["stress_condition"] = {"target_text": trt, "normalized": stress_cond}
        fields["trait_name"] = {"target_text": mat, "normalized": trait_full}
        fields["crop_ontology_id"] = {"target_text": mat, "normalized": onto_id}
        fields["crop_ontology_name"] = {"target_text": mat, "normalized": onto_name}
        fields["chromosome"] = {"target_text": ch_raw, "normalized": f"Chr{ch_clean}"}
        fields["marker_name"] = {"target_text": snp}
        fields["physical_pos_mb"] = {"target_text": pos_raw, "normalized": round(pos_mb, 6)}
        fields["p_value"] = {"target_text": pval_raw, "normalized": pval_num}

        prov = {
            "id": f"prov-{pid}-{idx:03d}",
            "paper_id": pid,
            "file_path": xlsx,
            "source_type": "supplement_table",
            "type": "text",
            "table_locator": {"sheet_name": "Supplmentary table 1", "row_index": r["_row_index"]},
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
                germplasm="Bengal and Assam Aus Panel (BAAP)",
                pop_type="Aus landrace GWAS panel",
                pop_size=266,
                stress_cat=stress_cat,
                stress_cond=stress_cond,
                assoc_type="GWAS",
                trait_name=trait_full,
                onto_id=onto_id,
                onto_name=onto_name,
                qtl_name=None,
                gene_id=None,
                gene_symbol=None,
                marker_name=snp,
                genome_assembly="IRGSP-1.0",
                chromosome=f"Chr{ch_clean}",
                pos_cm=None,
                phys_mb=round(pos_mb, 6),
                lod=None,
                p_value=pval_num,
                pve=None,
                add_eff=None,
                location="Mymensingh, Bangladesh (BAU Boro field trials 2013-2014)",
                notes=f"Supplementary Table 1 (Year {yr}, {trt}, {mat}); additional significant SNPs in locus: {r.get('no of additional sig SNPs', '')}.",
                provenance=prov,
            )
        )
    return recs


def build_pmc7841440() -> list[dict[str, Any]]:
    """Extract all 40 wheat spot blotch GWAS SNP-environment records + nearest TraesCS gene IDs from Tomar et al. (2021) Tables 2 & 3."""
    pid = "PMC7841440"
    pdf = f"data/downloads/{pid}/main.pdf"
    doi = "10.3389/fgene.2020.613217"

    doc = pymupdf.open(str(REPO / pdf))

    # Parse Table 3 (pages 12-13) for SNP -> nearest (gene_id, dist_bp, annotation, page_num)
    snp_gene: dict[str, tuple[str, int, str, int]] = {}
    cur_snp = None
    for pg_num in (12, 13):
        lines = [l.strip() for l in doc[pg_num - 1].get_text("text").splitlines() if l.strip()]
        i = 0
        while i < len(lines):
            ln = lines[i]
            m_snp = re.match(r"^(S\d[ABD]_\d+)$", ln)
            if m_snp:
                cur_snp = m_snp.group(1)
                i += 1
                continue
            if re.match(r"^TraesCS\w+$", ln) and cur_snp and i + 2 < len(lines):
                gid = ln
                dist_str = lines[i + 1].replace("−", "-").replace(",", "").strip()
                ann = lines[i + 2].strip()
                if re.match(r"^[+-]?\d+$", dist_str):
                    dist = abs(int(dist_str))
                    if cur_snp not in snp_gene or dist < snp_gene[cur_snp][1]:
                        snp_gene[cur_snp] = (gid, dist, ann, pg_num)
                    i += 3
                    continue
            i += 1

    # Parse Table 2 (page 9)
    p9_lines = [l.strip() for l in doc[8].get_text("text").splitlines() if l.strip()]
    cur_qtl = None
    cur_snp = None
    parsed_rows: list[tuple[str, str, str, str, str, str, str]] = []
    i = 0
    while i < len(p9_lines):
        ln = p9_lines[i]
        m_q = re.search(r"(Q\.Sb\.bisa-\d[ABD])", ln)
        if m_q:
            cur_qtl = m_q.group(1)
        m_s = re.match(r"^(S(\d[ABD])_(\d+))$", ln)
        if m_s:
            cur_snp = m_s.group(1)
        if ln in ("Env1", "Env2", "Env3") and cur_qtl and cur_snp and i + 4 < len(p9_lines):
            env = ln
            pos_s = p9_lines[i + 1]
            pval_s = p9_lines[i + 2]
            eff_s = p9_lines[i + 4]
            if re.match(r"^0\.\d+$", pval_s):
                ch = cur_snp[1:3]
                parsed_rows.append((cur_qtl, cur_snp, ch, env, pos_s, pval_s, eff_s))
                i += 5
                continue
        i += 1

    shared_pdf: dict[str, Any] = {
        "doi": {"source_type": "pdf_text", "page_number": 1, "target_text": doi},
        "license": {
            "source_type": "pdf_text",
            "page_number": 16,
            "target_text": "Creative Commons Attribution License (CC BY)",
            "normalized": "CC BY 4.0",
        },
        "permissive_license": {
            "source_type": "pdf_text",
            "page_number": 16,
            "target_text": "Creative Commons Attribution License (CC BY)",
            "normalized": True,
        },
        "species": {"source_type": "pdf_text", "page_number": 1, "target_text": "Triticum aestivum", "normalized": "Triticum aestivum"},
        "common_name": {"source_type": "pdf_text", "page_number": 1, "target_text": "Wheat", "normalized": "wheat"},
        "ncbi_taxon_id": {"source_type": "pdf_text", "page_number": 1, "target_text": "Triticum aestivum", "normalized": 4565},
        "germplasm_or_population": {
            "source_type": "pdf_text",
            "page_number": 2,
            "target_text": "139 advanced breeding",
            "normalized": "139 South Asia CIMMYT spring wheat advanced breeding lines",
        },
        "population_type": {"source_type": "pdf_text", "page_number": 2, "target_text": "advanced breeding", "normalized": "Spring wheat GWAS panel"},
        "population_size": {"source_type": "pdf_text", "page_number": 2, "target_text": "139 advanced breeding", "normalized": 139},
        "stress_category": {"source_type": "pdf_text", "page_number": 1, "target_text": "Spot Blotch", "normalized": "biotic_other"},
        "association_type": {"source_type": "pdf_text", "page_number": 3, "target_text": "GWAS", "normalized": "GWAS"},
        "trait_name": {"source_type": "pdf_text", "page_number": 3, "target_text": "spot blotch disease severity", "normalized": "Wheat spot blotch disease severity"},
        "crop_ontology_id": {"source_type": "pdf_text", "page_number": 1, "target_text": "Spot Blotch", "normalized": "TO:0020053"},
        "crop_ontology_name": {"source_type": "pdf_text", "page_number": 1, "target_text": "Spot Blotch", "normalized": "wheat spot blotch disease response"},
        "genome_assembly": {
            "source_type": "pdf_text",
            "page_number": 3,
            "target_text": "RefSeq v1.0",
            "normalized": "IWGSC RefSeq v1.0 (Chinese Spring)",
        },
    }

    env_meta = {
        "Env1": ("BISA, Pusa, India (2019; South Asian spot blotch panel including BARI Jamalpur, BD)", "Env1 (Pusa 2019 natural spot blotch infection)"),
        "Env2": ("BISA, Pusa, India (2020; South Asian spot blotch panel including BARI Jamalpur, BD)", "Env2 (Pusa 2020 natural spot blotch infection)"),
        "Env3": ("BARI, Jamalpur, Bangladesh (2017)", "Env3 (BARI Jamalpur 2017 natural spot blotch infection)"),
    }

    recs: list[dict[str, Any]] = []
    for idx, (qtl, snp, ch, env, pos_s, pval_s, eff_s) in enumerate(parsed_rows, 1):
        bp_int = int(snp.split("_")[1])
        phys_mb = round(bp_int / 1e6, 6)
        loc_str, cond_str = env_meta[env]
        gid_info = snp_gene.get(snp)
        gid = gid_info[0] if gid_info else None
        dist_bp = gid_info[1] if gid_info else None
        ann = gid_info[2] if gid_info else ""
        g_pg = gid_info[3] if gid_info else 12

        # Row anchor on p. 9: use pval_s if env line doesn't contain snp text directly
        anchor_env = pval_s
        fields = dict(shared_pdf)
        fields["locus_or_qtl_name"] = {"source_type": "pdf_table", "page_number": 9, "row_anchor": qtl, "target_text": qtl}
        fields["marker_name"] = {"source_type": "pdf_table", "page_number": 9, "row_anchor": snp, "target_text": snp}
        fields["chromosome"] = {"source_type": "pdf_table", "page_number": 9, "row_anchor": snp, "target_text": snp, "normalized": ch}
        fields["physical_pos_mb"] = {"source_type": "pdf_table", "page_number": 9, "row_anchor": snp, "target_text": snp, "normalized": phys_mb}
        fields["stress_condition"] = {"source_type": "pdf_table", "page_number": 9, "row_anchor": anchor_env, "target_text": env, "normalized": cond_str}
        fields["location_site"] = {"source_type": "pdf_table", "page_number": 9, "row_anchor": anchor_env, "target_text": env, "normalized": loc_str}
        fields["p_value"] = {"source_type": "pdf_table", "page_number": 9, "row_anchor": anchor_env, "target_text": pval_s, "normalized": float(pval_s)}
        fields["additive_effect"] = {"source_type": "pdf_table", "page_number": 9, "row_anchor": anchor_env, "target_text": eff_s, "normalized": parse_first_float(eff_s)}
        if gid:
            fields["gene_id"] = {"source_type": "pdf_table", "page_number": g_pg, "row_anchor": gid, "target_text": gid}

        prov = {
            "id": f"prov-{pid}-{idx:03d}",
            "paper_id": pid,
            "file_path": pdf,
            "source_type": "pdf_table",
            "type": "text",
            "page_number": 9,
            "row_anchor": anchor_env,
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
                germplasm="139 South Asia CIMMYT spring wheat advanced breeding lines",
                pop_type="Spring wheat GWAS panel",
                pop_size=139,
                stress_cat="biotic_other",
                stress_cond=cond_str,
                assoc_type="GWAS",
                trait_name="Wheat spot blotch disease severity",
                onto_id="TO:0020053",
                onto_name="wheat spot blotch disease response",
                qtl_name=qtl,
                gene_id=gid,
                gene_symbol=None,
                marker_name=snp,
                genome_assembly="IWGSC RefSeq v1.0 (Chinese Spring)",
                chromosome=ch,
                pos_cm=None,
                phys_mb=phys_mb,
                lod=None,
                p_value=float(pval_s),
                pve=None,
                add_eff=parse_first_float(eff_s),
                location=loc_str,
                notes=f"Table 2 & Table 3 ({env}); exact SNP bp {bp_int}; nearest RefSeq v1.0 gene {gid} ({dist_bp} bp; {ann}).",
                provenance=prov,
            )
        )
    return recs


def build_pmc13258015() -> list[dict[str, Any]]:
    """Extract all 45 wheat blast QTLs (Qwb.cim-*) from Farhad et al. (2026) Table 3 (pages 15-20)."""
    pid = "PMC13258015"
    pdf = f"data/downloads/{pid}/main.pdf"
    doi = "10.1371/journal.pone.0349201"

    doc = pymupdf.open(str(REPO / pdf))

    # Parse Table 3 across pages 15..20
    # Pattern: "<SL> Qwb.cim- <suffix>\n<chr> <leading_snp> <beta> ..."
    qtl_entries: list[tuple[int, int, str, str, str, str, bool]] = []
    entry_re = re.compile(
        r"(?m)^(\d{1,2})\s+Qwb\.cim-\s*\n?(\d[ABD]\.\d{2})\s*\n?(\d[ABD])\s+(\d{7,9})\s+([−-]?\d+(?:\.\d+)?)"
    )
    for pg_num in range(15, 21):
        txt = doc[pg_num - 1].get_text("text")
        matches = list(entry_re.finditer(txt))
        for i, m in enumerate(matches):
            sl = int(m.group(1))
            qtl_name = f"Qwb.cim-{m.group(2)}"
            ch = m.group(3)
            lead_snp = m.group(4)
            beta_s = m.group(5)
            end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(txt)
            block = txt[m.start():end_pos]
            has_jashore = "Jash" in block
            qtl_entries.append((pg_num, sl, qtl_name, ch, lead_snp, beta_s, has_jashore))

    shared_pdf: dict[str, Any] = {
        "doi": {"source_type": "pdf_text", "page_number": 1, "target_text": doi},
        "license": {
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution License",
            "normalized": "CC BY 4.0",
        },
        "permissive_license": {
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution License",
            "normalized": True,
        },
        "species": {"source_type": "pdf_text", "page_number": 3, "target_text": "Triticum aestivum", "normalized": "Triticum aestivum"},
        "common_name": {"source_type": "pdf_text", "page_number": 1, "target_text": "wheat", "normalized": "wheat"},
        "ncbi_taxon_id": {"source_type": "pdf_text", "page_number": 3, "target_text": "Triticum aestivum", "normalized": 4565},
        "germplasm_or_population": {
            "source_type": "pdf_text",
            "page_number": 3,
            "target_text": "432 common wheat",
            "normalized": "432 Bangladesh common wheat genotypes panel",
        },
        "population_type": {"source_type": "pdf_text", "page_number": 5, "target_text": "GWAS", "normalized": "Bangladesh wheat GWAS panel"},
        "population_size": {"source_type": "pdf_text", "page_number": 3, "target_text": "432 common wheat", "normalized": 432},
        "stress_category": {"source_type": "pdf_text", "page_number": 1, "target_text": "wheat blast", "normalized": "wheat_blast"},
        "stress_condition": {
            "source_type": "pdf_text",
            "page_number": 4,
            "target_text": "Field inoculations",
            "normalized": "MoT field inoculation across 14 environments (Jashore BD & Bolivia)",
        },
        "association_type": {"source_type": "pdf_text", "page_number": 5, "target_text": "GWAS", "normalized": "GWAS"},
        "trait_name": {"source_type": "pdf_text", "page_number": 1, "target_text": "wheat blast resistance", "normalized": "Wheat blast disease index"},
        "crop_ontology_id": {"source_type": "pdf_text", "page_number": 1, "target_text": "wheat blast", "normalized": "TO:0000439"},
        "crop_ontology_name": {"source_type": "pdf_text", "page_number": 1, "target_text": "wheat blast", "normalized": "fungal disease response"},
        "genome_assembly": {
            "source_type": "pdf_text",
            "page_number": 5,
            "target_text": "IWGSC RefSeq v2.1",
            "normalized": "IWGSC RefSeq v2.1",
        },
        "location_site": {
            "source_type": "pdf_text",
            "page_number": 8,
            "target_text": "Jashore",
            "normalized": "Jashore, Bangladesh (plus Okinawa & Quirusillas, Bolivia validation)",
        },
    }

    recs: list[dict[str, Any]] = []
    for idx, (pg_num, sl, qtl_name, ch, lead_snp, beta_s, has_jash) in enumerate(qtl_entries, 1):
        phys_mb = round(int(lead_snp) / 1e6, 6)
        qtl_suffix = qtl_name.replace("Qwb.cim-", "")
        marker = f"Chr{ch}_{lead_snp}"

        fields = dict(shared_pdf)
        fields["locus_or_qtl_name"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": qtl_suffix, "target_text": qtl_suffix, "normalized": qtl_name}
        fields["chromosome"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": lead_snp, "target_text": ch}
        fields["marker_name"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": lead_snp, "target_text": lead_snp, "normalized": marker}
        fields["physical_pos_mb"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": lead_snp, "target_text": lead_snp, "normalized": phys_mb}
        fields["additive_effect"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": lead_snp, "target_text": beta_s, "normalized": parse_first_float(beta_s)}

        prov = {
            "id": f"prov-{pid}-{idx:03d}",
            "paper_id": pid,
            "file_path": pdf,
            "source_type": "pdf_table",
            "type": "text",
            "page_number": pg_num,
            "row_anchor": lead_snp,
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
                germplasm="432 Bangladesh common wheat genotypes panel",
                pop_type="Bangladesh wheat GWAS panel",
                pop_size=432,
                stress_cat="wheat_blast",
                stress_cond="MoT field inoculation across 14 environments (Jashore BD & Bolivia)",
                assoc_type="GWAS",
                trait_name="Wheat blast disease index",
                onto_id="TO:0000439",
                onto_name="fungal disease response",
                qtl_name=qtl_name,
                gene_id=None,
                gene_symbol=None,
                marker_name=marker,
                genome_assembly="IWGSC RefSeq v2.1",
                chromosome=ch,
                pos_cm=None,
                phys_mb=phys_mb,
                lod=None,
                p_value=None,
                pve=None,
                add_eff=parse_first_float(beta_s),
                location="Jashore, Bangladesh (plus Okinawa & Quirusillas, Bolivia validation)",
                notes=f"Table 3 SL={sl}; Leading SNP {lead_snp} bp (RefSeq v2.1); detected in Jashore BD: {has_jash}.",
                provenance=prov,
            )
        )
    return recs


def build_pmc9569796() -> list[dict[str, Any]]:
    """Extract all 40 reproductive-stage salinity QTLs from Mondal et al. (2022) Hasawi x BRRI dhan28 Table 1 (pp. 6-7)."""
    pid = "PMC9569796"
    pdf = f"data/downloads/{pid}/main.pdf"
    doi = "10.3390/ijms231911376"

    doc = pymupdf.open(str(REPO / pdf))
    qtl_trait_prefix = {
        "qPH": ("Plant height", "Plant height"),
        "qPT": ("Effective tiller number", "Productive tillers"),
        "qNFS": ("Filled grain number", "spikelets"),
        "qNUFS": ("Unfilled spikelet number", "spikelets"),
        "qPFS": ("Percent filled spikelets", "spikelets"),
        "qGY": ("Grain yield", "Grain yield"),
        "qNaK": ("Leaf Na+/K+ ratio", "Na-K ratio"),
    }

    row_re = re.compile(
        r"(\d{1,2})\s+(\d+\.\d+)\s+(q[A-Za-z]+\d+\.\d+)\s+(CM\d+\.\d+_\d+_\d+)[;′']?\s+(CM\d+\.\d+_\d+_\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)\s+([−-]?\d+\.\d+)\s+(Hasawi|BRRI dhan28)"
    )
    parsed: list[tuple[int, str, str, str, str, str, str, str, str, str]] = []
    for pg_num in (6, 7):
        txt = doc[pg_num - 1].get_text("text")
        for m in row_re.finditer(txt):
            parsed.append((pg_num, *m.groups()))

    shared_pdf: dict[str, Any] = {
        "doi": {"source_type": "pdf_text", "page_number": 1, "target_text": doi},
        "license": {
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution (CC BY) license",
            "normalized": "CC BY 4.0",
        },
        "permissive_license": {
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Creative Commons Attribution (CC BY) license",
            "normalized": True,
        },
        "species": {"source_type": "pdf_text", "page_number": 1, "target_text": "Oryza sativa", "normalized": "Oryza sativa"},
        "common_name": {"source_type": "pdf_text", "page_number": 1, "target_text": "rice", "normalized": "rice"},
        "ncbi_taxon_id": {"source_type": "pdf_text", "page_number": 1, "target_text": "Oryza sativa", "normalized": 4530},
        "germplasm_or_population": {
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Hasawi and BRRI dhan28",
            "normalized": "Hasawi x BRRI dhan28",
        },
        "population_type": {"source_type": "pdf_text", "page_number": 6, "target_text": "BC1F2", "normalized": "BC1F2"},
        "population_size": {"source_type": "pdf_text", "page_number": 6, "target_text": "190 BC1F2", "normalized": 190},
        "stress_category": {"source_type": "pdf_text", "page_number": 1, "target_text": "Salinity Tolerance", "normalized": "salinity"},
        "stress_condition": {
            "source_type": "pdf_text",
            "page_number": 6,
            "target_text": "EC 10 dS/m",
            "normalized": "10 dS/m NaCl concrete tank (reproductive stage)",
        },
        "association_type": {"source_type": "pdf_text", "page_number": 6, "target_text": "QTLs", "normalized": "QTL"},
        "genome_assembly": {
            "source_type": "pdf_text",
            "page_number": 14,
            "target_text": "indica rice subgroup",
            "normalized": "Indica rice reference assembly (CM020682.1-CM020693.1)",
        },
        "location_site": {
            "source_type": "pdf_text",
            "page_number": 12,
            "target_text": "Bangladeshi rice variety, BRRI dhan28",
            "normalized": "Bangladesh mega-variety BRRI dhan28 x Hasawi (phenotyped at IRRI)",
        },
    }

    recs: list[dict[str, Any]] = []
    for idx, (pg_num, ch_s, cm_s, qtl_name, mk1, mk2, lod_s, pve_s, add_s, allele) in enumerate(parsed, 1):
        prefix = re.match(r"^(q[A-Za-z]+)", qtl_name).group(1)
        trait_full, trait_q = qtl_trait_prefix[prefix]
        onto_id, onto_name = TO_MAP.get(trait_full, (None, None))
        bp1 = int(mk1.split("_")[1])
        bp2 = int(mk2.split("_")[1])
        phys_mb = round(((bp1 + bp2) / 2.0) / 1e6, 6)

        fields = dict(shared_pdf)
        fields["trait_name"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": trait_q, "normalized": trait_full}
        if onto_id:
            fields["crop_ontology_id"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": trait_q, "normalized": onto_id}
            fields["crop_ontology_name"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": trait_q, "normalized": onto_name}
        fields["locus_or_qtl_name"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": qtl_name, "target_text": qtl_name}
        fields["chromosome"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": qtl_name, "target_text": ch_s, "normalized": f"Chr{ch_s}"}
        fields["position_cm"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": qtl_name, "target_text": cm_s, "normalized": float(cm_s)}
        fields["marker_name"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": qtl_name, "target_text": mk1}
        fields["physical_pos_mb"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": qtl_name, "target_text": mk1, "normalized": phys_mb}
        fields["lod_score"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": qtl_name, "target_text": lod_s, "normalized": float(lod_s)}
        fields["pve_pct"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": qtl_name, "target_text": pve_s, "normalized": float(pve_s)}
        fields["additive_effect"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": qtl_name, "target_text": add_s, "normalized": parse_first_float(add_s)}

        prov = {
            "id": f"prov-{pid}-{idx:03d}",
            "paper_id": pid,
            "file_path": pdf,
            "source_type": "pdf_table",
            "type": "text",
            "page_number": pg_num,
            "row_anchor": qtl_name,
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
                germplasm="Hasawi x BRRI dhan28",
                pop_type="BC1F2",
                pop_size=190,
                stress_cat="salinity",
                stress_cond="10 dS/m NaCl concrete tank (reproductive stage)",
                assoc_type="QTL",
                trait_name=trait_full,
                onto_id=onto_id,
                onto_name=onto_name,
                qtl_name=qtl_name,
                gene_id=None,
                gene_symbol=None,
                marker_name=mk1,
                genome_assembly="Indica rice reference assembly (CM020682.1-CM020693.1)",
                chromosome=f"Chr{ch_s}",
                pos_cm=float(cm_s),
                phys_mb=phys_mb,
                lod=float(lod_s),
                p_value=None,
                pve=float(pve_s),
                add_eff=parse_first_float(add_s),
                location="Bangladesh mega-variety BRRI dhan28 x Hasawi (phenotyped at IRRI)",
                notes=f"Table 1 (ICIMapping); flanking markers: {mk1} - {mk2}; allele effect source: {allele}.",
                provenance=prov,
            )
        )
    return recs


def build_pmc7644878() -> list[dict[str, Any]]:
    """Extract all major rice salt-tolerance GWAS loci from Chen et al. (2020) BAAP Tables 2 (hydroponic, p. 11) and 3 (soil, p. 13)."""
    pid = "PMC7644878"
    pdf = f"data/downloads/{pid}/main.pdf"
    doi = "10.3389/fpls.2020.576479"

    doc = pymupdf.open(str(REPO / pdf))

    col_expand = {
        "RSB": "Relative shoot biomass",
        "RRB": "Relative root biomass",
        "RTB": "Relative total biomass",
        "RSL": "Relative shoot length",
        "RRL": "Relative root length",
        "RTN": "Relative tiller number",
        "SIS": "Standard Evaluation System (SES) salt injury score",
        "Na": "Shoot sodium (Na+) concentration",
        "Na/K": "Leaf Na+/K+ ratio",
        "K": "Shoot potassium (K+) concentration",
    }
    pval_tier = {
        "a": "1e-5 <= P < 1e-4",
        "b": "1e-6 <= P < 1e-5",
        "c": "1e-7 <= P < 1e-6",
        "d": "P < 1e-7",
    }

    shared_pdf: dict[str, Any] = {
        "doi": {"source_type": "pdf_text", "page_number": 1, "target_text": doi},
        "license": {
            "source_type": "pdf_text",
            "page_number": 18,
            "target_text": "Creative Commons Attribution License (CC BY)",
            "normalized": "CC BY 4.0",
        },
        "permissive_license": {
            "source_type": "pdf_text",
            "page_number": 18,
            "target_text": "Creative Commons Attribution License (CC BY)",
            "normalized": True,
        },
        "species": {"source_type": "pdf_text", "page_number": 2, "target_text": "Oryza sativa", "normalized": "Oryza sativa"},
        "common_name": {"source_type": "pdf_text", "page_number": 1, "target_text": "Rice", "normalized": "rice"},
        "ncbi_taxon_id": {"source_type": "pdf_text", "page_number": 2, "target_text": "Oryza sativa", "normalized": 4530},
        "germplasm_or_population": {
            "source_type": "pdf_text",
            "page_number": 2,
            "target_text": "Bengal and Assam Aus Panel (BAAP)",
            "normalized": "Bengal and Assam Aus Panel (BAAP)",
        },
        "population_type": {"source_type": "pdf_text", "page_number": 1, "target_text": "Genome-Wide Association Mapping", "normalized": "Aus landrace GWAS panel"},
        "population_size": {"source_type": "pdf_text", "page_number": 2, "target_text": "300 cultivars", "normalized": 300},
        "stress_category": {"source_type": "pdf_text", "page_number": 1, "target_text": "Salt Tolerance", "normalized": "salinity"},
        "association_type": {"source_type": "pdf_text", "page_number": 1, "target_text": "Genome-Wide Association Mapping", "normalized": "GWAS"},
        "genome_assembly": {
            "source_type": "pdf_text",
            "page_number": 15,
            "target_text": "Nipponbare",
            "normalized": "IRGSP-1.0",
        },
        "location_site": {
            "source_type": "pdf_text",
            "page_number": 1,
            "target_text": "Bangladesh",
            "normalized": "Bengal & Assam Aus Panel (Bangladesh/Assam landraces; hydroponic & soil screens)",
        },
    }

    recs: list[dict[str, Any]] = []
    idx = 0

    for pg_num, sys_name, max_y in [(11, "Hydroponic NaCl seedling system", 445), (13, "Saline soil seedling system", 388)]:
        pg = doc[pg_num - 1]
        words = pg.get_text("words")
        # Locate header columns (y ~ 100-108)
        hdr_cols: list[tuple[float, str]] = []
        for w in words:
            if 95 <= w[1] <= 110 and w[4] in col_expand:
                hdr_cols.append(((w[0] + w[2]) / 2.0, w[4]))
        hdr_cols.sort()

        # Collect QTL interval rows (x0 in 70..135) and match chromosome (x0 < 60) + peak cells (x0 > 140) within +/- 5pt y
        intervals = [w for w in words if 112 <= w[1] <= max_y and 75 <= w[0] <= 125 and "–" in w[4]]
        intervals.sort(key=lambda w: w[1])

        for iv in intervals:
            y_mid = (iv[1] + iv[3]) / 2.0
            iv_str = iv[4]
            # Find chromosome token on same row
            chr_toks = [w for w in words if w[0] < 65 and abs(((w[1] + w[3]) / 2.0) - y_mid) <= 5.0 and w[4].isdigit()]
            if not chr_toks:
                continue
            ch_s = chr_toks[0][4]
            # Find all peak SNP tokens on this row (e.g., 11.382b)
            peaks = [
                w for w in words
                if w[0] > 140 and abs(((w[1] + w[3]) / 2.0) - y_mid) <= 5.0
                and re.match(r"^\d+(?:\.\d+)?[abcd]$", w[4])
            ]
            peaks.sort(key=lambda w: w[0])
            for pk in peaks:
                pk_str = pk[4]
                x_mid = (pk[0] + pk[2]) / 2.0
                nearest_col = min(hdr_cols, key=lambda c: abs(c[0] - x_mid))[1]
                trait_full = col_expand[nearest_col]
                onto_id, onto_name = TO_MAP.get(trait_full, (None, None))
                pos_mb = float(pk_str[:-1])
                tier = pk_str[-1]
                idx += 1

                fields = dict(shared_pdf)
                fields["stress_condition"] = {
                    "source_type": "pdf_text",
                    "page_number": pg_num,
                    "target_text": "hydroponic system" if pg_num == 11 else "soil system",
                    "normalized": sys_name,
                }
                fields["trait_name"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": nearest_col, "normalized": trait_full}
                if onto_id:
                    fields["crop_ontology_id"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": nearest_col, "normalized": onto_id}
                    fields["crop_ontology_name"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": nearest_col, "normalized": onto_name}
                fields["chromosome"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": iv_str, "target_text": ch_s, "normalized": f"Chr{ch_s}"}
                fields["locus_or_qtl_name"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": iv_str, "target_text": iv_str, "normalized": f"BAAP_Chr{ch_s}_{iv_str}Mb"}
                fields["physical_pos_mb"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": pk_str, "target_text": pk_str, "normalized": round(pos_mb, 6)}
                fields["marker_name"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": pk_str, "target_text": pk_str, "normalized": f"Chr{ch_s}_{int(round(pos_mb * 1e6))}"}

                prov = {
                    "id": f"prov-{pid}-{idx:03d}",
                    "paper_id": pid,
                    "file_path": pdf,
                    "source_type": "pdf_table",
                    "type": "text",
                    "page_number": pg_num,
                    "row_anchor": iv_str,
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
                        germplasm="Bengal and Assam Aus Panel (BAAP)",
                        pop_type="Aus landrace GWAS panel",
                        pop_size=300,
                        stress_cat="salinity",
                        stress_cond=sys_name,
                        assoc_type="GWAS",
                        trait_name=trait_full,
                        onto_id=onto_id,
                        onto_name=onto_name,
                        qtl_name=f"BAAP_Chr{ch_s}_{iv_str}Mb",
                        gene_id=None,
                        gene_symbol=None,
                        marker_name=f"Chr{ch_s}_{int(round(pos_mb * 1e6))}",
                        genome_assembly="IRGSP-1.0",
                        chromosome=f"Chr{ch_s}",
                        pos_cm=None,
                        phys_mb=round(pos_mb, 6),
                        lod=None,
                        p_value=None,
                        pve=None,
                        add_eff=None,
                        location="Bengal & Assam Aus Panel (Bangladesh/Assam landraces; hydroponic & soil screens)",
                        notes=f"Table {'2' if pg_num == 11 else '3'} ({sys_name}); QTL interval {iv_str} Mb; peak SNP significance tier '{tier}' ({pval_tier[tier]}).",
                        provenance=prov,
                    )
                )
    return recs


def build_pmc6129953() -> list[dict[str, Any]]:
    """Extract notable Bangladesh BAAP rice grain yield (Table 4, p. 11) and flowering time (Table 5, p. 13) GWAS loci from Norton et al. (2018)."""
    pid = "PMC6129953"
    pdf = f"data/downloads/{pid}/main.pdf"
    doi = "10.3389/fpls.2018.01223"

    doc = pymupdf.open(str(REPO / pdf))

    shared_pdf: dict[str, Any] = {
        "doi": {"source_type": "pdf_text", "page_number": 1, "target_text": doi},
        "license": {
            "source_type": "pdf_text",
            "page_number": 18,
            "target_text": "Creative Commons Attribution License (CC BY)",
            "normalized": "CC BY 4.0",
        },
        "permissive_license": {
            "source_type": "pdf_text",
            "page_number": 18,
            "target_text": "Creative Commons Attribution License (CC BY)",
            "normalized": True,
        },
        "species": {"source_type": "pdf_text", "page_number": 1, "target_text": "Oryza sativa", "normalized": "Oryza sativa"},
        "common_name": {"source_type": "pdf_text", "page_number": 1, "target_text": "rice", "normalized": "rice"},
        "ncbi_taxon_id": {"source_type": "pdf_text", "page_number": 1, "target_text": "Oryza sativa", "normalized": 4530},
        "germplasm_or_population": {
            "source_type": "pdf_text",
            "page_number": 5,
            "target_text": "298 cultivars from the BAAP population",
            "normalized": "Bengal and Assam Aus Panel (BAAP, 298 sequenced cultivars)",
        },
        "population_type": {"source_type": "pdf_text", "page_number": 1, "target_text": "GWAS", "normalized": "Aus landrace GWAS panel"},
        "population_size": {"source_type": "pdf_text", "page_number": 5, "target_text": "298 cultivars from the BAAP population", "normalized": 298},
        "association_type": {"source_type": "pdf_text", "page_number": 1, "target_text": "GWAS", "normalized": "GWAS"},
        "genome_assembly": {
            "source_type": "pdf_text",
            "page_number": 3,
            "target_text": "IRGSP-1.0",
            "normalized": "IRGSP-1.0",
        },
        "location_site": {
            "source_type": "pdf_text",
            "page_number": 10,
            "target_text": "Madhupur (Md2), Bangladesh",
            "normalized": "Mymensingh & Madhupur, Bangladesh (BAU 2013-2014 field trials)",
        },
    }

    recs: list[dict[str, Any]] = []
    idx = 0

    table_specs = [
        (11, "Grain yield", "yield", "agronomic_baseline", "AWD and CF Bangladesh field trials (Mymensingh 2013-2014 & Madhupur 2014)", "TABLE 4", 510),
        (13, "Flowering time", "flowering time", "agronomic_baseline", "AWD and CF Bangladesh field trials (Mymensingh 2013-2014)", "TABLE 5", 455),
    ]
    for pg_num, trait_full, trait_q, stress_cat, stress_cond, tbl_label, max_y in table_specs:
        onto_id, onto_name = TO_MAP[trait_full]
        words = doc[pg_num - 1].get_text("words")
        # Group table words by y-coordinate (table body starts around y=110)
        pos_toks = [
            w for w in words
            if 108 <= w[1] <= max_y and 70 <= w[0] <= 145
            and "." in w[4]
            and re.match(r"^\d+\.\d+(?:–\d+\.\d+)?[∗*]?$", w[4])
        ]
        pos_toks.sort(key=lambda w: w[1])
        for pt in pos_toks:
            y_mid = (pt[1] + pt[3]) / 2.0
            chr_toks = [w for w in words if w[0] < 70 and abs(((w[1] + w[3]) / 2.0) - y_mid) <= 4.5 and w[4].isdigit()]
            if not chr_toks:
                continue
            ch_s = chr_toks[0][4]
            ch_int = int(ch_s)
            if ch_int < 1 or ch_int > 12:
                continue
            pos_raw_tok = pt[4]
            pos_str = pos_raw_tok.rstrip("∗*")
            count_toks = sorted(
                [w for w in words if 170 < w[0] < 305 and abs(((w[1] + w[3]) / 2.0) - y_mid) <= 4.5 and w[4].isdigit()],
                key=lambda w: w[0],
            )
            counts_rest = " ".join(w[4] for w in count_toks)
            nums = [float(x) for x in pos_str.split("–")]
            mid_mb = round(sum(nums) / len(nums), 6)
            idx += 1

            fields = dict(shared_pdf)
            fields["stress_category"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": "AWD", "normalized": stress_cat}
            fields["stress_condition"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": "AWD", "normalized": stress_cond}
            fields["trait_name"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": trait_q, "normalized": trait_full}
            fields["crop_ontology_id"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": trait_q, "normalized": onto_id}
            fields["crop_ontology_name"] = {"source_type": "pdf_table", "page_number": pg_num, "target_text": trait_q, "normalized": onto_name}
            fields["chromosome"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": pos_str, "target_text": ch_s, "normalized": f"Chr{ch_s}"}
            fields["physical_pos_mb"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": pos_str, "target_text": pos_str, "normalized": mid_mb}
            fields["marker_name"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": pos_str, "target_text": pos_str, "normalized": f"Chr{ch_s}_{int(round(mid_mb * 1e6))}"}
            fields["locus_or_qtl_name"] = {"source_type": "pdf_table", "page_number": pg_num, "row_anchor": pos_str, "target_text": pos_str, "normalized": f"BAAP_{'GY' if pg_num == 11 else 'FT'}_Chr{ch_s}_{pos_str}Mb"}

            prov = {
                "id": f"prov-{pid}-{idx:03d}",
                "paper_id": pid,
                "file_path": pdf,
                "source_type": "pdf_table",
                "type": "text",
                "page_number": pg_num,
                "row_anchor": pos_str,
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
                    germplasm="Bengal and Assam Aus Panel (BAAP, 298 sequenced cultivars)",
                    pop_type="Aus landrace GWAS panel",
                    pop_size=298,
                    stress_cat=stress_cat,
                    stress_cond=stress_cond,
                    assoc_type="GWAS",
                    trait_name=trait_full,
                    onto_id=onto_id,
                    onto_name=onto_name,
                    qtl_name=f"BAAP_{'GY' if pg_num == 11 else 'FT'}_Chr{ch_s}_{pos_str}Mb",
                    gene_id=None,
                    gene_symbol=None,
                    marker_name=f"Chr{ch_s}_{int(round(mid_mb * 1e6))}",
                    genome_assembly="IRGSP-1.0",
                    chromosome=f"Chr{ch_s}",
                    pos_cm=None,
                    phys_mb=mid_mb,
                    lod=None,
                    p_value=None,
                    pve=None,
                    add_eff=None,
                    location="Mymensingh & Madhupur, Bangladesh (BAU 2013-2014 field trials)",
                    notes=f"{tbl_label}; interval {pos_str} Mbp; significant SNP counts across AWD/CF environments: {counts_rest}.",
                    provenance=prov,
                )
            )
    return recs


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Track 2 (BD-CropResilience-G2P) raw curation JSONs.")
    parser.add_argument("--only", nargs="*", default=None, help="Optional subset of PMCIDs to extract.")
    args = parser.parse_args()

    builders = {
        "PMC6692794": build_pmc6692794,
        "PMC9569374": build_pmc9569374,
        "PMC7532450": build_pmc7532450,
        "PMC8570475": build_pmc8570475,
        "PMC6646650": build_pmc6646650,
        "PMC7841440": build_pmc7841440,
        "PMC13258015": build_pmc13258015,
        "PMC9569796": build_pmc9569796,
        "PMC7644878": build_pmc7644878,
        "PMC6129953": build_pmc6129953,
    }
    targets = args.only if args.only else list(builders.keys())
    for pid in targets:
        recs = builders[pid]()
        path = OUT / f"{pid}.raw.json"
        path.write_text(json.dumps(recs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {len(recs)} raw records -> {path}")


if __name__ == "__main__":
    main()
