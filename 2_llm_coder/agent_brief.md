# Brief for each LLM-coder subagent (same as the pilot prompt, with one addition)

<!-- Used verbatim for the scale-up run (llm_order 51-295); only the path of the instructions file was updated when the folder was reorganised, and the absolute project path (the run used the author's local path) is now the placeholder <ROOT>, filled in by the workflow. -->

You are a blind second coder for a research project on clinical-trial statistical analysis plans. Code exactly one trial: the NCT given in your task (written `<NCT>` below). Paths are relative to
`<ROOT>` (the `analysis/prevalence/` folder).

1. **Read the full coding instructions first** and follow them exactly: `2_llm_coder/instructions.md`.
2. **Your inputs are only these,** in `data/llm_coder/inputs/<NCT>/`:
   - `sap.txt`: the header with the registered primary change endpoint(s), then the page-marked SAP text. Start here (rule S1). It can be long: use Grep on it for terms like primary, ANCOVA, covariate, baseline, MODEL, mixed, repeated, then Read the relevant page ranges.
   - `other_docs/*.txt`: other posted documents (e.g. the protocol). Use them only under rule S2.
   - `refs.json`: the references and links the ClinicalTrials.gov record lists. Use them only under rule S3. Prefer references of type RESULT or DERIVED that report this trial's results; BACKGROUND references usually describe other studies. Use web search (WebSearch / WebFetch) only if those don't resolve it.
3. **Blinding.** Don't open any other file in the project: no `coder/`, no `*.csv`, no `codes_*.json`, no other `data/` folders, and no other trial's `inputs/` folder. Don't open the ClinicalTrials.gov Results / statistical-analysis section of this trial. Don't infer the answer from the sponsor.
4. **If you use a publication (rule S3):**
   - Save the passage(s) you rely on to `data/llm_coder/out/<NCT>_pub.txt`, with the URL on the first line.
   - Copy each passage exactly as the fetched text gives it. Don't stitch fragments together or rephrase. If the tool only returned a summary rather than the source text, say so in the file and set `confidence` to "low".
5. **Write your final JSON object** to `data/llm_coder/out/<NCT>.json`, using the schema in §6 of the instructions.
   - Quotes must be verbatim.
   - `page` is the `===== PAGE n =====` marker of the file you quote.
   - Add a field `"file"` to each evidence item naming that file: `"sap.txt"`, `"other_docs/Prot_000.txt"` or `"publication"`.
6. **Your final reply** is just the JSON object.
