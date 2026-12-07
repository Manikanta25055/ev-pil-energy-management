"""Assemble the section drafts in paper/sections into the official IEEE Access
LaTeX template (ACCESS_latex_template_20260513). Run from the repository root:

    python3 paper/build_latex.py

Reads the same inputs as build_paper.py (00-front.json, every NN-*.md that is
not a claims file, every NN-refs.json) and writes
paper/ieee-access-tex/access.tex plus a copy of every figure it uses. The
template's class, style, font and logo files live in paper/ieee-access-tex/
and are not touched. Compile there with:  pdflatex access && pdflatex access
"""
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPER = ROOT / "paper"
SEC = PAPER / "sections"
OUT_DIR = PAPER / "ieee-access-tex"
OUT = OUT_DIR / "access.tex"

UNICODE = {
    "Ω": r"\ensuremath{\Omega}", "µ": r"\textmu{}", "°": r"\textdegree{}", "²": r"\textsuperscript{2}",
    "±": r"$\pm$", "é": r"\'{e}", "–": "--", "—": "---", "’": "'",
    "×": r"$\times$", "≤": r"$\le$", "≥": r"$\ge$", "→": r"$\to$",
}


# ------------------------------------------------------------------ parsing
# Same grammar as build_paper.load_blocks (see paper/BRIEF.md section 7).

def main_files():
    return sorted(p for p in SEC.glob("[0-9][0-9]-*.md")
                  if not p.name.endswith("-claims.md"))


def supp_files():
    return sorted(p for p in (SEC / "supp").glob("S[0-9]-*.md")
                  if not p.name.endswith("-claims.md"))


def load_blocks(files=None):
    blocks = []
    files = main_files() if files is None else files
    for path in files:
        lines = path.read_text().splitlines()
        i, para = 0, []

        def flush():
            if para:
                blocks.append({"t": "p", "text": " ".join(s.strip() for s in para)})
                para.clear()

        while i < len(lines):
            s = lines[i].strip()
            if not s:
                flush()
            elif s.startswith("#"):
                flush()
                m = re.match(r"^(#+)\s+(.*?)\s*(\{#(sec:[\w-]+)\})?\s*$", s)
                blocks.append({"t": "h", "level": len(m.group(1)),
                               "text": m.group(2).strip(), "id": m.group(4)})
            elif s.startswith("$$"):
                flush()
                m = re.match(r"^\$\$(.*)\$\$\s*(\{#(eq:[\w-]+)\})?\s*$", s)
                if not m:
                    raise SystemExit(f"{path.name}:{i+1}: bad equation line")
                blocks.append({"t": "eq", "tex": m.group(1).strip(), "id": m.group(3)})
            elif s.startswith("!["):
                flush()
                m = re.match(r"^!\[(fig:[\w-]+)\]\(([^)]+)\)\s*(\{width=(\w+)(?:\s+place=(\w+))?\})?", s)
                cap = ""
                if i + 1 < len(lines) and lines[i + 1].strip().startswith("Caption:"):
                    cap = lines[i + 1].strip()[len("Caption:"):].strip()
                    i += 1
                blocks.append({"t": "fig", "id": m.group(1), "path": m.group(2),
                               "width": m.group(4) or "col", "cap": cap,
                               "place": m.group(5) or "t"})
            elif s.startswith("Algorithm:"):
                flush()
                parts = [x.strip() for x in s[len("Algorithm:"):].split("|")]
                steps = []
                i += 1
                while i < len(lines) and lines[i].strip().startswith(">"):
                    r = lines[i].strip()
                    depth = len(r) - len(r.lstrip(">"))
                    steps.append((depth, r.lstrip(">").strip()))
                    i += 1
                i -= 1
                blocks.append({"t": "alg", "id": parts[0], "cap": parts[1], "steps": steps})
            elif s.startswith("Table:"):
                flush()
                parts = [x.strip() for x in s[len("Table:"):].split("|")]
                width = "col"
                for x in parts[2:]:
                    if x.startswith("width="):
                        width = x.split("=")[1]
                rows = []
                i += 1
                while i < len(lines) and lines[i].strip().startswith("|"):
                    r = lines[i].strip()
                    if not re.match(r"^\|[\s:|-]+\|$", r):
                        rows.append([c.strip() for c in r.strip("|").split("|")])
                    i += 1
                i -= 1
                blocks.append({"t": "tab", "id": parts[0], "cap": parts[1],
                               "width": width, "rows": rows})
            elif re.match(r"^[-*]\s+", s):
                flush()
                blocks.append({"t": "li", "text": re.sub(r"^[-*]\s+", "", s)})
            else:
                para.append(s)
            i += 1
        flush()
    return blocks


def load_refs():
    refs = {}
    for path in sorted(SEC.glob("[0-9][0-9]-refs.json")):
        for r in json.loads(path.read_text()):
            refs.setdefault(r["key"], r)
    return refs


# ------------------------------------------------- cross-document numbering
# The main paper and the supplementary material are separate PDFs. A reference
# from one to a label in the other is written out as text ("Table S2 of the
# supplementary material"), using the numbers each document will print.

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
EXTERNAL = {}


def numbering(blocks, supp=False):
    nums, sec, sub, subsub, tab, fig, eq, alg = {}, 0, 0, 0, 0, 0, 0, 0
    for b in blocks:
        t = b["t"]
        if t == "h" and b["level"] == 1:
            sec += 1; sub = 0
            if b["id"]:
                nums[b["id"]] = f"S{sec}" if supp else ROMAN[sec - 1]
        elif t == "h" and b["level"] == 3:
            subsub += 1
            if b["id"]:
                head = f"S{sec}" if supp else ROMAN[sec - 1]
                nums[b["id"]] = f"{head}-{chr(64 + sub)}{subsub}"
        elif t == "h" and b["level"] == 2:
            sub += 1; subsub = 0
            if b["id"]:
                head = f"S{sec}" if supp else ROMAN[sec - 1]
                nums[b["id"]] = f"{head}-{chr(64 + sub)}"
        elif t == "tab":
            tab += 1; nums[b["id"]] = f"S{tab}" if supp else str(tab)
        elif t == "fig":
            fig += 1; nums[b["id"]] = f"S{fig}" if supp else str(fig)
        elif t == "alg":
            alg += 1; nums[b["id"]] = f"S{alg}" if supp else str(alg)
        elif t == "eq" and True:
            eq += 1
            if b["id"]:
                nums[b["id"]] = f"S{eq}" if supp else str(eq)
    return nums


# ------------------------------------------------------------- inline text

def esc_plain(t):
    t = t.replace("\\", r"\textbackslash{}")
    for a, b in (("&", r"\&"), ("%", r"\%"), ("#", r"\#"), ("_", r"\_"),
                 ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}"),
                 ("<", r"\textless{}"), (">", r"\textgreater{}")):
        t = t.replace(a, b)
    t = re.sub(r'"([^"]*)"', r"``\1''", t)
    for a, b in UNICODE.items():
        t = t.replace(a, b)
    return t


def inline(text):
    """Markdown-ish paragraph text to LaTeX: maths kept, the rest escaped,
    citations and cross-references turned into \\cite and \\ref."""
    out = []
    # split on inline maths
    for k, piece in enumerate(re.split(r"(\$[^$]+\$)", text)):
        if k % 2:
            out.append(piece.replace("µ", r"\mu "))
            continue
        cites = []

        def keep_cite(m):
            cites.append(",".join(re.findall(r"@([\w-]+)", m.group(1))))
            return f"\x00C{len(cites)-1}\x00"
        piece = re.sub(r"\[(@[^\]]+)\]", keep_cite, piece)
        refs = []

        def keep_ref(m):
            refs.append(m.group(1))
            return f"\x00R{len(refs)-1}\x00"
        piece = re.sub(r"\(@(eq:[\w-]+)\)", lambda m: f"\x00E{m.group(1)}\x00", piece)
        piece = re.sub(r"@((?:fig|tab|eq|sec|alg):[\w-]+)", keep_ref, piece)
        urls = []

        def keep_url(m):
            urls.append(m.group(1))
            return f"\x00U{len(urls)-1}\x00" + m.group(2)
        piece = re.sub(r"(https?://\S+?)([.,;)]?(?:\s|$))", keep_url, piece)
        piece = re.sub(r"\*\*([^*]+)\*\*", "\x00B\\1\x00b", piece)
        piece = esc_plain(piece)
        piece = re.sub("\x00B(.*?)\x00b", r"\\textbf{\1}", piece)
        piece = re.sub("\x00C(\\d+)\x00", lambda m: r"~\cite{" + cites[int(m.group(1))] + "}", piece)
        piece = re.sub("\x00E(eq:[\\w-]+)\x00", lambda m: (
            "(" + EXTERNAL[m.group(1).replace(r"\_", "_")] + ")"
            if m.group(1).replace(r"\_", "_") in EXTERNAL
            else r"\eqref{" + m.group(1).replace(r"\_", "_") + "}"), piece)
        piece = re.sub("\x00U(\\d+)\x00", lambda m: r"\url{" + urls[int(m.group(1))] + "}", piece)
        piece = re.sub("\x00R(\\d+)\x00", lambda m: (
            EXTERNAL[refs[int(m.group(1))]] if refs[int(m.group(1))] in EXTERNAL
            else r"\ref{" + refs[int(m.group(1))] + "}"), piece)
        # tie Fig./Table/Section to their number
        piece = re.sub(r"(Fig\.|Figs\.|Table|Tables|Section|Sections|Algorithm|Algorithms) \\ref",
                       r"\1~\\ref", piece)
        piece = piece.replace(" ~\\cite", "~\\cite")
        out.append(piece)
    return "".join(out)


def heading(text, level):
    t = inline(text)
    if level == 1:
        return t.upper()
    return t


# ------------------------------------------------------------------ blocks

def table(b):
    rows = b["rows"]
    ncol = len(rows[0])
    star = "*" if b["width"] == "page" else ""
    width = r"\textwidth" if star else r"\columnwidth"
    spec = "@{}" + "X" * ncol + "@{}"
    lines = [rf"\begin{{table{star}}}[!t]",
             r"\centering",
             rf"\caption{{{inline(b['cap'])}}}",
             rf"\label{{{b['id']}}}",
             r"\footnotesize",
             r"\setlength{\tabcolsep}{3pt}",
             r"\renewcommand{\arraystretch}{1.15}",
             rf"\begin{{tabularx}}{{{width}}}{{{spec}}}",
             r"\hline"]
    for k, r in enumerate(rows):
        r = r + [""] * (ncol - len(r))
        cells = [inline(c) for c in r]
        if k == 0:
            cells = [rf"\textbf{{{c}}}" for c in cells]
        lines.append(" & ".join(cells) + r" \\")
        if k == 0:
            lines.append(r"\hline")
    lines += [r"\hline", r"\end{tabularx}", rf"\end{{table{star}}}", ""]
    return "\n".join(lines)


def figure(b, used):
    src = ROOT / b["path"]
    if src.with_suffix(".pdf").exists():
        src = src.with_suffix(".pdf")
    name = src.name
    used.append(src)
    star = "*" if b["width"] == "page" else ""
    width = r"\textwidth" if star else r"\columnwidth"
    # place=h keeps a figure where it is written, in the text flow.
    return "\n".join([rf"\begin{{figure{star}}}[!{b.get('place', 't')}]",
                      r"\centering",
                      rf"\includegraphics[width={width}]{{figures/{name}}}",
                      rf"\caption{{{inline(b['cap'])}}}",
                      rf"\label{{{b['id']}}}",
                      rf"\end{{figure{star}}}", ""])


def body(blocks, used):
    out, in_list, first_par = [], False, True
    for b in blocks:
        if b["t"] != "li" and in_list:
            out.append(r"\end{itemize}" + "\n")
            in_list = False
        t = b["t"]
        if t == "h":
            cmd = {1: "section", 2: "subsection", 3: "subsubsection"}[b["level"]]
            if b["level"] == 1 and b["text"].strip().lower() == "limitations":
                # Every result figure sits before Limitations (author's request).
                out.append(r"\FloatBarrier")
            out.append(rf"\{cmd}{{{heading(b['text'], b['level'])}}}")
            if b["id"]:
                out.append(rf"\label{{{b['id']}}}")
            out.append("")
        elif t == "p":
            txt = inline(b["text"])
            if first_par:
                m = re.match(r"^(\w)(\w*)(.*)$", txt, re.S)
                txt = rf"\PARstart{{{m.group(1)}}}{{{m.group(2)}}}{m.group(3)}"
                first_par = False
            elif b["text"][:1].islower():
                # continues the sentence of the display equation above it
                txt = r"\noindent " + txt
            out.append(txt + "\n")
        elif t == "li":
            if not in_list:
                out.append(r"\begin{itemize}")
                in_list = True
            out.append(r"\item " + inline(b["text"]))
        elif t == "eq":
            out.append(r"\begin{equation}")
            if b["id"]:
                out.append(rf"\label{{{b['id']}}}")
            tex = b["tex"]
            # long one-line equations are split at \qquad into aligned rows
            if len(tex) > 90 and r"\qquad" in tex:
                parts = [p.strip().rstrip(",") for p in tex.split(r"\qquad")]
                tex = r"\begin{gathered}" + r" \\ ".join(parts) + r"\end{gathered}"
            elif len(tex) > 90 and r"\quad" in tex:
                parts = [p.strip().rstrip(",") for p in tex.split(r"\quad")]
                tex = r"\begin{gathered}" + r" \\ ".join(parts) + r"\end{gathered}"
            out.append(tex)
            out.append(r"\end{equation}" + "\n")
        elif t == "alg":
            out.append(r"\begin{algorithm}[!t]")
            out.append(rf"\caption{{{inline(b['cap'])}}}")
            out.append(rf"\label{{{b['id']}}}")
            out.append(r"\begin{algorithmic}[1]\small")
            for depth, txt in b["steps"]:
                ind = rf"\hspace*{{{depth - 1}em}}" if depth > 1 else ""
                out.append(r"\State " + ind + inline(txt))
            out.append(r"\end{algorithmic}")
            out.append(r"\end{algorithm}" + "\n")
        elif t == "fig":
            out.append(figure(b, used))
        elif t == "tab":
            out.append(table(b))
    if in_list:
        out.append(r"\end{itemize}")
    return "\n".join(out)


# -------------------------------------------------------------- references

ACCESSED = "Dec.~4, 2026"


def bibitem(r):
    a = r["authors"]
    if len(a) > 6:
        auth = a[0] + " \\emph{et al.}"
    elif len(a) > 2:
        auth = ", ".join(a[:-1]) + ", and " + a[-1]
    else:
        auth = " and ".join(a)
    auth = esc_plain(auth).replace(r"\textbackslash{}emph\{et al.\}", r"\emph{et al.}")
    if len(a) > 6 or a[-1].strip() == "et al.":
        # IEEE style: a truncated author list is "First Author et al.",
        # never "..., and et al."
        auth = esc_plain(a[0]) + r" \emph{et al.}"
    venue = esc_plain(r["venue"])
    parts = []
    if auth:
        parts.append(auth)
    title = esc_plain(r["title"])
    is_book = r["key"] == "bellman1957" or r.get("type") == "book"
    if is_book:
        parts.append(rf"\emph{{{title}}}")
        parts.append(venue)
    else:
        parts.append(f"``{title},''")
        if venue.startswith(("Proc", "Advances")):
            parts.append(rf"in \emph{{{venue}}}")
        else:
            parts.append(rf"\emph{{{venue}}}")
    if r["volume"]:
        parts.append(f"vol.~{r['volume']}")
    if r["number"]:
        parts.append(f"no.~{r['number']}")
    if r["pages"]:
        pg = r["pages"].replace("-", "--")
        parts.append(("pp.~" if "--" in pg else "Art.~no.~") + pg)
    date = " ".join(x for x in (abbr_month(r["month"]), r["year"]) if x)
    if date:
        parts.append(date)
    s = ", ".join(p for p in parts if p)
    s = s.replace(",'', ", ",'' ")
    if r["doi"]:
        s += rf", doi: {esc_plain(r['doi'])}."
    elif r.get("verified_url"):
        # Web resources carry an access date, as in the authors' earlier paper.
        s += (rf". [Online]. Available: \url{{{r['verified_url']}}}"
              + ("" if r.get("venue", "").startswith(("Proc", "Advances"))
                 or r["key"] == "bellman1957" else f" [Accessed: {ACCESSED}]."))
    else:
        s += "."
    return rf"\bibitem{{{r['key']}}} {s}"


def abbr_month(m):
    if not m:
        return ""
    m = m.rstrip(".")
    full = {"January": "Jan.", "February": "Feb.", "March": "Mar.",
            "April": "Apr.", "May": "May", "June": "Jun.", "July": "Jul.",
            "August": "Aug.", "September": "Sep.", "October": "Oct.",
            "November": "Nov.", "December": "Dec."}
    for k, v in full.items():
        if k.startswith(m):
            return v
    return m


def cite_order(blocks, back):
    order = []
    texts = []
    for b in blocks:
        texts += [b.get("text", ""), b.get("cap", "")]
        for row in b.get("rows", []):
            texts += row
    texts += [t for _, t in back]
    for t in texts:
        for grp in re.findall(r"\[(@[^\]]+)\]", t):
            for k in re.findall(r"@([\w-]+)", grp):
                if k not in order:
                    order.append(k)
    return order


# ------------------------------------------------------------------- main

def main():
    front = json.loads((SEC / "00-front.json").read_text())
    blocks = load_blocks()
    sblocks = load_blocks(supp_files())
    main_nums, supp_nums = numbering(blocks), numbering(sblocks, supp=True)
    EXTERNAL.clear()
    EXTERNAL.update({k: f"{v} of the supplementary material" for k, v in supp_nums.items()
                     if k not in main_nums})
    refs = load_refs()
    used = []
    text = body(blocks, used)

    back = [(h, t) for h, t in front.get("back", [])]
    order = cite_order(blocks, back)
    missing = [k for k in order if k not in refs]
    if missing:
        raise SystemExit(f"missing reference entries: {missing}")
    unused = [k for k in refs if k not in order]

    # authors
    auths = []
    for k, a in enumerate(front["authors"]):
        s = r"\uppercase{" + esc_plain(a["name"]) + r"}\authorrefmark{" + a["mark"] + "}"
        if a.get("membership"):
            s += r", \IEEEmembership{" + a["membership"] + "}"
        auths.append(s)
    if len(auths) > 2:
        author = ", ".join(auths[:-1]) + ", AND " + auths[-1]
    else:
        author = " AND ".join(auths)
    addr = []
    for aff in front["affiliations"]:
        m = re.match(r"^(\d+)(.*)$", aff)
        addr.append(rf"\address[{m.group(1)}]{{{esc_plain(m.group(2).strip())}}}")
    corresp = esc_plain(front["notes"][0]) if front.get("notes") else ""
    title = esc_plain(front["title"])
    head = esc_plain(front["running_head"])
    # running head: "M. Gonugondla et al.: Title" -> template's \headeretal form
    head = head.replace(" et al.:", r" \headeretal:")

    backtex = []
    for h, t in back:
        backtex.append(rf"\section*{{{h.title() if h.isupper() else h}}}")
        backtex.append(inline(t) + "\n")

    # From the references on, text flows continuously without stretched gaps
    # to force level columns (authors' rule): ragged bottom, no balancing.
    bib = [r"\raggedbottom", r"\begin{thebibliography}{00}"]
    for k in order:
        bib.append(bibitem(refs[k]) + "\n")
    bib.append(r"\end{thebibliography}")

    # Biographies with photos, as in the authors' earlier IEEE Access paper;
    # an author without a bio entry falls back to a no-photo placeholder.
    bios = [r"\makeatletter",
            # IEEEbiography has an optional argument, so its body lives in
            # \\IEEEbiography; patch that to drop the 1fil stretch that
            # pushes the biographies apart on the last page.
            r"\expandafter\patchcmd\csname\string\IEEEbiography\endcsname{\vskip \@IEEEBIOskipN plus 1fil minus 0\baselineskip}{\vskip \@IEEEBIOskipN}{}{}",
            r"\makeatother", ""]
    by_name = {b["name"]: b for b in front.get("bios", [])}
    for a in front["authors"]:
        b = by_name.get(a["name"])
        if b and b.get("photo"):
            src = ROOT / b["photo"]
            used.append(src)
            bios.append(r"\begin{IEEEbiography}[{\includegraphics[width=1in,"
                        r"height=1.25in,clip,keepaspectratio]{figures/"
                        + src.name + "}}]{" + esc_plain(a["name"]) + "}")
            bios.append(b["text_tex"])
            bios.append(r"\end{IEEEbiography}" + "\n")
        else:
            bios.append(rf"\begin{{IEEEbiographynophoto}}{{{esc_plain(a['name'])}}}")
            bios.append("Biography to be written.")
            bios.append(r"\end{IEEEbiographynophoto}" + "\n")

    preamble = r"""\documentclass{ieeeaccess}
%Adjusted 05/13/2026 at the byline author names
% Official IEEE Access LaTeX template (ACCESS_latex_template_20260513).
% GENERATED by paper/build_latex.py from paper/sections; edit the sections,
% not this file, or your edits are lost on the next build.
\usepackage{cite}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{algorithm}
\usepackage{algpseudocode}
\usepackage{graphicx}
\usepackage{textcomp}
\usepackage{tabularx}
\usepackage{url}
\makeatletter\g@addto@macro{\UrlBreaks}{\UrlOrds}\makeatother % let long URLs break
\renewcommand{\tabularxcolumn}[1]{>{\raggedright\arraybackslash}p{#1}}

\usepackage{bm}
% Layout rules: a float never appears before the text that places it (flafter),
% both columns end level on every full page of the body (flushbottom), and
% from the references on the text flows continuously (raggedbottom there).
\usepackage{flafter}
\usepackage{placeins}
\usepackage{etoolbox}
\usepackage{hyperref}
\hypersetup{colorlinks=true,citecolor=blue,linkcolor=blue,urlcolor=blue}
\tolerance=9999
\emergencystretch=4em
\flushbottom
\makeatletter
\AtBeginDocument{\DeclareMathVersion{bold}
\SetSymbolFont{operators}{bold}{T1}{times}{b}{n}
\SetSymbolFont{NewLetters}{bold}{T1}{times}{b}{it}
\SetMathAlphabet{\mathrm}{bold}{T1}{times}{b}{n}
\SetMathAlphabet{\mathit}{bold}{T1}{times}{b}{it}
\SetMathAlphabet{\mathbf}{bold}{T1}{times}{b}{n}
\SetMathAlphabet{\mathtt}{bold}{OT1}{pcr}{b}{n}
\SetSymbolFont{symbols}{bold}{OMS}{cmsy}{b}{n}
\renewcommand\boldmath{\@nomath\boldmath\mathversion{bold}}}
\makeatother

% Suppress the template's "VOLUME X, YYYY" footer line on every page,
% the title page included, and the empty DOI line; IEEE sets both at production.
\makeatletter
\patchcmd{\@maketitle}{{\vss\doifont Digital Object Identifier\space\@doi\vss}}{}{}{}
\def\ps@titlepage{%
  \def\@oddhead{\parbox[t]{\textwidth}{\mbox{}\\[-6.3mm]\mbox{}\nheaderfont\color{accessblue}\headName\hfill\headerlogo{\raisebox{-2pt}{\,}}\color{black}\vspace*{-1.5mm}\par\hrulefill}}%
  \let\@evenhead\@oddhead
  \def\@oddfoot{\raisebox{3pt}{\hbox to 0pc{\hbox to \textwidth{\mbox{}\hfill{\footerpagefont\thepage}}}}}%
  \let\@evenfoot\@oddfoot}
\AtBeginDocument{%
  \def\@oddfoot{\raisebox{8pt}{%
    \hbox to 0pc{\hbox to \textwidth{\mbox{}\hfill{\footerpagefont\thepage}}}}}%
  \def\@evenfoot{\raisebox{8pt}{%
    \hbox to 0pc{\hbox to \textwidth{{\footerpagefont\thepage}\mbox{}\hfill}}\hspace*{1.8pc}}}%
}
\makeatother

%Your document starts from here ___________________________________________________
\begin{document}
% Publication history and DOI are assigned by IEEE Access at production.
\history{}
\doi{}
"""
    doc = [preamble,
           rf"\title{{{title}}}",
           rf"\author{{{author}}}",
           "\n".join(addr),
           (r"\tfootnote{" + esc_plain(front["funding"]) + "}") if front.get("funding") else "",
           "",
           r"\markboth",
           "{" + head + "}",
           "{" + head + "}",
           "",
           rf"\corresp{{{corresp} (e-mail: {front.get('corresp_email', 'to be added')}).}}",
           "",
           r"\begin{abstract}",
           esc_plain(front["abstract"]),
           r"\end{abstract}",
           "",
           r"\begin{keywords}",
           esc_plain(front["index_terms"].rstrip(".")),
           r"\end{keywords}",
           "",
           r"\titlepgskip=-21pt",
           "",
           r"\maketitle",
           "",
           text,
           "\n".join(backtex),
           "\n".join(bib),
           "",
           "\n".join(bios),
           r"\EOD",
           "",
           r"\end{document}",
           ""]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "figures").mkdir(exist_ok=True)
    for src in used:
        shutil.copy2(src, OUT_DIR / "figures" / src.name)
    OUT.write_text("\n".join(doc))
    print(f"wrote {OUT.relative_to(ROOT)}: {len(order)} references cited, "
          f"{len(used)} figures, {sum(b['t'] == 'tab' for b in blocks)} tables")
    supp_unused = build_supp(front, sblocks, refs, main_nums, supp_nums)
    unused = [k for k in unused if k in supp_unused]
    if unused:
        print("reference entries never cited:", ", ".join(unused))


SUPP = OUT_DIR / "supplementary.tex"


def build_supp(front, sblocks, refs, main_nums, supp_nums):
    """The supplementary material: Sections S1 and S2, the full accounts that
    the main paper summarises, as a separate single-column PDF with its own
    numbering (S1, Table S1, ...) and its own reference list."""
    EXTERNAL.clear()
    EXTERNAL.update({k: f"{v} of the main paper" for k, v in main_nums.items()
                     if k not in supp_nums})
    used = []
    text = body(sblocks, used)
    # The supplement is single-column with few floats: let each float sit
    # where it is mentioned, and never let one drift past the references.
    text = text.replace("}[!t]", "}[!htbp]")
    # Column-width figures were drawn 3.5 in wide; at the single column's full
    # width they are scaled up 1.8 times. Keep them near drawn size (text stays
    # at or above 8 pt) so they fit beside their paragraph.
    text = text.replace(r"[width=\columnwidth]{figures/", r"[width=0.6\columnwidth]{figures/")
    order = cite_order(sblocks, [])
    missing = [k for k in order if k not in refs]
    if missing:
        raise SystemExit(f"supplement: missing reference entries: {missing}")
    bib = [r"\FloatBarrier", r"\begin{thebibliography}{00}"]
    for k in order:
        bib.append(bibitem(refs[k]) + "\n")
    bib.append(r"\end{thebibliography}")
    authors = ", ".join(esc_plain(a["name"]) for a in front["authors"])
    doc = [r"""\documentclass[10pt]{article}
% GENERATED by paper/build_latex.py from paper/sections/supp; edit the sections.
\usepackage[margin=2.2cm]{geometry}
\usepackage{mathptmx}
\usepackage{amsmath,amssymb}
\usepackage{graphicx,textcomp,tabularx,url,flafter,placeins}
\usepackage{hyperref}
\hypersetup{colorlinks=true,citecolor=blue,linkcolor=blue,urlcolor=blue}
\renewcommand{\tabularxcolumn}[1]{>{\raggedright\arraybackslash}p{#1}}
\renewcommand{\thesection}{S\arabic{section}}
\renewcommand{\thesubsection}{\thesection-\Alph{subsection}}
\renewcommand{\thetable}{S\arabic{table}}
\renewcommand{\thefigure}{S\arabic{figure}}
\renewcommand{\theequation}{S\arabic{equation}}
\renewcommand{\refname}{References for the supplementary material}
\newcommand{\PARstart}[2]{#1#2}
\tolerance=9999
\emergencystretch=4em
% A float page only when the floats nearly fill it; otherwise they go at the
% top of a text page, so no page is left mostly blank.
\renewcommand{\floatpagefraction}{0.85}
\renewcommand{\topfraction}{0.85}
\renewcommand{\bottomfraction}{0.6}
\renewcommand{\textfraction}{0.1}
\setcounter{topnumber}{3}
\setcounter{totalnumber}{5}
\begin{document}
\begin{center}
{\Large Supplementary Material}\\[4pt]
{\large """ + esc_plain(front["title"]) + r"""}\\[6pt]
""" + authors + r"""
\end{center}
\noindent Sections S1 and S2 give the full account of the two supporting results that Section~""" + main_nums.get("sec:supporting", "") + r""" of the main paper summarises, and Section S3 holds tables and detail that support Sections III to V of the main paper. Tables, figures and equations here are numbered with the prefix S; references to the main paper are written out. References are numbered separately for this document. Abbreviations and terms are those defined in the main paper, whose Table~""" + main_nums.get("tab:platform-terms", "") + r""" defines the experimental terms; NEDC is the New European Driving Cycle.
""",
           text, "\n".join(bib), r"\end{document}", ""]
    for src in used:
        shutil.copy2(src, OUT_DIR / "figures" / src.name)
    SUPP.write_text("\n".join(doc))
    print(f"wrote {SUPP.relative_to(ROOT)}: {len(order)} references cited, "
          f"{sum(b['t'] == 'tab' for b in sblocks)} tables")
    return [k for k in refs if k not in order]


if __name__ == "__main__":
    main()
