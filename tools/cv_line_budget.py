#!/usr/bin/env python3
"""cv_line_budget.py - predict a CV's rendered length from the .tex, BEFORE compiling.

Why this exists: the slow part of /apply is the fit-to-one-page loop. Drafting to an
unknown length, then compile -> measure -> nudge -> recompile, wastes ~10 compile cycles.
cv_layout_check.py measures a *compiled* PDF; this measures the *source*, so you draft to
the page's budget on the FIRST pass and land within one nudge of full - roughly 2 compiles
instead of 10.

Unit: RENDERED TEXT ROWS (what `pdftotext -layout` emits, one per visual line, including
each wrapped continuation). Calibrated against the standard tailored template (moderncv
banking, 11pt Times New Roman, geometry hscale=0.87,vscale=0.90), where a full page holds
~51 text rows and a full-width body line holds ~128 characters (both measured, not guessed).

It is an ESTIMATE: exact wrapping depends on word boundaries, so per-item counts can be off
by a row and the total is good to about +/-2-3 rows. That is enough to convert a "surprise
2 pages" into a pre-warned draft. It does NOT replace the final cv_layout_check.py gate on
the compiled PDF; it is what makes that gate pass on the first or second compile.

Target: ~47 rows (FOUR rows under the ~51-row full page with the airier spacing — a deliberate safety
margin so an under-estimate never spills to 2 pages; the reliability of landing in one compile is worth a
slightly less-packed page), band +/-2. In band => draft is
sized for one full page; compile once and let cv_layout_check.py confirm. Over/under => the
message gives the delta in ROWS, so you make ONE edit of that magnitude (drop/add whole
bullets, or swap a described entry for a title-only one) instead of shaving words - the
anti-pattern that caused the 10-compile loop, because a sub-row word trim never drops a row.

Usage:
  python tools/cv_line_budget.py cv/main_<company>.tex
  python tools/cv_line_budget.py cv/main_<company>.tex --breakdown
  python tools/cv_line_budget.py cv/main_<company>.tex --target 49 --band 2 --json
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

# --- calibrated constants (standard tailored template; measured from a known-good CV) ---
CPL = 128            # characters per full-width rendered row (11pt Times, hscale=0.87)
NAME_ROWS = 2        # the \name title is 34pt (~2 body-row heights), not one text row
SECTION_ROWS = 1     # a \section heading is one text row (its rule/gaps cost page height,
                     # already priced into the ~51-row full-page capacity)
CVENTRY_HEADER_ROWS = 2   # banking header: org|loc row + title|dates row
SUBLABEL_ROWS = 1    # a {\small\textbf{...}} group label
FULL_PAGE_ROWS = 51  # measured text-row capacity of one full page on this template
                     # (re-measured 2026-07-20 after the airier spacing landed: enumitem
                     # itemsep=2pt between bullets + 4pt above in-role subheadings drops the
                     # per-page text capacity from ~56 to ~51 rows. Old value 55 predates the
                     # whitespace change and would wave through a CV that now overflows.)


def visible_len(tex: str) -> int:
    """Approximate the count of printed characters in a LaTeX fragment."""
    s = tex
    s = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r"\1", s)   # keep href label, drop url
    s = re.sub(r"\\color\{[^}]*\}", "", s)                # drop \color{...}
    s = re.sub(r"\\textsubscript\{([^}]*)\}", r"\1", s)   # keep subscript char
    s = re.sub(r"\\&", "&", s)                            # \& is one visible char
    s = re.sub(r"\\pounds|\\textbullet", "x", s)          # one glyph each
    s = re.sub(r"\\[a-zA-Z@]+", "", s)                    # any control word
    s = re.sub(r"\\[^a-zA-Z]", "", s)                     # control symbols
    s = s.replace("~", " ")
    s = re.sub(r"[{}]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return len(s)


def rows(text_len: int) -> int:
    return max(1, math.ceil(text_len / CPL)) if text_len else 0


def estimate(tex: str):
    m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", tex, re.S)
    body = m.group(1) if m else tex
    body = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in body.splitlines())

    total = 0.0
    breakdown = []

    def add(n, label):
        nonlocal total
        total += n
        breakdown.append((n, label))

    # Name + contact header (present in every CV). The contact block is however
    # many lines the preamble actually renders: each non-empty \address argument
    # is one centered line, and \extrainfo (LinkedIn) adds one more. Hardcoding
    # this under-counted the standard tailored header (2 \address lines + LinkedIn
    # = 3), the systematic ~2-row miss that let "in band" ship a 2-page CV.
    if "\\makecvtitle" in body:
        add(NAME_ROWS, "name title")
        preamble = tex.split("\\begin{document}", 1)[0]
        contact = 0
        addr = re.search(r"\\address((?:\{[^}]*\}){1,3})", preamble)
        if addr:
            contact += sum(1 for a in re.findall(r"\{([^}]*)\}", addr.group(1)) if a.strip())
        if re.search(r"\\extrainfo\{[^}]*\S[^}]*\}", preamble):
            contact += 1
        add(max(contact, 1), "contact lines")

    # Profile statement: \small block before the first \section
    head = body.split("\\section", 1)[0].replace("\\makecvtitle", "")
    prof = re.search(r"\\small\s*\{(.+?)\}\s*$", head, re.S) or re.search(r"\\small\s+(.+)$", head, re.S)
    if prof and visible_len(prof.group(1)) > 40:
        add(rows(visible_len(prof.group(1))), "profile statement")

    for sec in re.finditer(r"\\section\{([^}]*)\}", body):
        add(SECTION_ROWS, f"section: {sec.group(1)}")

    for cv in re.finditer(r"\\cventry\{[^}]*\}\{([^}]*)\}", body):
        add(CVENTRY_HEADER_ROWS, f"cventry header: {cv.group(1)[:38]}")

    # cventry free-text descriptions (no \item), e.g. Education blurbs
    for d in re.finditer(r"\\cventry(?:\{[^}]*\}){5}\{\\vspace\{[^}]*\}\s*([^\\{][^}]*?)\}", body):
        if "\\item" not in d.group(1) and visible_len(d.group(1)) > 15:
            add(rows(visible_len(d.group(1))), "cventry description")

    for _ in re.finditer(r"\{\\small\\textbf\{\\color\{color1\}", body):
        add(SUBLABEL_ROWS, "sub-group label")

    for it in re.finditer(r"\\item\s+(.+?)(?=\\item|\\end\{itemize\}|$)", body, re.S):
        tl = visible_len(it.group(1))
        if tl:
            label = re.sub(r"\\[a-zA-Z]+|[{}]", "", it.group(1)).strip()[:46]
            add(rows(tl), f"item: {label}")

    return total, breakdown


def main() -> int:
    ap = argparse.ArgumentParser(description="Predict a CV's rendered text-row count from the .tex")
    ap.add_argument("tex")
    ap.add_argument("--target", type=float, default=49.0,
                    help="target rendered text rows (default 49: ~2 under the ~51-row full page). "
                         "RAISED from 47 on 2026-07-23 because 47 was silently failing the OTHER "
                         "gate: cv_layout_check.py calls a page full only when content reaches "
                         "within ~1 line of the bottom margin (~50-51 rows), so a CV sized to 47 "
                         "was guaranteed to come back 'under-filled, add ~2 lines' - which both "
                         "cost an extra compile cycle AND shipped short pages (12 of 14 CVs in one "
                         "batch failed the fill gate this way). Still biased safe: an over-estimate "
                         "spills to 2 pages, a much worse failure than a short page, so do not "
                         "raise this to 51 - the source estimate is only good to +/-2-3 rows.")
    ap.add_argument("--band", type=float, default=2.0, help="+/- tolerance in rows (default 2)")
    ap.add_argument("--breakdown", action="store_true", help="print per-element row costs")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    p = Path(args.tex)
    if not p.exists():
        print(f"ERROR: {p} not found", file=sys.stderr)
        return 1
    est, breakdown = estimate(p.read_text(encoding="utf-8"))
    lo, hi = args.target - args.band, args.target + args.band

    if est > hi:
        delta = round(est - args.target)
        verdict = (f"OVER by ~{delta} row(s): likely spills to 2 pages. Cut ~{delta} whole row(s) "
                   f"BEFORE compiling (drop a bullet, or make a described entry title-only). Do NOT shave words.")
        ok = False
    elif est < lo:
        delta = round(args.target - est)
        verdict = (f"UNDER by ~{delta} row(s): will look thin. Add ~{delta} whole row(s) from the "
                   f"fill backlog BEFORE compiling.")
        ok = False
    else:
        verdict = "IN BAND: sized for one full page. Compile once and confirm with cv_layout_check.py."
        ok = True

    if args.json:
        print(json.dumps({"estimated_rows": round(est, 1), "target": args.target, "band": args.band,
                          "full_page_rows": FULL_PAGE_ROWS, "in_band": ok, "verdict": verdict}, indent=2))
    else:
        print(f"estimated rendered rows: {est:.0f}   (full page ~= {FULL_PAGE_ROWS}; target {args.target:.0f} +/- {args.band:.0f})")
        print(verdict)
        if args.breakdown:
            print("\n  per-element rows:")
            for n, label in breakdown:
                print(f"   {n:4.1f}  {label}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
