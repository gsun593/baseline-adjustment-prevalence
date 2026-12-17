"""Step 2. Flatten the registry snapshot into one row per trial.

Output: data/trials.csv. Every later step (sample frames, and all of the statistical
analysis in 3_analysis/) reads this table instead of the raw JSON.

Columns
  nct, title, sponsor, sponsor_class, industry, phase (as registered), phase_group, status
  enrollment, conditions, primary_completion (YYYY-MM or YYYY-MM-DD)
  masking, intervention_model, primary_purpose, n_primary_outcomes
  has_protocol_doc, has_sap, sap_files (';'-separated file names)
  change_screen     any primary outcome passes the broad 'change / from baseline' screen
  change_primary    any screened primary outcome passes the tightened change definition
                    (= the change-endpoint population)
  posted_class      mechanical class of the posted analysis of the screened primary outcomes
                    (no_analysis / adj / unadj / mixed_unstated / regression_unstated / other;
                    empty when change_screen is False)
  primary_outcome   title of the first screened primary outcome
"""
import pandas as pd

import registry as R


def trial_row(st):
    protocol = st["protocolSection"]
    design = protocol["designModule"]
    design_info = design.get("designInfo", {})
    docs = st.get("documentSection", {}).get("largeDocumentModule", {}).get("largeDocs", [])
    saps = R.sap_documents(st)
    screened = R.change_primary_outcomes(st)

    return {
        "nct": R.nct_id(st),
        "title": protocol["identificationModule"].get("briefTitle", ""),
        "sponsor": protocol["sponsorCollaboratorsModule"]["leadSponsor"].get("name", ""),
        "sponsor_class": protocol["sponsorCollaboratorsModule"]["leadSponsor"].get("class", ""),
        "industry": R.is_industry(st),
        "phase": "/".join(design.get("phases", []) or ["NA"]),
        "phase_group": R.phase_group(st),
        "status": R.overall_status(st),
        "enrollment": design.get("enrollmentInfo", {}).get("count"),
        "conditions": "; ".join(protocol.get("conditionsModule", {}).get("conditions", [])[:3]),
        "primary_completion": protocol["statusModule"].get("primaryCompletionDateStruct", {}).get("date", ""),
        "masking": design_info.get("maskingInfo", {}).get("masking", ""),
        "intervention_model": design_info.get("interventionModel", ""),
        "primary_purpose": design_info.get("primaryPurpose", ""),
        "n_primary_outcomes": len(protocol.get("outcomesModule", {}).get("primaryOutcomes", [])),
        "has_protocol_doc": any(d.get("hasProtocol") for d in docs),
        "has_sap": bool(saps),
        "sap_files": ";".join(d["filename"] for d in saps),
        "change_screen": bool(screened),
        "change_primary": R.has_change_primary(st),
        "posted_class": R.posted_analysis_class(screened) if screened else "",
        "primary_outcome": screened[0].get("title", "") if screened else "",
    }


def main():
    trials = pd.DataFrame(trial_row(st) for st in R.iter_trials())
    trials.to_csv(R.DATA / "trials.csv", index=False)
    print(f"{len(trials)} trials written to data/trials.csv")
    print(f"change-endpoint population (all phases): {trials.change_primary.sum()}")


if __name__ == "__main__":
    main()
