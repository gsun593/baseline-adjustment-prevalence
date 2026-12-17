"""Tool (not part of the automated pipeline). OCR selected pages of a SAP PDF.

Used on 2026-12-16 to read eight SAP passages whose extracted text was letter-spaced or
font-shifted, where the coder had recorded only a section number. The coder reviewed and
approved the resulting quotes, which are stored, with their pages, in
data/codes/evidence_additions.csv (applied by 06_apply_corrections.py).

Usage (from 1_registry_to_coder/):
    python3 tools/ocr_pages.py <out_dir> ../data/sap_pdf/<file>.pdf <label> <pages|all>
    e.g.  python3 tools/ocr_pages.py /tmp/ocr ../data/sap_pdf/NCT03526874_Prot_SAP_003.pdf B7 27,28
Writes <out_dir>/<label>_p<page>.txt. Renders each page at 300 dpi (PyMuPDF) and runs
tesseract with --psm 4.
"""
import pathlib
import subprocess
import sys

import fitz


def main():
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    pdf, label, which = sys.argv[2], sys.argv[3], sys.argv[4]
    doc = fitz.open(pdf)
    pages = range(1, len(doc) + 1) if which == "all" else [int(p) for p in which.split(",")]
    for page in pages:
        png = out / f"{label}_p{page}.png"
        doc[page - 1].get_pixmap(dpi=300).save(png)
        text = subprocess.run(["tesseract", str(png), "-", "--psm", "4"], capture_output=True, text=True).stdout
        (out / f"{label}_p{page}.txt").write_text(text)
        png.unlink()
    print(f"{label}: {len(pages)} pages written to {out}")


if __name__ == "__main__":
    main()
