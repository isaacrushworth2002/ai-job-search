#!/usr/bin/env python3
"""One-shot compile + verify for an application, to collapse the drafter's
compile/check/read loop (was ~11 tool calls) into ONE.

Usage:
    python tools/cv_finalize.py cv/main_<slug>.tex [--cover cover_letters/<file>.tex]

It does, in a single run:
  1. CV: compile ONCE with lualatex (batchmode), then run the deterministic
     one-page gate (cv_layout_check.py) and the ATS text-layer check
     (ats_check.py, advisory), and grep the SOURCE for the mechanical defects
     the review gate cares about (third-person refs, placeholders, em/en dashes).
  2. Cover letter (if --cover): compile ONCE with xelatex, one-page gate.
  3. Print ONE consolidated PASS/FAIL report and exit 0 (all gates pass) or 1.

Design rules this enforces so the agent can't relapse into the old expensive loop:
  - ONE compile per document. The agent must fit length FIRST with
    cv_line_budget.py (free, no compile); this script does not loop compiles.
  - The PDF is NEVER read as an image. cv_layout_check.py IS the page/fill gate;
    its exit code is authoritative. There is no reason to open the pixels.
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _rel(p):
    return p.replace("\\", "/")


def compile_once(texpath, engine):
    """Compile a .tex once. Return (ok, error_lines, pdf_relpath)."""
    texpath = _rel(texpath)
    d = os.path.dirname(texpath)
    base = os.path.basename(texpath)
    _run([engine, "-interaction=batchmode", base], cwd=os.path.join(ROOT, d))
    log = os.path.join(ROOT, texpath[:-4] + ".log")
    errs = []
    if os.path.isfile(log):
        with open(log, encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.startswith("!"):
                    errs.append(line.rstrip())
    pdf = texpath[:-4] + ".pdf"
    ok = os.path.isfile(os.path.join(ROOT, pdf)) and not errs
    return ok, errs, pdf


def grep_source(texpath):
    """Mechanical source defects. Return dict of {check: [hits]}."""
    with open(os.path.join(ROOT, texpath), encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    out = {"third_person": [], "placeholders": [], "dashes": []}
    # third-person references to the candidate (CV is implied first person)
    tp = re.compile(r"(?<![A-Za-z])(he|his|him|himself|the candidate)(?![A-Za-z])", re.I)
    # a real template placeholder is a mustache token wrapping an UPPERCASE name,
    # e.g. {{CV}} / {{SPEC}} - NOT LaTeX's nested grouping braces like {{\fontsize.
    ph = re.compile(r"\{\{\s*[A-Z][A-Z0-9_ -]{1,}\s*\}\}")
    for i, ln in enumerate(lines, 1):
        # skip the \name{} header line where the candidate's name legitimately appears
        low = ln.strip().lower()
        if tp.search(ln) and not low.startswith("\\name"):
            out["third_person"].append(f"L{i}: {ln.strip()[:90]}")
        if ph.search(ln) or ("PLACEHOLDER" in ln) or ("[YOUR" in ln) or ("FILL-IN" in ln):
            out["placeholders"].append(f"L{i}: {ln.strip()[:90]}")
        if ("—" in ln) or ("–" in ln) or (" -- " in ln):
            out["dashes"].append(f"L{i}: {ln.strip()[:90]}")
    return out


def layout_gate(pdf):
    r = _run([sys.executable, "tools/cv_layout_check.py", pdf])
    return r.returncode == 0, (r.stdout or r.stderr or "").strip()


def ats_check(pdf):
    script = os.path.join(ROOT, "tools", "ats_check.py")
    if not os.path.isfile(script):
        return None, "ats_check.py not present - skipped"
    r = _run([sys.executable, "tools/ats_check.py", pdf])
    return r.returncode == 0, (r.stdout or r.stderr or "").strip()


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser()
    ap.add_argument("cv", help="path to the CV .tex, e.g. cv/main_slug.tex")
    ap.add_argument("--cover", help="path to the cover letter .tex (optional)")
    a = ap.parse_args()

    report = []
    ok_all = True

    # --- CV ---
    report.append("=== CV ===")
    cv_ok, cv_errs, cv_pdf = compile_once(a.cv, "lualatex")
    if not cv_ok:
        ok_all = False
        report.append("  COMPILE: FAIL")
        for e in cv_errs[:5]:
            report.append("    " + e)
    else:
        report.append("  COMPILE: ok (1 run)")
        page_ok, page_msg = layout_gate(cv_pdf)
        report.append(f"  ONE-PAGE GATE: {'PASS' if page_ok else 'FAIL'} - {page_msg}")
        ok_all = ok_all and page_ok
        ats_ok, ats_msg = ats_check(cv_pdf)
        if ats_ok is None:
            report.append(f"  ATS: {ats_msg}")
        else:
            report.append(f"  ATS: {'ok' if ats_ok else 'WARN'} - {ats_msg[:200]}")
    g = grep_source(a.cv)
    for key, label in (("third_person", "THIRD-PERSON refs (must be 0)"),
                       ("placeholders", "PLACEHOLDERS (must be 0)"),
                       ("dashes", "em/en DASHES (must be 0)")):
        hits = g[key]
        if hits:
            ok_all = False
            report.append(f"  {label}: {len(hits)} - FAIL")
            for h in hits[:4]:
                report.append("    " + h)
        else:
            report.append(f"  {label}: 0 ok")

    # --- cover letter (optional) ---
    if a.cover:
        report.append("=== COVER LETTER ===")
        cl_ok, cl_errs, cl_pdf = compile_once(a.cover, "xelatex")
        if not cl_ok:
            ok_all = False
            report.append("  COMPILE: FAIL")
            for e in cl_errs[:5]:
                report.append("    " + e)
        else:
            report.append("  COMPILE: ok (1 run)")
            page_ok, page_msg = layout_gate(cl_pdf)
            report.append(f"  ONE-PAGE GATE: {'PASS' if page_ok else 'FAIL'} - {page_msg}")
            ok_all = ok_all and page_ok
        gc = grep_source(a.cover)
        # cover letters use "I", so third-person is still a defect
        for key, label in (("third_person", "THIRD-PERSON refs (must be 0)"),
                           ("dashes", "em/en DASHES (must be 0)")):
            hits = gc[key]
            if hits:
                ok_all = False
                report.append(f"  {label}: {len(hits)} - FAIL")
                for h in hits[:4]:
                    report.append("    " + h)
            else:
                report.append(f"  {label}: 0 ok")

    report.append("")
    report.append(f"OVERALL: {'PASS - ready for dossier' if ok_all else 'FAIL - fix the items above, then re-run finalize ONCE'}")
    print("\n".join(report))
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
