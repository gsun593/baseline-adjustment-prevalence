"""Step 8. Disease area of each change-endpoint trial (for the breakdown by condition).

ClinicalTrials.gov maps each trial's conditions to MeSH terms and lists their ancestors.
A trial belongs to every top-level MeSH disease category (tree C, plus F03 mental
disorders) that appears among its MeSH terms or their ancestors, so a trial can be in
several areas. Trials with no MeSH disease term are 'Unclassified'.

The MeSH mapping was not in the 2026-12-07 snapshot's field list, so it is fetched from the
live API for the population trials (Phase 3 / 2-3, change-endpoint, any status), the
sampled trials and the trials used for the variance reduction (data/vr_arms.csv). ClinicalTrials.gov re-derives these terms from the conditions as entered,
so they change rarely.

Output: data/condition_areas.csv  (nct, area), one row per trial and area
"""
import time

import pandas as pd
import requests

from registry import DATA

API = "https://clinicaltrials.gov/api/v2/studies"
FIELDS = "protocolSection.identificationModule.nctId,derivedSection.conditionBrowseModule"

# Top-level MeSH disease categories, shortened labels
AREAS = {
    "Infections": "Infections",
    "Neoplasms": "Neoplasms",
    "Musculoskeletal Diseases": "Musculoskeletal",
    "Digestive System Diseases": "Digestive system",
    "Stomatognathic Diseases": "Oral and dental",
    "Respiratory Tract Diseases": "Respiratory",
    "Otorhinolaryngologic Diseases": "Ear, nose and throat",
    "Nervous System Diseases": "Nervous system",
    "Eye Diseases": "Eye",
    "Urogenital Diseases": "Urogenital and pregnancy",
    "Female Urogenital Diseases and Pregnancy Complications": "Urogenital and pregnancy",
    "Male Urogenital Diseases": "Urogenital and pregnancy",
    "Cardiovascular Diseases": "Cardiovascular",
    "Hemic and Lymphatic Diseases": "Blood and lymphatic",
    "Congenital, Hereditary, and Neonatal Diseases and Abnormalities": "Congenital and neonatal",
    "Skin and Connective Tissue Diseases": "Skin and connective tissue",
    "Nutritional and Metabolic Diseases": "Nutritional and metabolic",
    "Endocrine System Diseases": "Endocrine",
    "Immune System Diseases": "Immune system",
    "Disorders of Environmental Origin": "Environmental",
    "Animal Diseases": "Other",
    "Pathological Conditions, Signs and Symptoms": "Signs and symptoms",
    "Occupational Diseases": "Other",
    "Chemically-Induced Disorders": "Chemically induced",
    "Wounds and Injuries": "Wounds and injuries",
    "Mental Disorders": "Mental disorders",
}


def areas_of(condition_module):
    terms = {m["term"] for m in condition_module.get("meshes", []) + condition_module.get("ancestors", [])}
    found = sorted({AREAS[t] for t in terms if t in AREAS})
    return found or ["Unclassified"]


def main():
    trials = pd.read_csv(DATA / "trials.csv", keep_default_na=False)
    population = trials[trials.phase_group.isin(["Phase 3", "Phase 2/3"]) & trials.change_primary.astype(str).eq("True")]
    sampled = pd.concat([pd.read_csv(DATA / "sample_blockA.csv"), pd.read_csv(DATA / "sample_blockB.csv")])
    vr_trials = pd.read_csv(DATA / "vr_arms.csv")
    wanted = sorted(set(population.nct) | set(sampled.nct) | set(vr_trials.nct))

    rows = []
    for start in range(0, len(wanted), 100):
        batch = wanted[start:start + 100]
        response = requests.get(API, params={"filter.ids": ",".join(batch), "fields": FIELDS, "pageSize": 100}, timeout=120)
        response.raise_for_status()
        for study in response.json()["studies"]:
            nct = study["protocolSection"]["identificationModule"]["nctId"]
            module = study.get("derivedSection", {}).get("conditionBrowseModule", {})
            rows += [{"nct": nct, "area": area} for area in areas_of(module)]
        time.sleep(0.3)

    out = pd.DataFrame(rows)
    out.to_csv(DATA / "condition_areas.csv", index=False)
    print(f"{out.nct.nunique()} of {len(wanted)} trials classified; {len(out)} trial-area rows")
    print(out.area.value_counts().to_string())


if __name__ == "__main__":
    main()
