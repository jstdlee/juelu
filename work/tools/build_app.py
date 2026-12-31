#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the single-file 觉路 app from chapter JSON files + template."""
import json, glob, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONTENT = os.path.join(ROOT, "work", "content")
TEMPLATE = os.path.join(ROOT, "work", "app", "template.html")
OUT = os.path.join(ROOT, "outputs", "juelu.html")

def load_chapters():
    files = sorted(glob.glob(os.path.join(CONTENT, "v*", "*.json")))
    chapters = {}
    terms = {}
    cards = {}
    for f in files:
        d = json.load(open(f, encoding="utf-8"))
        cid = d["id"]
        chapters[cid] = d
        for t in d.get("terms", []):
            tid = t["id"]
            if tid in terms:
                # keep the longer definition
                if len(t.get("def", "")) > len(terms[tid].get("def", "")):
                    terms[tid] = t
            else:
                terms[tid] = t
        for c in d.get("cards", []):
            cards[c["id"]] = c
    return chapters, terms, cards

def main():
    chapters, terms, cards = load_chapters()
    order = sorted(chapters.keys(), key=lambda x: (int(x[1]), int(x[3])))
    assert len(order) == 20, f"expected 20 chapters, got {len(order)}"
    data = {
        "CHAPTERS": chapters,
        "ORDER": order,
        "TERMS": terms,
        "KNOWLEDGE": cards,
    }
    html = open(TEMPLATE, encoding="utf-8").read()
    for key, val in data.items():
        blob = json.dumps(val, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        token = f"/*__{key}__*/"
        idx = html.find(token)
        assert idx != -1, f"token missing: {token}"
        # replace token plus the following empty literal ({ } or [ ])
        m = re.match(r"\{\}|\[\]", html[idx + len(token):])
        assert m, f"literal after token missing: {key}"
        html = html[:idx] + blob + html[idx + len(token) + m.end():]
    open(OUT, "w", encoding="utf-8").write(html)
    print(f"built {OUT}: {len(html)//1024} KB, chapters={len(chapters)}, cards={len(cards)}, terms={len(terms)}")

if __name__ == "__main__":
    main()
