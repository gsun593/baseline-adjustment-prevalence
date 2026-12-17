"""Step 4. Get the text of every sampled trial's SAP, page by page.

For each trial in data/sample_blockA.csv and data/sample_blockB.csv, and each of its
posted SAP documents:
  1. download the PDF                      -> data/sap_pdf/<NCT>_<file>.pdf
  2. extract reading-order text            -> data/sap_pages/<NCT>_<file>.txt
     (pdftotext; pages separated by form feeds). If a document has almost no text
     layer (scanned), it is OCR'd with tesseract instead, one page at a time.
  3. write one page-marked file per trial  -> data/sap_marked/<NCT>.txt
     header (trial title and registered primary change endpoints), then the SAP text
     with running headers / footers removed and '===== PAGE k =====' markers.
     Pages are numbered across all of a trial's SAP documents in file order.

The page-marked files are what the human coder's page links (step 5) and the LLM second
coder (2_llm_coder/) use. All three steps skip work already cached on disk.
"""
import collections
import pathlib
import re
import subprocess
import tempfile
import time

import fitz  # PyMuPDF, only used to render scanned pages for OCR
import pandas as pd
import requests

import registry as R

PDF_DIR = R.DATA / "sap_pdf"
PAGES_DIR = R.DATA / "sap_pages"
MARKED_DIR = R.DATA / "sap_marked"
MIN_TEXT_CHARS = 300   # below this a document is treated as scanned


def download_pdf(nct, filename):
    pdf = PDF_DIR / f"{nct}_{filename}"
    if not pdf.exists():
        response = requests.get(R.document_url(nct, filename), timeout=120)
        response.raise_for_status()
        pdf.write_bytes(response.content)
        time.sleep(0.5)
    return pdf


def ocr(pdf):
    """OCR every page of a scanned PDF; pages joined by form feeds."""
    pages = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, page in enumerate(fitz.open(pdf)):
            png = pathlib.Path(tmp) / f"p{i}.png"
            page.get_pixmap(dpi=200).save(png)
            result = subprocess.run(["tesseract", str(png), "-"], capture_output=True, text=True)
            pages.append(result.stdout)
    return "\f".join(pages)


def document_pages(nct, filename):
    """Text of one SAP document as a list of pages (cached in data/sap_pages/)."""
    cache = PAGES_DIR / f"{nct}_{filename[:-4]}.txt"
    if not cache.exists():
        pdf = download_pdf(nct, filename)
        subprocess.run(["pdftotext", str(pdf), str(cache)], check=False)
        text = cache.read_text(errors="ignore") if cache.exists() else ""
        if len(text.strip()) < MIN_TEXT_CHARS:
            cache.write_text(ocr(pdf))
    return cache.read_text(errors="ignore").split("\f")


def strip_running_headers(pages):
    """Drop lines that repeat on at least 30% of pages (running headers / footers) and bare page numbers."""
    if len(pages) < 4:
        return pages
    line_counts = collections.Counter(line.strip() for page in pages
                                      for line in set(page.splitlines()) if line.strip())
    repeated = {line for line, n in line_counts.items() if n >= 0.3 * len(pages)}
    page_number = re.compile(r"^(page\s*)?\d+(\s*(of|/)\s*\d+)?$", re.I)
    return ["\n".join(line for line in page.splitlines()
                      if line.strip() not in repeated and not page_number.match(line.strip()))
            for page in pages]


def trial_pages(nct, sap_files):
    """All pages of a trial's SAP documents, in file order, headers stripped."""
    pages = []
    for filename in sap_files.split(";"):
        pages += document_pages(nct, filename)
    return strip_running_headers(pages)


def primary_endpoints_text(st):
    return "\n".join(f"- {o.get('title', '')}: {o.get('description', '')} [time frame: {o.get('timeFrame', '')}]"
                     for o in R.change_primary_outcomes(st))


def main():
    for folder in (PDF_DIR, PAGES_DIR, MARKED_DIR):
        folder.mkdir(exist_ok=True)

    sampled = set(pd.read_csv(R.DATA / "sample_blockA.csv").nct) | set(pd.read_csv(R.DATA / "sample_blockB.csv").nct)
    for st in R.iter_trials():
        nct = R.nct_id(st)
        out = MARKED_DIR / f"{nct}.txt"
        if nct not in sampled or out.exists():
            continue
        sap_files = ";".join(d["filename"] for d in R.sap_documents(st))
        pages = trial_pages(nct, sap_files)
        header = (f"NCT: {nct}\n"
                  f"TITLE: {st['protocolSection']['identificationModule'].get('briefTitle', '')}\n"
                  f"PRIMARY CHANGE ENDPOINT(S):\n{primary_endpoints_text(st)}\n"
                  "\n===== SAP TEXT BELOW =====\n")
        body = "\n".join(f"\n===== PAGE {i} =====\n{page}" for i, page in enumerate(pages, 1))
        out.write_text(header + body)
        print(nct, f"{len(pages)} pages", flush=True)

    print(f"{len(list(MARKED_DIR.glob('*.txt')))} page-marked SAP files in data/sap_marked/")


if __name__ == "__main__":
    main()
