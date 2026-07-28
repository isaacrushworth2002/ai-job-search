#!/usr/bin/env python3
"""dashboard.py - read-only local web UI over jobs.db + documents/applications/.

Three views: /jobs (full triage table), /applications (submitted/drafted
applications), and /dossier?key=<job_key> (a readable re-render of a job's
dossier - or its posting/hydration record if no dossier exists yet). No write
endpoints - all state changes still go through tools/jobs.py, per CLAUDE.md's
single-source-of-truth rule. The DB connection is opened read-only (mode=ro)
so this can never become a second write path into jobs.db.

The dossier viewer re-parses the raw dossier.html on every request instead of
relying on its baked-in <style> - that's what lets a CSS/rendering improvement
here apply retroactively to every dossier already on disk, not just future
ones built by build_dossier.py.

Usage:
  python tools/dashboard.py [--port 8787]
Then open http://127.0.0.1:8787/
"""
import argparse
import html
import json
import os
import re
import sqlite3
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "job_scraper", "jobs.db")

# only these subtrees may be served via /files/ - blocks path traversal outside them
STATIC_ROOTS = [
    os.path.normcase(os.path.normpath(os.path.join(ROOT, "documents", "applications"))),
    os.path.normcase(os.path.normpath(os.path.join(ROOT, "cv"))),
    os.path.normcase(os.path.normpath(os.path.join(ROOT, "cover_letters"))),
]

CSS = """
<style>
:root{color-scheme:light dark}
*{box-sizing:border-box}
body{font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;margin:0;padding:0 28px 48px;
     background:#0b0d10;color:#e9ecf1;font-size:15px}
a{color:#7fbcff}
h1{font-size:22px;margin:22px 0 2px;font-weight:650}
.sub{color:#8a94a3;font-size:13.5px;margin-bottom:16px}
nav{padding:16px 0;border-bottom:1px solid #262b33;margin-bottom:18px;display:flex;align-items:center;gap:4px}
nav a{margin-right:6px;text-decoration:none;font-weight:650;color:#c7d0dc;padding:7px 14px;border-radius:7px;font-size:14px}
nav a.active{color:#dceaff;background:#18314f}
nav a:hover{background:#171b21}

.quickbar{display:flex;gap:10px;align-items:center;margin-bottom:14px;flex-wrap:wrap}
.quickbar button{background:#18314f;border:1px solid #2a5688;color:#cfe4ff;padding:8px 14px;border-radius:7px;
                  font-size:13.5px;font-weight:600;cursor:pointer}
.quickbar button:hover{background:#1e3d61}
.quickbar button.ghost{background:transparent;border:1px solid #2a303a;color:#9aa5b3}
.quickbar button.ghost:hover{color:#e9ecf1;border-color:#3a4150}
.refresh-group{display:flex;gap:8px;align-items:center;margin-left:auto}
.refresh-group input[type=checkbox]{width:auto;margin:0}
.refresh-group .auto-lbl{display:flex;gap:5px;align-items:center;color:#9aa5b3;font-size:13px;
                         font-weight:600;cursor:pointer;white-space:nowrap}
.refresh-group select.auto-int{width:auto;padding:5px 7px;font-size:12.5px}
.refresh-group .auto-status{font-size:12px;color:#5fc9b8;min-width:78px}
.refresh-group select.auto-int:disabled{opacity:.45}

.tablewrap{overflow-x:auto;border:1px solid #1d2128;border-radius:10px}
table{border-collapse:collapse;width:100%;font-size:14px;min-width:960px}
th,td{padding:9px 12px;border-bottom:1px solid #1d2128;text-align:left;vertical-align:top}
thead tr.headrow th{cursor:pointer;position:sticky;top:0;background:#12151a;color:#aab4c2;
                     font-weight:650;user-select:none;font-size:12.5px;text-transform:uppercase;letter-spacing:.03em}
thead tr.headrow th:hover{color:#e9ecf1}
thead tr.filterrow td{background:#0f1216;padding:6px 8px;position:sticky;top:35px}
tbody tr:nth-child(even) td{background:#0e1013}
tbody tr:hover td{background:#152037}

input,select{background:#161a20;border:1px solid #2a303a;color:#e6e9ef;padding:6px 9px;border-radius:6px;font-size:13px;width:100%}
input:focus,select:focus{outline:none;border-color:#4a7fc9}
.controls{display:flex;gap:10px;margin-bottom:12px;flex-wrap:wrap}

.badge{display:inline-block;padding:2px 9px;border-radius:10px;font-size:11.5px;font-weight:650;white-space:nowrap}
.st-ranked{background:#1d3a5f;color:#8fc4ff}
.st-drafting{background:#3a3550;color:#b9a8e8}
.st-drafted{background:#5a4a12;color:#f2c94c}
.st-applying{background:#5a4a12;color:#f2c94c}
.st-applied{background:#1e4620;color:#7ee08a}
.st-interview{background:#1e4620;color:#7ee08a}
.st-offer{background:#173d2e;color:#4fe0b0}
.st-rejected,.st-closed{background:#5a1e1e;color:#f28c8c}
.st-expired,.st-skipped,.st-parked,.st-unverified{background:#2a2e35;color:#9aa5b3}
.st-new{background:#26344a;color:#a9c6f2}
.st-{background:#2a2e35;color:#9aa5b3}

.gate-PASS{background:#173d2e;color:#5fe0a8}
.gate-STRETCH{background:#3f3a15;color:#e3cf72}
.gate-FAIL{background:#4a1f1f;color:#e88f8f}
.gate-unknown{background:#2a2e35;color:#9aa5b3}

.dr-yes{background:#173d2e;color:#5fe0a8}
.dr-posting{background:#2e2a12;color:#e0c15f}
.dr-no{background:#22252b;color:#6b7280}

.muted{color:#8a94a3}
.count{color:#6b7280;font-weight:400;font-size:14px}
.score-cell{font-variant-numeric:tabular-nums;font-weight:600}
.salary-cell{font-variant-numeric:tabular-nums;white-space:nowrap;color:#8fe0b8;font-weight:600;font-size:13px}
.salary-badge{background:#173d2e;color:#8fe0b8;font-variant-numeric:tabular-nums}

/* slide-over dossier panel */
#panel-overlay{position:fixed;inset:0;background:rgba(0,0,0,.55);opacity:0;visibility:hidden;
               transition:opacity .18s ease;z-index:50}
#panel-overlay.open{opacity:1;visibility:visible}
#panel{position:fixed;top:0;right:0;height:100vh;width:min(920px,94vw);background:#0b0d10;
       border-left:1px solid #262b33;box-shadow:-12px 0 40px rgba(0,0,0,.5);
       transform:translateX(100%);transition:transform .2s ease;z-index:51;
       display:flex;flex-direction:column}
#panel.open{transform:translateX(0)}
#panel-bar{display:flex;align-items:center;gap:12px;padding:12px 20px;border-bottom:1px solid #1d2128;flex:0 0 auto}
#panel-bar .spacer{flex:1}
#panel-bar a,#panel-bar button{font-size:13px;font-weight:600;text-decoration:none;
       padding:7px 13px;border-radius:7px;border:1px solid #2a303a;background:#171b21;color:#c7d0dc;cursor:pointer}
#panel-bar a:hover,#panel-bar button:hover{color:#fff;border-color:#3a4150}
#panel-bar .hint{font-weight:400;color:#6b7280;border:none;background:none;padding:0}
#panel-body{overflow-y:auto;padding:24px 28px 60px;flex:1}
#panel-body .dwrap{margin:0}
</style>
"""

FILTER_JS = """
<script>
function makeSortable(tableId){
  const table=document.getElementById(tableId);
  const ths=table.querySelectorAll('th[data-key]');
  const skey='dash-sort-'+tableId;
  function sortBy(key,dir){
    const th=[...ths].find(t=>t.dataset.key===key);
    if(!th) return;
    ths.forEach(t=>delete t.dataset.dir);
    th.dataset.dir=dir;
    const tbody=table.tBodies[0];
    const rows=[...tbody.rows];
    rows.sort((a,b)=>{
      let av=a.dataset[key], bv=b.dataset[key];
      const an=parseFloat(av), bn=parseFloat(bv);
      if(!isNaN(an)&&!isNaN(bn)){av=an;bv=bn;}
      if(av<bv) return dir==='asc'?-1:1;
      if(av>bv) return dir==='asc'?1:-1;
      return 0;
    });
    rows.forEach(r=>tbody.appendChild(r));
  }
  ths.forEach(th=>{
    th.addEventListener('click',()=>{
      const dir = th.dataset.dir==='asc' ? 'desc' : 'asc';
      sortBy(th.dataset.key,dir);
      try{sessionStorage.setItem(skey,JSON.stringify({key:th.dataset.key,dir}));}catch(e){}
    });
  });
  // Restore the saved sort so a refresh keeps the ordering. With nothing saved
  // the server's default order (score DESC) stands untouched.
  try{
    const s=JSON.parse(sessionStorage.getItem(skey)||'null');
    if(s&&s.key) sortBy(s.key,s.dir);
  }catch(e){}
}
function setupFilters(tableId, filters){
  const table=document.getElementById(tableId);
  // Persist filter values per tab so a refresh (manual or auto) keeps the view.
  const skey='dash-filters-'+tableId;
  function save(){
    const o={};
    filters.forEach(f=>{const el=document.getElementById(f.id); if(el) o[f.id]=el.value;});
    try{sessionStorage.setItem(skey,JSON.stringify(o));}catch(e){}
  }
  function restore(){
    let o={};
    try{o=JSON.parse(sessionStorage.getItem(skey)||'{}');}catch(e){}
    filters.forEach(f=>{const el=document.getElementById(f.id); if(el&&o[f.id]!==undefined) el.value=o[f.id];});
  }
  function apply(){
    let visible=0, total=0;
    for(const row of table.tBodies[0].rows){
      total++;
      let ok=true;
      for(const f of filters){
        const el=document.getElementById(f.id);
        if(!el) continue;
        const val=el.value.trim();
        if(!val) continue;
        const rowVal=(row.dataset[f.col]||'');
        if(f.type==='text'){ if(!rowVal.toLowerCase().includes(val.toLowerCase())){ok=false;break;} }
        else if(f.type==='select'){
          // a leading '!' negates, so a filter can mean "everything except FAIL"
          if(val[0]==='!'){ if(rowVal===val.slice(1)){ok=false;break;} }
          else if(rowVal!==val){ok=false;break;}
        }
        else if(f.type==='min'){ const n=parseFloat(rowVal); if(isNaN(n)||n<parseFloat(val)){ok=false;break;} }
      }
      row.style.display = ok ? '' : 'none';
      if(ok) visible++;
    }
    const cEl=document.getElementById(tableId+'-count');
    if(cEl) cEl.textContent = visible===total ? total : (visible+' / '+total);
  }
  restore();
  filters.forEach(f=>{
    const el=document.getElementById(f.id);
    if(!el) return;
    el.addEventListener(f.type==='select'?'change':'input', ()=>{save();apply();});
  });
  window['_apply_'+tableId]=function(){save();apply();};
  apply();
}
// Manual "Refresh" + optional auto-refresh. Filters are restored from
// sessionStorage on load, so a full-page reload here is non-destructive.
function setupRefresh(){
  const cb=document.getElementById('auto-refresh');
  const sel=document.getElementById('auto-int');
  const status=document.getElementById('auto-status');
  if(!cb||!sel) return;
  cb.checked = localStorage.getItem('dash-auto-on')==='1';
  sel.value = localStorage.getItem('dash-auto-int')||'30';
  let timer=null;
  function schedule(){
    if(timer){clearInterval(timer);timer=null;}
    sel.disabled=!cb.checked;
    if(cb.checked){
      const s=parseInt(sel.value,10)||30;
      timer=setInterval(()=>location.reload(), s*1000);
      status.textContent='every '+s+'s';
    }else{
      status.textContent='';
    }
  }
  cb.addEventListener('change',()=>{localStorage.setItem('dash-auto-on',cb.checked?'1':'0');schedule();});
  sel.addEventListener('change',()=>{localStorage.setItem('dash-auto-int',sel.value);schedule();});
  schedule();
}
function quickFilter(tableId, setters){
  for(const [id,val] of Object.entries(setters)){
    const el=document.getElementById(id);
    if(el) el.value = val;
  }
  window['_apply_'+tableId]();
}
function resetFilters(tableId, ids){
  ids.forEach(id=>{ const el=document.getElementById(id); if(el) el.value=''; });
  window['_apply_'+tableId]();
}
</script>
"""

# Refresh controls for the quickbar. The page renders live from the DB on every
# request, so a plain reload picks up new scrape/apply/outcome state; filters
# survive it via the sessionStorage persistence in setupFilters.
REFRESH_CONTROLS = """
<span class="refresh-group">
  <button class="ghost" onclick="location.reload()" title="Reload live from jobs.db">↻ Refresh</button>
  <label class="auto-lbl"><input type="checkbox" id="auto-refresh"> auto</label>
  <select id="auto-int" class="auto-int" title="Auto-refresh interval">
    <option value="10">10s</option>
    <option value="30">30s</option>
    <option value="60">60s</option>
    <option value="300">5m</option>
  </select>
  <span class="auto-status" id="auto-status"></span>
</span>
"""

# Slide-over dossier panel: markup + behaviour, dropped into the table pages.
# Clicking a .dossier-link fetches the dossier's embed fragment and shows it in
# the panel instead of navigating, so the list keeps its scroll and filters.
PANEL_HTML = """
<div id="panel-overlay"></div>
<aside id="panel" aria-hidden="true">
  <div id="panel-bar">
    <button id="panel-close" title="Close (Esc)">✕ Close</button>
    <a id="panel-open-full" href="#" target="_blank" rel="noopener">Open full page ↗</a>
    <span class="spacer"></span>
    <span class="hint">Esc to close · click outside to close</span>
  </div>
  <div id="panel-body"></div>
</aside>
<script>
(function(){
  const overlay=document.getElementById('panel-overlay');
  const panel=document.getElementById('panel');
  const body=document.getElementById('panel-body');
  const openFull=document.getElementById('panel-open-full');
  function open(){ overlay.classList.add('open'); panel.classList.add('open'); panel.setAttribute('aria-hidden','false'); }
  function close(){ overlay.classList.remove('open'); panel.classList.remove('open'); panel.setAttribute('aria-hidden','true'); }
  async function show(href){
    openFull.href=href;
    body.innerHTML='<p class="muted" style="padding:20px">Loading…</p>';
    open();
    try{
      const sep = href.includes('?') ? '&' : '?';
      const res = await fetch(href+sep+'embed=1');
      body.innerHTML = await res.text();
      body.scrollTop=0;
    }catch(err){
      body.innerHTML='<div class="notefound" style="margin:20px">Could not load dossier ('+err+'). <a href="'+href+'">Open the full page</a>.</div>';
    }
  }
  document.addEventListener('click', function(ev){
    const link=ev.target.closest('a.dossier-link');
    if(!link) return;
    if(ev.metaKey||ev.ctrlKey||ev.shiftKey) return;   // let modified-clicks open a real tab
    ev.preventDefault();
    show(link.getAttribute('href'));
  });
  document.getElementById('panel-close').addEventListener('click', close);
  overlay.addEventListener('click', close);
  document.addEventListener('keydown', function(ev){ if(ev.key==='Escape') close(); });
})();
</script>
"""


def db_ro():
    uri = f"file:{DB}?mode=ro"
    c = sqlite3.connect(uri, uri=True, timeout=10)
    c.row_factory = sqlite3.Row
    return c


def e(s, limit=None):
    s = "" if s is None else str(s)
    if limit is not None and len(s) > limit:
        s = s[:limit] + "…"
    return html.escape(s)


def nav(active):
    def link(href, label, key):
        cls = ' class="active"' if key == active else ""
        return f'<a href="{href}"{cls}>{label}</a>'
    return f"<nav>{link('/jobs', 'Jobs', 'jobs')}{link('/applications', 'Applications', 'applications')}</nav>"


def dossier_state(detail_dir):
    """'yes' = dossier.html exists, 'posting' = only raw posting/hydration, 'no' = nothing."""
    if not detail_dir:
        return "no"
    abs_dir = os.path.join(ROOT, detail_dir)
    if os.path.isfile(os.path.join(abs_dir, "dossier.html")):
        return "yes"
    if os.path.isfile(os.path.join(abs_dir, "job_posting.md")) or os.path.isfile(os.path.join(abs_dir, "hydration.json")):
        return "posting"
    return "no"


def gate_of(verdict):
    """Read the gate outcome out of rank_verdict.

    The gate lives inside the verdict string as a '[gate FAIL]' / '[gate PASS]'
    suffix - there is no separate column (see apply-batch.md Step 1 rule 2a).
    A missing tag is UNGATED ('?'), never a pass: an untagged verdict is
    byte-identical to one nobody ever gated, and reading that as approval is
    the documented 2026-07-21 defect that drafted applications for gate-failed
    roles. Anything not positively tagged PASS/STRETCH stays out of 'worth
    drafting'.
    """
    v = verdict or ""
    if "gate FAIL" in v:
        return "FAIL"
    if "loc FAIL" in v:
        return "FAIL"
    if "gate STRETCH" in v:
        return "STRETCH"
    if "gate PASS" in v:
        return "PASS"
    return "?"


DOSSIER_LABEL = {"yes": "View dossier", "posting": "Posting only", "no": "—"}
DOSSIER_BADGE_CLASS = {"yes": "dr-yes", "posting": "dr-posting", "no": "dr-no"}


def dossier_cell(key, state):
    if state == "no":
        return '<span class="muted">—</span>'
    # No target="_blank": the panel JS intercepts the click and opens a slide-over,
    # keeping the list's scroll/filter state. The href is a real /dossier URL so it
    # still works as a full-page fallback if JS is off or the fetch fails.
    href = f"/dossier?key={urllib.parse.quote(key)}"
    return (f'<a class="badge {DOSSIER_BADGE_CLASS[state]} dossier-link" href="{href}">'
            f'{DOSSIER_LABEL[state]}</a>')


def file_link(rel_path):
    if not rel_path:
        return None
    abs_path = os.path.join(ROOT, rel_path)
    if not os.path.isfile(abs_path):
        return None
    return f"/files/{urllib.parse.quote(rel_path.replace(os.sep, '/'))}"


def page_jobs():
    c = db_ro()
    rows = c.execute(
        "SELECT key,company,title,location,salary,source,status,rank_score,rank_verdict,"
        "rank_date,first_seen,detail_dir FROM jobs "
        "ORDER BY (rank_score IS NULL), rank_score DESC"
    ).fetchall()
    c.close()

    statuses = sorted({r["status"] or "" for r in rows} - {""})
    status_opts = "".join(f'<option value="{e(s)}">{e(s)}</option>' for s in statuses)

    awaiting = sum(1 for r in rows if r["status"] == "drafted")
    in_progress = sum(1 for r in rows if r["status"] == "drafting")
    gate_fail = sum(1 for r in rows if gate_of(r["rank_verdict"]) == "FAIL")

    trs = []
    for r in rows:
        state = dossier_state(r["detail_dir"])
        score = r["rank_score"]
        status = r["status"] or ""
        gate = gate_of(r["rank_verdict"])
        salary = r["salary"] or ""
        ds = (
            f'data-company="{e(r["company"])}" data-title="{e(r["title"])}" '
            f'data-status="{e(status)}" data-gate="{gate}" '
            f'data-score="{score if score is not None else ""}" '
            f'data-salary="{e(salary)}" '
            f'data-verdict="{e(r["rank_verdict"])}" '
            f'data-drafted="{state}" data-seen="{e(r["first_seen"])}"'
        )
        trs.append(
            f'<tr {ds}>'
            f'<td>{e(r["company"])}</td>'
            f'<td>{e(r["title"])}</td>'
            f'<td><span class="badge st-{e(status)}">{e(status)}</span></td>'
            f'<td><span class="badge gate-{"unknown" if gate == "?" else gate}">{gate}</span></td>'
            f'<td class="score-cell">{e(score)}</td>'
            f'<td class="salary-cell">{e(salary) or "<span class=\'muted\'>—</span>"}</td>'
            f'<td>{e(r["rank_verdict"], 90)}</td>'
            f'<td>{e(r["first_seen"])}</td>'
            f'<td>{dossier_cell(r["key"], state)}</td>'
            f'</tr>'
        )

    body = f"""
{nav('jobs')}
<h1>Jobs <span class="count" id="tbl-count">({len(rows)})</span></h1>
<div class="sub">Full triage table from job_scraper/jobs.db, read live on every request.
<b>drafted</b> = done and waiting on you; <b>drafting</b> = a run still has it (or died holding it).
<b>{gate_fail}</b> gate-FAIL roles are hidden by default (can never be applied to) — clear the Gate filter to see them.</div>
<div class="quickbar">
  <button onclick="quickFilter('tbl',{{'f-status':'drafted','f-drafted':'','f-gate':''}})">Awaiting my review ({awaiting})</button>
  <button class="ghost" onclick="quickFilter('tbl',{{'f-status':'ranked','f-gate':'PASS','f-drafted':''}})">Worth drafting (ranked, gate PASS)</button>
  <button class="ghost" onclick="quickFilter('tbl',{{'f-status':'drafting','f-drafted':'','f-gate':''}})">Still drafting ({in_progress})</button>
  <button class="ghost" onclick="resetFilters('tbl',['f-company','f-title','f-status','f-gate','f-score','f-salary','f-verdict','f-drafted'])">Show everything</button>
  {REFRESH_CONTROLS}
</div>
<div class="tablewrap">
<table id="tbl">
<thead>
<tr class="headrow">
<th data-key="company">Company</th><th data-key="title">Title</th>
<th data-key="status">Status</th><th data-key="gate">Gate</th><th data-key="score">Score</th><th data-key="salary">Salary</th><th data-key="verdict">Verdict</th>
<th data-key="seen">First seen</th><th>Dossier</th>
</tr>
<tr class="filterrow">
<td><input id="f-company" placeholder="filter..."></td>
<td><input id="f-title" placeholder="filter..."></td>
<td><select id="f-status"><option value="">all</option>{status_opts}</select></td>
<td><select id="f-gate"><option value="!FAIL" selected>hide FAIL</option><option value="">all</option><option value="PASS">PASS</option><option value="STRETCH">STRETCH</option><option value="FAIL">FAIL only</option><option value="?">ungated</option></select></td>
<td><input id="f-score" type="number" placeholder="min"></td>
<td><input id="f-salary" placeholder="filter..."></td>
<td><input id="f-verdict" placeholder="filter..."></td>
<td></td>
<td><select id="f-drafted"><option value="">all</option><option value="yes">Drafted</option><option value="posting">Posting only</option><option value="no">Nothing yet</option></select></td>
</tr>
</thead>
<tbody>{''.join(trs)}</tbody>
</table>
</div>
<script>
makeSortable('tbl');
setupFilters('tbl', [
  {{id:'f-company',col:'company',type:'text'}},
  {{id:'f-title',col:'title',type:'text'}},
  {{id:'f-status',col:'status',type:'select'}},
  {{id:'f-gate',col:'gate',type:'select'}},
  {{id:'f-score',col:'score',type:'min'}},
  {{id:'f-salary',col:'salary',type:'text'}},
  {{id:'f-verdict',col:'verdict',type:'text'}},
  {{id:'f-drafted',col:'drafted',type:'select'}},
]);
setupRefresh();
</script>
"""
    return wrap("Jobs", body + PANEL_HTML)


def page_applications():
    c = db_ro()
    rows = c.execute(
        "SELECT a.id,a.date,a.company,a.role,a.status,a.fit_rating,a.notes,a.cv_file,"
        "a.cover_letter_file,a.job_key,j.detail_dir,j.rank_score "
        "FROM applications a LEFT JOIN jobs j ON a.job_key = j.key "
        "ORDER BY a.date DESC, a.id DESC"
    ).fetchall()
    c.close()

    statuses = sorted({r["status"] or "" for r in rows} - {""})
    status_opts = "".join(f'<option value="{e(s)}">{e(s)}</option>' for s in statuses)

    trs = []
    for r in rows:
        state = dossier_state(r["detail_dir"]) if r["job_key"] else "no"
        parts = []
        if state != "no":
            parts.append(dossier_cell(r["job_key"], state))
        cv = file_link(r["cv_file"])
        if cv:
            parts.append(f'<a href="{cv}" target="_blank">cv.tex</a>')
        cl = file_link(r["cover_letter_file"])
        if cl:
            parts.append(f'<a href="{cl}" target="_blank">cover.tex</a>')
        link_html = " &middot; ".join(parts) if parts else '<span class="muted">—</span>'
        status = r["status"] or ""
        ds = (
            f'data-company="{e(r["company"])}" data-role="{e(r["role"])}" '
            f'data-status="{e(status)}" data-fit="{e(r["fit_rating"])}" data-notes="{e(r["notes"])}" '
            f'data-date="{e(r["date"])}"'
        )
        trs.append(
            f'<tr {ds}>'
            f'<td>{e(r["date"])}</td>'
            f'<td>{e(r["company"])}</td>'
            f'<td>{e(r["role"])}</td>'
            f'<td><span class="badge st-{e(status)}">{e(status)}</span></td>'
            f'<td>{e(r["fit_rating"])}</td>'
            f'<td>{e(r["notes"], 110)}</td>'
            f'<td>{link_html}</td>'
            f'</tr>'
        )

    body = f"""
{nav('applications')}
<h1>Applications <span class="count" id="tbl-count">({len(rows)})</span></h1>
<div class="sub">Submitted / drafted applications, joined to their dossier where a job_key link exists.</div>
<div class="quickbar">
  <button class="ghost" onclick="resetFilters('tbl',['f-company','f-role','f-status','f-fit','f-notes'])">Reset filters</button>
  {REFRESH_CONTROLS}
</div>
<div class="tablewrap">
<table id="tbl">
<thead>
<tr class="headrow">
<th data-key="date">Date</th><th data-key="company">Company</th><th data-key="role">Role</th>
<th data-key="status">Status</th><th data-key="fit">Fit</th><th data-key="notes">Notes</th><th>Files</th>
</tr>
<tr class="filterrow">
<td></td>
<td><input id="f-company" placeholder="filter..."></td>
<td><input id="f-role" placeholder="filter..."></td>
<td><select id="f-status"><option value="">all</option>{status_opts}</select></td>
<td><input id="f-fit" placeholder="filter..."></td>
<td><input id="f-notes" placeholder="filter..."></td>
<td></td>
</tr>
</thead>
<tbody>{''.join(trs)}</tbody>
</table>
</div>
<script>
makeSortable('tbl');
setupFilters('tbl', [
  {{id:'f-company',col:'company',type:'text'}},
  {{id:'f-role',col:'role',type:'text'}},
  {{id:'f-status',col:'status',type:'select'}},
  {{id:'f-fit',col:'fit',type:'text'}},
  {{id:'f-notes',col:'notes',type:'text'}},
]);
setupRefresh();
</script>
"""
    return wrap("Applications", body + PANEL_HTML)


# --------------------------------------------------------------- dossier view

DOSSIER_CSS_INNER = """
.dwrap{max-width:880px;margin:0 auto}
.dwrap h1{font-size:26px;margin:4px 0 2px}
.dwrap .at{color:#8a94a3;font-weight:400;font-size:17px}
.dmeta{display:flex;gap:10px;align-items:center;margin:8px 0 14px;flex-wrap:wrap}
.dlinks{display:flex;gap:10px;margin-bottom:22px;flex-wrap:wrap}
.dlinks a{display:inline-block;padding:8px 14px;border-radius:7px;text-decoration:none;font-weight:600;font-size:13.5px}
.dlinks a.primary{background:#1d5f4f;color:#c8ffef}
.dlinks a.secondary{background:#171b21;border:1px solid #2a303a;color:#c7d0dc}
.dwrap h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:#5fc9b8;margin:28px 0 10px}
.dwrap .card{background:#12151a;border:1px solid #232830;border-radius:10px;padding:18px 22px}
.dwrap .spec{white-space:pre-wrap;font-size:15px;line-height:1.65;color:#c7ced8}
.dwrap .spec-h{font-weight:700;color:#e9ecf1;margin:14px 0 4px;font-size:15.5px}
.dwrap .spec hr{border:none;border-top:1px solid #2a303a;margin:16px 0}
.dwrap .qa{border-top:1px solid #232830;padding:16px 0}
.dwrap .qa:first-child{border-top:none}
.dwrap .q{font-weight:650;margin:0 0 8px;font-size:15px;color:#e9ecf1}
.dwrap .a{color:#c7ced8;margin:0;white-space:pre-wrap;font-size:14.5px;line-height:1.6}
.dwrap .cv p{font-size:14.5px}
.dwrap .cv ul{padding-left:20px}.dwrap .cv li{font-size:14px;color:#c7ced8;margin:6px 0}
.dwrap .cv b{color:#e9ecf1}
.dwrap ul{padding-left:20px}.dwrap li{font-size:14.5px;color:#c7ced8;margin:6px 0;line-height:1.5}
.dwrap .muted{color:#8a94a3}
.notefound{padding:20px;background:#241a1a;border:1px solid #4a2a2a;border-radius:10px;color:#e8b4b4}
"""

DOSSIER_CSS = f"<style>{DOSSIER_CSS_INNER}</style>"


def render_markdown_lite(text):
    """Light structure for raw ATS markdown: bold, headers, hr, collapse blank-line runs."""
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?m)^#{1,6}\s+(.+)$", r'<div class="spec-h">\1</div>', text)
    text = re.sub(r"(?m)^[\-_*]{3,}\s*$", "<hr>", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def parse_dossier_sections(raw):
    # drop the trailing authoring-notes HTML comment before it's mistaken for content
    idx = raw.find("FILL-IN NOTES for the skill:")
    if idx != -1:
        cut = raw.rfind("<!--", 0, idx)
        if cut != -1:
            raw = raw[:cut]

    h2s = list(re.finditer(r"<h2>(.*?)</h2>", raw, re.S))
    header = raw[: h2s[0].start()] if h2s else raw

    h1_m = re.search(r"<h1>(.*?)<small>at (.*?)</small></h1>", header, re.S)
    role, company = (h1_m.group(1).strip(), h1_m.group(2).strip()) if h1_m else ("", "")
    loc_m = re.search(r"</h1>\s*<p class=\"muted\">(.*?)</p>", header, re.S)
    location = loc_m.group(1).strip() if loc_m else ""
    apply_m = re.search(r'<a class="apply" href="(.*?)"', header)
    apply_url = apply_m.group(1) if apply_m else ""

    sections = {}
    for i, m in enumerate(h2s):
        title = m.group(1).strip()
        start = m.end()
        end = h2s[i + 1].start() if i + 1 < len(h2s) else len(raw)
        sections[title] = raw[start:end].strip()

    if "Job spec" in sections:
        sections["Job spec"] = render_markdown_lite(sections["Job spec"])
    if "CV" in sections:
        sections["CV"] = re.sub(r"font:13px/1\.5", "font:15px/1.7", sections["CV"])

    return {"role": role, "company": company, "location": location, "apply_url": apply_url, "sections": sections}


def render_dossier_html(detail_dir):
    dossier_path = os.path.join(ROOT, detail_dir, "dossier.html")
    raw = open(dossier_path, encoding="utf-8").read()
    d = parse_dossier_sections(raw)
    parts = []
    for title, body in d["sections"].items():
        parts.append(f"<h2>{e(title)}</h2>{body}")
    return d["role"], d["company"], d["location"], d["apply_url"], "".join(parts)


def render_posting_fallback(detail_dir):
    posting_path = os.path.join(ROOT, detail_dir, "job_posting.md")
    if os.path.isfile(posting_path):
        text = open(posting_path, encoding="utf-8").read()
        body = render_markdown_lite(html.escape(text))
        return (
            '<p class="muted">No dossier built yet for this role - showing the raw saved posting.</p>'
            f'<h2>Job spec</h2><div class="card spec">{body}</div>'
        )
    hydration_path = os.path.join(ROOT, detail_dir, "hydration.json")
    if os.path.isfile(hydration_path):
        d = json.load(open(hydration_path, encoding="utf-8"))
        rows = []
        for k in ("company_brief", "provisional_gate", "provisional_score", "salary", "salary_source", "cover_letter_required"):
            if d.get(k) not in (None, ""):
                rows.append(f"<li><b>{e(k.replace('_', ' ').title())}:</b> {e(d[k])}</li>")
        qs = d.get("questions") or []
        if qs:
            rows.append(f"<li><b>Form questions ({len(qs)}):</b> " + "; ".join(e(q, 80) for q in qs) + "</li>")
        return (
            '<p class="muted">Only a rank-stage hydration record exists - no dossier drafted yet.</p>'
            f'<h2>Hydration record</h2><div class="card"><ul>{"".join(rows) or "<li class=\'muted\'>No extra fields saved.</li>"}</ul></div>'
        )
    return '<div class="notefound">No artifacts saved on disk for this job yet.</div>'


def page_dossier(key, embed=False):
    # embed=True returns just the .dwrap content (+ scoped CSS), no <html>/nav, so the
    # table pages can fetch() it into the slide-over panel. embed=False is the standalone
    # full page (the no-JS fallback the dossier links point at).
    def shell(inner, title="Dossier"):
        if embed:
            return f"<style>{DOSSIER_CSS_INNER}</style>{inner}"
        return wrap(title, nav("jobs") + inner, extra_css=DOSSIER_CSS)

    if not key:
        return shell('<div class="dwrap"><div class="notefound">Missing ?key=</div></div>')

    c = db_ro()
    job = c.execute("SELECT * FROM jobs WHERE key=?", (key,)).fetchone()
    app = c.execute(
        "SELECT * FROM applications WHERE job_key=? ORDER BY id DESC LIMIT 1", (key,)
    ).fetchone()
    c.close()

    if not job:
        return shell(f'<div class="dwrap"><div class="notefound">No job found for key {e(key)}</div></div>')

    detail_dir = job["detail_dir"]
    has_dossier = bool(detail_dir and os.path.isfile(os.path.join(ROOT, detail_dir, "dossier.html")))

    if has_dossier:
        role, company, location, apply_url, sections_html = render_dossier_html(detail_dir)
        role = role or job["title"]
        company = company or job["company"]
        location = location or job["location"] or ""
    else:
        role, company, location, apply_url = job["title"], job["company"], job["location"] or "", job["url"] or ""
        sections_html = render_posting_fallback(detail_dir) if detail_dir else '<div class="notefound">No detail directory recorded for this job.</div>'

    status = job["status"] or ""
    score_badge = f'<span class="badge score-cell">score {e(job["rank_score"])}</span>' if job["rank_score"] is not None else ""
    salary_badge = f'<span class="badge salary-badge">{e(job["salary"])}</span>' if job["salary"] else ""
    verdict_block = f'<h2>Rank verdict</h2><div class="card"><p class="muted" style="white-space:pre-wrap">{e(job["rank_verdict"])}</p></div>' if job["rank_verdict"] else ""

    links = []
    if apply_url:
        links.append(f'<a class="primary" href="{e(apply_url)}" target="_blank" rel="noopener">Open posting / apply ↗</a>')
    if has_dossier:
        raw_url = f"/files/{urllib.parse.quote(os.path.join(detail_dir, 'dossier.html').replace(os.sep, '/'))}"
        links.append(f'<a class="secondary" href="{raw_url}" target="_blank">View raw dossier file</a>')
    if app and app["cv_file"]:
        lk = file_link(app["cv_file"])
        if lk:
            links.append(f'<a class="secondary" href="{lk}" target="_blank">CV (.tex)</a>')
    if app and app["cover_letter_file"]:
        lk = file_link(app["cover_letter_file"])
        if lk:
            links.append(f'<a class="secondary" href="{lk}" target="_blank">Cover letter (.tex)</a>')

    app_block = ""
    if app:
        app_block = (
            "<h2>Application record</h2><div class=\"card\"><ul>"
            f'<li><b>Status:</b> {e(app["status"])}</li>'
            f'<li><b>Date:</b> {e(app["date"])}</li>'
            + (f'<li><b>Fit rating:</b> {e(app["fit_rating"])}</li>' if app["fit_rating"] else "")
            + (f'<li><b>Notes:</b> {e(app["notes"])}</li>' if app["notes"] else "")
            + "</ul></div>"
        )

    inner = f"""
<div class="dwrap">
  <h1>{e(role)} <span class="at">at {e(company)}</span></h1>
  <div class="dmeta">
    <span class="badge st-{e(status)}">{e(status)}</span>
    {score_badge}
    {salary_badge}
    <span class="muted">{e(location)}</span>
  </div>
  <div class="dlinks">{''.join(links)}</div>
  {app_block}
  {verdict_block}
  {sections_html}
</div>
"""
    return shell(inner, f"{role} · {company}")


def wrap(title, body, extra_css=""):
    return (f"<!doctype html><html><head><meta charset='utf-8'>"
            f"<title>{e(title)} · job dashboard</title>{CSS}{extra_css}{FILTER_JS}</head>"
            f"<body>{body}</body></html>")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # quiet

    def _send_html(self, content, status=200):
        b = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)

        if path in ("/", "/jobs"):
            self._send_html(page_jobs())
        elif path == "/applications":
            self._send_html(page_applications())
        elif path == "/dossier":
            qs = urllib.parse.parse_qs(parsed.query)
            embed = (qs.get("embed") or ["0"])[0] == "1"
            self._send_html(page_dossier((qs.get("key") or [None])[0], embed=embed))
        elif path.startswith("/files/"):
            self._serve_file(path[len("/files/"):])
        else:
            self._send_html("<h1>404</h1>", status=404)

    def _serve_file(self, rel_path):
        abs_path = os.path.normcase(os.path.normpath(os.path.join(ROOT, rel_path)))
        allowed = any(
            abs_path == root or abs_path.startswith(root + os.sep)
            for root in STATIC_ROOTS
        )
        if not allowed or not os.path.isfile(abs_path):
            self._send_html("<h1>404</h1>", status=404)
            return
        ext = os.path.splitext(abs_path)[1].lower()
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".md": "text/plain; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".tex": "text/plain; charset=utf-8",
            ".pdf": "application/pdf",
        }.get(ext, "application/octet-stream")
        with open(abs_path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8787)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"Dashboard (read-only) at http://127.0.0.1:{a.port}/jobs")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
