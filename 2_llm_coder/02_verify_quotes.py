"""Step 3 (after running the coder, step 2). Verify the LLM coder's quotes and export its codes.

Each coded trial has data/llm_coder/out/<NCT>.json (code, confidence, source, rationale and
evidence quotes). A quote is verified if its words, after normalising case, punctuation,
ligatures and line-break hyphenation, appear as one contiguous run in the file it claims to
quote: sap.txt, other_docs/<file>.txt, or, for publications, the saved out/<NCT>_pub.txt.

Agreement with the human codes is computed in 3_analysis/03_coder_agreement.R.

Output: data/llm_codes.csv  one row per trial in data/llm_coder/sample.csv:
        nct, llm_order, block, llm_code, llm_confidence, llm_source,
        n_quotes, n_quotes_verified, llm_rationale,
        llm_evidence_location, llm_evidence_quote   (verified quotes only, joined by [...])
"""
import json
import pathlib
import re
import unicodedata

import pandas as pd

LLM = pathlib.Path(__file__).resolve().parent.parent / "data" / "llm_coder"
PAGE_MARKER = re.compile(r"===== PAGE (\d+) =====")


def words(text):
    text = unicodedata.normalize("NFKC", text)              # ligatures, full-width characters
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)      # line-break hyphenation
    return re.findall(r"[a-z0-9]+", text.lower())


def contains(haystack, needle):
    if not needle:
        return False
    n = len(needle)
    return any(haystack[i:i + n] == needle for i in range(len(haystack) - n + 1) if haystack[i] == needle[0])


def source_words(nct, file_name):
    if file_name.startswith("pub"):
        path = LLM / "out" / f"{nct}_pub.txt"
    else:
        path = LLM / "inputs" / nct / file_name
    if not path.exists():
        return None
    text = path.read_text(errors="ignore").split("===== SAP TEXT BELOW =====", 1)[-1]
    return words(PAGE_MARKER.sub(" ", text))


def main():
    sample = pd.read_csv(LLM / "sample.csv")
    rows = []
    for _, s in sample.iterrows():
        result_file = LLM / "out" / f"{s.nct}.json"
        if not result_file.exists():
            rows.append({"nct": s.nct, "llm_order": s.llm_order, "block": s.block, "llm_code": ""})
            continue
        result = json.loads(result_file.read_text())
        quotes = result.get("evidence", [])
        verified = []
        for q in quotes:
            text = source_words(s.nct, str(q.get("file", "sap.txt")))
            if text is not None and contains(text, words(q.get("quote", ""))):
                verified.append(q)
        n_verified = len(verified)
        rows.append({"nct": s.nct, "llm_order": s.llm_order, "block": s.block,
                     "llm_code": result.get("code"), "llm_confidence": result.get("confidence"),
                     "llm_source": result.get("source"), "n_quotes": len(quotes),
                     "n_quotes_verified": n_verified, "llm_rationale": result.get("rationale", ""),
                     "llm_evidence_location": "; ".join(f"{q.get('file', 'sap.txt')} p.{q.get('page')}" for q in verified),
                     "llm_evidence_quote": "\n[...]\n".join(q["quote"] for q in verified)})

    out = pd.DataFrame(rows)
    out.to_csv(LLM.parent / "llm_codes.csv", index=False)
    print(f"{(out.llm_code != '').sum()} of {len(out)} trials coded; "
          f"quotes verified {int(out.n_quotes_verified.sum())} of {int(out.n_quotes.sum())}")


if __name__ == "__main__":
    main()
