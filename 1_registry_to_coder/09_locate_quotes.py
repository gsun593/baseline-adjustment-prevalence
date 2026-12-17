"""Step 9. Find where in the posted documents each evidence quote comes from.

The hand codes record a verbatim quote for each trial but rarely its page. This step finds
every quote shown in Additional file 3 (the author's quotes in data/codes.csv, and the LLM
coder's verified quotes in data/llm_codes.csv) in the trial's posted documents, and records
the document and page, as "<document>.pdf p.<page>".

Documents searched, in order: the trial's SAP documents (data/sap_pages/<NCT>_<file>.txt, one
page per form feed), then its other posted documents (data/llm_coder/inputs/<NCT>/other_docs/,
page-marked). Quotes from publications or the registry record are not in these documents and
get no location; quotes the coder marked as taken from such a source are not searched for
(match "other source").

Matching is on words, after normalising case, punctuation, ligatures and line-break
hyphenation (as in 2_llm_coder/02_verify_quotes.py). A quote is split into segments at
ellipses and blank lines; each segment of at least 6 words is located:
  exact     all of its words appear as one contiguous run on the page(s)
  partial   no exact run, but one contiguous run of the segment's words appears that is at
            least 10 words and half the segment, or at least 15 words, or at least 6 words and
            three quarters of the segment (allows for transcription differences, tables, OCR
            noise and the coder's own notes within a quote)
  letters   no match on words, but the segment's letters and digits, with spaces removed,
            appear on the page(s): exactly, or as one run of at least 60 characters and half
            the segment (for text layers that space out letters, as in "m o difi e d")
A quote's location lists the pages of its located segments; match is the weakest match among
them. Quotes with no segment located get no location; Additional file 3 then shows the
location the coder recorded, if any.

Output: data/codes/quote_locations.csv  nct, coder (author / llm), location, match,
        segments, segments_located
The output is kept in the repository so that part 3 runs without the SAP documents.
"""
import difflib
import pathlib
import re
import unicodedata

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PAGE_MARKER = re.compile(r"===== PAGE (\d+) =====")
SEGMENT_BREAK = re.compile(r"\[\s*(?:\.\.\.|…)\s*\]|\.\.\.+|…|\n\s*\n")
MIN_SEGMENT, MIN_PARTIAL = 6, 10
# a quote the coder marked as taken from elsewhere (a publication, the posted results, an FDA
# review) is not searched for: text shared with the SAP would give a misleading location
OTHER_SOURCE = re.compile(r"from (?:the )?(?:paper|publication|posted results|study link)|published paper|"
                          r"fda (?:site|review)|cited this paper", re.I)


def words(text):
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    return re.findall(r"[a-z0-9]+", text.lower())


def documents(nct):
    """[(document name, words, page of each word)] for the trial's posted documents."""
    docs = []
    for path in sorted((DATA / "sap_pages").glob(f"{nct}_*.txt")):
        doc_words, pages = [], []
        for page, text in enumerate(path.read_text(errors="ignore").split("\f"), start=1):
            w = words(text)
            doc_words += w
            pages += [page] * len(w)
        docs.append((path.stem + ".pdf", doc_words, pages))
    for path in sorted((DATA / "llm_coder" / "inputs" / nct / "other_docs").glob("*.txt")):
        doc_words, pages = [], []
        chunks = PAGE_MARKER.split(path.read_text(errors="ignore"))
        for page, text in zip(chunks[1::2], chunks[2::2]):
            w = words(text)
            doc_words += w
            pages += [int(page)] * len(w)
        docs.append((f"{nct}_{path.stem}.pdf", doc_words, pages))
    return docs


def find_exact(segment, doc_words):
    n = len(segment)
    for i in range(len(doc_words) - n + 1):
        if doc_words[i] == segment[0] and doc_words[i:i + n] == segment:
            return i, n
    return None


def find_partial(segment, doc_words):
    match = difflib.SequenceMatcher(None, doc_words, segment, autojunk=False).find_longest_match(
        0, len(doc_words), 0, len(segment))
    size, share = match.size, match.size / len(segment)
    if (size >= MIN_PARTIAL and share >= 0.5) or size >= 15 or (size >= MIN_SEGMENT and share >= 0.75):
        return match.a, match.size
    return None


MIN_LETTERS = 60


def find_letters(segment, doc_words, pages):
    """Match on letters with spaces removed; returns (start, size) in word positions."""
    doc_letters = "".join(doc_words)
    owner = [i for i, w in enumerate(doc_words) for _ in w]       # word index of each letter
    target = "".join(segment)
    start = doc_letters.find(target)
    size = len(target)
    if start < 0:
        match = difflib.SequenceMatcher(None, doc_letters, target, autojunk=False).find_longest_match(
            0, len(doc_letters), 0, len(target))
        if match.size < MIN_LETTERS or match.size < len(target) / 2:
            return None
        start, size = match.a, match.size
    first, last = owner[start], owner[start + size - 1]
    return first, last - first + 1


def page_label(pages, start, size):
    first, last = pages[start], pages[start + size - 1]
    return f"p.{first}" if first == last else f"pp.{first}-{last}"


def main():
    codes = pd.read_csv(DATA / "codes.csv").fillna("")
    llm = pd.read_csv(DATA / "llm_codes.csv").fillna("")
    quotes = ([("author", r.nct, r.ev_quote) for r in codes.itertuples() if r.ev_quote.strip()]
              + [("llm", r.nct, r.llm_evidence_quote) for r in llm.itertuples() if r.llm_evidence_quote.strip()])
    rows, cache = [], {}
    for coder, nct, quote in quotes:
        docs = cache.setdefault(nct, documents(nct))
        if OTHER_SOURCE.search(quote):
            rows.append({"nct": nct, "coder": coder, "location": "", "match": "other source",
                         "segments": 0, "segments_located": 0})
            continue
        segments = [w for w in (words(s) for s in SEGMENT_BREAK.split(quote)) if len(w) >= MIN_SEGMENT]
        found, located, strength = [], 0, "exact"
        for segment in segments:
            hit = next(((name, pages, *h) for name, w, pages in docs if (h := find_exact(segment, w))), None)
            if hit is None:
                hit = next(((name, pages, *h) for name, w, pages in docs if (h := find_partial(segment, w))), None)
                if hit is not None:
                    strength = "partial"
            if hit is None:
                hit = next(((name, pages, *h) for name, w, pages in docs
                            if (h := find_letters(segment, w, pages))), None)
                if hit is not None and strength == "exact":
                    strength = "letters"
            if hit is not None:
                located += 1
                name, pages, start, size = hit
                label = f"{name} {page_label(pages, start, size)}"
                if label not in found:
                    found.append(label)
        rows.append({"nct": nct, "coder": coder, "location": "; ".join(found),
                     "match": strength if found else "not found",
                     "segments": len(segments), "segments_located": located})
    out = pd.DataFrame(rows)
    out.to_csv(DATA / "codes" / "quote_locations.csv", index=False)
    print(out.groupby(["coder", "match"]).size())


if __name__ == "__main__":
    main()
