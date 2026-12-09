#!/usr/bin/env python3
"""Build the public read-only EVA tracker (GitHub Pages) from the admin page + a DB dump.
Usage: build_public.py <admin index.html> <dbdump dir> <out dir>
"""
import json, os, sys, re, glob, datetime

src, dump, out = sys.argv[1], sys.argv[2], sys.argv[3]
SITE = "https://mvnzh.github.io/eva-tracker/"
LABEL = "Groupe"

html = open(src, encoding="utf-8").read()

def load(coll):
    d = {}
    for f in sorted(glob.glob(os.path.join(dump, coll, "*.json"))):
        d[os.path.splitext(os.path.basename(f))[0]] = json.load(open(f, encoding="utf-8"))
    return d

players = load("players")
matches = load("matches")
event = load("event")
# hidden players are dropped entirely from the public data
hidden = {p["name"] for p in players.values() if p.get("hidden")}
players = {k: v for k, v in players.items() if not v.get("hidden")}
for m in matches.values():
    m["lavg"] = (sum(float(p.get("score") or 0) for p in m["players"]) / len(m["players"])) if m["players"] else 0  # moyenne du match avec TOUS les joueurs, masqués inclus
    m["players"] = [p for p in m["players"] if p["name"] not in hidden]
data = {"players": players, "matches": matches, "event": event,
        "updated": datetime.datetime.now().strftime("%d/%m/%Y")}

def rep(a, b, count=1):
    global html
    n = html.count(a)
    assert n >= count, (n, a[:80])
    html = html.replace(a, b)

# 1. read-only data source instead of the Claude database
rep("async function start(){\n", """async function start(){
  if(window.EVA_DATA){const D=window.EVA_DATA;
    state.rawMatches=Object.entries(D.matches).map(([id,x])=>normMatch({id,data:()=>x})).filter(Boolean);
    const o={};for(const [id,x] of Object.entries(D.players))o[id]={name:String(x.name),cohesion:!!x.cohesion,estimate:typeof x.estimate==="number"?x.estimate:undefined,aliases:Array.isArray(x.aliases)?x.aliases.map(String):[],hidden:!!x.hidden,rodage:!!x.rodage,skin:typeof x.skin==="string"?x.skin:undefined,emblem:typeof x.emblem==="string"?x.emblem:undefined,card:typeof x.card==="string"?x.card:undefined,coach:x.coach&&typeof x.coach.t==="string"?{s:String(x.coach.s||""),t:String(x.coach.t),p:String(x.coach.p||"")}:undefined};
    state.players=o;const ev=D.event&&D.event[EVENT.id];if(ev)state.evTeams={m1:ev.m1&&{A:(ev.m1.A||[]).map(String),B:(ev.m1.B||[]).map(String)},m2:ev.m2&&{A:(ev.m2.A||[]).map(String),B:(ev.m2.B||[]).map(String)}};state.loaded.m=state.loaded.p=true;state.canEdit=false;render();return;}
""")
# 1b. public page opens on all players
# (default view is already "Tous les joueurs")
# 2. group label
rep(">SNAIC<", f">{LABEL}<")
html = html.replace("SNAIC", LABEL)  # any remaining mention (filters panel, admin form)
# 3. no admin tab, no import
html = re.sub(r'\n\s*<a href="#gerer"[^\n]*</a>', "", html)
# 4. show update date
rep('mt.title=C.N?"Dernière session : "+C.sessions[C.N-1].label:"Aucun match enregistré";',
    'mt.title=C.N?"Mis à jour le "+(window.EVA_DATA?window.EVA_DATA.updated:"")+" · dernière session : "+C.sessions[C.N-1].label:"Aucun match enregistré";')

title = re.search(r"<title>(.*?)</title>", html).group(1)
GC_CODE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"gc_code.txt")).read().strip() if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),"gc_code.txt")) else ""
head = f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow">
<meta name="theme-color" content="#0B1020">
<meta name="description" content="Classement, sessions et évolution des joueurs EVA Battle Arena.">
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="Classement, sessions et évolution des joueurs. Mis à jour le {data['updated']}.">
<meta property="og:url" content="{SITE}">
<meta property="og:image" content="{SITE}preview.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230B1020'/%3E%3Cpath d='M9 24V14M16 24V8M23 24V17' stroke='%23F2C14E' stroke-width='3' stroke-linecap='round'/%3E%3C/svg%3E">
<style>:root{{padding:env(safe-area-inset-top,0px) 0 env(safe-area-inset-bottom,0px)}}body{{margin:0;font:14px/1.45 system-ui,sans-serif}}img{{max-width:100%}}[hidden]{{display:none!important}}</style>
<script>window.EVA_GC={json.dumps(GC_CODE)};</script>
<script>window.EVA_DATA={json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")};</script>
</head>
<body>
"""
os.makedirs(out, exist_ok=True)
open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(head + html + "\n</body>\n</html>\n")
open(os.path.join(out, ".nojekyll"), "w").write("")
print("built", len(matches), "matches,", len(players), "players, hidden:", sorted(hidden))
