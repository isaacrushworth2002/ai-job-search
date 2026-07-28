#!/usr/bin/env python3
"""
jobs.py - single source of truth for the job pipeline.

State lives in job_scraper/jobs.db (SQLite). Documents (postings, CVs,
dossiers) stay as files on disk under documents/applications/<slug>/ and
cv/; only *state* lives here.

Why a DB and not jobs.json: multiple Claude conversations run /apply and
/apply-batch concurrently. Read-whole-file / modify / write-whole-file is a
lost-update race - two runs read the same 500KB array, both write, one
clobbers the other. `claim` below is a single conditional UPDATE, so
exactly one caller can ever win a role.

Every command prints JSON to stdout so agents can parse it.

IDENTIFYING A JOB - use job_id, never the key.
  Every row has a stable internal id of the form 'J0926'. USE IT. The legacy
  `key` is source-derived and comes in FOUR incompatible shapes (560 bare
  LinkedIn numeric ids, 331 full URLs, 65 'ats-' slugs, 238 other), so it is a
  primary key but NOT an identifier: you cannot type it, say it, or match on it.
  Every <ident> below accepts a job_id OR a legacy key and resolves it first.
  job_id is assigned on INSERT by upsert() and by a backstop trigger, so it is
  never NULL, including for jobs added by a future /scrape.

  Company matching goes through company_norm (lowercase, alphanumerics only), so
  "Carbon Chain", "CarbonChain" and "carbon-chain" all resolve to the same row.

  Single-row mutations REFUSE TO GUESS. An unresolvable or ambiguous identifier
  is a hard error: exit 1, nothing written, candidate job_ids printed. The
  exceptions are `release --company` and `release --all`, which are bulk
  operations by design.

Usage:
  python tools/jobs.py stats
  python tools/jobs.py select --top 10 [--min-score 60] [--gated] [--json]
  python tools/jobs.py claim <ident> --by "<run tag>"      # atomic; -> 'drafting'
  python tools/jobs.py drafted --key <ident>               # 'drafting' -> 'drafted' (end of /apply)
  python tools/jobs.py release <--key ident|--company X|--all> [--drafting-only]
  python tools/jobs.py set-status <ident> <status> [--note "..."]
  python tools/jobs.py get <ident>
  python tools/jobs.py upsert --file new_jobs.json          # scrape ingest, skips dupes
  python tools/jobs.py rank-set <ident> --score N --verdict "..." [--detail-dir path]
  python tools/jobs.py applied --job-id J0926 [--company X --role Y] [--unlinked]
  python tools/jobs.py export [--out job_scraper/jobs.json]
  python tools/jobs.py migrate --from-json job_scraper/jobs.json --from-csv job_search_tracker.csv
"""
import argparse, csv, json, os, re, sqlite3, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "job_scraper", "jobs.db")
AGENCIES_FILE = os.path.join(ROOT, "job_scraper", "agencies.json")


# ---------------------------------------------------------------------------
# Employer resolution: an AGENCY IS NOT THE EMPLOYER.
#
# The one-live-application-per-company rule tests the HIRING COMPANY, and
# recruitment agencies are explicitly exempt (04-job-evaluation.md): applying
# through Jack & Jill for Parsewise and again through Jack & Jill for a
# different end client is two applications to two different employers, which
# Isaac confirmed 2026-07-22 is welcome.
#
# Blocking on the listing's company name inverts that rule: one live Jack &
# Jill role blocked ALL fifteen other Jack & Jill roles, each for a different
# end client. `--dedupe-company` had the same bug, collapsing a whole agency's
# board to one role per batch. Both now key on the EFFECTIVE EMPLOYER.
# ---------------------------------------------------------------------------

def norm_company_name(name):
    """Normalise an employer name for comparison. Shapes vary for one employer,
    so raw string equality leaks ('via Jack & Jill' vs 'Jack & Jill')."""
    n = (name or "").lower().strip()
    n = re.sub(r"^(via|through)\s+", "", n)
    n = re.sub(r"\((?:[^()]*)\)", " ", n)          # drop parenthetical asides
    n = re.sub(r"\b(ltd|limited|inc|llc|plc|group|gmbh|corp|co)\b", " ", n)
    n = re.sub(r"[^a-z0-9]+", "", n)
    return n


_agency_cache = None


def known_agencies():
    """Normalised names of recruitment agencies / staffing firms.

    Data file, not a code constant, so /rank and /scrape can grow the list
    without a code change. Missing file just means 'no known agencies'.
    """
    global _agency_cache
    if _agency_cache is None:
        try:
            with open(AGENCIES_FILE, encoding="utf-8") as f:
                data = json.load(f)
            _agency_cache = {norm_company_name(x) for x in data.get("agencies", [])}
            _agency_cache.discard("")
        except Exception:
            _agency_cache = set()
    return _agency_cache


def is_agency(company):
    return norm_company_name(company) in known_agencies()


def end_client(title):
    """Pull the end client out of an agency listing's title.

    Agencies advertise as '<Role> (<comp>) at <Client>', which is the only
    place the actual employer appears. Returns None when the client is
    undisclosed - the common case for agency listings, and the reason such a
    listing is also a 'thin spec' (04-job-evaluation.md).
    """
    t = (title or "").strip()
    t = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]\s*$", "", t)      # trailing "(£80k + Equity)"
    m = re.search(r"\bat\s+([^,|@]{2,45})$", t)
    if not m:
        return None
    client = m.group(1).strip(" .-–—")
    # Guard against role-phrase tails that merely end in 'at X' and name no company.
    if not client or len(client) < 2:
        return None
    if re.match(r"(?i)^(scale|speed|pace|heart|home|work|times|all|our|the|a|an)\b", client):
        return None
    # "at a VC-backed enterprise AI platform" is a DESCRIPTION, not a name. Treating
    # it as a named client would key the gate on prose that can never match a real
    # employer, i.e. silently undisclosed while claiming to be disclosed.
    if re.search(r"(?i)\b(vc[- ]backed|well[- ]funded|stealth|series [a-e]|yc[- ]backed|"
                 r"fast[- ]growing|high[- ]growth|scale[- ]?up|start[- ]?up|unicorn|"
                 r"platform|company|business|client|firm|fintech|scaleup)\b", client):
        return None
    return client


def effective_employer(company, title):
    """Who is actually hiring. For an agency listing that names its end client,
    that client; otherwise the listing's company.

    Returns (display_name, normalised_name, is_agency_listing, client_disclosed).
    An agency listing with an undisclosed client stays keyed on the agency but
    is reported as undisclosed, so callers can flag rather than silently block.
    """
    if is_agency(company):
        ec = end_client(title)
        if ec:
            return ec, norm_company_name(ec), True, True
        return company, norm_company_name(company), True, False
    return company, norm_company_name(company), False, True

# statuses that make a role unavailable for selection.
# 'applying' is the pre-2026-07-22 name for 'drafting'; kept here so any stale row
# left at the old status stays excluded rather than silently re-entering the pool.
UNAVAILABLE = ("drafting", "drafted", "applying", "applied", "skipped", "rejected",
               "expired", "parked", "unverified")

# a role is claimed (owned by a run, or waiting on the user) at these statuses
CLAIMED = ("drafting", "drafted", "applying")

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  key            TEXT PRIMARY KEY,
  company        TEXT NOT NULL,
  title          TEXT NOT NULL,
  url            TEXT,
  location       TEXT,
  salary         TEXT,          -- verbatim comp string as posted, e.g. "$150k-$225k + ~1% equity"
  source         TEXT,
  first_seen     TEXT,
  status         TEXT NOT NULL DEFAULT 'new',
  rank_score     INTEGER,
  rank_verdict   TEXT,
  rank_date      TEXT,
  detail_dir     TEXT,
  rerank_meta    TEXT,          -- JSON blob, preserved verbatim
  expired_note   TEXT,
  applying_since TEXT,
  applying_by    TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_score  ON jobs(rank_score DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_company ON jobs(company);

CREATE TABLE IF NOT EXISTS applications (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  job_key       TEXT,           -- FK to jobs.key; NULL if applied outside the pipeline
  date          TEXT,
  company       TEXT NOT NULL,
  sector        TEXT,
  role          TEXT,
  role_type     TEXT,
  channel       TEXT,
  status        TEXT,           -- applied / interview / offer / rejected / ...
  contact_person TEXT,
  fit_rating    TEXT,
  notes         TEXT,
  cv_file       TEXT,
  cover_letter_file TEXT,
  source        TEXT
);
CREATE INDEX IF NOT EXISTS idx_app_company ON applications(company);
"""


def conn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)          # wait rather than fail under contention
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")          # concurrent readers alongside a writer
    c.execute("PRAGMA busy_timeout=30000")
    c.execute("PRAGMA foreign_keys=ON")
    return c


def out(obj):
    """Print JSON to stdout as UTF-8.

    Windows' default console encoding is cp1252, which cannot encode the emoji
    and variation selectors that appear in scraped job titles (a "️" in one
    title crashed `select --top 2000` with UnicodeEncodeError). Since ensure_ascii
    is False, the encode happens at print time, so stdout itself must be UTF-8 or
    ANY command whose result set happens to contain one dies. That is a silent
    time-bomb for an unattended batch: it works on small --top values and fails
    only once the pool grows past the first emoji.
    """
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass  # non-reconfigurable stream (pipe wrapper, older Python): fall through
    print(json.dumps(obj, ensure_ascii=False, indent=1, default=str))


def today():
    return datetime.date.today().isoformat()


def row_to_dict(r):
    d = dict(r)
    if d.get("rerank_meta"):
        try:
            d["rerank_meta"] = json.loads(d["rerank_meta"])
        except Exception:
            pass
    return d


# ---------------------------------------------------------------- migrate
def cmd_migrate(a):
    c = conn()
    c.executescript(SCHEMA)
    n_j = n_a = 0
    if a.from_json and os.path.exists(a.from_json):
        data = json.load(open(a.from_json, encoding="utf-8"))
        for e in data:
            rm = e.get("rerank_meta")
            c.execute(
                """INSERT OR REPLACE INTO jobs
                (key,company,title,url,location,salary,source,first_seen,status,rank_score,
                 rank_verdict,rank_date,detail_dir,rerank_meta,expired_note,
                 applying_since,applying_by)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (e.get("key"), e.get("company", ""), e.get("title", ""), e.get("url"),
                 e.get("location"), e.get("salary"), e.get("source"), e.get("first_seen"),
                 e.get("status", "new"), e.get("rank_score"), e.get("rank_verdict"),
                 e.get("rank_date"), e.get("detail_dir"),
                 json.dumps(rm, ensure_ascii=False) if rm is not None else None,
                 e.get("expired_note"), e.get("applying_since"), e.get("applying_by")))
            n_j += 1
    if a.from_csv and os.path.exists(a.from_csv):
        with open(a.from_csv, encoding="utf-8", errors="replace") as f:
            for row in csv.DictReader(f):
                # link to a job row by exact company+role where possible
                jk = None
                cur = c.execute(
                    "SELECT key FROM jobs WHERE lower(company)=lower(?) AND lower(title)=lower(?)",
                    (row.get("company", ""), row.get("role", "")))
                hit = cur.fetchone()
                if hit:
                    jk = hit["key"]
                c.execute(
                    """INSERT INTO applications
                    (job_key,date,company,sector,role,role_type,channel,status,
                     contact_person,fit_rating,notes,cv_file,cover_letter_file,source)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (jk, row.get("date"), row.get("company", ""), row.get("sector"),
                     row.get("role"), row.get("role_type"), row.get("channel"),
                     row.get("status"), row.get("contact_person"), row.get("fit_rating"),
                     row.get("notes"), row.get("cv_file"), row.get("cover_letter_file"),
                     row.get("source")))
                n_a += 1
    c.commit()
    linked = c.execute("SELECT COUNT(*) n FROM applications WHERE job_key IS NOT NULL").fetchone()["n"]
    out({"migrated_jobs": n_j, "migrated_applications": n_a,
         "applications_linked_to_a_job_row": linked, "db": DB})


# ---------------------------------------------------------------- claim
def cmd_claim(a):
    """Atomic. Exactly one caller can win a given role.

    Sets 'drafting' (work in progress), NOT 'drafted'. The drafting -> drafted
    transition is a separate call made at the END of /apply, once the artifacts
    exist and pass verification. Keeping them distinct is what makes an abandoned
    run visible: it stays at 'drafting' forever instead of masquerading as work
    that is ready for review.
    """
    c = conn()
    key, err = resolve_job(c, ident=a.key)
    if err:
        out({**err, "claimed": False}); sys.exit(1)
    cur = c.execute(
        """UPDATE jobs SET status='drafting', applying_since=?, applying_by=?
           WHERE key=? AND status='ranked'""",
        (today(), a.by, key))
    c.commit()
    won = cur.rowcount == 1
    r = c.execute("SELECT * FROM jobs WHERE key=?", (key,)).fetchone()
    if won:
        out({"claimed": True, "job_id": r["job_id"], "key": key, "company": r["company"],
             "title": r["title"], "detail_dir": r["detail_dir"], "by": a.by})
    else:
        out({"claimed": False, "job_id": r["job_id"], "key": key,
             "reason": f"already {r['status']}" + (f" by {r['applying_by']}" if r["applying_by"] else ""),
             "current_status": r["status"], "applying_by": r["applying_by"]})
        sys.exit(1)


def cmd_release(a):
    """Hand a claimed role back to the selectable pool.

    Releases both 'drafting' (abandoned mid-run) and 'drafted' (drafted, but you
    decided not to send it). Pass --drafting-only to reclaim just the abandoned
    runs and leave finished, review-ready work alone.
    """
    c = conn()
    statuses = ("drafting", "applying") if a.drafting_only else CLAIMED
    marks = ",".join("?" * len(statuses))
    base = (f"UPDATE jobs SET status='ranked', applying_since=NULL, applying_by=NULL "
            f"WHERE status IN ({marks})")
    if a.all:
        cur = c.execute(base, statuses)
    elif a.key:
        # Accepts a job_id ('J0926') or a legacy key. Resolving first means a typo
        # is an error rather than a silent zero-row release.
        key, err = resolve_job(c, ident=a.key)
        if err:
            out({**err, "released": 0}); sys.exit(1)
        cur = c.execute(base + " AND key=?", (*statuses, key))
    elif a.company:
        # Normalised match, so "Carbon Chain" / "CarbonChain" / "carbon-chain" all hit.
        # Deliberately a bulk operation: releasing every claimed role at a company is
        # the point, so multiple matches are fine here, unlike `applied`.
        cur = c.execute(base + " AND company_norm=?", (*statuses, norm_company(a.company)))
    else:
        out({"error": "give --key (job_id or key), --company or --all"}); sys.exit(2)
    c.commit()
    out({"released": cur.rowcount, "from_statuses": list(statuses)})


def cmd_drafted(a):
    """Mark a claimed role as fully drafted and awaiting the user's review.

    This is the end-of-/apply transition: CV, cover letter, form answers and
    dossier all exist and have passed the verification checklist. Guarded to
    'drafting' so it cannot resurrect an 'applied' role or promote something
    that was never claimed - the same class of guard as rank-set.
    """
    c = conn()
    key, err = resolve_job(c, ident=a.key, company=a.company, role=a.role)
    if err:
        out(err); sys.exit(1)
    row = c.execute("SELECT status FROM jobs WHERE key=?", (key,)).fetchone()
    if row["status"] not in ("drafting", "applying"):
        out({"updated": 0, "key": key, "skipped": True, "status": row["status"],
             "reason": f"status is '{row['status']}', not 'drafting'; only a claimed role "
                       f"can be marked drafted. Claim it first."})
        sys.exit(1)
    cur = c.execute("UPDATE jobs SET status='drafted' WHERE key=? AND status IN ('drafting','applying')",
                    (key,))
    c.commit()
    out({"updated": cur.rowcount, "key": key, "status": "drafted"})


# ---------------------------------------------------------------- select
def cmd_select(a):
    c = conn()
    q = "SELECT * FROM jobs WHERE status='ranked'"
    p = []
    if a.min_score is not None:
        q += " AND rank_score >= ?"; p.append(a.min_score)
    q += " AND COALESCE(rank_verdict,'') NOT LIKE '%gate FAIL%'"
    q += " AND COALESCE(rank_verdict,'') NOT LIKE '%loc FAIL%'"
    if a.gated:
        # positive evidence of gating: a gate tag, or rerank_meta carrying a gate
        q += " AND (rank_verdict LIKE '%gate %' OR COALESCE(rerank_meta,'') LIKE '%\"gate\"%')"
    q += " ORDER BY rank_score DESC"
    rows = [row_to_dict(r) for r in c.execute(q, p).fetchall()]

    # One live application per company. A company with an application still in
    # flight is EXCLUDED, not flagged: never open a second application at a
    # company while the first is unresolved. Once it concludes (rejected /
    # closed / withdrawn), the company is selectable again.
    # Company names arrive in several shapes for the same employer, so the
    # one-open-application rule has to compare normalised names or it leaks:
    # "via Jack & Jill" read as a different company from "Jack & Jill" and a
    # second application was nearly opened while the first was live (2026-07-22).
    # And the comparison is on the EFFECTIVE EMPLOYER, so an agency's board is
    # not collapsed to one blockable company - see effective_employer() above.
    TERMINAL = ("rejected", "closed", "withdrawn", "declined")
    open_co = {
        effective_employer(r[0], r[1])[1]
        for r in c.execute(
            "SELECT DISTINCT company, role FROM applications WHERE COALESCE(status,'') NOT IN (%s)"
            % ",".join("?" * len(TERMINAL)), TERMINAL).fetchall()
        if r[0]
    }
    # a role mid-pipeline (claimed, drafted-awaiting-review, or submitted) is also an
    # open application. This MUST list every claimed status: miss one and the
    # one-live-application-per-company gate silently stops blocking that company.
    open_co |= {
        effective_employer(r[0], r[1])[1]
        for r in c.execute(
            "SELECT DISTINCT company, title FROM jobs WHERE status IN (%s)"
            % ",".join("?" * (len(CLAIMED) + 1)), (*CLAIMED, "applied")).fetchall()
        if r[0]
    }
    open_co.discard("")

    picked, seen, blocked = [], set(), []
    for r in rows:
        emp, cn, agency, disclosed = effective_employer(r["company"], r["title"])
        # Dedupe still keys on the agency for an undisclosed listing, so one batch
        # does not go out entirely through a single recruiter; that is a variety
        # preference, not the one-live-application gate.
        if a.dedupe_company and cn in seen:
            continue
        # An agency listing whose end client is undisclosed is NEVER blocked: the
        # employer is unknown, so no collision can be proven, and agencies are
        # exempt from the gate anyway. It is flagged instead, so the risk is
        # visible rather than silently swallowed either way.
        blockable = not (agency and not disclosed)
        if blockable and cn in open_co and not a.allow_open_company:
            blocked.append({"key": r["key"], "job_id": r.get("job_id"),
                            "company": r["company"], "employer": emp, "title": r["title"],
                            "reason": ("open application already with this end client"
                                       if agency else "open application already at this company")})
            continue
        seen.add(cn)
        r["already_applied_company"] = blockable and cn in open_co
        r["employer"] = emp
        if agency:
            r["agency_listing"] = True
            r["end_client_disclosed"] = disclosed
            if not disclosed:
                r["employer_unknown"] = True
        picked.append(r)
        if a.top and len(picked) >= a.top:
            break
    out({"count": len(picked), "roles": picked,
         "blocked_open_company": blocked})


def next_job_id(c):
    """Allocate the next stable internal id, 'J0001'-style.

    Every INSERT into jobs must set one. A row with a NULL job_id is invisible to
    `resolve_job` by id, so it can only be reached by its inconsistent legacy key,
    which is the whole problem job_id exists to solve. A backstop trigger
    (trg_jobs_job_id) fills it in if some other writer forgets.
    """
    n = c.execute(
        "SELECT COALESCE(MAX(CAST(substr(job_id,2) AS INTEGER)),0) m "
        "FROM jobs WHERE job_id LIKE 'J%'").fetchone()["m"]
    return f"J{n + 1:04d}"


def norm_company(s):
    """Fold a company name to alphanumerics-only lowercase.

    'Carbon Chain', 'CarbonChain' and 'carbon-chain' all collapse to 'carbonchain'.
    Company names arrive from four different sources with inconsistent spacing and
    punctuation, so every company match goes through this.
    """
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def resolve_job(c, ident=None, company=None, role=None):
    """Resolve a job to exactly ONE row, or explain why it could not.

    Accepts, in order of precedence:
      1. job_id   - the stable internal id, e.g. 'J0926'. Always unambiguous.
      2. key      - the legacy source-derived primary key (a bare LinkedIn id, a
                    full URL, an 'ats-' slug, or something else entirely; it is
                    NOT a consistent identifier, which is why job_id exists).
      3. company [+ role] - normalised match, and ONLY if it lands on one row.

    Returns (key, None) on success, or (None, error_dict) on failure. Never
    guesses: an ambiguous company name is an error with the candidates listed,
    not a silent pick of the highest-scoring row.
    """
    if ident:
        r = c.execute("SELECT key FROM jobs WHERE job_id=?", (ident,)).fetchone()
        if r:
            return r["key"], None
        r = c.execute("SELECT key FROM jobs WHERE key=?", (ident,)).fetchone()
        if r:
            return r["key"], None
        return None, {"error": "no job matches that job_id or key", "ident": ident}

    if not company:
        return None, {"error": "need a job_id, a key, or a company to resolve a job"}

    params = [norm_company(company)]
    sql = "SELECT job_id, key, company, title, status FROM jobs WHERE company_norm=?"
    if role:
        sql += " AND lower(title)=lower(?)"
        params.append(role)
    hits = list(c.execute(sql, params))

    if len(hits) == 1:
        return hits[0]["key"], None

    if not hits and role:
        # role given but no exact title match: retry on company alone so the error
        # can show what titles DO exist at that company.
        hits = list(c.execute(
            "SELECT job_id, key, company, title, status FROM jobs WHERE company_norm=?",
            [norm_company(company)]))
        return None, {
            "error": "no job at that company has that exact role title",
            "company": company, "role": role,
            "roles_at_this_company": [{"job_id": h["job_id"], "title": h["title"],
                                       "status": h["status"]} for h in hits[:20]],
            "hint": "pass --job-id, or use the exact title shown above",
        }

    if not hits:
        return None, {"error": "no job at that company", "company": company,
                      "normalised_to": norm_company(company),
                      "hint": "check spelling, or pass --job-id"}

    return None, {
        "error": f"{len(hits)} jobs match that company; refusing to guess",
        "company": company, "role": role,
        "candidates": [{"job_id": h["job_id"], "title": h["title"], "status": h["status"]}
                       for h in hits[:20]],
        "hint": "pass --job-id (or --role with the exact title) to disambiguate",
    }


def cmd_get(a):
    c = conn()
    key, err = resolve_job(c, ident=a.key)
    if err:
        out(err); sys.exit(1)
    out(row_to_dict(c.execute("SELECT * FROM jobs WHERE key=?", (key,)).fetchone()))


def cmd_set_status(a):
    c = conn()
    key, err = resolve_job(c, ident=a.key)
    if err:
        out(err); sys.exit(1)
    cur = c.execute("UPDATE jobs SET status=?, expired_note=COALESCE(?,expired_note) WHERE key=?",
                    (a.status, a.note, key))
    c.commit()
    out({"updated": cur.rowcount, "key": key, "status": a.status})


def cmd_app_status(a):
    """Transition an EXISTING application (applied -> interview -> offer -> hired/rejected).

    This exists because `applied` is a plain INSERT, not an upsert: re-running it to
    record a status change silently creates a SECOND application row for the same
    role, so the tracker then shows one application twice at two different stages
    and every count derived from it is wrong.

    FAILS LOUDLY if it cannot bind to exactly one application row, for the same
    reason `applied` does: a status change that writes nothing while exiting 0 means
    an interview or a rejection is not recorded, and a rejection that is not
    recorded never lifts the one-live-application-per-company block.

    Notes are APPENDED with a date, never overwritten, so the history of a process
    survives. Use --job-id to disambiguate when a company has more than one row.
    """
    c = conn()
    where, params = [], []
    if a.job_id:
        key, err = resolve_job(c, ident=a.job_id)
        if err:
            err["refused"] = "no application row was updated"
            out(err); sys.exit(1)
        where.append("job_key=?"); params.append(key)
    if a.company:
        where.append("LOWER(REPLACE(REPLACE(company,' ',''),'-','')) = ?")
        params.append("".join(ch for ch in a.company.lower() if ch.isalnum()))
    if a.role:
        where.append("LOWER(role) LIKE ?"); params.append(f"%{a.role.lower()}%")
    if not where:
        out({"error": "specify --job-id and/or --company (optionally --role)",
             "refused": "no application row was updated"}); sys.exit(1)

    rows = c.execute(f"SELECT * FROM applications WHERE {' AND '.join(where)}",
                     params).fetchall()
    if len(rows) != 1:
        out({"error": f"expected exactly 1 application row, matched {len(rows)}",
             "candidates": [{"id": r["id"], "company": r["company"],
                             "role": r["role"], "status": r["status"]} for r in rows],
             "refused": "no application row was updated",
             "hint": "pass --job-id to disambiguate"}); sys.exit(1)

    r = rows[0]
    stamped = f"[{a.date or today()}] {a.note}" if a.note else None
    merged = "\n".join(x for x in ((r["notes"] or "").strip(), stamped) if x) or None
    cur = c.execute("UPDATE applications SET status=?, notes=COALESCE(?,notes) WHERE id=?",
                    (a.status, merged, r["id"]))
    c.commit()
    if cur.rowcount != 1:
        out({"error": "matched an application row but the UPDATE did not land",
             "id": r["id"]}); sys.exit(1)
    out({"updated": 1, "company": r["company"], "role": r["role"],
         "status_from": r["status"], "status_to": a.status, "job_key": r["job_key"]})


def cmd_rank_set(a):
    """Score a job. Only 'new' and 'ranked' rows are scoreable.

    This UPDATE sets status='ranked', so without the WHERE guard it would silently
    release a claim on a 'drafting'/'drafted' role or resurrect an 'applied'/'skipped' one
    back into the selectable pool - the exact collision the claim system prevents.
    'new' -> 'ranked' is the legitimate promotion /rank performs on a fresh scrape.
    Use --force only to deliberately re-open a terminal role for re-ranking.
    """
    c = conn()
    key, err = resolve_job(c, ident=a.key)
    if err:
        out({**err, "updated": 0}); sys.exit(1)
    row = c.execute("SELECT job_id, status FROM jobs WHERE key=?", (key,)).fetchone()
    status = row["status"]
    if status not in ("new", "ranked") and not a.force:
        out({"updated": 0, "job_id": row["job_id"], "key": key, "skipped": True, "status": status,
             "reason": f"status is '{status}', not scoreable; rank-set would reset it to "
                       f"'ranked' and undo a claim/application. Pass --force to override."})
        return
    cur = c.execute(
        """UPDATE jobs SET status='ranked', rank_score=?, rank_verdict=?, rank_date=?,
           detail_dir=COALESCE(?,detail_dir)
           WHERE key=? AND (status IN ('new','ranked') OR ?=1)""",
        (a.score, a.verdict, a.date or today(), a.detail_dir, key, 1 if a.force else 0))
    c.commit()
    out({"updated": cur.rowcount, "job_id": row["job_id"], "key": key, "rank_score": a.score,
         "prior_status": status, "forced": bool(a.force)})


def cmd_upsert(a):
    """Scrape ingest. Never overwrites an existing row's state."""
    c = conn()
    data = json.load(open(a.file, encoding="utf-8"))
    added = skipped = 0
    for e in data:
        k = e.get("key") or e.get("url") or f"{e.get('company','')}|{e.get('title','')}"
        if c.execute("SELECT 1 FROM jobs WHERE key=?", (k,)).fetchone():
            skipped += 1; continue
        # dupe guard on company+title too
        if c.execute("SELECT 1 FROM jobs WHERE lower(company)=lower(?) AND lower(title)=lower(?)",
                     (e.get("company", ""), e.get("title", ""))).fetchone():
            skipped += 1; continue
        c.execute("""INSERT INTO jobs (key,company,title,url,location,salary,source,first_seen,status,
                                       job_id,company_norm)
                     VALUES (?,?,?,?,?,?,?,?,'new',?,?)""",
                  (k, e.get("company", ""), e.get("title", ""), e.get("url"),
                   e.get("location"), e.get("salary"), e.get("source"), e.get("first_seen") or today(),
                   next_job_id(c), norm_company(e.get("company", ""))))
        added += 1
    c.commit()
    out({"added": added, "skipped_duplicates": skipped,
         "total": c.execute("SELECT COUNT(*) n FROM jobs").fetchone()["n"]})


def cmd_applied(a):
    """Record a submitted application AND de-list the job in one transaction.

    FAILS LOUDLY if the job cannot be resolved. Recording an application that is
    not bound to a job row leaves the job stuck at 'drafted', so it stays claimed,
    never de-lists, and does not block its company under the one-live-application
    rule, while the CLI reports success and exits 0.

    Failure this prevents (2026-07-22): `applied --company "CarbonChain"` used a
    LIKE '%CarbonChain%' match against a row whose company is "Carbon Chain". No
    match, job_key silently NULL, exit 0, and the Product Engineer row sat
    claimed after the application had actually been submitted.

    Use --unlinked ONLY for a genuine off-pipeline application (a role never
    scraped into the DB). It is an explicit choice, never a fallback.
    """
    c = conn()
    key = None
    if not a.unlinked:
        key, err = resolve_job(c, ident=a.key, company=a.company, role=a.role)
        if err:
            err["refused"] = "no application row was written"
            err["escape_hatch"] = ("pass --unlinked if this really is an application to a role "
                                   "that was never in the pipeline")
            out(err); sys.exit(1)

    c.execute("""INSERT INTO applications
                 (job_key,date,company,sector,role,role_type,channel,status,notes,cv_file,source)
                 VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
              (key, a.date or today(), a.company, a.sector, a.role, a.role_type,
               a.channel, a.status or "applied", a.notes, a.cv_file, a.source))
    n = 0
    if key:
        cur = c.execute("UPDATE jobs SET status='applied', applying_since=NULL, applying_by=NULL, "
                        "expired_note=? WHERE key=?",
                        (f"applied {a.date or today()}", key))
        n = cur.rowcount
    c.commit()
    res = {"application_recorded": True, "job_key": key, "job_delisted": n == 1}
    if a.unlinked:
        res["unlinked"] = True
        res["warning"] = "not bound to any job row (--unlinked was passed)"
    elif n != 1:
        # Resolved but the UPDATE did not land: surface it rather than report success.
        res["warning"] = "job resolved but its row was not de-listed; inspect it"
        out(res); sys.exit(1)
    out(res)


def cmd_stats(a):
    c = conn()
    st = {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) n FROM jobs GROUP BY status ORDER BY n DESC")}
    out({"db": DB,
         "jobs_total": c.execute("SELECT COUNT(*) n FROM jobs").fetchone()["n"],
         "by_status": st,
         "applications": c.execute("SELECT COUNT(*) n FROM applications").fetchone()["n"],
         "awaiting_review": c.execute("SELECT COUNT(*) n FROM jobs WHERE status='drafted'").fetchone()["n"],
         "in_progress": c.execute("SELECT COUNT(*) n FROM jobs WHERE status='drafting'").fetchone()["n"],
         "claims_held": c.execute(
             f"SELECT COUNT(*) n FROM jobs WHERE status IN ({','.join('?' * len(CLAIMED))})",
             CLAIMED).fetchone()["n"]})


def cmd_export(a):
    """Write jobs.json (and optionally the tracker CSV) from the DB, for grepping/back-compat."""
    c = conn()
    rows = [row_to_dict(r) for r in c.execute(
        "SELECT * FROM jobs ORDER BY CASE status WHEN 'ranked' THEN 0 WHEN 'drafted' THEN 1 "
        "WHEN 'drafting' THEN 2 WHEN 'new' THEN 3 ELSE 4 END, rank_score DESC").fetchall()]
    path = a.out or os.path.join(ROOT, "job_scraper", "jobs.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n")
    written = {"jobs_json": path, "rows": len(rows)}
    if a.csv:
        cols = ["date", "company", "sector", "role", "role_type", "channel", "status",
                "contact_person", "fit_rating", "notes", "cv_file", "cover_letter_file", "source"]
        with open(a.csv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
            for r in c.execute("SELECT * FROM applications ORDER BY date"):
                w.writerow({k: (r[k] if k in r.keys() else "") for k in cols})
        written["tracker_csv"] = a.csv
    out(written)


def cmd_hydration_audit(a):
    """Enforce the ranked=>hydrated invariant (see rank.md Step 4.5/Step 5).

    Lists every SURVIVOR role - ranked, fit score >= threshold (default 45 = Moderate+),
    and NOT blocked by the one-live-application gate - whose detail_dir is unset or points
    at a folder with no hydration.json. Exits 1 if any survivor is un-hydrated, so /rank
    can gate its shortlist presentation on `python tools/jobs.py hydration-audit`."""
    c = conn()
    thr = a.min_score if a.min_score is not None else 45
    # same open-application ("blocked") set as cmd_select, keyed on effective employer
    TERMINAL = ("rejected", "closed", "withdrawn", "declined")
    open_co = {effective_employer(r[0], r[1])[1] for r in c.execute(
        "SELECT DISTINCT company, role FROM applications WHERE COALESCE(status,'') NOT IN (%s)"
        % ",".join("?" * len(TERMINAL)), TERMINAL).fetchall() if r[0]}
    open_co |= {effective_employer(r[0], r[1])[1] for r in c.execute(
        "SELECT DISTINCT company, title FROM jobs WHERE status IN (%s)"
        % ",".join("?" * (len(CLAIMED) + 1)), (*CLAIMED, "applied")).fetchall() if r[0]}
    open_co.discard("")

    def hydrated(dd):
        if not dd:
            return False
        folder = dd if os.path.isabs(dd) else os.path.join(ROOT, dd)
        return os.path.isfile(os.path.join(folder, "hydration.json"))

    survivors, unhydrated, blocked_ct = 0, [], 0
    for r in c.execute("SELECT job_id, company, title, detail_dir, rank_score FROM jobs "
                       "WHERE status='ranked' AND COALESCE(rank_score,-1) >= ?", (thr,)).fetchall():
        emp, cn, agency, disclosed = effective_employer(r["company"], r["title"])
        blockable = not (agency and not disclosed)
        if blockable and cn in open_co:
            blocked_ct += 1
            continue
        survivors += 1
        if not hydrated(r["detail_dir"]):
            unhydrated.append({"job_id": r["job_id"], "company": r["company"],
                               "title": r["title"], "detail_dir": r["detail_dir"]})
    out({"threshold": thr, "survivors": survivors, "hydrated": survivors - len(unhydrated),
         "unhydrated_count": len(unhydrated), "unhydrated": unhydrated,
         "blocked_excluded": blocked_ct, "invariant_holds": not unhydrated})
    if unhydrated:
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("migrate"); m.add_argument("--from-json"); m.add_argument("--from-csv"); m.set_defaults(f=cmd_migrate)
    s = sub.add_parser("select"); s.add_argument("--top", type=int); s.add_argument("--min-score", type=int)
    s.add_argument("--gated", action="store_true"); s.add_argument("--dedupe-company", action="store_true", default=True)
    s.add_argument("--allow-open-company", action="store_true",
                   help="override: also return companies with an application still in flight")
    s.set_defaults(f=cmd_select)
    cl = sub.add_parser("claim"); cl.add_argument("key"); cl.add_argument("--by", required=True); cl.set_defaults(f=cmd_claim)
    rl = sub.add_parser("release"); rl.add_argument("--key"); rl.add_argument("--company"); rl.add_argument("--all", action="store_true")
    rl.add_argument("--drafting-only", action="store_true",
                    help="release only abandoned in-progress runs, keep review-ready 'drafted' work")
    rl.set_defaults(f=cmd_release)
    dr = sub.add_parser("drafted"); dr.add_argument("--key"); dr.add_argument("--company"); dr.add_argument("--role")
    dr.set_defaults(f=cmd_drafted)
    ss = sub.add_parser("set-status"); ss.add_argument("key"); ss.add_argument("status"); ss.add_argument("--note"); ss.set_defaults(f=cmd_set_status)
    g = sub.add_parser("get"); g.add_argument("key"); g.set_defaults(f=cmd_get)
    rs = sub.add_parser("rank-set"); rs.add_argument("key"); rs.add_argument("--score", type=int); rs.add_argument("--verdict")
    rs.add_argument("--date"); rs.add_argument("--detail-dir")
    rs.add_argument("--force", action="store_true",
                    help="re-score a claimed/applied/terminal role, resetting it to 'ranked'")
    rs.set_defaults(f=cmd_rank_set)
    up = sub.add_parser("upsert"); up.add_argument("--file", required=True); up.set_defaults(f=cmd_upsert)
    ad = sub.add_parser("applied")
    for x in ("company", "role", "sector", "role_type", "channel", "status", "notes", "cv_file", "source", "date", "key"):
        ad.add_argument(f"--{x}")
    ad.add_argument("--job-id", dest="key",
                    help="stable internal id, e.g. J0926. Unambiguous; prefer this over --company.")
    ad.add_argument("--unlinked", action="store_true",
                    help="record an application NOT bound to any job row. Only for roles that "
                         "were never in the pipeline. Without this, an unresolvable job is a "
                         "hard error and nothing is written.")
    ad.set_defaults(f=cmd_applied)
    aps = sub.add_parser("app-status", help="transition an EXISTING application (applied->interview->offer->...)")
    aps.add_argument("status"); aps.add_argument("--job-id", dest="job_id")
    aps.add_argument("--company"); aps.add_argument("--role")
    aps.add_argument("--note"); aps.add_argument("--date")
    aps.set_defaults(f=cmd_app_status)
    st = sub.add_parser("stats"); st.set_defaults(f=cmd_stats)
    ex = sub.add_parser("export"); ex.add_argument("--out"); ex.add_argument("--csv"); ex.set_defaults(f=cmd_export)
    ha = sub.add_parser("hydration-audit", help="enforce ranked=>hydrated; exit 1 if any survivor is un-hydrated")
    ha.add_argument("--min-score", type=int, help="survivor fit-score threshold (default 45)")
    ha.set_defaults(f=cmd_hydration_audit)

    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
