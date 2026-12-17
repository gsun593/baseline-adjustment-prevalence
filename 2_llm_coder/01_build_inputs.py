"""Step 1. Build the blind inputs for the LLM second coder (see instructions.md).

Which trials: every in-scope hand-coded trial, i.e. Block A main draws plus Block B,
excluding registry-TERMINATED trials (295 trials), in a fixed random order:
  llm_order 1-50    pilot: 50 trials drawn with seed 20261210 from the in-scope trials
                    of the original waves, sorted by NCT
  llm_order 51-295  scale-up: all remaining in-scope trials, seed '20261210-ext'

Per trial, data/llm_coder/inputs/<NCT>/ holds ONLY what the coder may see:
  sap.txt            the page-marked SAP text (copy of data/sap_marked/<NCT>.txt)  [rule S1]
  other_docs/*.txt   other posted documents (protocol, other SAP versions; not consent
                     forms), page-marked like sap.txt                              [rule S2]
  refs.json          references and links listed by the ClinicalTrials.gov record
                     (live API: referencesModule)                                  [rule S3]
Nothing about the human code, the posted results analysis or the mechanical class.

Output: data/llm_coder/sample.csv (nct, llm_order, block) and data/llm_coder/inputs/
"""
import json
import random
import subprocess
import sys
import time

import pandas as pd
import requests

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "1_registry_to_coder"))
import registry as R  # noqa: E402

OUT = R.DATA / "llm_coder"
INPUTS = OUT / "inputs"
REFERENCES_API = "https://clinicaltrials.gov/api/v2/studies/{}?fields=protocolSection.referencesModule"


def shuffled(frame, seed):
    order = list(range(len(frame)))
    random.Random(seed).shuffle(order)
    return frame.iloc[order].reset_index(drop=True)


def coding_order():
    trials = pd.read_csv(R.DATA / "trials.csv", keep_default_na=False).set_index("nct")
    block_A = pd.read_csv(R.DATA / "sample_blockA.csv").query("set == 'main'").assign(block="A_sap_only")
    block_B = pd.read_csv(R.DATA / "sample_blockB.csv").assign(block="B_validation")
    in_scope = pd.concat([block_A, block_B], ignore_index=True)
    in_scope = in_scope[in_scope.nct.map(trials.status) != "TERMINATED"]

    # pilot: drawn when only the original waves existed
    original = in_scope[in_scope.wave == "orig"][["nct", "block"]].sort_values("nct")
    pilot = shuffled(original, 20261210).head(50)

    # scale-up: everything else
    rest = in_scope[~in_scope.nct.isin(pilot.nct)][["nct", "block"]].sort_values("nct")
    rest = shuffled(rest, "20261210-ext")

    order = pd.concat([pilot, rest], ignore_index=True)
    order.insert(1, "llm_order", range(1, len(order) + 1))
    return order


def pdf_to_marked_text(pdf, txt):
    raw = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True).stdout
    txt.write_text("\n".join(f"\n===== PAGE {i} =====\n{page}" for i, page in enumerate(raw.split("\f"), 1)))
    return len(raw.strip())


def is_other_document(doc):
    """Posted documents the coder may read under rule S2: not the SAP itself, not consent forms."""
    if doc.get("hasSap") or doc.get("typeAbbrev") == "ICF":
        return False
    return not (doc.get("hasIcf") and not doc.get("hasProtocol"))


def build_inputs(nct, documents):
    folder = INPUTS / nct
    if (folder / "refs.json").exists():
        return   # already built
    (folder / "other_docs").mkdir(parents=True, exist_ok=True)
    (folder / "sap.txt").write_text((R.DATA / "sap_marked" / f"{nct}.txt").read_text())

    for doc in filter(is_other_document, documents):
        pdf = folder / "other_docs" / doc["filename"]
        response = requests.get(R.document_url(nct, doc["filename"]), timeout=120)
        response.raise_for_status()
        pdf.write_bytes(response.content)
        n_chars = pdf_to_marked_text(pdf, folder / "other_docs" / (doc["filename"][:-4] + ".txt"))
        pdf.unlink()   # keep the text only
        if n_chars < 300:
            print(nct, doc["filename"], "has little text (scanned?)")
        time.sleep(0.5)

    refs = requests.get(REFERENCES_API.format(nct), timeout=60).json()
    (folder / "refs.json").write_text(json.dumps(refs.get("protocolSection", {}).get("referencesModule", {}), indent=1))
    time.sleep(0.3)


def main():
    order = coding_order()
    documents = {}
    for st in R.iter_trials():
        if R.nct_id(st) in set(order.nct):
            documents[R.nct_id(st)] = st.get("documentSection", {}).get("largeDocumentModule", {}).get("largeDocs", [])

    for _, row in order.iterrows():
        build_inputs(row.nct, documents[row.nct])

    order.to_csv(OUT / "sample.csv", index=False)
    (OUT / "out").mkdir(exist_ok=True)
    print(f"{len(order)} trials in data/llm_coder/sample.csv")


if __name__ == "__main__":
    main()
