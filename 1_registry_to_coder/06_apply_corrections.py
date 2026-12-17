"""Step 6. Apply documented corrections to the hand codes and export them as a flat table.

Input   coder/codes_*.json            the newest export from the HTML coder
        data/codes/code_overrides.csv corrections made outside the coder, one row each
                                      (nct, code, source, reason, date)
        data/llm_coder/out/<NCT>.json the LLM second coder's evidence, used as the
                                      evidence for corrections whose source is
                                      'human slip (LLM second coder)'
        data/codes/evidence_additions.csv  evidence approved by the coder after export
                                      (OCR of SAP pages where the coder had recorded only a
                                      location, replacement evidence, and three quotes typed
                                      into the coder after the first export), one row each
                                      (nct, label, ev_page, ev_quote, source, date)

Rules for corrections
  * A correction changes the code, and a dated note records the old code, source and reason.
  * Human coding slips found by comparison with the LLM second coder (confirmed by the
    human coder) take the LLM coder's verified quotes as evidence; the old evidence moves to
    the notes. Disagreements the human coder did not call a slip are left unchanged.
  * Any correction made after comparison with the LLM second coder (source 'human slip ...'
    or '... after LLM second coder') is undone for code_before_reconciliation, so the
    independent agreement uses the code as first coded.
  * Evidence additions replace the evidence; the old evidence moves to the notes.

Output  the export, updated in place (a one-time backup goes to data/codes/; the backup kept is
        of the first export, 2026-12-15T03:21, and re-running this script on it reproduces
        data/codes.csv exactly)
        coder/codes_seed.js           the same codes, merged into the browser coder on load
                                      (an entry replaces the browser's copy only if newer)
        data/codes.csv                one row per sampled trial:
            nct, block, label, code, code_before_reconciliation, vague_sap,
            confidence, ev_page, ev_quote, notes
          code_before_reconciliation  the code before the LLM-comparison slip corrections
                                      (for the independent inter-coder agreement)
          vague_sap                   SAP vague enough that the LLM coder called it UNCLEAR
                                      and the human coder kept a determinate code; the
                                      analysis recodes these as UNCLEAR in a sensitivity check
"""
import datetime
import json
import pathlib
import re
import shutil

import pandas as pd

from registry import DATA

CODER = pathlib.Path(__file__).resolve().parent / "coder"

# Evidence for two corrections whose source lies outside the coder's SAP view.
EXTRA_EVIDENCE = {
    "NCT04099667": ("SAP_001.pdf p.8 (s3.4, OCR)",
                    "3.4 Efficacy. All efficacy data will be listed by double-blind treatment group and subject ID. "
                    "3.4.1 Modified Ashworth Scale (MAS): The observed MAS score and change from Baseline in MAS for each "
                    "muscle group will be summarized by treatment group and visit separated for the DBP and OLE."),
    "NCT05850494": ("Prot_002.pdf p.56 (protocol; SAP redacted)",
                    "A Mixed Model Repeated Measures analysis with treatment sequence, period, average baseline FEV1, "
                    "and treatment as fixed effects, and participant within sequence as the random effect will be used."),
}

# Notes added without changing the code (date, note).
EXTRA_NOTES = {
    "NCT03199469": ("2026-12-14", "A95: coded on the original plan. SAP v4.0 version history (p.6) documents what was removed: "
                    "'All comparisons and hypothesis testing has been removed from the primary analysis' and 'Removal of continuous "
                    "baseline values (e.g., age, ventilator status and duration ...) being used as covariates in the MMRM', i.e. the "
                    "pre-hold plan compared arms with an MMRM adjusting for baseline ventilation."),
    "NCT02338193": ("2026-12-14", "B20: posted SAP belongs to another trial (NCT03480022, PCOS); code kept UNADJ by user: "
                    "rung 3, the published paper agrees with the posted results analysis."),
    "NCT01301183": ("2026-12-14", "B14: kept UNADJ by user (plan/posted analysis first; publication's shared-baseline model "
                    "not used since the publication is only a fallback)."),
}

# Vague SAPs: human code determinate, LLM coder UNCLEAR, human coder kept their code (2026-12-15).
VAGUE_SAP = {"NCT03331185", "NCT03273387", "NCT02984644", "NCT05740813", "NCT02913521"}


def apply_overrides(codes, overrides, now):
    for _, row in overrides.iterrows():
        entry = codes.setdefault(row.nct, {"code": "", "flags": [], "baseline": "", "confidence": "",
                                           "ev_page": "", "ev_quote": "", "notes": ""})
        if entry.get("code") == row.code:
            continue
        old = entry.get("code") or "(uncoded)"
        entry["code"] = row.code
        entry["notes"] = (entry.get("notes", "").rstrip()
                          + f" [{row.date} correction {old}->{row.code}; source: {row.source}; {row.reason}]").strip()
        if row.nct in EXTRA_EVIDENCE and not entry.get("ev_quote"):
            entry["ev_page"], entry["ev_quote"] = EXTRA_EVIDENCE[row.nct]
        entry["updated"] = now
        print(f"{row.nct}: {old} -> {row.code}")


def use_llm_evidence_for_slips(codes, overrides, now):
    for nct in overrides[overrides.source.str.startswith("human slip")].nct:
        llm = json.loads((DATA / "llm_coder" / "out" / f"{nct}.json").read_text())
        pages = "; ".join(f"{q.get('file', 'sap.txt')} p.{q.get('page')}" for q in llm["evidence"])
        if llm.get("source", "").startswith("publication") and llm.get("publication"):
            pages += f" ({llm['publication']})"
        quote = "\n[...]\n".join(q["quote"] for q in llm["evidence"])
        entry = codes[nct]
        if entry.get("ev_quote") != quote:
            old = (str(entry.get("ev_page") or "") + " " + str(entry.get("ev_quote") or "")).strip()
            entry["notes"] = (entry.get("notes", "").rstrip() + f" [previous evidence: {old[:300]}]").strip()
            entry["ev_page"], entry["ev_quote"], entry["updated"] = pages, quote, now
            print(f"{nct}: evidence set from the LLM second coder")


def add_evidence(codes, additions, now):
    for _, row in additions.iterrows():
        entry = codes[row.nct]
        if entry.get("ev_quote") != row.ev_quote:
            old = (str(entry.get("ev_page") or "") + " " + str(entry.get("ev_quote") or "")).strip()
            if old:   # evidence entered where there was none needs no note
                entry["notes"] = (entry.get("notes", "").rstrip()
                                  + f" [{row.date} evidence replaced; source: {row.source}; previous evidence: {old[:300]}]").strip()
            entry["ev_page"], entry["ev_quote"], entry["updated"] = row.ev_page, row.ev_quote, now
            print(f"{row.nct}: evidence replaced ({row.source})")


def add_notes(codes, now):
    for nct, (date, note) in EXTRA_NOTES.items():
        entry = codes[nct]
        if note not in entry.get("notes", ""):
            entry["notes"] = (entry.get("notes", "").rstrip() + f" [{date} {note}]").strip()
            entry["updated"] = now


def code_before_reconciliation(entry):
    """Undo a correction prompted by the LLM comparison, using the dated note it left."""
    found = re.search(r"correction (\w+)->\w+; source: (?:human slip|[^;]*after LLM second coder)", entry.get("notes", ""))
    return found.group(1) if found else entry.get("code", "")


def main():
    export = max(CODER.glob("codes_*.json"), key=lambda p: p.stat().st_mtime)
    backup = DATA / "codes" / f"{export.stem}_before_overrides.json"
    if not backup.exists():
        shutil.copy2(export, backup)

    data = json.loads(export.read_text())
    codes = data["codes"]
    overrides = pd.read_csv(DATA / "codes" / "code_overrides.csv")
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    apply_overrides(codes, overrides, now)
    use_llm_evidence_for_slips(codes, overrides, now)
    add_evidence(codes, pd.read_csv(DATA / "codes" / "evidence_additions.csv"), now)
    add_notes(codes, now)

    data["overrides_applied"] = now
    export.write_text(json.dumps(data, indent=1))
    (CODER / "codes_seed.js").write_text("window.CODES_SEED = " + json.dumps(data).replace("</", "<\\/") + ";\n")

    # flat table of the sampled trials' codes
    block_A = pd.read_csv(DATA / "sample_blockA.csv").assign(block="A")
    block_B = pd.read_csv(DATA / "sample_blockB.csv").assign(block="B")
    sample = pd.concat([block_A, block_B], ignore_index=True)[["nct", "block", "draw_order"]]
    rows = []
    for _, s in sample.iterrows():
        entry = codes.get(s.nct, {})
        rows.append({"nct": s.nct, "block": s.block, "label": f"{s.block}{s.draw_order}",
                     "code": entry.get("code", ""),
                     "code_before_reconciliation": code_before_reconciliation(entry),
                     "vague_sap": s.nct in VAGUE_SAP,
                     "confidence": entry.get("confidence", ""),
                     "ev_page": entry.get("ev_page", ""), "ev_quote": entry.get("ev_quote", ""),
                     "notes": entry.get("notes", "")})
    pd.DataFrame(rows).to_csv(DATA / "codes.csv", index=False)
    print(f"{export.name} updated; data/codes.csv written ({len(rows)} sampled trials)")


if __name__ == "__main__":
    main()
