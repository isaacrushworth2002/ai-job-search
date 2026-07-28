"""Liveness sweep for /rank Step 1.5.

Re-verifies stale `ranked` postings and expires the ones that are provably
dead. A page that still renders is NOT proof of life, and equally an
unreachable page is NOT proof of death -- so this only ever acts on a
POSITIVE dead signal and reports everything else as unknown.

LinkedIn deserves special care. Logged out we cannot see apply state, so the
ONLY signal trusted here is the 301 to `?trk=expired_jd_redirect` (or a hard
404). "Fetch found no open signal" is the login wall, not a closed posting,
and treating it as death would wrongly kill a large slice of the board.

Usage:
    python tools/liveness.py [--min-score 45] [--stale-days 3]
                             [--workers 10] [--limit N] [--apply]
"""
import argparse
import sqlite3
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import requests

DB = "job_scraper/jobs.db"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "en-GB,en;q=0.9"}
LI_EXPIRED = "trk=expired_jd_redirect"

_lock = threading.Lock()


def check(row):
    """Return (job_id, alive, reason). alive is True / False / None."""
    job_id, url, source = row
    if not url:
        return job_id, None, "no url on record"
    try:
        r = requests.get(url, headers=HEADERS, timeout=25, allow_redirects=True)
    except Exception as e:
        return job_id, None, f"unreachable: {type(e).__name__}"

    final = r.url or ""
    if "linkedin.com" in url:
        if LI_EXPIRED in final:
            return job_id, False, "linkedin expired_jd_redirect"
        if r.status_code == 404:
            return job_id, False, "404"
        if "/jobs/search" in final or "/jobs/collections" in final:
            return job_id, False, "redirected to jobs search listing"
        # Anything else logged-out is the login wall, NOT evidence of closure.
        return job_id, None, f"linkedin ambiguous (http {r.status_code})"

    if r.status_code in (404, 410):
        return job_id, False, f"http {r.status_code}"
    if r.status_code == 200:
        low = r.text[:200000].lower()
        for sig in ("no longer available", "no longer accepting",
                    "position has been filled", "this job is closed",
                    "job posting is not available", "vacancy has expired",
                    "this role has closed", "applications are closed"):
            if sig in low:
                return job_id, False, f"page states: {sig}"
        return job_id, True, "alive"
    return job_id, None, f"http {r.status_code}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-score", type=float, default=45)
    ap.add_argument("--stale-days", type=int, default=3)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    con = sqlite3.connect(DB)
    q = (
        "select job_id, url, source from jobs "
        "where status='ranked' and rank_score >= ? "
        "and coalesce(nullif(rank_date,''), first_seen) < date('now', ?) "
        "order by rank_score desc"
    )
    rows = con.execute(q, (args.min_score, f"-{args.stale_days} day")).fetchall()
    if args.limit:
        rows = rows[:args.limit]
    print(f"sweeping {len(rows)} stale ranked roles "
          f"(score >= {args.min_score}, older than {args.stale_days}d)")

    counts = Counter()
    dead, done = [], 0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for job_id, alive, reason in ex.map(check, rows):
            done += 1
            counts[{True: "alive", False: "DEAD", None: "unknown"}[alive]] += 1
            if alive is False:
                dead.append((job_id, reason))
                if args.apply:
                    con.execute(
                        "update jobs set status='expired', rank_verdict="
                        "coalesce(nullif(rank_verdict,''),'') || ' | Expired on liveness sweep: ' || ?, "
                        "rank_date=date('now') where job_id=? and status='ranked'",
                        (reason, job_id))
            elif alive is True and args.apply:
                # Re-verified today, so it is not re-swept tomorrow.
                con.execute("update jobs set rank_date=date('now') where job_id=?",
                            (job_id,))
            if args.apply and done % 25 == 0:
                con.commit()
            if done % 50 == 0 or done == len(rows):
                print(f"  {done}/{len(rows)}  {dict(counts)}", flush=True)
    if args.apply:
        con.commit()

    print(f"\nRESULT {dict(counts)}")
    print(f"dead ({len(dead)}):")
    for j, why in dead[:60]:
        print("  ", j, why)
    if not args.apply:
        print("\n(dry run - pass --apply to write)")


if __name__ == "__main__":
    main()
