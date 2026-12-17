# Prevalence of baseline adjustment in change-endpoint trials

How often do Phase 3 and Phase 2/3 trials with a change-from-baseline primary endpoint fail
to adjust for the baseline value of the outcome, and what does that cost? This folder holds
the full pipeline: from the ClinicalTrials.gov registry to the hand-coding interface (part 1),
the blind LLM second coder (part 2), and every statistical result (part 3).

```
1_registry_to_coder/   Python: registry download -> trial table -> samples -> SAP text -> coder
2_llm_coder/           Python + agent workflow: blind second coding of the same trials
3_analysis/            R (dplyr): every number in the paper; results in 3_analysis/output/
data/                  inputs and intermediate files shared by the three parts
```

## Part 1: registry to coder (`1_registry_to_coder/`, run each script from that folder)

| Step | Script | Output |
|---|---|---|
| | `registry.py` | shared definitions: change-endpoint rule, phase groups, mechanical classifier of posted analyses |
| 1 | `01_download_registry.py` | `data/trials.jsonl.gz` and the list of its trials, `data/snapshot_trials.csv` (snapshot of 2026-12-07; re-running the query downloads a new one, `--from-list` rebuilds this one) |
| 2 | `02_trial_table.py` | `data/trials.csv`, one row per trial: everything part 3 needs |
| 3 | `03_draw_samples.py` | `data/sample_blockA.csv`, `data/sample_blockB.csv` (replays the three drawing stages with the original seeds) |
| 4 | `04_sap_text.py` | SAP PDFs, page text (OCR for scanned SAPs) and page-marked text: `data/sap_pdf/`, `data/sap_pages/`, `data/sap_marked/` |
| 5 | `05_build_coder.py` | `coder/coder_data.js` for the coding page |
| – | open `coder/index.html` | hand coding; export the codes to `coder/codes_<coder>_<date>.json` |
| 6 | `06_apply_corrections.py` | applies `data/codes/code_overrides.csv` (code corrections) and `data/codes/evidence_additions.csv` (coder-approved evidence); writes `data/codes.csv` |
| 7 | `07_vr_arms.py` | `data/vr_arms.csv`, per-arm baseline / follow-up / change SDs |
| 8 | `08_condition_areas.py` | `data/condition_areas.csv`, top-level MeSH disease areas of each trial (from the live API) |
| 9 | `09_locate_quotes.py` | `data/codes/quote_locations.csv`: the document and page of each evidence quote, found in the posted documents (for Additional file 3) |
| – | `tools/ocr_pages.py` | not part of the pipeline: OCR of selected SAP pages, used once to read garbled passages whose quotes the coder then approved |

## Part 2: LLM second coder (`2_llm_coder/`)

| Step | File | What it does |
|---|---|---|
| 1 | `01_build_inputs.py` | coding order (`data/llm_coder/sample.csv`) and blind inputs per trial (`data/llm_coder/inputs/`) |
| 2 | `run_llm_coder.workflow.js` + `agent_brief.md` + `instructions.md` | one blind agent per trial writes `data/llm_coder/out/<NCT>.json` (Claude Code workflow; args `{root, ncts}`). A rerun will not reproduce the stored outputs exactly; `data/llm_coder/out/` is the record. |
| 3 | `02_verify_quotes.py` | checks every quote against its source; writes `data/llm_codes.csv` |
| 4 | `03_instructions_for_paper.py` | writes the coding instructions, verbatim, as LaTeX for Additional file 2 of the paper (`additional_files/author_rules.tex`, from the coding tool; `additional_files/llm_rules.tex`, from `instructions.md`); requires pandoc |

## Part 3: analysis (`3_analysis/`, run `Rscript run_all.R` from that folder)

| Script | Result |
|---|---|
| `01_change_endpoint_prevalence.R` | pi1 by sponsor, by trials and by enrollment |
| `02_nonadjustment_prevalence.R` | Block A and B tables, weighted pi2 with stratified Jeffreys intervals, contrasts, sensitivity range |
| `03_coder_agreement.R` | human vs LLM agreement and Cohen's kappa, before and after reconciliation (in-scope trials, and all double-coded trials) |
| `04_variance_reduction.R` | variance reduction from registry SDs (r and K both estimated); by disease area and follow-up length |
| `05_cost_and_power.R` | annual savings by sponsor as a range (equal cost per trial / per participant), each input varied one at a time at both ends; power gain (spending sources in the script header) |
| `06_who_does_not_adjust.R` | profile of trials with and without an SAP, with and without a posted analysis; non-adjustment by era, size, blinding |
| `07_trial_table.R` | every coded trial with its code, the LLM's code and the evidence: `output/trial_table.csv` (internal labels) and `output/additional_file_3.csv` (the paper's Additional file 3, with the author's exclusion reasons from `data/codes/exclusion_reasons.csv`) |
| `08_other_phases.R` | all phases, descriptive (registry only; Additional file 4) |
| `09_tables.R` | numeric rows of the paper's Tables 1-2, the strata table of Additional file 2, and the tables of Additional file 4 (`af4_*.tex`) as LaTeX (`output/tables/*.tex`), which the manuscript (`trials.tex`) and the additional files read in; captions, headers and notes are in those files |

## Key definitions

* **Population**: randomized trials with posted results, Phase 3 or Phase 2/3, registry status not
  TERMINATED, with a primary endpoint that is a change from baseline (`change_primary` in
  `data/trials.csv`).
* **Codes**: ADJ (baseline of the outcome is a covariate, or a constrained / shared baseline as in
  cLDA), UNADJ (no baseline covariate, including conditional adjustment), UNCLEAR, NO_METHODS,
  DESCRIPTIVE (no between-arm test), EXCLUDE (not in scope: e.g. extension studies, binary
  primaries). Source ladder: SAP; then other posted documents and the registry; then
  publications, registry-linked first.
* **Labels**: coder labels are block letter + `draw_order` (A1 ..., B1 ...).

## Software

Python 3.9.6 (`requirements.txt`); `pdftotext` (poppler 26.04.0), `tesseract` 5.5.1, and `pandoc` 3.8.3 on the path.
R 4.5.2 with dplyr 1.1.4, tidyr 1.3.2, readr 2.1.6 (`3_analysis/install_packages.R`);
`run_all.R` writes `output/session_info.txt`.

The samples are drawn with Python's `random` module, seeded with the values in
`03_draw_samples.py`. Re-running that script under Python 3.9.6 with the snapshot of
2026-12-07 regenerates the coded samples exactly; string seeding and `random.shuffle` have
been stable since Python 3.2, but other versions have not been tested.

## What is in this repository

Everything except the registry download, the SAP documents, and files derived from them,
which are rebuilt by running the pipeline:

| Not included | Rebuilt by |
|---|---|
| `data/trials.jsonl.gz`, the registry snapshot of 2026-12-07 | `1_registry_to_coder/01_download_registry.py --from-list` |
| `data/sap_pdf/`, `data/sap_pages/`, `data/sap_marked/` | `1_registry_to_coder/04_sap_text.py` |
| `1_registry_to_coder/coder/coder_data.js` | `1_registry_to_coder/05_build_coder.py` |
| `data/llm_coder/inputs/` | `2_llm_coder/01_build_inputs.py` |

The snapshot is recorded in `data/snapshot_trials.csv`: every trial in it, with the date its
record was last updated. `--from-list` downloads exactly these trials and reports any record
updated since; for those, the version used here is in the record's history of changes on
ClinicalTrials.gov. Sponsors can also remove SAP documents.

To reproduce the paper, use `--from-list`. Running `01_download_registry.py` with no option
runs the query afresh: it downloads the trials that match it today and overwrites
`data/snapshot_trials.csv` with them, so the paper's list is then recoverable only from git.

Part 3, and with it every number in the paper, runs from the files in this repository alone
and is deterministic (the random draws for the intervals are seeded). Its inputs from parts 1 and 2 are included as
frozen records: the trial table (`data/trials.csv`), the samples, the hand codes and the
coder-approved corrections, evidence, and exclusion reasons
(`1_registry_to_coder/coder/codes_*.json`, `data/codes/`), the LLM coder outputs
(`data/llm_coder/out/`, which a rerun would not reproduce exactly),
the per-arm standard deviations (`data/vr_arms.csv`), and `data/condition_areas.csv`
(fetched 2026-12-15).

## License

Code: MIT (see `LICENSE`). ClinicalTrials.gov data are from the U.S. National Library of Medicine.
