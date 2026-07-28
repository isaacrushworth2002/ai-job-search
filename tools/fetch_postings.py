"""Fetch-once stage for /rank Step 2b.

Fetches every pre-gate survivor exactly once, writes the posting verbatim to
documents/applications/<slug>/job_posting.md, and sets the row's detail_dir.
A role whose job_posting.md already exists is SKIPPED, never re-fetched --
that is the whole point of the stage.

Per-source fetchers matter: WebFetch-style plain requests get a login wall or
a 403 on several major sources. LinkedIn needs a browser User-Agent, Ashby /
Greenhouse / Lever have JSON APIs, and Adzuna's /land/ad/ path 403s where
/jobs/details/ works.

Usage:
    python tools/fetch_postings.py [--limit N] [--workers N]
"""
import argparse
import json
import re
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from bs4 import BeautifulSoup

DB = "job_scraper/jobs.db"
ROOT = Path("documents/applications")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "en-GB,en;q=0.9"}

# LinkedIn's ONLY trustworthy logged-out dead signal.
LI_EXPIRED = "trk=expired_jd_redirect"

_print_lock = threading.Lock()


def log(msg):
    with _print_lock:
        print(msg, flush=True)


def slugify(s, maxlen=48):
    s = re.sub(r"[^\w\s-]", "", (s or "").lower())
    s = re.sub(r"[\s_]+", "-", s).strip("-")
    return s[:maxlen].rstrip("-") or "unknown"


def html_text(html, selector=None):
    soup = BeautifulSoup(html, "lxml")
    for bad in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        bad.decompose()
    node = soup.select_one(selector) if selector else None
    target = node or soup.body or soup
    text = target.get_text("\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def get(url, **kw):
    return requests.get(url, headers=HEADERS, timeout=30,
                        allow_redirects=True, **kw)


# --------------------------------------------------------------------------
# per-source fetchers: each returns (text, note) or raises
# --------------------------------------------------------------------------

def fetch_linkedin(url):
    """LinkedIn serves the full description to a browser UA when logged out.

    Transient empties are the norm (~20-30% of first passes) and every one
    recovers on retry -- so an empty body means retry, NEVER expired.
    """
    for attempt in range(3):
        r = get(url)
        if LI_EXPIRED in r.url:
            return None, "expired: linkedin expired_jd_redirect"
        if r.status_code == 404:
            return None, "expired: 404"
        if r.status_code == 200:
            body = html_text(r.text, "div.show-more-less-html__markup")
            if len(body) < 200:
                body = html_text(r.text, "section.description")
            if len(body) >= 200:
                return body, "ok"
        time.sleep(1.5 * (attempt + 1))
    return None, "failed: linkedin returned no description after 3 tries"


def fetch_ats(url):
    m = re.search(r"jobs\.ashbyhq\.com/([^/]+)/([0-9a-f-]{36})", url)
    if m:
        board, jid = m.groups()
        r = get(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
        if r.ok:
            for j in r.json().get("jobs", []):
                if j.get("id") == jid or jid in json.dumps(j):
                    return j.get("descriptionPlain") or j.get("descriptionHtml", ""), "ok"
    m = re.search(r"gh_jid=(\d+)", url) or re.search(r"greenhouse\.io/[^/]+/jobs/(\d+)", url)
    if m:
        jid = m.group(1)
        slug = re.search(r"boards?\.greenhouse\.io/([^/]+)", url)
        if slug:
            r = get(f"https://boards-api.greenhouse.io/v1/boards/{slug.group(1)}/jobs/{jid}")
            if r.ok:
                import html as _h
                # Greenhouse content is DOUBLE html-escaped.
                return html_text(_h.unescape(_h.unescape(r.json().get("content", "")))), "ok"
    m = re.search(r"lever\.co/([^/]+)/([0-9a-f-]{36})", url)
    if m:
        board, jid = m.groups()
        r = get(f"https://api.lever.co/v0/postings/{board}?mode=json")
        if r.ok:
            for j in r.json():
                if j.get("id") == jid:
                    return html_text(j.get("descriptionHtml", "")) + "\n" + \
                        html_text(json.dumps(j.get("lists", []))), "ok"
    return fetch_generic(url)


def fetch_adzuna(url):
    m = re.search(r"/ad/(\d+)", url)
    if m:
        alt = f"https://www.adzuna.co.uk/jobs/details/{m.group(1)}"
        r = get(alt)
        if r.ok:
            t = html_text(r.text, "section.adp-body") or html_text(r.text)
            if len(t) > 200:
                return t, "ok"
    return fetch_generic(url)


def fetch_reed(url):
    r = get(url)
    if not r.ok:
        return None, f"failed: http {r.status_code}"
    soup = BeautifulSoup(r.text, "lxml")
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            d = json.loads(tag.string or "{}")
        except Exception:
            continue
        if isinstance(d, dict) and d.get("description"):
            return html_text(d["description"]), "ok"
    return html_text(r.text, "div[itemprop=description]") or html_text(r.text), "ok"


def fetch_generic(url):
    r = get(url)
    if r.status_code == 404:
        return None, "expired: 404"
    if not r.ok:
        return None, f"failed: http {r.status_code}"
    t = html_text(r.text)
    if len(t) < 200:
        return None, "failed: page too short (likely bot-walled or JS-rendered)"
    return t, "ok"


def pick(source, url):
    s = (source or "").lower()
    if "linkedin" in s or "linkedin.com" in url:
        return fetch_linkedin
    if s == "ats" or any(k in url for k in ("ashbyhq", "greenhouse", "lever.co")):
        return fetch_ats
    if s == "adzuna" or "adzuna" in url:
        return fetch_adzuna
    if s == "reed" or "reed.co.uk" in url:
        return fetch_reed
    return fetch_generic


# --------------------------------------------------------------------------

def handle(row):
    job_id, company, title, url, location, salary, source = row
    slug = f"{slugify(company, 40)}_{slugify(title, 44)}"
    folder = ROOT / slug
    dest = folder / "job_posting.md"

    if dest.exists() and dest.stat().st_size > 300:
        return job_id, str(folder).replace("\\", "/"), "cached", None

    if not url:
        return job_id, None, "failed: no url on record", None

    try:
        text, note = pick(source, url)(url)
    except Exception as e:
        return job_id, None, f"failed: {type(e).__name__}: {e}"[:160], None

    if text is None:
        return job_id, None, note, None

    folder.mkdir(parents=True, exist_ok=True)
    header = (
        f"# {title}\n\n"
        f"**Company:** {company}\n"
        f"**Location:** {location or '(not stated)'}\n"
        f"**Salary (verbatim from source):** {salary or '(not stated)'}\n"
        f"**Source:** {source}\n"
        f"**URL:** {url}\n"
        f"**Fetched:** 2026-07-28\n\n---\n\n"
    )
    dest.write_text(header + text, encoding="utf-8")
    return job_id, str(folder).replace("\\", "/"), "ok", len(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    con = sqlite3.connect(DB)
    q = ("select job_id, company, title, url, location, salary, source "
         "from jobs where status='new' order by job_id")
    rows = con.execute(q).fetchall()
    if args.limit:
        rows = rows[:args.limit]
    log(f"fetching {len(rows)} postings with {args.workers} workers")

    stats = {}
    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for job_id, folder, note, n in ex.map(handle, rows):
            done += 1
            kind = note.split(":")[0]
            stats[kind] = stats.get(kind, 0) + 1
            # Persist incrementally: a crash costs one role, not the batch.
            if folder:
                con.execute("update jobs set detail_dir=? where job_id=?",
                            (folder, job_id))
            if note.startswith("expired"):
                con.execute(
                    "update jobs set status='expired', rank_verdict=?, "
                    "rank_date=date('now') where job_id=? and status='new'",
                    (f"Excluded: {note} [liveness]", job_id))
            con.commit()
            if done % 20 == 0 or done == len(rows):
                log(f"  {done}/{len(rows)}  {stats}")

    log(f"\nDONE {stats}")


if __name__ == "__main__":
    main()
