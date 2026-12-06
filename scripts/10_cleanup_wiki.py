#!/usr/bin/env python3
"""
Safe cleanup script for Wiki Rappelz France (requires Admin/Bureaucrat + 'Delete pages' grant in Spécial:BotPasswords).
Dry-run by default; pass --apply to actually delete pages.

Deletes ONLY when safe (canonical replacement verified on the wiki):
  1. Double-prefix templates: Modèle:Compétence/Compétence/...
  2. Apostrophe/space duplicate templates (e.g. "d Arme" when "d'Arme" exists)
  3. Old English-named templates (e.g. "Agile Style" when official FR template exists)
  4. Accidental '_' pages/templates from ':' or '(version:7.3)>' names (ONLY once the canonical ':' page exists!)
"""

import argparse
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
pub = import_module("09_publish_wiki")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MODELES_DIR = Path(__file__).resolve().parent.parent / "output/personnages/modeles"
CREATURES_DIR = Path(__file__).resolve().parent.parent / "output/creatures/competences"
LOG_PATH = DATA_DIR / "cleanup_log.jsonl"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("'", " ").replace("’", " ").replace("-", " ")
    return " ".join(s.split())


def batch_exists(client, titles: list[str]) -> set[str]:
    existing = set()
    for i in range(0, len(titles), 45):
        batch = titles[i:i + 45]
        res = client.get({"action": "query", "titles": "|".join(batch)})
        for pid, p in res.get("query", {}).get("pages", {}).items():
            if int(pid) > 0 and "missing" not in p:
                existing.add(p["title"])
        time.sleep(0.15)
    return existing


def delete_page(client, title: str, reason: str) -> dict:
    assert client.csrf_token, "Must login before deleting"
    return client.post({
        "action": "delete",
        "title": title,
        "reason": reason,
        "token": client.csrf_token,
    })


def main():
    parser = argparse.ArgumentParser(description="Clean up obsolete/duplicate skill templates & '_' pages on Wiki FR")
    parser.add_argument("--apply", action="store_true", help="Actually delete pages on Fandom (default is dry-run)")
    parser.add_argument("--delay", type=float, default=1.5, help="Seconds between delete calls")
    parser.add_argument("--limit", type=int, default=0, help="Max deletions (0 = all)")
    args = parser.parse_args()

    client = pub.MediaWikiClient(pub.API_URL)
    if args.apply:
        user = os.environ.get("WIKI_BOT_USER", "")
        pwd = os.environ.get("WIKI_BOT_PASS", "")
        if not user or not pwd:
            print("ERROR: Set WIKI_BOT_USER and WIKI_BOT_PASS before using --apply.", file=sys.stderr)
            sys.exit(1)
        client.login(user, pwd)
    else:
        print("=== DRY-RUN MODE (pass --apply to delete) ===")

    # 1. Fetch all current Modèle:Compétence/* live from Wiki FR
    all_fr_tpls = []
    apcontinue = None
    while True:
        params = {"action": "query", "list": "allpages", "apnamespace": 10, "apprefix": "Compétence/", "aplimit": 500}
        if apcontinue:
            params["apcontinue"] = apcontinue
        data = client.get(params)
        for p in data.get("query", {}).get("allpages", []):
            all_fr_tpls.append(p["title"])
        apcontinue = data.get("continue", {}).get("apcontinue")
        if not apcontinue:
            break

    all_fr_tpl_set = set(all_fr_tpls)
    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    en_to_fr = {
        norm(s["name_en"]): s["name_fr"]
        for s in skills
        if s["name_en"] and s["name_fr"] and norm(s["name_en"]) != norm(s["name_fr"])
    }
    canonical_player_names = {p.stem for p in MODELES_DIR.glob("*.wiki")}
    canonical_player_norms = {norm(n): n for n in canonical_player_names}
    canonical_creature_names = {p.stem for p in CREATURES_DIR.glob("*.wiki")}

    to_delete: list[tuple[str, str, str | None]] = []  # (title_to_delete, reason, required_replacement_or_None)

    # A. Double-prefix templates
    for t in sorted(all_fr_tpls):
        short = t.split("Modèle:Compétence/", 1)[-1]
        if short.startswith("Compétence/"):
            to_delete.append((t, "Nettoyage : double préfixe Modèle:Compétence/Compétence/", None))

    # B. Apostrophe / spacing duplicates (delete the one NOT matching canonical FR name or lacking apostrophe)
    by_norm: dict[str, list[str]] = {}
    for t in all_fr_tpls:
        short = t.split("Modèle:Compétence/", 1)[-1]
        if short in ("présentation", "format", "doc", "contribuer") or short.endswith("/doc") or short.startswith("Compétence/"):
            continue
        by_norm.setdefault(norm(short), []).append(t)

    for n, group in sorted(by_norm.items()):
        if len(group) <= 1:
            continue
        canon_short = canonical_player_norms.get(n)
        canon_title = f"Modèle:Compétence/{canon_short}" if canon_short else None
        if canon_title not in group:
            # Prefer the one with an apostrophe or accent
            canon_title = max(group, key=lambda x: ("'" in x, len(x)))
        for t in group:
            if t != canon_title:
                to_delete.append((t, f"Nettoyage : doublon remplacé par {canon_title}", canon_title))

    # C. Old English-named templates (only when canonical FR template exists!)
    for t in sorted(all_fr_tpls):
        short = t.split("Modèle:Compétence/", 1)[-1]
        if short in ("présentation", "format", "doc", "contribuer") or short.endswith("/doc"):
            continue
        n = norm(short)
        if n in en_to_fr and n not in canonical_player_norms:
            fr_title = f"Modèle:Compétence/{en_to_fr[n]}"
            if fr_title in all_fr_tpl_set:
                to_delete.append((t, f"Nettoyage : ancien modèle anglais remplacé par {fr_title}", fr_title))

    # D. Accidental space-collapsed pages/templates from ':' or '(version:7.3)>' (MediaWiki converts '_' to space)
    underscore_candidates = []
    for name in sorted(canonical_player_names):
        if ":" in name:
            old_name = " ".join(name.replace(":", " ").split())
            underscore_candidates.append((f"Modèle:Compétence/{old_name}", f"Modèle:Compétence/{name}"))
            underscore_candidates.append((old_name, name))
    # Also Malice d'Ange(version 7.3)
    underscore_candidates.append(("Modèle:Compétence/Malice d'Ange(version 7.3)", "Modèle:Compétence/Malice d'Ange"))
    underscore_candidates.append(("Malice d'Ange(version 7.3)", "Malice d'Ange"))
    for name in sorted(canonical_creature_names):
        if ":" in name:
            old_name = " ".join(name.replace(":", " ").split())
            underscore_candidates.append((old_name, name))

    old_titles = [c[0] for c in underscore_candidates]
    new_titles = list({c[1] for c in underscore_candidates})
    existing_old = batch_exists(client, old_titles)
    existing_new = batch_exists(client, new_titles)

    deferred = 0
    for old_t, new_t in underscore_candidates:
        if old_t in existing_old:
            if new_t in existing_new:
                to_delete.append((old_t, f"Nettoyage : titre corrigé vers {new_t}", new_t))
            else:
                deferred += 1

    # Deduplicate to_delete
    seen = set()
    final_list = []
    for item in to_delete:
        if item[0] not in seen:
            seen.add(item[0])
            final_list.append(item)

    if args.limit > 0:
        final_list = final_list[:args.limit]

    print(f"Found {len(final_list)} page(s) ready to delete ({deferred} '_' page(s) deferred until ':' versions are published).")
    done = errors = 0
    for title, reason, _ in final_list:
        if not args.apply:
            print(f"  [DRY-RUN DELETE] {title}  ({reason})")
            done += 1
            continue
        try:
            res = delete_page(client, title, reason)
            if "delete" in res:
                print(f"  [DELETED] {title}")
                with open(LOG_PATH, "a", encoding="utf-8") as lf:
                    lf.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "title": title, "reason": reason}, ensure_ascii=False) + "\n")
                done += 1
            else:
                print(f"  [ERR] {title} -> {res}")
                errors += 1
            time.sleep(args.delay)
        except Exception as ex:
            print(f"  [ERR] {title} -> {ex}")
            errors += 1

    print(f"\nSummary: processed={done}, deferred={deferred}, errors={errors}")


if __name__ == "__main__":
    main()
