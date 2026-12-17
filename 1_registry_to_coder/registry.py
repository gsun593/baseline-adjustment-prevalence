"""Shared definitions for reading the ClinicalTrials.gov snapshot.

Every script in this folder imports from here, so the change-endpoint definition,
the phase grouping and the mechanical classifier of posted analyses are identical
everywhere.
"""
import gzip
import json
import pathlib
import re

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
TRIALS_JSONL = DATA / "trials.jsonl.gz"


def iter_trials():
    """Yield one registry record (dict) per trial from the downloaded snapshot."""
    with gzip.open(TRIALS_JSONL, "rt") as f:
        for line in f:
            yield json.loads(line)


# ---------------------------------------------------------------------------
# Basic trial attributes
# ---------------------------------------------------------------------------

def nct_id(st):
    return st["protocolSection"]["identificationModule"]["nctId"]


def is_industry(st):
    return st["protocolSection"]["sponsorCollaboratorsModule"]["leadSponsor"].get("class") == "INDUSTRY"


def overall_status(st):
    return st["protocolSection"]["statusModule"].get("overallStatus")


def phase_group(st):
    phases = set(st["protocolSection"]["designModule"].get("phases", []) or [])
    if phases == {"PHASE3"}:
        return "Phase 3"
    if phases == {"PHASE2", "PHASE3"}:
        return "Phase 2/3"
    if phases == {"PHASE4"}:
        return "Phase 4"
    if phases & {"EARLY_PHASE1", "PHASE1", "PHASE2"}:
        return "Phase 1-2"
    return "NA (not applicable)"


def outcome_measures(st):
    """Posted results for every outcome (primary and secondary)."""
    return st.get("resultsSection", {}).get("outcomeMeasuresModule", {}).get("outcomeMeasures", [])


def sap_documents(st):
    """Posted documents flagged as containing a statistical analysis plan."""
    docs = st.get("documentSection", {}).get("largeDocumentModule", {}).get("largeDocs", [])
    return [d for d in docs if d.get("hasSap")]


def document_url(nct, filename):
    return f"https://cdn.clinicaltrials.gov/large-docs/{nct[-2:]}/{nct}/{filename}"


# ---------------------------------------------------------------------------
# Change-from-baseline primary endpoints
# ---------------------------------------------------------------------------

# Continuous summary measures only (excludes counts / proportions).
CONTINUOUS = {"MEAN", "LEAST_SQUARES_MEAN", "MEDIAN", "GEOMETRIC_MEAN",
              "GEOMETRIC_LEAST_SQUARES_MEAN", "LOG_MEAN"}

# Step 1 (broad screen): 'change' or 'from baseline' anywhere in the outcome's title or description.
CHANGE_RE = re.compile(r"\bchange|reduction from baseline|from baseline", re.I)


def change_primary_outcomes(st):
    """Primary outcomes with a continuous summary measure that pass the broad screen.
    The posted analysis of these outcomes is what the mechanical classifier reads."""
    return [o for o in outcome_measures(st)
            if o.get("type") == "PRIMARY"
            and o.get("paramType") in CONTINUOUS
            and CHANGE_RE.search(o.get("title", "") + " " + o.get("description", ""))]


# Step 2 (tightened definition): the broad screen also caught time-to-event, rate, proportion and
# level outcomes that only mention a change in passing. An outcome passes if its unit says
# 'change', or its title names a change-type measure, or (title not time-to-event / rate /
# proportion) its title signals a change from baseline, or its description clearly states one.
# Blind audit (data/regex_audit_labels.csv): of 150 random kept trials, 148 were labelled change;
# of the 134 dropped trials (census), 117 were labelled not-change, 11 unclear, 6 change.

# title signals a change from baseline
TITLE_CHANGE = re.compile(
    r"\bchanges?\b|from (the )?baseline|(reduction|decrease|increase|improvement|decline|difference|shift)s? "
    r"(in [^,;]{0,80} )?(from|since|relative to|compared (to|with)) (the )?(baseline|pre-?(dose|treatment)|screening|"
    r"day ?(0|1)|week ?0|randomi[sz]ation)|\bbaseline to\b", re.I)

# description states a change from baseline (not an incidental 'change')
DESCRIPTION_CHANGE = re.compile(
    r"change[sd]? (in [^.;]{0,120}?)?(from|since|relative to|compared (to|with)|versus|vs\.?) (the )?(study )?(baseline|pre-?(dose|treatment|operative|infusion)|screening|day ?(-?0|1)\b|week ?0|randomi[sz]ation|visit ?(1|2)\b)"
    r"|(baseline|pre-?treatment)[^.;]{0,60}\bminus\b|\bminus\b[^.;]{0,60}\bbaseline"
    r"|change (score|value)s? (was|were|is|are) (calculated|computed|defined|derived)"
    r"|(reduction|decrease|increase|improvement|difference) (in [^.;]{0,80}?)?from (the )?baseline"
    r"|^\W*(the )?(mean |median |average |absolute |relative |percent(age)? |% )?changes? (in|of)\b"
    r"|\b(mean|average|absolute|median) (percent(age)? )?changes? (in|of)\b"
    r"|changes? [^.;]{0,160}\b(before and after|pre[- ]?(and|to|vs\.?)[- ]?post)"
    r"|\bchanges? (in|of) [^.;]{0,80}?\b(after|at|over|during|by|through) (\d+|one|two|three|four|six|twelve) ?(weeks?|months?|days?|years?|hours?)\b"
    r"|\bchanges? (in|of) [^.;]{0,60}?\b(at|by|to|through) (week|month|day|year|visit|the end)\b"
    r"|difference between [^.;]{0,80}\b(baseline|pre-?(dose|treatment))\b"
    r"|\brate of change\b|\bannuali[sz]ed change\b"
    r"|baseline[- ]adjusted|change (from|since|relative to) (the )?[\w-]+ baseline|changes? (in [^.;]{0,60}?)?between (the )?(baseline|first|pre-?\w*|study entry|inclusion)"
    r"|between baseline\b[^.;]{0,60}\band\b|intra-?(patient|individual|subject|participant) (difference|change)[^.;]{0,80}\bbaseline|\bslope\b[^.;]{0,80}\bbaseline|change was (calculated|computed|derived)|change or gain score"
    r"|(score|value|level)s? at (inclusion|baseline|entry|enrol\w*) minus|area under the (change|difference)|\bmean change\b"
    r"|changes? (in [^.;]{0,80}?)?(from|between) [^.;]{0,40}\b(start|pre-?\w*|before|enrol\w*|entry|admission|first (visit|dose))\b",
    re.I)

# titles that are time-to-event / rates / proportions / counts / associations, not a change of a measure
TITLE_NOT_CHANGE = re.compile(
    r"^\s*(the )?(mean |median )?(time\b|duration\b|days? (to|until)\b|(overall |progression[- ]free |event[- ]free |disease[- ]free |relapse[- ]free |recurrence[- ]free |metastasis[- ]free )?survival\b|\b(os|pfs|efs|dfs|rfs|ttp)\b"
    r"|(annuali[sz]ed )?(relapse|exacerbation|event|bleed\w*|infection|attack|seizure|migraine|headache|hypoglycemi\w*|response|remission|failure|mortality|death|cure|eradication) rates?\b"
    r"|annuali[sz]ed|number of (participants|patients|subjects|people|events|days)|(percent(age)?|proportion|%) of (participants|patients|subjects|people|responders)|incidence\b|correlation\b|hazard|odds\b|probability\b)"
    r"|progression[- ]free survival|overall survival|event[- ]free survival|disease[- ]free survival|time to (first |onset|confirmed|sustained|clinical|disease|relapse|progression|recovery|resolution|event|death)",
    re.I)

# change-type measures named without the word 'change'
TITLE_CHANGE_MEASURE = re.compile(
    r"pain intensity differences?|\bt?spid\d*\b|height velocity|growth velocity|\bslope\b|caries increment|"
    r"\bgain scores?\b|\bchange scores?\b", re.I)

DESCRIPTION_TIME_TO_EVENT = re.compile(r"\b(kaplan|time from (randomi[sz]ation|first dose|baseline) (to|until)|hazard ratio)\b", re.I)


def is_change_outcome(o):
    """Tightened change-from-baseline test for one outcome (a strict subset of the broad screen)."""
    title = o.get("title", "") or ""
    description = o.get("description", "") or ""
    unit = o.get("unitOfMeasure", "") or ""
    if not CHANGE_RE.search(title + " " + description):
        return False
    if re.search(r"\bchange", unit, re.I):
        return True
    if TITLE_CHANGE_MEASURE.search(title):
        return True
    if TITLE_NOT_CHANGE.search(title) and not re.search(r"\bchange", title, re.I):
        return False
    if TITLE_CHANGE.search(title):
        return True
    return bool(DESCRIPTION_CHANGE.search(description) and not DESCRIPTION_TIME_TO_EVENT.search(description))


def has_change_primary(st):
    """A trial is in the change-endpoint population if any of its screened primary outcomes
    passes the tightened test."""
    return any(is_change_outcome(o) for o in change_primary_outcomes(st))


# ---------------------------------------------------------------------------
# Mechanical classifier of POSTED statistical analyses
# ---------------------------------------------------------------------------
# Reads the structured analysis posted for the screened primary outcomes and assigns
# one class, in order of precedence: explicit adjustment > mixed / longitudinal model >
# regression > unadjusted test > other. Mixed and regression models whose baseline role
# is unstated are grouped as 'ambiguous' in the analysis.

ANALYSIS_FIELDS = ("statisticalMethod", "paramType", "methodDescription", "statisticalComment", "estimateComment")
EXPLICIT_ADJ = re.compile(
    r"ancova|covariance|covariate|adjust\w*\s+for|baseline\s+(value|score|measure\w*)?\s*(as|was|is)?\s*"
    r"(a\s+)?(fixed\s+)?(effect|factor|term)|constrained|clda|least[- ]?squares?|ls ?mean|lsmean|adjusted mean", re.I)
LONGITUDINAL = re.compile(r"mixed|mmrm|repeated measure|longitudinal|random effect|generali[sz]ed estimating|gee", re.I)
REGRESSION = re.compile(r"regression", re.I)
UNADJ_TEST = re.compile(r"t-test|t test|wilcoxon|mann|kruskal|anova|analysis of variance|mean difference \((net|final)", re.I)


def posted_analysis_class(primary_outcomes):
    """no_analysis | adj | mixed_unstated | regression_unstated | unadj | other"""
    analyses = [a for o in primary_outcomes for a in o.get("analyses", [])]
    if not analyses:
        return "no_analysis"
    text = (" ".join(" ".join(str(a.get(k, "")) for k in ANALYSIS_FIELDS) for a in analyses)
            + " " + " ".join(o.get("paramType", "") for o in primary_outcomes))
    if EXPLICIT_ADJ.search(text):
        return "adj"
    if LONGITUDINAL.search(text):
        return "mixed_unstated"
    if REGRESSION.search(text):
        return "regression_unstated"
    if UNADJ_TEST.search(text):
        return "unadj"
    return "other"
