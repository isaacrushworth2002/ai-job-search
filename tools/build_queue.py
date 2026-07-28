#!/usr/bin/env python3
"""Build the drafting queue for the `draft-backlog` workflow.

Emits (to STDOUT) a JSON array of up to N role objects that are ready to draft:
gate-PASS/STRETCH, hydrated on disk, not already drafted, and NOT below the comp
floor. A human-readable summary goes to STDERR so stdout stays parseable.

The heavy selection rules already live in `tools/jobs.py select --gated`, which
this script shells out to, so they are enforced in ONE place, not duplicated:
  - status == 'ranked' only (drafting/drafted/applied/... all excluded)
  - gate FAIL / loc FAIL excluded
  - `--gated` requires POSITIVE evidence of gating (an explicit `gate ` tag or a
    rerank_meta gate field), so an untagged/ungated role never leaks in as a
    pass (apply-batch.md Step 2a)
  - one-live-application-per-company on the EFFECTIVE EMPLOYER, agency-aware
    (apply-batch.md Step 1 rule 5)
  - company dedupe

This script adds the three things `select` does not know about:
  1. HYDRATION on disk (job_posting.md present) and NOT-yet-drafted (no dossier.html)
  2. The COMP FLOOR (apply-batch.md Step 2b): resolve each role's published salary
     and drop anything that is knowably below £70k. Unknown comp is KEPT and
     flagged (comp_status='unknown') - unknown pay is not below-floor pay, it has
     simply never been measured, and 72% of hydrated roles publish no figure.
  3. STANDOUT-COMP PROMOTION (apply-batch.md Step 2b): a gate-passing role whose
     published GBP top clears STANDOUT_GBP is floated to the FRONT of the queue, so
     an exceptional package is not sorted off the bottom by a middling fit score.
     Reorders only; never rescues a gate FAIL (those are not in the pool).
"""
import collections
import json
import os
import re
import subprocess
import sys

# Repo root = parent of this file's directory (tools/). No hard-coded absolute paths.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --- comp floor -------------------------------------------------------------
FLOOR_GBP = 70_000  # apply-batch.md Step 2b hard floor

# --- standout-comp promotion ------------------------------------------------
# A gate-passing role with an exceptional PUBLISHED figure should not wait behind
# dozens of higher-scored-but-lower-paid roles just because its fit score is
# middling: comp is Isaac's #1 tiebreaker among roles he could actually land
# (CLAUDE.md, "How to Weight a Role"). So a role whose published GBP top is at or
# above this bar is floated to the FRONT of the draft queue. This never rescues a
# gate FAIL - failed roles never enter this pool - it only reorders among roles
# that already passed the gate. Tune the bar here.
STANDOUT_GBP = 130_000

# job-board estimates are banned as comp evidence, and hydration has captured
# degenerate values; both are treated as "no figure", never as a number, because
# a wrong number is worse than no number (it passes the gate quietly).
_ESTIMATE_MARKERS = ("estimat", "est.")


def parse_salary(raw):
    """Return (status, top_gbp_or_None).

    status is one of:
      'ok'          - a GBP figure at/above the floor
      'below-floor' - a GBP figure knowably below the floor  -> caller drops it
      'unknown'     - no usable figure (null, estimate, degenerate 0-0)
      'review-fx'   - a real NON-GBP figure; kept, but flag for a human FX check
                      rather than risk a bad conversion dropping a good role
    """
    if not raw or not str(raw).strip():
        return ("unknown", None)
    s = str(raw).lower()
    if any(m in s for m in _ESTIMATE_MARKERS):
        return ("unknown", None)  # estimates are banned as evidence

    nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", s)]
    nums = [n for n in nums if n >= 1000]  # drop stray '2' from "£140k" style / years
    if not nums:
        # catch "£140k" shorthand: numbers under 1000 followed by k
        kmatch = re.findall(r"(\d[\d,.]*)\s*k", s)
        nums = [int(float(k.replace(",", "")) * 1000) for k in kmatch] if kmatch else []
    if not nums or max(nums) == 0:
        return ("unknown", None)  # degenerate 0-0 etc.

    top = max(nums)
    is_gbp = ("£" in s) or ("gbp" in s) or not any(c in s for c in ("$", "usd", "€", "eur"))
    if not is_gbp:
        return ("review-fx", top)  # real figure, foreign currency - keep + flag
    return (("ok" if top >= FLOOR_GBP else "below-floor"), top)


def norm_dir(dd):
    if not dd:
        return None
    dd = dd.replace("\\", "/")
    root_fwd = ROOT.replace("\\", "/")
    if dd.startswith(root_fwd + "/"):
        dd = dd[len(root_fwd) + 1:]
    return dd


def load_salary(detail_dir):
    if not detail_dir:
        return None
    hp = os.path.join(ROOT, detail_dir, "hydration.json")
    if not os.path.isfile(hp):
        return None
    try:
        with open(hp, encoding="utf-8") as f:
            return (json.load(f) or {}).get("salary")
    except (json.JSONDecodeError, OSError):
        return None


def main():
    # Windows consoles default to cp1252, which mangles the £ in salary strings
    # and produces non-UTF-8 stdout the workflow then fails to parse.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    n = 100
    if len(sys.argv) > 1:
        try:
            n = int(sys.argv[1])
        except ValueError:
            pass

    # Pull a generous candidate pool so the on-disk + comp filters below still
    # leave at least N. `select` is already sorted by rank_score desc. The pool is
    # widened (was 300 / n*3) so a standout-comp role with a mid-range score is
    # still inside the window to be promoted, not sorted off the bottom first.
    cap = max(600, n * 4)
    proc = subprocess.run(
        [sys.executable, "tools/jobs.py", "select", "--top", str(cap), "--gated"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
    )
    if proc.returncode != 0:
        sys.stderr.write("build_queue: `jobs.py select` failed:\n" + (proc.stderr or "") + "\n")
        sys.exit(1)
    rows = json.loads(proc.stdout)["roles"]

    # Same-employer comp cross-check, scoped to this candidate pool (cheap, no
    # extra DB hits). Map a genuine (non-agency) employer to a published GBP top,
    # so a null-salary sibling of a role that DID publish can inherit it. Never
    # propagate comp from an agency listing - a second agency listing is a
    # different end client and its pay is unrelated (apply-batch.md Step 2b).
    sibling_gbp = {}
    for r in rows:
        if r.get("agency_listing"):
            continue
        status, top = parse_salary(load_salary(norm_dir(r.get("detail_dir"))))
        if status in ("ok", "below-floor") and top:
            emp = (r.get("employer") or r.get("company") or "").strip().lower()
            if emp:
                sibling_gbp[emp] = max(sibling_gbp.get(emp, 0), top)

    # Resolve each row's effective comp ONCE (with sibling inheritance), before the
    # pick loop, so the standout-comp reorder below has the figures to sort on and
    # the loop never recomputes them.
    for r in rows:
        raw_salary = load_salary(norm_dir(r.get("detail_dir")))
        comp_status, top = parse_salary(raw_salary)
        if comp_status == "unknown" and not r.get("agency_listing"):
            emp = (r.get("employer") or r.get("company") or "").strip().lower()
            if emp in sibling_gbp:
                top = sibling_gbp[emp]
                comp_status = "ok-sibling" if top >= FLOOR_GBP else "below-floor-sibling"
        r["_raw_salary"] = raw_salary
        r["_comp_status"] = comp_status
        r["_top_gbp"] = top

    # Standout-comp promotion: float roles whose published GBP top clears
    # STANDOUT_GBP to the FRONT, keeping rank_score order within each tier (sort is
    # stable and `rows` arrives score-sorted). Foreign-currency ('review-fx') comp
    # is NOT promoted - the figure isn't in GBP and such a role often carries a
    # location question too, so it stays in normal score order and keeps its flag.
    def _is_standout(r):
        return r["_comp_status"] in ("ok", "ok-sibling") and (r["_top_gbp"] or 0) >= STANDOUT_GBP
    rows.sort(key=lambda r: 0 if _is_standout(r) else 1)

    picked = []
    dropped_no_hydration = 0
    dropped_below_floor = []
    comp_counts = collections.Counter()
    n_standout = 0

    for r in rows:
        dd = norm_dir(r.get("detail_dir"))
        if not dd or not os.path.isfile(os.path.join(ROOT, dd, "job_posting.md")):
            dropped_no_hydration += 1
            continue
        if os.path.isfile(os.path.join(ROOT, dd, "dossier.html")):
            continue  # already drafted

        raw_salary = r["_raw_salary"]
        comp_status = r["_comp_status"]
        top = r["_top_gbp"]

        if comp_status in ("below-floor", "below-floor-sibling"):
            dropped_below_floor.append({"job_id": r.get("job_id"), "company": r["company"],
                                        "salary": raw_salary, "top_gbp": top})
            continue

        standout = _is_standout(r)
        n_standout += standout
        comp_counts[comp_status] += 1
        picked.append({
            "job_id": r["job_id"], "company": r["company"], "title": r["title"],
            "detail_dir": dd, "rank_score": r["rank_score"], "rank_verdict": r["rank_verdict"],
            "salary": raw_salary, "comp_status": comp_status,
            "standout_comp": standout,
            "agency_listing": bool(r.get("agency_listing")),
        })
        if len(picked) >= n:
            break

    json.dump(picked, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")

    if picked:
        span = f"{picked[0]['rank_score']}->{picked[-1]['rank_score']}"
    else:
        span = "n/a"
    sys.stderr.write(
        f"build_queue: picked {len(picked)} (score {span}) | "
        f"standout-comp (>=£{STANDOUT_GBP:,}) floated to front: {n_standout} | "
        f"excluded no-hydration: {dropped_no_hydration} | "
        f"dropped below £{FLOOR_GBP:,}: {len(dropped_below_floor)}\n"
        f"  comp: {dict(comp_counts)}\n"
    )
    if dropped_below_floor:
        sys.stderr.write("  below-floor drops: "
                         + ", ".join(f"{d['company']}({d['salary']})" for d in dropped_below_floor)
                         + "\n")


if __name__ == "__main__":
    main()
