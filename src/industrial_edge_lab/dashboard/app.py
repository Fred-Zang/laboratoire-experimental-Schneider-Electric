"""Dashboard P08 en lecture seule : trois sources indépendantes, état dégradé explicite.

CLI: uvicorn industrial_edge_lab.dashboard.app:app --host 0.0.0.0 --port 8000
Aucune route de commande OT ni lecture des jetons de synchronisation.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from industrial_edge_lab.common.http import open_http
from industrial_edge_lab.dashboard.aggregate import summarize

app = FastAPI(title="Industrial Edge AI Lab — Dashboard", version="0.8.0")


def remote_json(base: str, path: str, timeout: float = 1.0):
    """Interroge une API locale bornée, sans transmettre de données sensibles."""
    with open_http(base.rstrip("/") + path, timeout=timeout) as response:
        return json.load(response)


def local_backlog(file: str) -> dict:
    """Lit l'outbox existante en mode SQLite strictement read-only."""
    path = Path(file)
    if not path.is_file():
        raise FileNotFoundError("Outbox encore absente")
    with sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True, timeout=1) as db:
        total, acked, attempts = db.execute(
            "SELECT COUNT(*), COALESCE(SUM(acked),0), COALESCE(SUM(attempts),0) FROM outbox"
        ).fetchone()
    return {"total": total, "acked": acked, "pending": total - acked, "attempts": attempts}


def snapshot() -> dict:
    """Isolation des pannes : le dashboard continue si une API centrale est arrêtée."""
    started = time.monotonic()
    fleet_url = os.getenv("DASH_FLEET_URL", "http://127.0.0.1:8003")
    edge_url = os.getenv("DASH_EDGE_URL", "http://127.0.0.1:8002")
    sources: dict[str, str] = {}
    results: dict[str, object] = {}
    for key, source, endpoint in (
        ("fleet", fleet_url, "/nodes"),
        ("edge", edge_url, "/events?limit=30"),
        ("audit", fleet_url, "/audit?limit=12"),
    ):
        try:
            results[key] = remote_json(source, endpoint)
            sources[key] = "ok"
        except (OSError, HTTPError, URLError, ValueError, TimeoutError, json.JSONDecodeError):
            results[key] = []
            sources[key] = "unavailable"
    try:
        backlog = local_backlog(os.getenv("DASH_OUTBOX_FILE", "data/sync-edge/outbox.sqlite"))
        sources["outbox"] = "ok"
    except (OSError, sqlite3.Error):
        backlog = None
        sources["outbox"] = "unavailable"
    nodes = results["fleet"] if isinstance(results["fleet"], list) else []
    events = results["edge"] if isinstance(results["edge"], list) else []
    summary = summarize(nodes, events, backlog)
    return {
        "status": "ok" if all(s == "ok" for s in sources.values()) else "degraded",
        "sources": sources,
        "nodes": nodes[:100],
        "audit": results["audit"][:12] if isinstance(results["audit"], list) else [],
        "summary": summary,
        "latency_ms": round((time.monotonic() - started) * 1000, 1),
        "actions_enabled": False,
    }


@app.get("/health")
def health():
    """Liveness du dashboard ; ne dépend pas de la disponibilité du Control Plane."""
    return {"status": "ok", "component": "dashboard"}


@app.get("/ready")
def ready():
    """Expose explicitement les sources dégradées sans empêcher l'affichage."""
    result = snapshot()
    return {"status": result["status"], "sources": result["sources"]}


@app.get("/api/snapshot")
def api_snapshot():
    """Retourne une vue sans secrets ni mutations."""
    return snapshot()


@app.get("/", response_class=HTMLResponse)
def home():
    """Interface entièrement statique, avec insertion sûre via textContent."""
    return HTML


HTML = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Industrial Edge AI Lab · P08</title>
<style>body{font:15px system-ui,sans-serif;max-width:1100px;margin:32px auto;padding:0 16px;background:#111923;color:#e5eaf0}
h1{font-size:1.7rem}a{color:#8bd0fc}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.card,.panel{background:#1c2937;padding:16px;border:1px solid #344456;border-radius:10px;margin-bottom:16px}
.num{font-size:2rem;font-weight:700}table{border-collapse:collapse;width:100%;font-size:.85rem}td,th{padding:8px;border-bottom:1px solid #394655;text-align:left;word-break:break-word}
input{padding:9px;border-radius:7px;border:1px solid #607287;background:#142131;color:white;width:min(100%,340px)}
.good{color:#95e7b1}.bad{color:#ffb59b}small{color:#a8b7c9}</style></head>
<body><h1>Industrial Edge AI Lab — P08</h1><p>Supervision locale en lecture seule · actualisation toutes les 5 s</p>
<p id="state" aria-live="polite">Chargement…</p><div class="cards" id="metrics"></div>
<section class="panel"><h2>Flotte Edge</h2><div id="fleet"></div></section>
<section class="panel"><h2>Événements et corrélation</h2><label>Filtrer <input id="filter" placeholder="Machine, statut ou identifiant"></label><div id="events"></div></section>
<section class="panel"><h2>Journal d'audit</h2><div id="audit"></div></section>
<small>Les anomalies sont simulées. Aucune commande industrielle n'est exposée.</small>
<script>
'use strict';let last=[];
function cell(row, value, tag='td'){const x=document.createElement(tag);x.textContent=String(value??'—');row.appendChild(x)}
function table(target, entries, fields){const dest=document.getElementById(target);dest.replaceChildren();const t=document.createElement('table');
const h=document.createElement('tr');for(const f of fields)cell(h,f,'th');t.appendChild(h);
for(const e of entries){const r=document.createElement('tr');for(const f of fields)cell(r,e[f]);t.appendChild(r)}dest.appendChild(t)}
function renderEvents(){const q=document.getElementById('filter').value.toLowerCase();table('events',last.filter(x=>JSON.stringify(x).toLowerCase().includes(q)),['machine_id','status','sequence','correlation_id'])}
async function update(){try{const r=await fetch('/api/snapshot',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const d=await r.json();
const st=document.getElementById('state');st.textContent='État : '+d.status+' · Sources : '+JSON.stringify(d.sources)+' · latence '+d.latency_ms+' ms';st.className=d.status==='ok'?'good':'bad';
const m=d.summary;const cards=[['Nœuds',m.fleet_total],['Online',m.fleet_online],['Convergents',m.fleet_converged],['Alertes échantillon',m.sample_alerts],['Backlog',m.outbox.pending]];
const box=document.getElementById('metrics');box.replaceChildren();for(const [title,value] of cards){const e=document.createElement('div');e.className='card';const name=document.createElement('div');name.textContent=title;const num=document.createElement('div');num.className='num';num.textContent=String(value);e.append(name,num);box.appendChild(e)}
table('fleet',d.nodes,['node_id','online','desired_version','actual_version','converged']);last=m.events;renderEvents();table('audit',d.audit,['kind','node_id','created_at']);
}catch(error){const st=document.getElementById('state');st.textContent='Dashboard indisponible : '+error.message;st.className='bad'}}
document.getElementById('filter').addEventListener('input',renderEvents);update();setInterval(update,5000);
</script></body></html>"""
