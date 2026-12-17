# Instructions for the LLM second coder

<!-- Kept as used in the run. The file names in section 1 (finder_in/, other_docs/, refs/) are those of an earlier layout; the agent brief (agent_brief.md, item 2) gave each agent the actual input paths, data/llm_coder/inputs/<NCT>/{sap.txt, other_docs/, refs.json}, and those took precedence. -->

**Version:** draft 2, 2026-12-09 (source ladder: SAP → other posted documents → publications).
**Purpose:** an independent, blind second coding of the statistical analysis plans (SAPs) the human coder has already coded. We use it to measure inter-rater agreement (Cohen's κ) for the paper's prevalence estimate.

You are coding **one trial**. You are not judging the trial's quality. You are recording one fact: **does the pre-specified primary analysis of the trial's registered change-from-baseline endpoint adjust for the baseline value of that outcome?**

Start from the files you are given. Go beyond them only as the source ladder in §3 allows: first other posted documents, then publications (registry-linked first, then web search). Do not guess from the sponsor's name, the trial's reputation, or what "trials like this usually do".

---

## 1. Inputs

The input is a text file `finder_in/<NCT>.txt`. It contains:

- **A header.** This holds the NCT number, the title, and the **registered primary change endpoint(s)**: the outcome title, the registry's outcome description, and the time frame.
- **The SAP text.** It comes after the line `===== SAP TEXT BELOW =====`, split into pages by `===== PAGE n =====` markers. Page numbers in your output refer to these markers. Some SAPs were OCR'd from scans, so expect typos and broken tables.
- **Other posted documents**, if any, in `other_docs/<NCT>_*.txt`: the protocol, other SAP versions, and the like. **Read them only under S2 (§3).**
- **Registry-linked references**, in `refs/<NCT>.json`: the publications (PMIDs, DOIs, citations) and links that the ClinicalTrials.gov record itself lists. **Use them only under S3 (§3).**

You are **not** given:
- the human code
- the registry's posted statistical analysis
- any machine classification

Do not try to infer them.

---

## 2. Procedure

1. **Identify the endpoint.**
   - Read the header. Find the registered primary outcome that is a **continuous change from baseline**.
   - If several are listed, code the first one that is a change endpoint, and say which one you coded.
   - If no listed primary is really a between-arm comparison of change, see EXCLUDE in §4.
2. **Find the primary analysis of that endpoint in the SAP.**
   - Look for sections titled "Primary efficacy analysis", "Analysis of the primary endpoint", "Statistical methods", and the like. Also look at any SAS/R code.
   - **Ignore** the following entirely, even if they use a different method:
     - power and sample-size sections
     - sensitivity and supportive analyses
     - secondary, exploratory, safety and PK endpoints
     - baseline-balance tables (e.g. "baseline characteristics compared by ANOVA/chi-square")
     - DSMB monitoring
3. **If the SAP has several versions or amendments,** use the final or latest one. If the text says that one version "supersedes" another, follow it.
4. **Decide how baseline enters the primary model** (§4), then apply the source rules (§3).
5. **Quote your evidence verbatim** from the page where it appears, then write the output (§6).

---

## 3. Source rules (in this order)

- **S1. Start with the SAP; use it alone when it is unambiguous.** If the SAP specifies the primary analysis clearly enough to decide either way, code from the SAP alone. That holds even if other sources disagree.
- **S2. Other posted documents, only if the SAP doesn't settle it.** Use this step when the SAP is redacted, vague or silent about the primary model. Look, in order, at:
  1. the other posted documents (protocol statistical section, other SAP versions)
  2. the registry outcome description in the header (e.g. "means estimated… assuming a common mean between treatment groups at baseline")
- **S3. Publications, only if S1–S2 leave the code genuinely unresolvable.** In order:
  1. **Registry-linked publications first.** These are the references and links in `refs/<NCT>.json`, which is what the ClinicalTrials.gov record lists. Fetch the PubMed record, PMC full text or DOI landing page. Use the methods section's description of the primary analysis.
  2. **Web search only if no registry-linked source resolves it.** Search for the trial's primary results paper (NCT number, acronym, drug + condition + "randomized"). Accept a paper only if it clearly reports **this** trial: the NCT number is stated, or the design, arms and sample size all match. Prefer the primary results paper over secondary analyses, and say how you matched it in the rationale.
  3. **Don't use:** the ClinicalTrials.gov **Results / Statistical Analysis** section of this trial (it's held out for blinding), press releases, conference abstracts with no methods, or regulatory reviews.
  4. A publication reports what was **done**, which can differ from the plan. Use it only to resolve a plan that is unclear. Never use it to override an unambiguous SAP (S1).

  Record which rung of the ladder decided the code. If nothing resolves it, code UNCLEAR (or NO_METHODS; see §4). Stop as soon as a rung resolves it: don't keep searching to confirm.
- **S4. Conditional adjustment counts as no adjustment.** Examples:
  - ANCOVA used "only if baseline differs significantly between groups"
  - covariates added "when necessary"
  - covariates "considered if imbalance is observed"

  If the primary analysis adjusts only under a condition, code **UNADJ** and set `conditional = true`.

---

## 4. Codes

### ADJ: baseline of the outcome is used to adjust the treatment comparison

Any of the following counts.

- **The baseline value of the same outcome measure is a covariate** in the primary model. The outcome may be the follow-up value or the change from baseline; both count. Examples:
  - ANCOVA "adjusted for baseline [score]"
  - `MODEL CHG = BASE TRT …`
  - MMRM with `BASE` and/or `BASE*VISIT`
  - regression with baseline as a predictor
  - a negative binomial or Poisson model with the baseline count (or log count) as a covariate
  - rank ANCOVA with the baseline rank as a covariate
- **A shared, common or constrained baseline (cLDA).**
  - This is a longitudinal model in which baseline is one of the time points but the arms are **forced to have the same baseline mean**. Typically there are terms for time and treatment × time, with **no treatment main effect**.
  - Phrases to look for: "shared baseline", "common baseline", "constrained longitudinal data analysis", "assuming a common mean between treatment groups at baseline".
  - This is asymptotically equivalent to ANCOVA.
- **The outcome is itself a difference, and its baseline value is a covariate.** Example: change in a pre-to-post challenge response, adjusted for the baseline pre-to-post response.
- **A categorized baseline of the same outcome** used as a covariate or stratification term in the model. Example: classes defined from baseline TKV entered with a class × time interaction. Code **ADJ**, set `baseline_entry = "categorized_baseline"`, and say so in the rationale.

### UNADJ: the primary comparison does not use the outcome's baseline value as a covariate

- t-test, Wilcoxon/Mann–Whitney, or ANOVA on the change score or on the follow-up value.
- A longitudinal or mixed model with a **treatment main effect**, time, and treatment × time, where baseline is just one of the time points and there is **no** baseline covariate.
  - Each arm has its own baseline mean, so the treatment contrast is the difference in mean change.
  - This applies whether time is categorical or continuous (random slopes with arm-specific intercepts).
- A pre-specified contrast "comparing the change from [lead-in] to [endpoint] between groups" with arm-specific baseline means.
- Models whose only covariates are **not** the outcome's baseline: sex, site, region, age, the randomization strata (unless they are a categorization of the outcome's own baseline), and so on.
- Any conditional adjustment (rule S4).

### UNCLEAR: the SAP names a model but not enough terms to decide, and neither S2 nor S3 resolves it

- Examples:
  - "a linear mixed model using PROC MIXED with a REPEATED statement"
  - "linear regression will be used" with the covariates unspecified
  - "mixed models ANOVA to evaluate group and time effects" with the full term list not given
- Fill `lean` with `leans_UNADJ`, `leans_ADJ` or `none`. A typical lean is a panel-style description (arms compared "over time", "group × time interaction") with no mention of baseline as a covariate: that's `leans_UNADJ`. The lean is a note only; it doesn't change the code.

### DESCRIPTIVE

The SAP plans **no between-arm test or estimate** for this endpoint: summaries by group and visit only.

### NO_METHODS

The document doesn't describe the primary analysis at all. Examples:
- only a power calculation
- the analysis section is fully redacted and S2–S3 don't resolve it
- the document is a table shell or mock-up

### EXCLUDE: out of scope

Use only for these reasons, and state the reason:

- **The registered primary is not really a change-from-baseline comparison between arms.** Examples:
  - time-to-event or duration outcomes where the "event" is defined relative to baseline
  - a correlation between two measures
  - level-only endpoints that were picked up because the description mentions "changes" in another sense
  - a crossover comparing period-end levels
- **The primary estimand is not a randomized comparison,** e.g. the primary is computed in a single-arm open-label period.
- **The document is unreadable** or isn't a SAP or protocol for this trial.

Don't exclude for early termination. Terminated trials are removed before coding.

---

## 5. Things that trip coders up

- **"Fixed effect" (biostatistics) means a non-random coefficient,** not econometric unit fixed effects. "Fixed effect for baseline [score]" means baseline is a covariate, so ADJ.
- **LS means, "adjusted means", "mean contrasts" and "estimated marginal means" are neutral on their own.** Decide from the model terms, not the output.
- **A variable is a covariate if it's in the `MODEL` statement but not in `CLASS`.** In SAS, `BASE`, `BASELINE` or `BL_x` in `MODEL` is a continuous covariate. Variables listed in `CLASS` are factors.
- **Multiple-imputation wrappers** (`PROC MI`, `PROC MIANALYZE`, `BY _IMPUTATION_`) don't matter. Classify the analysis model run on each imputed dataset.
- **Crossover trials:**
  - If the endpoint is a change from a period-specific baseline and the model includes (average) baseline as a covariate, code ADJ.
  - If the comparison is of period-end levels and the registered endpoint isn't a change, code EXCLUDE.
- **Baseline comparisons in "Table 1"** (ANOVA or chi-square across arms) are not the primary analysis.
- **Adjustment for multiple comparisons** (Bonferroni, Hochberg, "multiplicity adjusted") is not covariate adjustment.
- **Only the primary analysis counts.** A t-test listed as a "sensitivity analysis" doesn't make an ANCOVA primary UNADJ. An ANCOVA listed as a sensitivity analysis doesn't make a t-test primary ADJ.
- **Covariates "considered" or "explored"** without being specified for the primary model don't count as ADJ.
- **Redacted text:** code only from what's visible, then apply S2.
- **Don't infer from the sponsor.** Industry SAPs usually adjust, but code what *this* document says.

---

## 6. Output

Return **only** one JSON object, with no prose before or after it:

```json
{
  "nct": "NCT01234567",
  "endpoint_coded": "Change from baseline in X at Week 12",
  "code": "ADJ | UNADJ | UNCLEAR | DESCRIPTIVE | NO_METHODS | EXCLUDE",
  "baseline_entry": "continuous_covariate | shared_baseline | categorized_baseline | time_level_only | none | unstated | not_applicable",
  "conditional": false,
  "lean": "leans_ADJ | leans_UNADJ | none",
  "source": "SAP | other_posted_document | registry_description | publication_registry_linked | publication_web_search",
  "publication": "PMID / DOI / URL if source is a publication, else empty",
  "exclude_reason": "",
  "evidence": [
    {"page": 23, "quote": "exact words copied from the text"}
  ],
  "confidence": "high | medium | low",
  "rationale": "At most 3 sentences: which analysis is primary, how baseline enters, and which rule decided the code."
}
```

- **Evidence quotes:**
  - Give 1–3 quotes, each **verbatim**: a contiguous span copied exactly, at most about 60 words.
  - Each `page` must be the `===== PAGE n =====` marker the quote sits under.
  - Quotes are machine-checked against the text. A quote that can't be found makes the whole record invalid.
  - For S2/S3 codes, quote the document, registry description or publication, and set `source` accordingly. For publications, `page` is the section name (e.g. "Methods, Statistical analysis"), and the quote must be verbatim from the fetched text.
  - For OCR'd text, copy the OCR errors exactly as they appear.
- **Confidence:**
  - `high`: the model terms are explicit.
  - `medium`: the code follows from a clear rule but the text is indirect, or it was decided via S2.
  - `low`: you're unsure between two codes.
- If the SAP is long, use search (e.g. for "primary", "ANCOVA", "covariate", "baseline", "MODEL", "mixed", "repeated") to find the relevant pages, but read the whole primary-analysis section before deciding.

---

## 7. Worked examples (abridged)

| SAP says | Code | Why |
|---|---|---|
| `MODEL CHG_BL = BASE RANDTRT VISIT RANDTRT*VISIT STRATA` (BASE not in CLASS) | ADJ | Baseline is a continuous covariate |
| "random slopes model with shared baseline… fixed terms for time, treatment × time, sex…" | ADJ | Constrained baseline (cLDA) |
| "fixed effects of treatment group, time, time by treatment group interaction, and a random effect of participant intercept" | UNADJ | Treatment main effect; baseline only a time level |
| "contrasts… compute the average… during the lead-in period and in the endpoint weeks… test the differences in change between the two groups"; covariates sex and site type | UNADJ | Arm-specific baselines; covariates are not the outcome's baseline |
| "t-test; if baseline differs significantly between groups, ANCOVA will be used" | UNADJ, conditional | Rule S4 |
| "mixed effects linear model using PROC MIXED with a REPEATED statement" (nothing else) | UNCLEAR, lean none (unless S2/S3 resolves it) | No terms given |
| "fixed effects of treatment, Mayo Imaging Class, time, treatment × time, Mayo class × time; random intercept and slope" (Mayo class derived from baseline TKV) | ADJ, categorized_baseline | Categorized baseline of the outcome × time |
| Primary: Spearman correlation of ΔCFS with symptom score in a single-arm open-label period | EXCLUDE | No randomized between-arm estimand |
| "Analysis… will be specified in the SAP" (protocol) + SAP §3.4: "change from Baseline… will be summarized by treatment group and visit" | DESCRIPTIVE | No between-arm test planned |
