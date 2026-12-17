"""Write the coding instructions, verbatim, as LaTeX for Additional file 2 of the paper.

Two documents, exactly as each coder saw them:
  author_rules.tex  the rule summary and code list shown in the author's coding tool
                    (1_registry_to_coder/coder/index.html)
  llm_rules.tex     the instructions given to the LLM coder (instructions.md), sections 2-5
                    (procedure, source rules, codes, pitfalls) and 7 (worked examples).
                    Sections 1 (input files) and 6 (output format) describe the mechanics of
                    the run, not the coding rules, and are left out; the full file is in this
                    folder.

The text is converted, not edited: Markdown -> LaTeX with pandoc, then non-ASCII characters
are replaced by their LaTeX equivalents. additional_file_2.tex reads both files with \\input.

Run from 2_llm_coder/. Requires pandoc. Writes ../additional_files/{author_rules,llm_rules}.tex.
"""
import html
import pathlib
import re
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "additional_files"
OUT.mkdir(exist_ok=True)

UNICODE = {"§": "\\S{}", "×": "$\\times$", "Δ": "$\\Delta$", "…": "\\ldots{}", "–": "--",
           "—": "---", "→": "$\\rightarrow$", "≥": "$\\geq$", "≤": "$\\leq$", "·": "$\\cdot$"}


def to_latex(markdown):
    latex = subprocess.run(["pandoc", "-f", "markdown", "-t", "latex", "--wrap=none", "--shift-heading-level-by=1"],
                           input=markdown, capture_output=True, text=True, check=True).stdout
    latex = re.sub(r"\\subsubsection\{(.*?)\}\\label\{[^}]*\}", r"\\subsubsection*{\1}", latex)
    latex = re.sub(r"\\paragraph\{(.*?)\}\\label\{[^}]*\}", r"\\paragraph*{\1}", latex)
    # pandoc writes tables as longtable, which clashes with the paper's floatrow package;
    # the one table here is short, so make it an ordinary tabular
    latex = latex.replace("\\begin{longtable}[]{", "\\begin{tabular}{").replace("\\noalign{}", "")
    latex = latex.replace("\\endhead\n\\bottomrule\n\\endlastfoot\n", "")
    latex = latex.replace("\\end{longtable}", "\\bottomrule\n\\end{tabular}")
    assert "longtable" not in latex and "\\endhead" not in latex, "unexpected table layout"
    for char, replacement in UNICODE.items():
        latex = latex.replace(char, replacement)
    # inside \texttt, use the typewriter font's own angle brackets (\textless would switch
    # fonts) and allow a line break after each slash in a path
    latex = re.sub(r"\\texttt\{((?:[^{}]|\{\})*)\}",
                   lambda m: "\\texttt{" + m.group(1).replace("\\textless{}", "\\char60{}")
                   .replace("\\textgreater{}", "\\char62{}").replace("/", "/\\allowbreak{}") + "}", latex)
    leftover = sorted({c for c in latex if ord(c) > 127})
    assert not leftover, f"unconverted characters: {leftover}"
    return latex


# ---- LLM instructions --------------------------------------------------------------------
lines = (HERE / "instructions.md").read_text().splitlines()
keep, include = [], False
for line in lines:
    if line.startswith("## "):
        number = line[3:].split(".")[0]
        include = number in {"2", "3", "4", "5", "7"}
    if include and line.strip() != "---":
        keep.append(line)
(OUT / "llm_rules.tex").write_text(to_latex("\n".join(keep) + "\n"))


# ---- author's coding tool ----------------------------------------------------------------
page = (HERE.parent / "1_registry_to_coder" / "coder" / "index.html").read_text()
help_text = re.search(r'<div class="help">(.*?)</div>', page, re.S).group(1)
help_text = help_text[help_text.index("Source ladder"):]          # drop keyboard shortcuts
help_text = help_text.replace("<br>", "\n\n")
help_text = html.unescape(re.sub(r"<[^>]+>", "", help_text))
help_text = re.sub(r"[ \t]*\n[ \t]*", "\n", help_text)
help_text = "\n".join(p for p in help_text.split("\n") if "reserve" not in p)  # sampling mechanics
code_block = re.search(r"const CODES = \[(.*?)\];", page, re.S).group(1)
codes = re.findall(r'\["(\w+)", "([^"]+)", "([^"]+)"\]', code_block)
code_list = "\n".join(f"- **{label}** ({code}): {meaning}" for code, label, meaning in codes)
markdown = help_text.strip() + "\n\nCodes:\n\n" + code_list + "\n"
(OUT / "author_rules.tex").write_text(to_latex(markdown))

print("wrote", OUT / "author_rules.tex", "and", OUT / "llm_rules.tex")
