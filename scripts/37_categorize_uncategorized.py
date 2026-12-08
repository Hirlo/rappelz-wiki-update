#!/usr/bin/env python3
"""
37_categorize_uncategorized.py
Fetches pages from Special:Uncategorizedpages (main namespace), classifies them
conservatively by template/content/title, and appends the appropriate [[Catégorie:...]]
when --apply is passed.
"""
import argparse
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

p35 = import_module("35_extract_and_upload_equip_icons")

BASE_DIR = Path(__file__).resolve().parent.parent


def classify_page(title: str, wt: str) -> list[str]:
    low_t = title.lower()
    low_w = wt.lower()
    if wt.lstrip().upper().startswith("#REDIRECT"):
        return []
    if "[[catégorie:" in low_w or "[[category:" in low_w:
        return []
    if "{{compétence familier" in low_w or "compétence de familier" in low_w or "unité :" in low_t or "éveil de défense" in low_t or "éveil d'attaque" in low_t or "stimulation :" in low_t or low_t.startswith("carte "):
        return ["Catégorie:Compétence", "Catégorie:Créatures"]
    if "{{#invoke:compétences" in low_w or "{{compétence/" in low_w:
        return ["Catégorie:Compétence"]
    if "{{#invoke:équipements|armes" in low_w or any(k in low_t for k in ("épée", "hache", "masse", "lance", "bâton", "dague", "arc", "arbalète")):
        return ["Catégorie:Armes", "Catégorie:Équipements"]
    if "{{#invoke:équipements|armures" in low_w or any(k in low_t for k in ("armure", "bouclier", "casque", "gant", "botte", "ceinture", "cape")):
        return ["Catégorie:Armures", "Catégorie:Équipements"]
    if "{{#invoke:équipements|accessoires" in low_w or any(k in low_t for k in ("bague", "boucle", "collier")):
        return ["Catégorie:Accessoires", "Catégorie:Équipements"]
    if "quête" in low_t or "pnj" in low_w:
        return ["Catégorie:Quêtes"]
    if "donjon" in low_t or "boss" in low_t:
        return ["Catégorie:Lieux"]
    if any(k in low_w for k in ("créature", "familier", "évolution", "stadage", "apprivoisement")):
        return ["Catégorie:Créatures"]
    return ["Catégorie:Guide"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--delay", type=float, default=1.2)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    p35.load_env(BASE_DIR / ".env")
    wiki = p35.WikiUploader()

    # Fetch all uncategorized main-ns pages
    titles = []
    qpoffset = None
    while True:
        params = {"action": "query", "list": "querypage", "qppage": "Uncategorizedpages", "qplimit": 500}
        if qpoffset is not None:
            params["qpoffset"] = qpoffset
        d = wiki.get(params)
        for r in d.get("query", {}).get("querypage", {}).get("results", []):
            if r.get("ns", 0) == 0:
                titles.append(r["title"])
        if "continue" in d and "qpoffset" in d["continue"]:
            qpoffset = d["continue"]["qpoffset"]
        else:
            break

    print(f"Found {len(titles)} uncategorized main-namespace pages.", flush=True)
    if args.limit > 0:
        titles = titles[: args.limit]

    # Fetch wikitext in batches of 50
    plan = []
    for i in range(0, len(titles), 50):
        batch = titles[i : i + 50]
        d = wiki.get({"action": "query", "titles": "|".join(batch), "prop": "revisions", "rvprop": "content"})
        for p in d.get("query", {}).get("pages", {}).values():
            if "missing" in p or "revisions" not in p:
                continue
            t = p["title"]
            wt = p["revisions"][0]["*"]
            cats = classify_page(t, wt)
            if cats:
                plan.append((t, wt, cats))

    print(f"Ready to categorize {len(plan)} pages.", flush=True)
    if not args.apply:
        for t, _, cats in plan[:20]:
            print(f"  [PLAN] {t:42s} -> {cats}")
        return

    csrf = wiki.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    ok = err = 0
    for idx, (t, wt, cats) in enumerate(plan, 1):
        cat_block = "\n".join(f"[[{c}]]" for c in cats)
        new_wt = wt.rstrip() + "\n\n" + cat_block + "\n"
        for attempt in range(5):
            r = wiki.post_form({
                "action": "edit",
                "title": t,
                "text": new_wt,
                "summary": f"Catégorisation automatique ({', '.join(cats)})",
                "bot": 1,
                "token": csrf,
            })
            if r.get("edit", {}).get("result") == "Success":
                ok += 1
                break
            code = r.get("error", {}).get("code", "")
            if code == "ratelimited":
                time.sleep(25 * (attempt + 1))
                continue
            err += 1
            print(f"  [ERR] {t}: {r}", flush=True)
            break
        if idx % 25 == 0 or idx == len(plan):
            print(f"  Progress: {idx}/{len(plan)} (ok={ok}, err={err})", flush=True)
        time.sleep(args.delay)

    print(f"Done! Categorized={ok}, Errors={err}", flush=True)


if __name__ == "__main__":
    main()
