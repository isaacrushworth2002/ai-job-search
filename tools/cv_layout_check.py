#!/usr/bin/env python3
"""cv_layout_check.py - deterministic layout gate for a compiled CV PDF.

"Is the page full?" is a continuous quantity. Humans and LLM review agents
both ESTIMATE it from an image and both get it wrong (a 35%-blank page got
waved through as "82%, fine"). This script MEASURES it: it renders the page,
finds the bounding box of the actual content in pixels, and reports how far the
content reaches toward the bottom margin. Exact, instant, not a judgment call.

Checks:
  1. Page count == 1 (a tailored CV is one page).
  2. Fill: the content must reach down to the bottom margin. The template's
     geometry is vertically symmetric, so the content should end about as far
     from the bottom edge as it starts from the top edge. If the bottom gap is
     materially larger than the top margin, the page is under-filled.
  3. No stale page-total footer (a "1/N" with N>1 on a 1-page PDF).

A CV is "full" when it is ONE LINE from overflowing: content reaches within a
single body line of the symmetric bottom margin. That is the honest definition,
and it matches the skill's overshoot-then-trim rule. Do NOT gate on a raw fill
percentage: a body line is ~2.3% of the page, so a "content must reach >=98%"
rule leaves an acceptance band narrower than one line — an unsatisfiable
dead-zone where the page is either one line short (fails) or one line over
(2 pages). The gap tolerance below is expressed in LINES for exactly this reason.

Usage:
  python tools/cv_layout_check.py cv/main_incident.pdf
  python tools/cv_layout_check.py cv/main_incident.pdf --max-gap-lines 1.5 --json

Exit 0 = 1 page and full; 1 = under-filled / over a page / stale footer; 3 =
pdftoppm or Pillow unavailable (skip with a warning, fall back to a visual read).
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def page_count(pdf: Path) -> int:
    out = subprocess.run(["pdfinfo", str(pdf)], check=True, capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.lower().startswith("pages"):
            return int(line.split(":")[1].strip())
    return -1


def stale_footer(pdf: Path, pages: int) -> str | None:
    """Return the offending token if the text layer shows a '1/N' page total with N != pages."""
    txt = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"],
                         check=True, capture_output=True, text=True, errors="replace").stdout
    import re
    for m in re.finditer(r"\b1\s*/\s*(\d+)\b", txt):
        if int(m.group(1)) != pages:
            return m.group(0)
    return None


def measure_fill(pdf: Path):
    """Render page 1 and return (top_margin_frac, bottom_content_frac, shortfall_frac).

    shortfall = how far short of the symmetric bottom margin the content stops,
    as a fraction of page height. 0 = content reaches the bottom margin (full);
    positive = under-filled by that fraction of the page.
    """
    from PIL import Image, ImageOps
    with tempfile.TemporaryDirectory() as td:
        stem = Path(td) / "pg"
        subprocess.run(["pdftoppm", "-r", "150", "-png", "-f", "1", "-l", "1", str(pdf), str(stem)],
                       check=True, capture_output=True)
        png = next(Path(td).glob("pg*.png"))
        img = ImageOps.grayscale(Image.open(png))
        h = img.height
        # Non-white bounding box. Invert so content is bright, then getbbox.
        bbox = ImageOps.invert(img).getbbox()  # (left, top, right, bottom) or None
        if bbox is None:
            return 0.0, 0.0, 1.0  # blank page
        top_frac = bbox[1] / h
        bottom_frac = bbox[3] / h
        expected_bottom = 1.0 - top_frac        # symmetric margin
        shortfall = max(0.0, expected_bottom - bottom_frac)
        return top_frac, bottom_frac, shortfall


# One body line as a fraction of A4 page height, for this template (11pt Times,
# moderncv banking, geometry scale 0.87). Measured empirically: adding/removing a
# single bullet line moves the content bottom by ~2.3% of page height. This is the
# unit the gap tolerance is counted in; it does NOT change with the margins (font
# and page size fixed), so it is stable across geometry tweaks.
LINE_FRAC = 0.023


def main() -> int:
    ap = argparse.ArgumentParser(description="Deterministic CV layout/fill gate")
    ap.add_argument("pdf")
    ap.add_argument("--max-gap-lines", type=float, default=3.0,
                    help="pass if content ends within this many body lines of the symmetric "
                         "bottom margin (default 3.0). A percentage gate narrower than one line "
                         "is an unsatisfiable dead-zone, so the tolerance is counted in LINES. "
                         "RAISED from 1.25 to 3.0 on 2026-07-23, deliberately: a body line is "
                         "~2.3% of the page, so 1.25 lines demanded a near-perfect fill that the "
                         "source-side estimator (accurate only to +/-2-3 rows) cannot hit blind. "
                         "The result was an adjust-and-recompile cycle on almost every CV - 12 of "
                         "14 in one batch failed this gate by 1-2 lines - which bought a few "
                         "millimetres of whitespace for ~438k cache-read tokens per extra compile. "
                         "Isaac's call (2026-07-23): a 2-line bottom gap does not cost an "
                         "interview. Page COUNT is still strict (must be exactly 1); only the "
                         "under-fill tolerance is lenient.")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    pdf = Path(args.pdf)
    if not pdf.exists():
        print(f"ERROR: {pdf} not found", file=sys.stderr)
        return 1
    if shutil.which("pdftoppm") is None or shutil.which("pdfinfo") is None:
        print("WARN: pdftoppm/pdfinfo (poppler) missing - skipping mechanical layout check; do a visual read.")
        return 3
    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        print("WARN: Pillow missing - skipping mechanical fill check; do a visual read.")
        return 3

    pages = page_count(pdf)
    top_frac, bottom_frac, shortfall = measure_fill(pdf)
    # "fill" = how far content reaches toward the symmetric bottom margin (1.0 = reaches it).
    expected_bottom = 1.0 - top_frac
    fill = bottom_frac / expected_bottom if expected_bottom > 0 else 0.0
    footer = stale_footer(pdf, pages) if pages >= 1 else None

    gap_lines = shortfall / LINE_FRAC  # how many body lines short of the symmetric bottom margin
    ok_pages = pages == 1
    ok_fill = gap_lines <= args.max_gap_lines
    ok_footer = footer is None
    ok = ok_pages and ok_fill and ok_footer

    if args.json:
        print(json.dumps({
            "pages": pages, "top_margin_frac": round(top_frac, 4),
            "content_bottom_frac": round(bottom_frac, 4),
            "shortfall_frac": round(shortfall, 4), "fill_ratio": round(fill, 4),
            "gap_lines": round(gap_lines, 2), "max_gap_lines": args.max_gap_lines,
            "stale_footer": footer, "pass": ok,
        }, indent=2))
    else:
        print(f"pages:            {pages}  [{'OK' if ok_pages else 'FAIL - must be 1'}]")
        print(f"top margin:       {top_frac*100:.1f}% of page height")
        print(f"content ends at:  {bottom_frac*100:.1f}% down (symmetric bottom margin is at {expected_bottom*100:.1f}%)")
        print(f"fill:             {fill*100:.1f}% of usable height  (gap to bottom margin: {gap_lines:.1f} lines)  "
              f"[{'OK' if ok_fill else f'FAIL - under-filled, add ~{gap_lines:.0f} more line(s) of content'}]")
        print(f"stale footer:     {footer or 'none'}  [{'OK' if ok_footer else 'FAIL - recompile twice'}]")
        print(f"\n{'PASS - one full page' if ok else 'FAIL - fix and re-check'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
