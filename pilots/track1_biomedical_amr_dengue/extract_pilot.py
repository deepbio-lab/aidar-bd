#!/usr/bin/env python3
"""Build Pilot 1 raw curation JSON files with exact verbatim provenance from downloaded XMLs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "curation_outputs"
OUT.mkdir(parents=True, exist_ok=True)


def make_record(
    *,
    record_id: str,
    paper_id: str,
    doi: str,
    file_path: str,
    study_domain: str,
    pathogen_or_condition: str,
    target_feature: str,
    metric_type: str,
    metric_value: float | int,
    metric_unit: str,
    n_positive: int | None,
    sample_size: int | None,
    specimen_or_source: str,
    population_group: str,
    assay_or_method: str,
    location_site: str,
    bangladesh_division: str,
    study_period_start_year: int,
    study_period_end_year: int,
    notes: str | None,
    fields: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    return {
        "record_id": record_id,
        "paper_id": paper_id,
        "doi": doi,
        "study_domain": study_domain,
        "pathogen_or_condition": pathogen_or_condition,
        "target_feature": target_feature,
        "metric_type": metric_type,
        "metric_value": metric_value,
        "metric_unit": metric_unit,
        "n_positive": n_positive,
        "sample_size": sample_size,
        "specimen_or_source": specimen_or_source,
        "population_group": population_group,
        "assay_or_method": assay_or_method,
        "location_site": location_site,
        "bangladesh_division": bangladesh_division,
        "study_period_start_year": study_period_start_year,
        "study_period_end_year": study_period_end_year,
        "notes": notes,
        "provenance": {
            "id": f"prov-{record_id}",
            "paper_id": paper_id,
            "file_path": file_path,
            "source_type": "xml_text",
            "type": "text",
            "fields": fields,
        },
    }


def build_pmc9477272() -> list[dict[str, Any]]:
    pid = "PMC9477272"
    doi = "10.1371/journal.pone.0274423"
    fp = f"data/downloads/{pid}/main.xml"

    shared = {
        "doi": {"target_text": "10.1371/journal.pone.0274423"},
        "study_domain": {
            "target_text": "antibiotic resistance patterns of community-acquired urinary tract infections",
            "normalized": "AMR",
        },
        "specimen_or_source": {"target_text": "urine samples", "normalized": "Urine"},
        "population_group": {
            "target_text": "patients from communities who visited the clinical diagnostic center",
            "normalized": "Community diagnostic center patients",
        },
        "assay_or_method": {
            "target_text": "disc diffusion method and VITEK-2",
            "normalized": "Urine culture, disk diffusion (CLSI) and VITEK-2",
        },
        "location_site": {
            "target_text": "icddr,b diagnostic clinic in Dhaka, Bangladesh",
            "normalized": "icddr,b clinical diagnostic center, Dhaka",
        },
        "bangladesh_division": {"target_text": "Dhaka", "normalized": "Dhaka"},
        "study_period_start_year": {"target_text": "2016–2018", "normalized": 2016},
        "study_period_end_year": {"target_text": "2016–2018", "normalized": 2018},
    }

    recs: list[dict[str, Any]] = []
    idx = 1

    def add(
        *,
        pathogen: str,
        pathogen_q: str,
        feature: str,
        feature_q: str,
        mtype: str,
        mtype_q: str,
        mval: float | int,
        mval_q: str,
        munit: str = "%",
        npos: int | None = None,
        npos_q: str | None = None,
        n_tot: int | None = None,
        n_tot_q: str | None = None,
        pop: str = "Community diagnostic center patients",
        pop_q: str | None = None,
        notes: str | None = None,
        domain: str = "AMR",
    ) -> None:
        nonlocal idx
        f = dict(shared)
        if domain != "AMR":
            f["study_domain"] = {"target_text": mtype_q, "normalized": domain}
        f["pathogen_or_condition"] = {"target_text": pathogen_q, "normalized": pathogen}
        f["target_feature"] = {"target_text": feature_q, "normalized": feature}
        f["metric_type"] = {"target_text": mtype_q, "normalized": mtype}
        f["metric_value"] = {"target_text": mval_q, "normalized": mval}
        f["metric_unit"] = {"target_text": mval_q, "normalized": munit}
        if npos is not None and npos_q is not None:
            f["n_positive"] = {"target_text": npos_q, "normalized": npos}
        if n_tot is not None and n_tot_q is not None:
            f["sample_size"] = {"target_text": n_tot_q, "normalized": n_tot}
        if pop_q is not None:
            f["population_group"] = {"target_text": pop_q, "normalized": pop}
        recs.append(
            make_record(
                record_id=f"{pid}-{idx:03d}",
                paper_id=pid,
                doi=doi,
                file_path=fp,
                study_domain=domain,
                pathogen_or_condition=pathogen,
                target_feature=feature,
                metric_type=mtype,
                metric_value=mval,
                metric_unit=munit,
                n_positive=npos,
                sample_size=n_tot,
                specimen_or_source="Urine",
                population_group=pop,
                assay_or_method="Urine culture, disk diffusion (CLSI) and VITEK-2",
                location_site="icddr,b clinical diagnostic center, Dhaka",
                bangladesh_division="Dhaka",
                study_period_start_year=2016,
                study_period_end_year=2018,
                notes=notes,
                fields=f,
            )
        )
        idx += 1

    # CA-UTI overall prevalence
    add(
        domain="Infectious_Disease_Epidemiology",
        pathogen="Community-acquired urinary tract infection (CA-UTI)",
        pathogen_q="prevalence of CA-UTI cases",
        feature="Significant bacteriuria (>=1.0x10^5 CFU/ml)",
        feature_q="significant bacterial count",
        mtype="prevalence",
        mtype_q="the prevalence of CA-UTI cases among samples tested was 20% (920 of 4,500)",
        mval=20.0,
        mval_q="20% (920 of 4,500)",
        npos=920,
        npos_q="920 of 4,500",
        n_tot=4500,
        n_tot_q="920 of 4,500",
        notes="Laboratory-confirmed CA-UTI defined as >=1.0x10^5 CFU/ml of urine.",
    )

    # Uropathogen etiology proportions (N=989 bacterial isolates)
    etiologies = [
        ("Escherichia coli", "predominant (51.6%)", 51.6, "51.6%", 510, "Of 510 E. coli isolates"),
        ("Streptococcus spp.", "Streptococcus spp. (15.7%)", 15.7, "15.7%", None, None),
        ("Klebsiella spp.", "Klebsiella spp. (12.1%)", 12.1, "12.1%", None, None),
        ("Enterococcus spp.", "Enterococcus spp. (6.4%)", 6.4, "6.4%", None, None),
        ("Pseudomonas spp.", "Pseudomonas spp. (4.4%)", 4.4, "4.4%", None, None),
        ("Coagulase-negative Staphylococcus spp.", "coagulase negative Staphylococcus spp. (2.0%)", 2.0, "2.0%", None, None),
    ]
    for org, q, val, vq, npos, npos_q in etiologies:
        add(
            domain="Infectious_Disease_Epidemiology",
            pathogen=org,
            pathogen_q=q,
            feature="Etiologic share among CA-UTI bacterial isolates",
            feature_q="Among bacterial isolates",
            mtype="prevalence",
            mtype_q=q,
            mval=val,
            mval_q=vq,
            npos=npos,
            npos_q=npos_q,
            n_tot=989,
            n_tot_q="989 were bacterial isolates",
            notes="Proportion among 989 bacterial uropathogen isolates from 920 CA-UTI patients.",
        )

    # E. coli resistance rates
    ecoli_amr = [
        ("Penicillin", "penicillin (85%, 95%, respectively)", 85.0, "penicillin (85%, 95%, respectively)", None, None),
        ("Macrolide", "macrolide (70%, 76%)", 70.0, "macrolide (70%, 76%)", None, None),
        ("Third-generation cephalosporins", "350 (69%) were third-generation cephalosporins resistant", 69.0, "350 (69%)", 350, "350 (69%)"),
        ("Fluoroquinolones", "fluoroquinolones (69%, 53%)", 69.0, "fluoroquinolones (69%, 53%)", None, None),
        ("Sulfonamide", "sulfonamide (56%, 41%)", 56.0, "sulfonamide (56%, 41%)", None, None),
        ("Carbapenem", "Carbapenem resistance was the least prevalent in both E. coli (5%)", 5.0, "E. coli (5%)", None, None),
        ("Multidrug resistance (MDR)", "E. coli and Klebsiella spp. were the predominant with a prevalence of 74% and 68%, respectively", 74.0, "74% and 68%", None, None),
    ]
    for drug, dq, val, vq, npos, npos_q in ecoli_amr:
        add(
            pathogen="Escherichia coli",
            pathogen_q="Of 510 E. coli isolates",
            feature=drug,
            feature_q=dq,
            mtype="resistance_rate",
            mtype_q=dq,
            mval=val,
            mval_q=vq,
            npos=npos,
            npos_q=npos_q,
            n_tot=510,
            n_tot_q="Of 510 E. coli isolates",
            notes="Resistance among community-acquired UTI E. coli isolates.",
        )

    # ESBL among 3GCr E. coli
    add(
        pathogen="Escherichia coli",
        pathogen_q="3GCr E. coli were positive for ESBL",
        feature="ESBL production (among 3GC-resistant isolates)",
        feature_q="233 (67%) of 3GCr E. coli were positive for ESBL",
        mtype="prevalence",
        mtype_q="233 (67%) of 3GCr E. coli were positive for ESBL",
        mval=67.0,
        mval_q="233 (67%)",
        npos=233,
        npos_q="233 (67%)",
        n_tot=350,
        n_tot_q="350 (69%) were third-generation cephalosporins resistant",
        notes="Combination disk diffusion test per CLSI guidelines.",
    )

    # Klebsiella spp. resistance rates
    kleb_amr = [
        ("Penicillin", "penicillin (85%, 95%, respectively)", 95.0, "penicillin (85%, 95%, respectively)"),
        ("Macrolide", "macrolide (70%, 76%)", 76.0, "macrolide (70%, 76%)"),
        ("Third-generation cephalosporins", "third-generation cephalosporins (69%, 58%)", 58.0, "third-generation cephalosporins (69%, 58%)"),
        ("Fluoroquinolones", "fluoroquinolones (69%, 53%)", 53.0, "fluoroquinolones (69%, 53%)"),
        ("Sulfonamide", "sulfonamide (56%, 41%)", 41.0, "sulfonamide (56%, 41%)"),
        ("Carbapenem", "Klebsiella spp. (9%)", 9.0, "Klebsiella spp. (9%)"),
        ("Multidrug resistance (MDR)", "74% and 68%, respectively", 68.0, "74% and 68%, respectively"),
    ]
    for drug, dq, val, vq in kleb_amr:
        add(
            pathogen="Klebsiella spp.",
            pathogen_q="E. coli and Klebsiella spp. were resistant",
            feature=drug,
            feature_q=dq,
            mtype="resistance_rate",
            mtype_q=dq,
            mval=val,
            mval_q=vq,
            notes="Resistance among community-acquired UTI Klebsiella spp. isolates.",
        )

    # Gram-negative & Gram-positive overall MDR
    add(
        pathogen="Gram-negative uropathogens (combined)",
        pathogen_q="454 (71%) Gram-negative isolates were multidrug-resistant",
        feature="Multidrug resistance (MDR)",
        feature_q="454 (71%) Gram-negative isolates were multidrug-resistant",
        mtype="resistance_rate",
        mtype_q="454 (71%) Gram-negative isolates were multidrug-resistant",
        mval=71.0,
        mval_q="454 (71%)",
        npos=454,
        npos_q="454 (71%)",
        notes="Resistant to >=1 agent in >=3 antibiotic classes.",
    )
    add(
        pathogen="Gram-positive uropathogens (combined)",
        pathogen_q="Overall, 46% of Gram-positive isolates were identified as MDR",
        feature="Multidrug resistance (MDR)",
        feature_q="Overall, 46% of Gram-positive isolates were identified as MDR",
        mtype="resistance_rate",
        mtype_q="Overall, 46% of Gram-positive isolates were identified as MDR",
        mval=46.0,
        mval_q="46% of Gram-positive isolates",
        n_tot=194,
        n_tot_q="available for 194 (75%) isolates",
        notes="Among 194 Gram-positive isolates with susceptibility test results.",
    )

    # Overall MDR among UTI patients (Table 3 / Abstract)
    add(
        pathogen="All CA-UTI uropathogens (patient-level)",
        pathogen_q="Around 65% of patients tested positive for multi-drug resistant (MDR) uropathogens",
        feature="Multidrug resistance (MDR)",
        feature_q="MDR (n = 575)",
        mtype="prevalence",
        mtype_q="Around 65% of patients tested positive for multi-drug resistant (MDR) uropathogens",
        mval=65.0,
        mval_q="Around 65%",
        npos=575,
        npos_q="MDR (n = 575)",
        n_tot=892,
        n_tot_q="892 out of 920 patients",
        notes="Table 3 reports 575/892 (64.5%) UTI patients with susceptibility results; text reports ~65%.",
    )

    return recs


def build_pmc9678309() -> list[dict[str, Any]]:
    pid = "PMC9678309"
    doi = "10.1371/journal.pone.0277574"
    fp = f"data/downloads/{pid}/main.xml"

    recs: list[dict[str, Any]] = []
    idx = 1

    def add(
        *,
        site_key: str,
        pathogen: str,
        pathogen_q: str,
        feature: str,
        feature_q: str,
        mtype: str,
        mtype_q: str,
        mval: float | int,
        mval_q: str,
        start_yr: int,
        end_yr: int,
        yr_q: str,
        npos: int | None = None,
        npos_q: str | None = None,
        n_tot: int | None = None,
        n_tot_q: str | None = None,
        notes: str | None = None,
        domain: str = "AMR",
    ) -> None:
        nonlocal idx
        if site_key == "urban":
            loc = "Dhaka Hospital, icddr,b (urban site)"
            loc_q = "Dhaka Hospital (urban site)"
            div = "Dhaka"
            div_q = "Dhaka Hospital"
        else:
            loc = "Matlab Hospital, icddr,b (rural site)"
            loc_q = "Matlab Hospital (rural site)"
            div = "Chattogram"
            div_q = "Matlab Hospital"

        f: dict[str, Any] = {
            "doi": {"target_text": "10.1371/journal.pone.0277574"},
            "study_domain": {"target_text": "Antimicrobial resistance in shigellosis", "normalized": domain},
            "pathogen_or_condition": {"target_text": pathogen_q, "normalized": pathogen},
            "target_feature": {"target_text": feature_q, "normalized": feature},
            "metric_type": {"target_text": mtype_q, "normalized": mtype},
            "metric_value": {"target_text": mval_q, "normalized": mval},
            "metric_unit": {"target_text": mval_q, "normalized": "%"},
            "specimen_or_source": {"target_text": "fresh stool specimen", "normalized": "Stool"},
            "population_group": {
                "target_text": "under-5 children",
                "normalized": "Under-5 children with diarrheal disease",
            },
            "assay_or_method": {
                "target_text": "disc diffusion method as recommended by the Clinical Laboratory and Standard Institute, CLSI",
                "normalized": "Stool culture (MAC/SS agar), slide agglutination, disk diffusion (CLSI/WHO)",
            },
            "location_site": {"target_text": loc_q, "normalized": loc},
            "bangladesh_division": {"target_text": div_q, "normalized": div},
            "study_period_start_year": {"target_text": yr_q, "normalized": start_yr},
            "study_period_end_year": {"target_text": yr_q, "normalized": end_yr},
        }
        if npos is not None and npos_q is not None:
            f["n_positive"] = {"target_text": npos_q, "normalized": npos}
        if n_tot is not None and n_tot_q is not None:
            f["sample_size"] = {"target_text": n_tot_q, "normalized": n_tot}

        recs.append(
            make_record(
                record_id=f"{pid}-{idx:03d}",
                paper_id=pid,
                doi=doi,
                file_path=fp,
                study_domain=domain,
                pathogen_or_condition=pathogen,
                target_feature=feature,
                metric_type=mtype,
                metric_value=mval,
                metric_unit="%",
                n_positive=npos,
                sample_size=n_tot,
                specimen_or_source="Stool",
                population_group="Under-5 children with diarrheal disease",
                assay_or_method="Stool culture (MAC/SS agar), slide agglutination, disk diffusion (CLSI/WHO)",
                location_site=loc,
                bangladesh_division=div,
                study_period_start_year=start_yr,
                study_period_end_year=end_yr,
                notes=notes,
                fields=f,
            )
        )
        idx += 1

    # 20-year overall Shigella isolation prevalence (Urban & Rural)
    add(
        site_key="urban",
        domain="Infectious_Disease_Epidemiology",
        pathogen="Shigella spp.",
        pathogen_q="isolation rates of Shigella",
        feature="Shigella culture positivity among under-5 diarrhea cases",
        feature_q="883/26804 (3.3%)",
        mtype="prevalence",
        mtype_q="883/26804 (3.3%)",
        mval=3.3,
        mval_q="883/26804 (3.3%)",
        start_yr=2001,
        end_yr=2020,
        yr_q="January 2001 and December 2020",
        npos=883,
        npos_q="883/26804 (3.3%)",
        n_tot=26804,
        n_tot_q="883/26804 (3.3%)",
        notes="20-year DDSS surveillance at urban Dhaka Hospital.",
    )
    add(
        site_key="rural",
        domain="Infectious_Disease_Epidemiology",
        pathogen="Shigella spp.",
        pathogen_q="isolation rates of Shigella",
        feature="Shigella culture positivity among under-5 diarrhea cases",
        feature_q="1263/15684 (8.1%)",
        mtype="prevalence",
        mtype_q="1263/15684 (8.1%)",
        mval=8.1,
        mval_q="1263/15684 (8.1%)",
        start_yr=2001,
        end_yr=2020,
        yr_q="January 2001 and December 2020",
        npos=1263,
        npos_q="1263/15684 (8.1%)",
        n_tot=15684,
        n_tot_q="1263/15684 (8.1%)",
        notes="20-year DDSS surveillance at rural Matlab Hospital (Chandpur, Chattogram Division).",
    )

    # Species distribution (Table 1)
    species_urban = [
        ("Shigella flexneri", "flexneri", 52.43, "463 (52.43)", 463),
        ("Shigella sonnei", "sonnei", 25.03, "221 (25.03)", 221),
        ("Shigella boydii", "boydii", 16.65, "147 (16.65)", 147),
        ("Shigella dysenteriae", "dysentreriae", 5.89, "52 (5.89)", 52),
    ]
    for sp, sp_q, pct, pq, cnt in species_urban:
        add(
            site_key="urban",
            domain="Infectious_Disease_Epidemiology",
            pathogen=sp,
            pathogen_q=sp_q,
            feature="Species proportion among Shigella isolates",
            feature_q="Trend of different Shigella species",
            mtype="prevalence",
            mtype_q=pq,
            mval=pct,
            mval_q=pq,
            start_yr=2001,
            end_yr=2020,
            yr_q="January 2001 and December 2020",
            npos=cnt,
            npos_q=pq,
            n_tot=883,
            n_tot_q="Total isolates (n = 883)",
            notes="Table 1 urban Dhaka Hospital (2001-2020).",
        )

    species_rural = [
        ("Shigella flexneri", "flexneri", 74.82, "945 (74.82)", 945),
        ("Shigella sonnei", "sonnei", 12.83, "162 (12.83)", 162),
        ("Shigella boydii", "boydii", 7.60, "96 (7.60)", 96),
        ("Shigella dysenteriae", "dysentreriae", 4.75, "60 (4.75)", 60),
    ]
    for sp, sp_q, pct, pq, cnt in species_rural:
        add(
            site_key="rural",
            domain="Infectious_Disease_Epidemiology",
            pathogen=sp,
            pathogen_q=sp_q,
            feature="Species proportion among Shigella isolates",
            feature_q="Trend of different Shigella species",
            mtype="prevalence",
            mtype_q=pq,
            mval=pct,
            mval_q=pq,
            start_yr=2001,
            end_yr=2020,
            yr_q="January 2001 and December 2020",
            npos=cnt,
            npos_q=pq,
            n_tot=1263,
            n_tot_q="Total isolates (n = 1263)",
            notes="Table 1 rural Matlab Hospital (2001-2020).",
        )

    # Last 5-year period (2016-2020) AMR summary reported in Discussion
    last5_sentence = "33.9% vs. 18.8%, 55.1% vs. 51.4%, 83.6% vs. 72.3%, 12.2% vs. 8.3% and 47.7% vs. 43.1%"
    last5_urban = [
        ("Ciprofloxacin", "ciprofloxacin", 72.3, "83.6% vs. 72.3%"),
        ("Azithromycin", "azithromycin", 51.4, "55.1% vs. 51.4%"),
        ("Mecillinam", "mecillinam", 18.8, "33.9% vs. 18.8%"),
        ("Ceftriaxone", "ceftriaxone", 8.3, "12.2% vs. 8.3%"),
        ("Multidrug resistance (>=2 of 4 drugs)", "multidrug resistance", 43.1, "47.7% vs. 43.1%"),
    ]
    for drug, dq, val, vq in last5_urban:
        add(
            site_key="urban",
            pathogen="Shigella spp.",
            pathogen_q="Shigella isolates among under-5 children",
            feature=drug,
            feature_q=dq,
            mtype="resistance_rate",
            mtype_q=last5_sentence,
            mval=val,
            mval_q=vq,
            start_yr=2016,
            end_yr=2020,
            yr_q="in last 5-year period",
            notes="5-year pooled resistance rate (2016-2020) in urban Dhaka Hospital (Discussion).",
        )

    last5_rural = [
        ("Ciprofloxacin", "ciprofloxacin", 83.6, "83.6% vs. 72.3%"),
        ("Azithromycin", "azithromycin", 55.1, "55.1% vs. 51.4%"),
        ("Mecillinam", "mecillinam", 33.9, "33.9% vs. 18.8%"),
        ("Ceftriaxone", "ceftriaxone", 12.2, "12.2% vs. 8.3%"),
        ("Multidrug resistance (>=2 of 4 drugs)", "multidrug resistance", 47.7, "47.7% vs. 43.1%"),
    ]
    for drug, dq, val, vq in last5_rural:
        add(
            site_key="rural",
            pathogen="Shigella spp.",
            pathogen_q="Shigella isolates among under-5 children",
            feature=drug,
            feature_q=dq,
            mtype="resistance_rate",
            mtype_q=last5_sentence,
            mval=val,
            mval_q=vq,
            start_yr=2016,
            end_yr=2020,
            yr_q="in last 5-year period",
            notes="5-year pooled resistance rate (2016-2020) in rural Matlab Hospital (Discussion).",
        )

    # 2020 annual endpoint (Table 3 urban, Table 4 rural)
    urban_2020 = [
        ("Ciprofloxacin", "Ciprofloxacin resistance (%)", 68.4, "68.4"),
        ("Azithromycin", "Azithromycin resistance (%)", 66.67, "66.67"),
        ("Mecillinam", "Mecillinam resistance (%)", 11.11, "11.11"),
        ("Ceftriaxone", "Ceftriaxone resistance (%)", 10.53, "10.53"),
        ("Multidrug resistance (>=2 of 4 drugs)", "Multidrug resistance (%)", 58.82, "58.82"),
    ]
    for drug, dq, val, vq in urban_2020:
        add(
            site_key="urban",
            pathogen="Shigella spp.",
            pathogen_q="shigellosis from 2001–2020 in urban site",
            feature=drug,
            feature_q=dq,
            mtype="resistance_rate",
            mtype_q=dq,
            mval=val,
            mval_q=vq,
            start_yr=2020,
            end_yr=2020,
            yr_q="2020",
            notes="Table 3 annual resistance percentage for 2020 in urban Dhaka Hospital.",
        )

    rural_2020 = [
        ("Ciprofloxacin", "Ciprofloxacin resistance (%)", 91.67, "91.67"),
        ("Azithromycin", "Azithromycin resistance (%)", 56.25, "56.25"),
        ("Mecillinam", "Mecillinam resistance (%)", 25.0, "25.0"),
        ("Ceftriaxone", "Ceftriaxone resistance (%)", 18.75, "18.75"),
        ("Multidrug resistance (>=2 of 4 drugs)", "Multidrug resistance (%)", 55.56, "55.56"),
    ]
    for drug, dq, val, vq in rural_2020:
        add(
            site_key="rural",
            pathogen="Shigella spp.",
            pathogen_q="shigellosis from 2001–2020 in rural site",
            feature=drug,
            feature_q=dq,
            mtype="resistance_rate",
            mtype_q=dq,
            mval=val,
            mval_q=vq,
            start_yr=2020,
            end_yr=2020,
            yr_q="2020",
            notes="Table 4 annual resistance percentage for 2020 in rural Matlab Hospital.",
        )

    return recs


def build_pmc11813092() -> list[dict[str, Any]]:
    pid = "PMC11813092"
    doi = "10.1371/journal.pntd.0012866"
    fp = f"data/downloads/{pid}/main.xml"

    base_fields = {
        "doi": {"target_text": "10.1371/journal.pntd.0012866"},
        "specimen_or_source": {"target_text": "Serum samples", "normalized": "Serum"},
        "population_group": {
            "target_text": "suspected individuals aged between 5 and 65 years",
            "normalized": "Febrile patients aged 5-65 years presenting for dengue testing",
        },
        "assay_or_method": {
            "target_text": "VIASURE Zika, Dengue & Chikungunya Real Time RT-PCR Detection Kit",
            "normalized": "Multiplex real-time RT-PCR (VIASURE Zika/Dengue/Chikungunya)",
        },
        "location_site": {
            "target_text": "diagnostic facility of icddr,b at Mohakhali, Dhaka",
            "normalized": "icddr,b diagnostic facility, Mohakhali, Dhaka",
        },
        "bangladesh_division": {"target_text": "Dhaka, Bangladesh", "normalized": "Dhaka"},
        "study_period_start_year": {"target_text": "between July and December in 2023", "normalized": 2023},
        "study_period_end_year": {"target_text": "between July and December in 2023", "normalized": 2023},
    }

    recs: list[dict[str, Any]] = []

    def add(
        rid: str,
        domain: str,
        domain_q: str,
        pathogen: str,
        pathogen_q: str,
        feature: str,
        feature_q: str,
        mtype: str,
        mtype_q: str,
        mval: float | int,
        mval_q: str,
        munit: str,
        npos: int | None,
        npos_q: str | None,
        n_tot: int | None,
        n_tot_q: str | None,
        assay_override: tuple[str, str] | None = None,
        notes: str | None = None,
    ) -> None:
        f = dict(base_fields)
        f["study_domain"] = {"target_text": domain_q, "normalized": domain}
        f["pathogen_or_condition"] = {"target_text": pathogen_q, "normalized": pathogen}
        f["target_feature"] = {"target_text": feature_q, "normalized": feature}
        f["metric_type"] = {"target_text": mtype_q, "normalized": mtype}
        f["metric_value"] = {"target_text": mval_q, "normalized": mval}
        f["metric_unit"] = {"target_text": mval_q, "normalized": munit}
        if npos is not None and npos_q is not None:
            f["n_positive"] = {"target_text": npos_q, "normalized": npos}
        if n_tot is not None and n_tot_q is not None:
            f["sample_size"] = {"target_text": n_tot_q, "normalized": n_tot}
        assay = "Multiplex real-time RT-PCR (VIASURE Zika/Dengue/Chikungunya)"
        if assay_override:
            assay, aq = assay_override
            f["assay_or_method"] = {"target_text": aq, "normalized": assay}
        recs.append(
            make_record(
                record_id=rid,
                paper_id=pid,
                doi=doi,
                file_path=fp,
                study_domain=domain,
                pathogen_or_condition=pathogen,
                target_feature=feature,
                metric_type=mtype,
                metric_value=mval,
                metric_unit=munit,
                n_positive=npos,
                sample_size=n_tot,
                specimen_or_source="Serum",
                population_group="Febrile patients aged 5-65 years presenting for dengue testing",
                assay_or_method=assay,
                location_site="icddr,b diagnostic facility, Mohakhali, Dhaka",
                bangladesh_division="Dhaka",
                study_period_start_year=2023,
                study_period_end_year=2023,
                notes=notes,
                fields=f,
            )
        )

    # 1. ZIKV overall positivity (%)
    add(
        rid=f"{pid}-001",
        domain="Infectious_Disease_Epidemiology",
        domain_q="Concurrent transmission of Zika virus during the 2023 dengue outbreak",
        pathogen="Zika virus",
        pathogen_q="five ZIKV-positive samples (3.3%)",
        feature="ZIKV RNA positivity (all RT-PCR tested febrile cases)",
        feature_q="five ZIKV-positive samples (3.3%) were identified out of the 152 PCR samples",
        mtype="prevalence",
        mtype_q="five ZIKV-positive samples (3.3%) were identified out of the 152 PCR samples",
        mval=3.3,
        mval_q="3.3%",
        munit="%",
        npos=5,
        npos_q="five ZIKV-positive samples",
        n_tot=152,
        n_tot_q="152 PCR samples",
        notes="All 5 cases were male, median age 24 years, living within a 1-km radius in Dhaka with no recent international travel.",
    )

    # 2. DENV RT-PCR positive count
    add(
        rid=f"{pid}-002",
        domain="Dengue",
        domain_q="2023 dengue outbreak in Dhaka, Bangladesh",
        pathogen="Dengue virus",
        pathogen_q="50 as tested PCR-positive for DENV",
        feature="DENV RNA positivity (RT-PCR tested febrile cases)",
        feature_q="50 as tested PCR-positive for DENV",
        mtype="prevalence",
        mtype_q="RT-PCR was performed on 152 samples, resulting in 50 as tested PCR-positive for DENV",
        mval=50,
        mval_q="50 as tested PCR-positive for DENV",
        munit="count",
        npos=50,
        npos_q="50 as tested PCR-positive for DENV",
        n_tot=152,
        n_tot_q="RT-PCR was performed on 152 samples",
        notes="Exact count reported; 50 of 152 RT-PCR tested febrile patients were DENV-positive.",
    )

    # 3. DENV-ZIKV co-infection count among DENV-positive cases
    add(
        rid=f"{pid}-003",
        domain="Dengue",
        domain_q="DENV-ZIKV co-infection",
        pathogen="Dengue virus / Zika virus co-infection",
        pathogen_q="indicating a DENV-ZIKV co-infection",
        feature="DENV-ZIKV co-infection among DENV PCR-positive cases",
        feature_q="Among the 50 DENV-positive samples, one was also positive for ZIKV",
        mtype="prevalence",
        mtype_q="Among the 50 DENV-positive samples, one was also positive for ZIKV",
        mval=1,
        mval_q="one was also positive for ZIKV",
        munit="count",
        npos=1,
        npos_q="one was also positive for ZIKV",
        n_tot=50,
        n_tot_q="Among the 50 DENV-positive samples",
        notes="First documented DENV-ZIKV co-infection in Bangladesh (Case-4; DENV Ct 29.24, ZIKV Ct 34.16, NS1 RDT negative).",
    )

    # 4. ZIKV mono-infection among DENV-negative cases
    add(
        rid=f"{pid}-004",
        domain="Infectious_Disease_Epidemiology",
        domain_q="Concurrent transmission of Zika virus",
        pathogen="Zika virus",
        pathogen_q="four tested positive for ZIKV",
        feature="ZIKV mono-infection among DENV PCR-negative febrile cases",
        feature_q="Rest of 102 DENV-negative samples, four tested positive for ZIKV",
        mtype="prevalence",
        mtype_q="Rest of 102 DENV-negative samples, four tested positive for ZIKV",
        mval=4,
        mval_q="four tested positive for ZIKV",
        munit="count",
        npos=4,
        npos_q="four tested positive for ZIKV",
        n_tot=102,
        n_tot_q="102 DENV-negative samples",
        notes="All four ZIKV mono-infected cases tested negative by Dengue NS1 rapid diagnostic test.",
    )

    # 5. Pathogen genomics: Asian sublineage confirmation via WGS
    add(
        rid=f"{pid}-005",
        domain="Pathogen_Genomics",
        domain_q="Phylogenetic analysis revealed the ZIKV strains were part of the Asian lineage",
        pathogen="Zika virus",
        pathogen_q="All three BD ZIKV strains were closely related to each other and classified under the Asian sublineage",
        feature="Asian sublineage (E-gene phylogeny & complete genome WGS)",
        feature_q="classified under the Asian sublineage",
        mtype="serotype_proportion",
        mtype_q="All three BD ZIKV strains were closely related to each other and classified under the Asian sublineage",
        mval=3,
        mval_q="All three BD ZIKV strains",
        munit="count",
        npos=3,
        npos_q="All three BD ZIKV strains",
        n_tot=3,
        n_tot_q="three Zika strains with Ct values less than 32",
        assay_override=(
            "Oxford Nanopore MinION MK1C WGS + IQ-TREE2 E-gene phylogeny",
            "sequenced on MinION MK1C device",
        ),
        notes="GenBank accessions PQ203661, PQ129494, PQ129495; clustered with 2019 Cambodian and Chinese strains.",
    )

    return recs


def main() -> None:
    papers = {
        "PMC9477272": build_pmc9477272(),
        "PMC9678309": build_pmc9678309(),
        "PMC11813092": build_pmc11813092(),
    }
    for pid, recs in papers.items():
        path = OUT / f"{pid}.raw.json"
        path.write_text(json.dumps(recs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {len(recs)} raw records -> {path}")


def run_build() -> None:
    main()


# All IDs verified via EMBL-EBI OLS (ncbitaxon & doid)
TAXON_MAP: dict[str, int | None] = {
    "Escherichia coli": 562,
    "Klebsiella spp.": 570,
    "Streptococcus spp.": 1301,
    "Enterococcus spp.": 1350,
    "Pseudomonas spp.": 286,
    "Coagulase-negative Staphylococcus spp.": 1279,
    "Shigella spp.": 620,
    "Shigella flexneri": 623,
    "Shigella sonnei": 624,
    "Shigella boydii": 621,
    "Shigella dysenteriae": 622,
    "Dengue virus": 12637,
    "Zika virus": 64320,
    "Dengue virus / Zika virus co-infection": None,
    "Community-acquired urinary tract infection (CA-UTI)": None,
    "Gram-negative uropathogens (combined)": None,
    "Gram-positive uropathogens (combined)": None,
    "All CA-UTI uropathogens (patient-level)": None,
}

# Paper/condition -> (ontology_id, ontology_name, verbatim_quote_in_xml)
def resolve_ontology(rec: dict) -> tuple[str, str, str]:
    pid = rec["paper_id"]
    if pid == "PMC9477272":
        return ("DOID:0080784", "urinary tract infection", "Urinary tract infection")
    if pid == "PMC9678309":
        return ("DOID:12385", "shigellosis", "shigellosis")
    # PMC11813092
    if rec["study_domain"] == "Dengue":
        return ("DOID:12205", "dengue disease", "dengue")
    return ("DOID:0060478", "Zika fever", "Zika virus")


def enrich_file(raw_path: Path) -> None:
    records = json.loads(raw_path.read_text(encoding="utf-8"))
    enriched = []
    for rec in records:
        taxid = TAXON_MAP.get(rec["pathogen_or_condition"])
        onto_id, onto_name, onto_q = resolve_ontology(rec)

        prov = rec["provenance"]
        fields = prov.setdefault("fields", {})
        fields["license"] = {
            "target_text": "https://creativecommons.org/licenses/by/4.0/",
            "normalized": "CC BY 4.0",
        }
        fields["permissive_license"] = {
            "target_text": "https://creativecommons.org/licenses/by/4.0/",
            "normalized": True,
        }
        if taxid is not None:
            pathogen_quote = fields.get("pathogen_or_condition", {}).get("target_text")
            fields["ncbi_taxon_id"] = {
                "target_text": pathogen_quote,
                "normalized": taxid,
            }
        fields["ontology_id"] = {"target_text": onto_q, "normalized": onto_id}
        fields["ontology_name"] = {"target_text": onto_q, "normalized": onto_name}

        # Preserve clean schema key order
        new_rec = {
            "record_id": rec["record_id"],
            "paper_id": rec["paper_id"],
            "doi": rec["doi"],
            "license": "CC BY 4.0",
            "permissive_license": True,
            "study_domain": rec["study_domain"],
            "pathogen_or_condition": rec["pathogen_or_condition"],
            "ncbi_taxon_id": taxid,
            "target_feature": rec["target_feature"],
            "ontology_id": onto_id,
            "ontology_name": onto_name,
            "metric_type": rec["metric_type"],
            "metric_value": rec["metric_value"],
            "metric_unit": rec["metric_unit"],
            "n_positive": rec["n_positive"],
            "sample_size": rec["sample_size"],
            "specimen_or_source": rec["specimen_or_source"],
            "population_group": rec["population_group"],
            "assay_or_method": rec["assay_or_method"],
            "location_site": rec["location_site"],
            "bangladesh_division": rec["bangladesh_division"],
            "study_period_start_year": rec["study_period_start_year"],
            "study_period_end_year": rec["study_period_end_year"],
            "notes": rec.get("notes"),
            "provenance": prov,
        }
        enriched.append(new_rec)

    raw_path.write_text(json.dumps(enriched, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Enriched {len(enriched)} records in {raw_path.name}")


def enrich_all() -> None:
    for pid in ("PMC9477272", "PMC9678309", "PMC11813092"):
        enrich_file(OUT / f"{pid}.raw.json")



if __name__ == "__main__":
    run_build()
    enrich_all()

