#!/usr/bin/env python3
"""ats_check.py - deterministic ATS text-layer check for a compiled CV PDF.

Extracts the PDF's embedded text layer (what an ATS parser actually reads, not
the rendered page) with pdftotext, then verifies:
  1. Text extracted at all, with no cid/garbage runs.
  2. Contact details survive as LITERAL text: phone, email, and every profile
     URL you pass. A LinkedIn/GitHub carried only by a hyperlink LABEL (e.g.
     \\href{url}{LinkedIn}) is invisible to an ATS - this catches that bug.
  3. Keyword coverage: each posting keyword you pass is present or absent.

This exists so the /apply and /cv workflows call ONE tested script instead of
re-improvising the extraction each run (which reintroduced encoding bugs and an
ATS-invisible LinkedIn URL). pdftotext (poppler) is an OPTIONAL dependency; if
it is missing this exits 3 so the caller can degrade gracefully to a visual read.

Usage:
  python tools/ats_check.py cv/main_incident.pdf \
      --contact "you@example.com" "PHONE" "linkedin.com/in/your-handle" \
      --keywords "TypeScript" "React" "Claude Code" "FastAPI" "PostgreSQL"

Exit codes: 0 = all contact checks passed; 1 = a contact detail is missing or
garbage was found (real ATS problem); 3 = pdftotext unavailable (skip, warn).
Keyword misses do NOT fail the run - they are reported for the caller to judge
(a genuine gap is left visible, never stuffed).
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description="ATS text-layer check for a CV PDF")
    ap.add_argument("pdf", help="path to the compiled CV PDF")
    ap.add_argument("--contact", nargs="*", default=[],
                    help="literal contact strings that MUST appear (phone, email, profile URLs)")
    ap.add_argument("--keywords", nargs="*", default=[],
                    help="posting keywords to report coverage for (misses are reported, not failed)")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = ap.parse_args()

    pdf = Path(args.pdf)
    if not pdf.exists():
        print(f"ERROR: {pdf} not found", file=sys.stderr)
        return 1

    if shutil.which("pdftotext") is None:
        print("WARN: pdftotext (poppler) not installed - skipping mechanical ATS check. "
              "Do the keyword-coverage check against a visual Read of the PDF instead.")
        return 3

    # Always extract as UTF-8: without it poppler emits Latin-1 and a GBP sign
    # becomes a lone 0xA3 byte that any UTF-8 reader renders as U+FFFD, a
    # false alarm that has repeatedly wasted time.
    with tempfile.TemporaryDirectory() as td:
        txt_path = Path(td) / "extract.txt"
        try:
            subprocess.run(
                ["pdftotext", "-enc", "UTF-8", "-layout", str(pdf), str(txt_path)],
                check=True, capture_output=True,
            )
        except subprocess.CalledProcessError as e:
            print(f"ERROR: pdftotext failed: {e.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
            return 1
        # Read tolerantly - the fontawesome bullet glyphs extract as private-use
        # codepoints that are harmless icon noise, not a real defect.
        text = txt_path.read_text(encoding="utf-8", errors="replace")

    # Icon-glyph noise (bullet markers) shows up as U+FFFD; that is expected and
    # harmless. Real garbage is cid markers, which mean a font has no unicode map.
    cid = "cid:" in text
    fffd = text.count("�")

    contact_results = [{"value": c, "found": c in text} for c in args.contact]
    contact_ok = all(r["found"] for r in contact_results)

    # Keyword coverage is case-insensitive: a real ATS matches keywords without
    # regard to case, so "full-stack" must match a CV that renders "Full-stack"
    # and "founding engineer" must match "Founding Engineer". A case-sensitive
    # check produced false MISSING reports that invited keyword-stuffing of terms
    # the CV already carried.
    text_lower = text.lower()
    keyword_results = [{"value": k, "found": k.lower() in text_lower} for k in args.keywords]

    if args.json:
        print(json.dumps({
            "cid_markers": cid,
            "replacement_char_count": fffd,
            "contact": contact_results,
            "contact_ok": contact_ok,
            "keywords": keyword_results,
        }, indent=2))
    else:
        print(f"cid markers (BAD if true): {cid}")
        print(f"replacement chars (icon noise, harmless): {fffd}")
        print("\nContact details (must be literal text):")
        for r in contact_results:
            print(f"  [{'OK ' if r['found'] else 'MISS'}] {r['value']}")
        if keyword_results:
            print("\nKeyword coverage (misses are reported, not failed - never stuff a gap):")
            for r in keyword_results:
                print(f"  [{'covered' if r['found'] else 'MISSING'}] {r['value']}")
        if not contact_ok:
            print("\nFAIL: a contact detail is missing from the text layer. If it is a "
                  "profile URL, the CV is showing it as a hyperlink LABEL - print the "
                  "visible URL text instead, recompile, and re-run.")
        if cid:
            print("\nFAIL: cid markers present - a font is embedded without a unicode map.")

    return 0 if (contact_ok and not cid) else 1


if __name__ == "__main__":
    sys.exit(main())
