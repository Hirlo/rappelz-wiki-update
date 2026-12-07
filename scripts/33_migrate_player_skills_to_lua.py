#!/usr/bin/env python3
"""
Migre les 42 pages de classes (`--type arbres`) et les 610 pages de compétences personnages (`--type fiches`)
vers `Module:Compétences` (`{{#invoke:Compétences|arbre}}` et `{{#invoke:Compétences|fiche}}`).

Dry-run par défaut ; passer --apply pour exécuter sur Fandom.
"""

import argparse
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

pub = import_module("09_publish_wiki")

BASE_DIR = Path(__file__).resolve().parent.parent
ARBRES_DIR = BASE_DIR / "output/personnages/arbres"
MODELES_DIR = BASE_DIR / "output/personnages/modeles"


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def replace_arbre_block(raw_text: str) -> str:
    """Replace {{Arbre de compétence ... }} block with {{#invoke:Compétences|arbre}}."""
    pat = re.compile(r"\{\{\s*Arbre de compétence\b.*?\}\}", flags=re.I | re.S)
    if pat.search(raw_text):
        return pat.sub("{{#invoke:Compétences|arbre}}", raw_text, count=1)
    if "{{#invoke:Compétences|arbre}}" in raw_text:
        return raw_text
    return raw_text.rstrip() + "\n\n{{#invoke:Compétences|arbre}}\n"


def main():
    parser = argparse.ArgumentParser(description="Migrate 42 class trees & 610 player skill pages to Module:Compétences")
    parser.add_argument("--type", choices=["arbres", "fiches"], required=True)
    parser.add_argument("--only", type=str, default="", help="Comma-separated page titles")
    parser.add_argument("--apply", action="store_true", help="Apply edits on Fandom")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between edits")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    client = pub.MediaWikiClient(pub.API_URL)
    if args.apply:
        client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    else:
        print("=== DRY-RUN MODE (pass --apply to execute) ===")

    if args.type == "arbres":
        all_titles = sorted(p.stem for p in ARBRES_DIR.glob("*.wiki"))
    else:
        all_titles = sorted(p.stem for p in MODELES_DIR.glob("*.wiki"))

    if args.only:
        wanted = {x.strip().lower() for x in args.only.split(",") if x.strip()}
        targets = [t for t in all_titles if t.lower() in wanted]
    else:
        targets = all_titles

    # Fetch live contents in batches
    live = {}
    for i in range(0, len(targets), 40):
        batch = targets[i:i + 40]
        res = client.get({"action": "query", "prop": "revisions", "rvprop": "content", "titles": "|".join(batch)})
        for p in res.get("query", {}).get("pages", {}).values():
            if "missing" not in p:
                live[p["title"]] = p["revisions"][0]["*"]

    print(f"Cibles ({args.type}) trouvées sur le wiki : {len(live)}/{len(targets)}")

    ok = 0
    skipped = 0
    for title in targets:
        raw = live.get(title)
        if raw is None:
            print(f"  [MISS] {title}")
            continue
        if args.type == "arbres":
            new_txt = replace_arbre_block(raw)
            summary = "Migration de l'arbre de compétences vers Module:Compétences"
        else:
            # Skip if already migrated
            if "{{#invoke:Compétences|fiche}}" in raw:
                skipped += 1
                continue
            # Only migrate standard skill pages (don't overwrite disambiguation or creature pages with extra prose)
            if "{{Compétence/" not in raw and "{{compétence/" not in raw:
                skipped += 1
                continue
            new_txt = "{{#invoke:Compétences|fiche}}\n"
            summary = "Migration de la fiche de compétence vers Module:Compétences"

        if new_txt == raw:
            skipped += 1
            continue

        if not args.apply:
            print(f"  [PLAN] {title}: {len(raw):,} o -> {len(new_txt):,} o")
            continue

        for attempt in range(4):
            res = client.edit_page(title, new_txt, summary)
            if res.get("error", {}).get("code") == "ratelimited":
                wait = 25 * (attempt + 1)
                print(f"  [WAIT] {title}: ratelimited, pause {wait}s...")
                time.sleep(wait)
                continue
            st = res.get("edit", {}).get("result", res)
            print(f"  [OK]   {title}: {st}")
            if st == "Success":
                ok += 1
            break
        time.sleep(args.delay)

    if args.apply:
        print(f"\nTerminé ({args.type}) : {ok} mises à jour, {skipped} déjà à jour / ignorées.")
    else:
        print(f"\nDry-run ({args.type}) : {len(targets) - skipped} à migrer, {skipped} ignorées.")


if __name__ == "__main__":
    main()
