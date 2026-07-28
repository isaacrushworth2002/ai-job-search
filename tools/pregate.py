"""Deterministic title-level pre-gate for /rank Step 2a.

Kills roles a cheap script can reject with certainty, from the title alone.
No LLM, no network. Everything it cannot decide passes through to the fetch.

Usage:
    python tools/pregate.py            # dry run, prints the breakdown
    python tools/pregate.py --apply    # writes status=expired on the drops
"""
import argparse
import re
import sqlite3
import sys
import io

DB = "job_scraper/jobs.db"

# Each rule: (reason, compiled regex). First match wins, so order matters.
RULES = [
    # --- employment type -------------------------------------------------
    ("contract employment type", re.compile(
        r"\b(contract|contractor|freelance|freelancer|ir35|umbrella|fixed[- ]term"
        r"|\bftc\b|interim|temp(orary)?|maternity|paternity|day[- ]rate|per day"
        r"|part[- ]time|internship|intern|placement year|工作)\b", re.I)),

    # --- wrong level -----------------------------------------------------
    ("graduate/junior level", re.compile(
        r"\b(graduate|new grad|trainee|apprentice(ship)?|entry[- ]level)\b", re.I)),

    # --- seniority above the bar -----------------------------------------
    ("seniority above bar", re.compile(
        r"\b(staff|principal|distinguished|director|\bvp\b|vice president"
        r"|head of|chief|\bcto\b|\bcio\b|\bceo\b|engineering manager"
        r"|\bem\b|architect)\b", re.I)),

    # --- not a software discipline ---------------------------------------
    ("not a software role", re.compile(
        r"\b(air conditioning|refrigeration|hvac|gas engineer|commercial gas"
        r"|catering|escalator|lift engineer|gate engineer|multi[- ]skilled"
        r"|shift engineer|field service|service engineer|maintenance engineer"
        r"|pump engineer|gas safe|plumb|gritting|gardener|gardening"
        r"|mechanical|electrical engineer|\bec&i\b|avionics|aerospace"
        r"|powerplant|section engineer|site engineer|cost engineer"
        r"|quantity survey|architectural technologist|structural"
        r"|civil engineer|building services|\bpv engineer\b|solar pv"
        r"|installer|datacentre engineer|data cent(re|er) (deployment )?engineer"
        r"|fluidics|supplier quality|apparel|underwriter|counsel|accountant"
        r"|technologist|drainage|welding|fabrication)\b", re.I)),

    # --- non-engineering functions ---------------------------------------
    ("non-engineering function", re.compile(
        r"\b(recruit(er|ment)|talent|sales|account (executive|manager|director)"
        r"|business development|\bbdr\b|\bsdr\b|marketing|growth lead"
        r"|\bgtm\b|go[- ]to[- ]market|partnerships?|customer success"
        r"|business operations|founders? associate|entrepreneur in residence"
        r"|co[- ]?founder|operations lead|people |\bhr\b|legal|paralegal"
        r"|designer|\bui/ux\b|copywriter|content|community)\b", re.I)),

    # --- stack Isaac provably lacks, at title level -----------------------
    ("hard stack mismatch", re.compile(
        r"\b(c\+\+|golang|\bgo developer\b|\brust\b|embedded|firmware"
        r"|\bios\b|android|swift|kotlin|\bjava\b(?!script)|\bscala\b|\b\.net\b"
        r"|\bc#\b|salesforce|sap\b|servicenow|sharepoint|power ?platform"
        r"|powerbi|power bi|sccm|\bvmware\b|network engineer|robotics"
        r"|hardware|\bfpga\b|\basic\b|quant(itative)? (developer|researcher|analyst)"
        r"|\bwix\b|wordpress|drupal)\b", re.I)),

    # --- adjacent-but-not-Isaac software disciplines ----------------------
    ("adjacent discipline (QA/SRE/DevOps/data/ML-research)", re.compile(
        r"\b(\bqa\b|quality assurance|test(er|ing)? (engineer|analyst)"
        r"|automation qa|software tester|\bsre\b|site reliability"
        r"|devops|dev[- ]?sec[- ]?ops|platform engineer|infrastructure engineer"
        r"|cloud engineer|network|security (architect|engineer|analyst)"
        r"|penetration|data (architect|engineer|scientist|analyst)"
        r"|\bbi\b|analytics engineer|database administrator|\bdba\b"
        r"|research scientist|applied scientist|research engineer"
        r"|\bml\b ?(ops|engineer)|machine learning (engineer|scientist)"
        r"|\bmlops\b|deep learning|computer vision|\bnlp\b)\b", re.I)),

    # --- clearly onsite outside London/Leeds ------------------------------
    ("office outside London/Leeds", re.compile(
        r"\b(manchester|birmingham|bristol|edinburgh|glasgow|cardiff|belfast"
        r"|cambridge|oxford|reading|bath|brighton|newcastle|sheffield|liverpool"
        r"|nottingham|coventry|southampton|portsmouth|swindon|milton keynes"
        r"|basingstoke|guildford|woking|slough|watford|stevenage|royston"
        r"|st albans|crawley|gatwick|luton|ipswich|norwich|derby|leicester"
        r"|york|hull|preston|bolton|wigan|warrington|chester|exeter|plymouth"
        r"|new york|san francisco|\bsf\b|boston|austin|seattle|chicago"
        r"|paris|berlin|munich|amsterdam|madrid|barcelona|dublin|zurich"
        r"|warsaw|lisbon|stockholm|copenhagen|bengaluru|bangalore|mumbai"
        r"|pune|delhi|gurgaon|singapore|sydney|toronto|tokyo)\b", re.I)),
]

# Titles that look like a drop but are genuinely Isaac's target. Checked FIRST.
# The engineering noun is required: "Founding Engineer" is a rescue,
# "Founding GTM Lead" and "Founding Talent" are not - which is why bare
# "founding" is deliberately not enough on its own.
RESCUE = re.compile(
    r"\b(founding[\w /&-]*?(engineer|developer)"
    r"|forward[- ]?deploy\w*|deployment strateg\w+|deployment engineer"
    r"|solutions? engineer|solutions? architect|sales engineer|applied engineer"
    r"|product engineer|full[- ]?stack|back[- ]?end"
    r"|software engineer|technical lead|member of technical staff)\b", re.I)

# ...but a rescue never overrides these: they are disqualifying regardless
# of how well the title matches, because they are facts about the contract
# or the level rather than about the discipline.
# "not a software role" is here because a trades/hardware title is never
# rescued by a keyword match - "Data Center Deployment Engineer" must not
# survive on the strength of the words "deployment engineer".
NEVER_RESCUE = {"contract employment type", "graduate/junior level",
                "not a software role"}

# A location naming somewhere Isaac can actually be. Multi-city postings
# ("Paris; Amsterdam; Munich; London") are London roles and must NOT be
# dropped just because another city appears in the same string.
REACHABLE = re.compile(
    r"\b(london|leeds|united kingdom|\buk\b|\bgb\b|england|remote)\b", re.I)


def classify(title, company, location):
    """Return a drop reason, or None to pass the role through to the fetch.

    Matching is scoped deliberately: seniority, stack and discipline are
    judged from the TITLE only, because a company name ("Get Staff") or a
    location string will otherwise trigger them spuriously.
    """
    title = title or ""
    location = location or ""
    rescued = bool(RESCUE.search(title))

    for reason, rx in RULES:
        if reason == "office outside London/Leeds":
            # Only a location that names nowhere reachable is a drop.
            if REACHABLE.search(location) or REACHABLE.search(title):
                continue
            target = f"{title} {location}"
        elif reason == "contract employment type":
            target = f"{title} {location}"
        else:
            target = title

        if rx.search(target):
            if rescued and reason not in NEVER_RESCUE:
                continue
            return reason
    return None


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    rows = con.execute(
        "select job_id, title, company, location from jobs where status='new'"
    ).fetchall()

    drops, keeps = [], []
    for job_id, title, company, location in rows:
        reason = classify(title or "", company or "", location or "")
        (drops if reason else keeps).append((job_id, title, company, reason))

    counts = {}
    for _, _, _, r in drops:
        counts[r] = counts.get(r, 0) + 1

    print(f"candidates : {len(rows)}")
    print(f"pre-gated  : {len(drops)}  ({100*len(drops)//max(len(rows),1)}%)")
    print(f"survivors  : {len(keeps)}")
    print()
    for r, n in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {n:4d}  {r}")

    if args.apply:
        for job_id, _, _, reason in drops:
            con.execute(
                "update jobs set status='expired', "
                "rank_verdict=?, rank_date=date('now') "
                "where job_id=? and status='new'",
                (f"Excluded: {reason} [pre-gate]", job_id),
            )
        con.commit()
        print(f"\nAPPLIED: {len(drops)} rows -> expired")
    else:
        print("\n(dry run - pass --apply to write)")
        print("\nSample survivors:")
        for job_id, title, company, _ in keeps[:40]:
            print(f"  {job_id}  {company[:28]:30s} {title[:60]}")


if __name__ == "__main__":
    main()
