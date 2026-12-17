"""Step 5. Package the sampled trials for the HTML coder (coder/index.html).

For each sampled trial the coder shows the registry record (title, sponsor, phase,
enrollment, registered primary change endpoints), links to the SAP PDFs, and the four
SAP paragraphs most likely to describe the primary analysis, each with a link to its
PDF page. It shows NO machine-suggested code and, for Block B, not the posted analysis
or its mechanical class, so coding stays blind.

Paragraph ranking: paragraphs that mention a statistical method are scored by
  3 x (words of the endpoint title they contain, up to 3)
  + 2 if they mention the primary analysis / endpoint
  + (number of method keywords, up to 3)
  - 2 x (off-topic words such as safety, PK, survival, secondary; up to 2).

Output: coder/coder_data.js (window.TRIALS = [...])
"""
import importlib
import json
import pathlib
import re

import pandas as pd

import registry as R

sap_text = importlib.import_module("04_sap_text")   # page extraction is shared with step 4
CODER = pathlib.Path(__file__).resolve().parent / "coder"

METHOD = re.compile(r"ancova|analysis of covariance|covariates?\b|adjust(ed|ing|ment)?\s+for|least[- ]squares?|ls ?means?|"
                    r"mmrm|mixed[- ]?(effects? )?models?|repeated measures|regression|t[- ]tests?|wilcoxon|"
                    r"mann[- ]whitney|kruskal|anova|analysis of variance|generali[sz]ed estimating|proc (mixed|glm|reg)", re.I)
PRIMARY = re.compile(r"primary (efficacy )?(analysis|endpoint|outcome|objective|hypothesis)", re.I)
OFF_TOPIC = re.compile(r"pharmacokinetic|dose[- ]proportional|\bauc\b|cmax|safety|adverse event|survival|"
                       r"kaplan|log[- ]rank|\bcox\b|secondary|exploratory", re.I)
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
TABLE_OF_CONTENTS = re.compile(r"\.{5,}\s*\d+|…{2,}\s*\d+")
TITLE_STOPWORDS = set("change from baseline in of the to at and or for with by on a an week weeks day days month months "
                      "visit end treatment period score total mean percent percentage units unit measured scale "
                      "assessed using as per post pre rate level levels values value".split())


def paragraphs(pages):
    """(page number, paragraph text) for every paragraph of at least 40 characters."""
    out = []
    for page_number, page in enumerate(pages, 1):
        for para in re.split(r"\n\s*\n", page):
            text = re.sub(r"\s+", " ", CONTROL_CHARS.sub(" ", para)).strip()
            if len(text) >= 40 and not TABLE_OF_CONTENTS.search(text) and "abbreviation" not in text.lower()[:200]:
                out.append((page_number, text))
    return out


def endpoint_words(title):
    words = re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", title)
    return {w.lower() for w in words if w.lower() not in TITLE_STOPWORDS}


def score(text, words):
    n_methods = len(METHOD.findall(text))
    if not n_methods:
        return None
    lower = text.lower()
    return (3 * min(sum(w in lower for w in words), 3) + 2 * bool(PRIMARY.search(text))
            + min(n_methods, 3) - 2 * min(len(OFF_TOPIC.findall(text)), 2))


def trim(text, limit=1800):
    """Shorten a very long paragraph to whole sentences around its first method keyword."""
    if len(text) <= limit:
        return text
    sentences = re.split(r"(?<=[.;:])\s+", text)
    k = next((i for i, s in enumerate(sentences) if METHOD.search(s)), 0)
    lo, hi, out = k, k, sentences[k]
    while len(out) < limit and (lo > 0 or hi < len(sentences) - 1):
        if hi < len(sentences) - 1:
            hi += 1
        if lo > 0:
            lo -= 1
        out = " ".join(sentences[lo:hi + 1])
    return ("… " if lo > 0 else "") + out + (" …" if hi < len(sentences) - 1 else "")


def page_to_pdf(nct, sap_files):
    """Trial-wide page number -> (PDF file name, page within that PDF)."""
    out, offset = {}, 0
    for filename in sap_files.split(";"):
        n_pages = len(sap_text.document_pages(nct, filename))
        for local in range(1, n_pages + 1):
            out[offset + local] = (f"{nct}_{filename}", local)
        offset += n_pages
    return out


def ranked_paragraphs(nct, sap_files, endpoint_title, k=4):
    pages = sap_text.trial_pages(nct, sap_files)
    words = endpoint_words(str(endpoint_title))
    scored = [(score(text, words), page, text) for page, text in paragraphs(pages)]
    scored = sorted((x for x in scored if x[0] is not None), key=lambda x: -x[0])
    pdf_page = page_to_pdf(nct, sap_files)
    first_pdf = (f"{nct}_{sap_files.split(';')[0]}", 1)
    return [{"page": page, "text": trim(text),
             "pdf": pdf_page.get(page, first_pdf)[0], "pdf_page": pdf_page.get(page, first_pdf)[1]}
            for _, page, text in scored[:k]]


def main():
    trials = pd.read_csv(R.DATA / "trials.csv", keep_default_na=False).set_index("nct")
    block_A = pd.read_csv(R.DATA / "sample_blockA.csv").assign(block="A_sap_only")
    block_B = pd.read_csv(R.DATA / "sample_blockB.csv").assign(block="B_validation", set="main")
    sample = pd.concat([block_A, block_B], ignore_index=True)

    endpoints = {}   # registered primary change endpoints, as shown in the SAP text header
    for st in R.iter_trials():
        if R.nct_id(st) in set(sample.nct):
            endpoints[R.nct_id(st)] = sap_text.primary_endpoints_text(st)

    records = []
    for _, s in sample.iterrows():
        t = trials.loc[s.nct]
        records.append({
            "nct": s.nct, "block": s.block, "set": s.set, "draw_order": int(s.draw_order),
            "title": t.title, "sponsor": t.sponsor, "sponsor_class": t.sponsor_class, "phase": t.phase,
            "enrollment": int(t.enrollment), "conditions": t.conditions,
            "primary_outcome_full": endpoints[s.nct],
            "pdfs": [f"{s.nct}_{f}" for f in t.sap_files.split(";")],
            "keyword_passages": ranked_paragraphs(s.nct, t.sap_files, t.primary_outcome),
        })
    records.sort(key=lambda r: (r["block"], r["set"] != "main", r["draw_order"]))

    CODER.mkdir(exist_ok=True)
    js = "window.TRIALS = " + json.dumps(records).replace("</", "<\\/") + ";\n"
    (CODER / "coder_data.js").write_text(js)
    print(f"{len(records)} trials written to coder/coder_data.js")


if __name__ == "__main__":
    main()
