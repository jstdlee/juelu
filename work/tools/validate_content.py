#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate all 20 chapter JSON files for 觉路."""
import json, glob, os, sys, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = sorted(glob.glob(os.path.join(ROOT, "content", "v*", "*.json")))
EXPECTED_IDS = ([f"v1c{c}" for c in range(1,8)] + [f"v2c{c}" for c in range(1,5)] + [f"v3c{c}" for c in range(1,5)] + [f"v4c{c}" for c in range(1,6)] + [f"v5c{c}" for c in range(1,6)])

errors = []
warnings = []
flags = {}
cards = {}
terms = {}

def err(ch, msg): errors.append(f"[{ch}] {msg}")
def warn(ch, msg): warnings.append(f"[{ch}] {msg}")

def count_lines(d):
    n = 0
    for node in d.get("nodes", {}).values():
        n += len(node.get("lines", []))
        if "choice" in node:
            for o in node["choice"].get("options", []):
                n += len(o.get("reply", []))
    return n

if len(FILES) != len(EXPECTED_IDS):
    err("global", f"expected {len(EXPECTED_IDS)} files, got {len(FILES)}")

for f in FILES:
    cid = os.path.splitext(os.path.basename(f))[0]
    try:
        d = json.load(open(f, encoding="utf-8"))
    except Exception as e:
        err(cid, f"JSON parse error: {e}")
        continue
    for k in ["id","volume","volumeTitle","title","stage","minutes","summary","start","nodes","endings","terms","cards","quiz"]:
        if k not in d: err(cid, f"missing top-level field {k}")
    if d.get("id") != cid: err(cid, f"id mismatch: {d.get('id')}")
    if d.get("stage") not in ("闻","思","修"): err(cid, f"bad stage {d.get('stage')}")
    if not isinstance(d.get("minutes"), int) or not (8 <= d["minutes"] <= 20): warn(cid, f"minutes={d.get('minutes')}")

    nodes = d.get("nodes", {})
    if d.get("start") not in nodes: err(cid, "start node missing")
    # graph checks
    reachable = set()
    stack = [d.get("start")]
    while stack:
        nid = stack.pop()
        if nid in reachable or nid not in nodes: continue
        reachable.add(nid)
        node = nodes[nid]
        if "choice" in node:
            go = node["choice"].get("go")
            if go not in nodes: err(cid, f"choice.go missing: {nid}->{go}")
            else: stack.append(go)
        elif node.get("end"):
            pass
        else:
            go = node.get("go")
            if go not in nodes: err(cid, f"go missing: {nid}->{go}")
            else: stack.append(go)
    if reachable != set(nodes):
        err(cid, f"unreachable nodes: {sorted(set(nodes)-reachable)}")
    ends = [n for n in nodes if nodes[n].get("end")]
    if len(ends) != 1: warn(cid, f"end nodes: {ends}")
    for nid, node in nodes.items():
        if node.get("end"):
            if "reflect" not in node: err(cid, f"end node {nid} missing reflect")
        elif "choice" not in node and "go" not in node:
            err(cid, f"node {nid} has no go/choice/end")
        # lines
        for l in node.get("lines", []):
            keys = set(l.keys())
            known = {"n","s","t","me","quote","term","know","ifFlag","persp","note"}
            if not keys & known: err(cid, f"unknown line shape {l}")
            if "know" in l:
                if l["know"] not in {c["id"] for c in d.get("cards", [])}:
                    err(cid, f"know id not in chapter cards: {l['know']}")
            if "persp" in l:
                p = l["persp"]
                vs = p.get("views", [])
                if not (2 <= len(vs) <= 3): err(cid, f"persp views={len(vs)}")
                for v in vs:
                    if not (v.get("who") and v.get("text") and v.get("src")):
                        err(cid, f"persp view missing fields: {v}")
                if not p.get("note"): warn(cid, "persp missing note")
            if "quote" in l:
                q = l["quote"]
                if not (q.get("text") and q.get("source", {}).get("text")):
                    err(cid, f"quote missing text/source: {l}")
        # choice
        if "choice" in node:
            c = node["choice"]
            opts = c.get("options", [])
            if not (2 <= len(opts) <= 4): err(cid, f"choice options={len(opts)} at {nid}")
            for o in opts:
                if not (o.get("t") and o.get("flag") and "reply" in o):
                    err(cid, f"choice option missing fields at {nid}: {o}")
                fl = o.get("flag")
                if fl:
                    if fl in flags and flags[fl] != cid:
                        err(cid, f"flag collision {fl} with {flags[fl]}")
                    flags[fl] = cid
                for r in o.get("reply", []):
                    if "know" in r and r["know"] not in {c["id"] for c in d.get("cards", [])}:
                        err(cid, f"reply know not in cards: {r['know']}")

    # cards
    if not (2 <= len(d.get("cards", [])) <= 9): warn(cid, f"cards={len(d.get('cards',[]))}")
    for c in d.get("cards", []):
        cidk = c.get("id")
        if not cidk: err(cid, "card missing id"); continue
        if cidk in cards and cards[cidk] != cid:
            err(cid, f"card id collision {cidk} with {cards[cidk]}")
        cards[cidk] = cid
        if c.get("type") not in ("concept","contrast","parable","person","sutra"):
            err(cid, f"bad card type {c.get('type')} ({cidk})")
        if not c.get("title") or not c.get("text"): err(cid, f"card missing title/text {cidk}")
        if not c.get("sources"): err(cid, f"card missing sources {cidk}")
        if c.get("type") == "contrast" and not c.get("rows"):
            err(cid, f"contrast card missing rows {cidk}")
    # terms
    for t in d.get("terms", []):
        tid = t.get("id")
        if not tid: err(cid, "term missing id"); continue
        terms.setdefault(tid, []).append(cid)
        if not (t.get("zh") and t.get("pali") and t.get("def")):
            err(cid, f"term missing fields {tid}")
    # quiz
    if len(d.get("quiz", [])) != 3: warn(cid, f"quiz={len(d.get('quiz',[]))}")
    for q in d.get("quiz", []):
        if len(q.get("opts", [])) != 3: err(cid, f"quiz opts != 3: {q.get('q')}")
        if q.get("answer") not in (0,1,2): err(cid, f"quiz answer bad: {q.get('q')}")
        if not q.get("why"): err(cid, f"quiz missing why: {q.get('q')}")
    # endings
    if not d.get("endings"): err(cid, "no endings")
    else:
        if "ifFlag" in d["endings"][-1]: err(cid, "last ending must be unconditional default")
        for e in d["endings"]:
            if e.get("ifFlag") and e["ifFlag"] not in flags:
                # flag may be defined later in another file; collect after
                pass
            if not (e.get("title") and e.get("text")): err(cid, "ending missing title/text")

    # style checks
    blob = json.dumps(d, ensure_ascii=False)
    for bad in ["满级佛", "打怪升级", "通关"]:
        if bad in blob: err(cid, f"banned phrase: {bad}")
    if re.search(r"(?<!「)佛教认为", blob): warn(cid, "phrase 佛教认为 (check context)")
    if count_lines(d) < 45: warn(cid, f"line count low: {count_lines(d)}")

# ending flags must exist globally
for f in FILES:
    cid = os.path.splitext(os.path.basename(f))[0]
    try: d = json.load(open(f, encoding="utf-8"))
    except Exception: continue
    for e in d.get("endings", []):
        if e.get("ifFlag") and e["ifFlag"] not in flags:
            err(cid, f"ending ifFlag undefined: {e['ifFlag']}")

dups = {k: v for k, v in terms.items() if len(v) > 1}
if dups: warnings.append(f"[terms] duplicate ids across chapters (will merge): {dups}")

print(f"files={len(FILES)} cards={len(cards)} terms={len(terms)} flags={len(flags)}")
print(f"errors={len(errors)} warnings={len(warnings)}")
for e in errors: print("ERROR", e)
for w in warnings: print("WARN ", w)
sys.exit(1 if errors else 0)
