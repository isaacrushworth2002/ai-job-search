#!/usr/bin/env python3
"""build_dossier.py - assemble the per-role application dossier from existing artifacts.

Replaces hand-writing a bespoke script + re-typing the whole CV as HTML every run (slow,
and it broke once on bash-heredoc quoting). This reads the pieces that already exist:
  - the verbatim posting (job_posting.md)         -> Job spec (escaped, unchanged)
  - the COMPILED CV PDF (pdftotext -layout)        -> CV text (extracted, not re-typed)
  - a small form-fields JSON you write (~10 lines) -> Form fields
  - an optional questions JSON                      -> Application questions + answers
and fills the shared dossier template. You provide only the values that need judgement
(salary figure, flags); the tool does the templating and the CV extraction.

Usage:
  python tools/build_dossier.py \
    --out documents/applications/<c>_<r>/dossier.html \
    --company "Faculty" --role "Senior Full Stack Software Engineer" \
    --location "London (Hybrid)" --url "https://jobs.ashbyhq.com/faculty/<id>/application" \
    --posting documents/applications/<c>_<r>/job_posting.md \
    --cv-pdf cv/main_<c>.pdf \
    --fields documents/applications/<c>_<r>/form_fields.json \
    [--questions documents/applications/<c>_<r>/form_answers.json]

form_fields.json:  {"fields":[{"label":"Name","value":"Your Name"},
                              {"label":"Salary expectations","value":"NEEDS INPUT",
                               "flag":true,"note":"no range published; ~£95-100k"}],
                    "notes":"<optional trailing HTML paragraph, e.g. honest gaps>"}
form_answers.json: [{"q":"Why us?","a":"..."}]  (omit --questions for a CV-only form)
"""
import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path

TEMPLATE = Path(".claude/skills/job-application-assistant/dossier-template.html")


def cv_text_html(pdf: Path) -> str:
    """Extract the compiled CV's text layer and wrap it as readable, escaped HTML."""
    try:
        # -enc UTF-8 makes pdftotext EMIT utf-8; encoding="utf-8" makes Python DECODE it as
        # utf-8 (not the Windows cp1252 locale default, which mojibakes bullets/en-dashes).
        txt = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"],
                             check=True, capture_output=True, text=True,
                             encoding="utf-8", errors="replace").stdout
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        return f'<p class="muted">Could not extract CV text ({e}). Open {html.escape(pdf.name)} directly.</p>'
    import re
    # moderncv's bullet-marker glyph has no Unicode mapping and extracts as a run of U+FFFD
    # replacement chars (the "icon noise" ats_check counts). They look bad AND the artifact
    # host rejects U+FFFD, so fold each run into a real bullet.
    txt = re.sub(r"�+\s*", "• ", txt)
    txt = txt.replace("�", "")  # any stray singletons
    # drop the moderncv "N/M" page-number footer lines
    lines = [ln.rstrip() for ln in txt.splitlines()
             if ln.strip() and not re.fullmatch(r"\s*\d+\s*/\s*\d+\s*", ln)]
    body = html.escape("\n".join(lines))
    return (f'<pre style="white-space:pre-wrap;overflow-x:auto;margin:0;'
            f'font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:var(--soft)">'
            f'{body}</pre>')


def fields_html(fields_path: Path):
    data = json.loads(fields_path.read_text(encoding="utf-8"))
    fields = data.get("fields", data if isinstance(data, list) else [])
    out = ["<ul>"]
    for f in fields:
        label = html.escape(str(f.get("label", "")))
        value = html.escape(str(f.get("value", "")))
        if f.get("flag"):
            value = f'<b style="color:#c0392b">{value}</b>'
        note = f' &mdash; {html.escape(str(f["note"]))}' if f.get("note") else ""
        out.append(f"<li><b>{label}:</b> {value}{note}</li>")
    out.append("</ul>")
    if data.get("notes"):
        out.append(f'<p class="muted">{data["notes"]}</p>')  # notes is trusted HTML you wrote
    return "\n".join(out)


def questions_html(q_path):
    if not q_path:
        return ('<p class="muted">CV only &mdash; this form has no written questions or '
                'cover-letter field. (Confirmed from the ATS application schema.)</p>')
    qs = json.loads(Path(q_path).read_text(encoding="utf-8"))
    blocks = []
    for item in qs:
        q = html.escape(str(item.get("q", "")))
        a = html.escape(str(item.get("a", "")))
        blocks.append(f'<div class="qa"><p class="q">{q}</p><p class="a">{a}</p></div>')
    return "\n".join(blocks)


def main() -> int:
    ap = argparse.ArgumentParser(description="Assemble the per-role application dossier")
    ap.add_argument("--out", required=True)
    ap.add_argument("--company", required=True)
    ap.add_argument("--role", required=True)
    ap.add_argument("--location", default="")
    ap.add_argument("--url", default="")
    ap.add_argument("--posting", required=True, help="job_posting.md (verbatim spec)")
    ap.add_argument("--cv-pdf", required=True, help="compiled CV PDF")
    ap.add_argument("--fields", required=True, help="form_fields.json")
    ap.add_argument("--questions", default=None, help="form_answers.json (omit for CV-only)")
    args = ap.parse_args()

    tmpl = TEMPLATE.read_text(encoding="utf-8")
    # The template ends with a <!-- FILL-IN NOTES --> block that DOCUMENTS the placeholders
    # by name, so a blind str.replace() substitutes the real CV/spec/answers into the comment
    # too: every dossier carried a hidden duplicate of its own content, and any injected text
    # containing "-->" would break out of the comment and corrupt the page. Strip the notes
    # before substituting; they are guidance for whoever edits the template, not output.
    tmpl = re.sub(r"\n?<!--\s*\nFILL-IN NOTES for the skill:.*?-->\s*", "\n", tmpl, flags=re.S)
    spec = html.escape(Path(args.posting).read_text(encoding="utf-8"))
    cv_pdf = Path(args.cv_pdf)

    out = (tmpl
           .replace("{{COMPANY}}", html.escape(args.company))
           .replace("{{ROLE}}", html.escape(args.role))
           .replace("{{LOCATION}}", html.escape(args.location))
           .replace("{{APPLY_URL}}", html.escape(args.url))
           .replace("{{JOB_SPEC}}", spec)
           .replace("{{CV_FILENAME}}", cv_pdf.name)
           .replace("{{CV_PATH}}", "already in your Downloads folder")
           .replace("{{CV_TEXT}}", cv_text_html(cv_pdf))
           .replace("{{QUESTIONS_AND_ANSWERS}}", questions_html(args.questions))
           .replace("{{FORM_FIELDS}}", fields_html(Path(args.fields))))

    leftover = [t for t in ("{{COMPANY}}", "{{ROLE}}", "{{JOB_SPEC}}", "{{CV_TEXT}}",
                            "{{FORM_FIELDS}}", "{{QUESTIONS_AND_ANSWERS}}", "{{APPLY_URL}}",
                            "{{LOCATION}}", "{{CV_PATH}}", "{{CV_FILENAME}}") if t in out]
    Path(args.out).write_text(out, encoding="utf-8")
    print(f"dossier written to {args.out}")
    if leftover:
        print(f"WARNING leftover placeholders: {leftover}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
