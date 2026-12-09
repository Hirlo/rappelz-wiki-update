#!/usr/bin/env python3
"""
Script 47 : Publie les 396 fiches PNJ sur Fandom :
- Vérifie les collisions de titres par lots de 50.
- Sur une page inexistante : crée la fiche {{#invoke:PNJ|fiche|<Nom>}} + [[Catégorie:PNJ]].
- Sur une page existante : ajoute/met à jour le bloc <!-- FICHE_PNJ_DEBUT -->...<!-- FICHE_PNJ_FIN --> sans écraser le contenu existant.
"""

import argparse
import importlib.util
import json
import os
import pathlib
import re
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def get_wiki():
    spec = importlib.util.spec_from_file_location("u", ROOT / "scripts" / "35_extract_and_upload_equip_icons.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.load_env(ROOT / ".env")
    wiki = mod.WikiUploader()
    wiki.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    return wiki


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilots", action="store_true", help="Publie uniquement les 3 pages pilotes et vérifie le rendu")
    args = parser.parse_args()

    fiches = json.loads((DATA_DIR / "npc_details.json").read_text(encoding="utf-8"))
    if args.pilots:
        target_names = {"Justice", "Guide Canopus", "Famille Nostra"}
        fiches = [f for f in fiches if f["page_title"] in target_names]

    wiki = get_wiki()
    tok = wiki.get({"action": "query", "meta": "tokens", "type": "csrf"})["query"]["tokens"]["csrftoken"]

    # Récupérer l'état existant de toutes les pages par lots de 50
    existing = {}
    titles = [f["page_title"] for f in fiches]
    for i in range(0, len(titles), 50):
        batch = titles[i : i + 50]
        r = wiki.get({
            "action": "query",
            "titles": "|".join(batch),
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
        })
        for p in r["query"]["pages"].values():
            if "missing" not in p:
                existing[p["title"]] = p["revisions"][0]["slots"]["main"]["*"]

    print(f"Fiches à traiter : {len(fiches)} (déjà existantes sur le wiki : {len(existing)})")
    if existing:
        print("  Collisions existantes :", sorted(existing.keys())[:25])

    ok = 0
    err = 0
    for idx, f in enumerate(fiches, 1):
        pt = f["page_title"]
        invoke_call = f"{{{{#invoke:PNJ|fiche|{pt}}}}}"
        cur = existing.get(pt)

        if cur is None:
            text = f"{invoke_call}\n\n[[Catégorie:PNJ]]\n"
        else:
            block = f"<!-- FICHE_PNJ_DEBUT -->\n== Fiche PNJ ==\n{invoke_call}\n<!-- FICHE_PNJ_FIN -->"
            if "<!-- FICHE_PNJ_DEBUT -->" in cur:
                text = re.sub(r"<!-- FICHE_PNJ_DEBUT -->.*?<!-- FICHE_PNJ_FIN -->", lambda _: block, cur, flags=re.S)
            elif invoke_call in cur:
                continue
            else:
                m = re.search(r"\n?\[\[Catégorie:", cur)
                if m:
                    text = cur[:m.start()].rstrip() + "\n\n" + block + "\n\n" + cur[m.start():].lstrip("\n")
                else:
                    text = cur.rstrip() + "\n\n" + block + "\n"
            if "[[Catégorie:PNJ]]" not in text:
                text = text.rstrip() + "\n[[Catégorie:PNJ]]\n"

        if cur == text:
            ok += 1
            continue

        res = None
        st = None
        for attempt in range(8):
            res = wiki.post_form({
                "action": "edit",
                "title": pt,
                "text": text,
                "summary": "Fiche PNJ (localisation, quêtes, boutique, dialogues)",
                "token": tok,
                "bot": "1",
            })
            err_code = res.get("error", {}).get("code")
            if err_code == "ratelimited":
                wait_s = 25 + attempt * 10
                print(f"  [rate-limit] pause {wait_s}s avant retry pour {pt}...", flush=True)
                time.sleep(wait_s)
                continue
            st = res.get("edit", {}).get("result")
            break

        if st == "Success":
            ok += 1
        else:
            err += 1
            print(f"  ERR {pt}: {res}", flush=True)

        if idx % 25 == 0 or args.pilots:
            print(f"  [{idx}/{len(fiches)}] {pt} -> {st} (ok={ok}, err={err})", flush=True)
        if not args.pilots:
            time.sleep(1.2)

    print(f"\nTerminé : {ok} OK, {err} erreurs.")

    if args.pilots:
        for f in fiches:
            pt = f["page_title"]
            p = wiki.get({"action": "parse", "page": pt, "prop": "text"})
            html = p["parse"]["text"]["*"]
            print(f"  Verify {pt:18s} : len={len(html):5d}, scribunto_err={'scribunto-error' in html}")


if __name__ == "__main__":
    main()
