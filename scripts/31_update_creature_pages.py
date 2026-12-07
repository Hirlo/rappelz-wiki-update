#!/usr/bin/env python3
"""
Met à jour les 44 pages de familiers sur Wiki Rappelz France pour utiliser
l'affichage uniformisé `{{#invoke:Créatures|stats}}` et `{{#invoke:Créatures|competences}}`
tout en préservant les textes de présentation, galeries et catégories existantes.

Dry-run par défaut ; passer --apply pour publier (et --only "La Tortue,La Fée Éthérée" pour cibler).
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
p30 = import_module("30_generate_creatures_lua")

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def extract_categories(text: str) -> tuple[str, list[str]]:
    cats = re.findall(r"\[\[\s*Catégorie\s*:[^\]]+\]\]", text, flags=re.I)
    body = re.sub(r"\[\[\s*Catégorie\s*:[^\]]+\]\]\s*", "", text, flags=re.I)
    # Deduplicate while preserving order
    seen = set()
    uniq = []
    for c in cats:
        key = c.strip().lower()
        if key not in seen:
            seen.add(key)
            uniq.append(c.strip())
    if not any("catégorie:créatures" in c.lower() for c in uniq):
        uniq.insert(0, "[[Catégorie:Créatures]]")
    if not any("catégorie:familier" in c.lower() for c in uniq):
        uniq.append("[[Catégorie:Familier]]")
    return body.rstrip(), uniq


def remove_section(text: str, heading_pattern: str) -> str:
    """Remove a level-2 section matching heading_pattern up to the next == Heading == or end of text."""
    pat = re.compile(
        r"(?:^|\n)==\s*(?:" + heading_pattern + r")\s*==\s*\n.*?(?=\n==[^=]|\Z)",
        flags=re.I | re.S,
    )
    return pat.sub("\n", text)


def remove_old_skill_blocks(text: str) -> str:
    """Remove legacy creature skill templates or raw skill tables outside sections."""
    # Remove {{Compétences_Familiers...}}, {{Compétences_Enny...}}, {{Compétences_Joker...}}, {{Compétences Familiers...}}
    text = re.sub(
        r"\{\{\s*Compétences[_ ][A-Za-zÀ-ÿ_ ]+\s*(?:\|.*?)?\}\}",
        "",
        text,
        flags=re.I | re.S,
    )
    # Remove raw skill tables like on La Fée Éthérée / La Fée des Vents (containing {{Icone2| or Compétence header)
    def drop_if_skill_table(m):
        blk = m.group(0)
        if "{{Icone" in blk or "!Compétence" in blk or "! Compétence" in blk or "Nv. max" in blk:
            return ""
        return blk

    text = re.sub(r"\{\|.*?\|\}", drop_if_skill_table, text, flags=re.S)
    return text


def transform_creature_page(raw_text: str) -> str:
    body, cats = extract_categories(raw_text)
    body = remove_section(body, r"Statistiques(?:\s+de\s+base)?|Stats")
    body = remove_section(body, r"Compétences(?:\s+de\s+la\s+créature)?|Arbre\s+de\s+compétences")
    body = remove_old_skill_blocks(body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()

    new_blocks = (
        "== Statistiques ==\n"
        "{{#invoke:Créatures|stats}}\n\n"
        "== Compétences ==\n"
        "{{#invoke:Créatures|competences}}"
    )
    if body:
        out = f"{body}\n\n{new_blocks}\n\n" + "\n".join(cats) + "\n"
    else:
        out = f"{new_blocks}\n\n" + "\n".join(cats) + "\n"
    return out


def main():
    parser = argparse.ArgumentParser(description="Roll out Module:Créatures stats & skills onto all 44 creature pages")
    parser.add_argument("--apply", action="store_true", help="Apply changes on Fandom")
    parser.add_argument("--only", type=str, default="", help="Comma-separated creature page titles")
    parser.add_argument("--delay", type=float, default=1.2, help="Delay between edits")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    client = pub.MediaWikiClient(pub.API_URL)
    if args.apply:
        client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    else:
        print("=== DRY-RUN MODE (pass --apply to execute) ===")

    all_titles = [spec[0] for spec in p30.CREATURE_SPECS]
    if args.only:
        wanted = {x.strip().lower() for x in args.only.split(",") if x.strip()}
        targets = [t for t in all_titles if t.lower() in wanted]
    else:
        targets = all_titles

    # Fetch live contents in batches
    live = {}
    for i in range(0, len(targets), 30):
        batch = targets[i:i + 30]
        res = client.get({"action": "query", "prop": "revisions", "rvprop": "content", "titles": "|".join(batch)})
        for p in res.get("query", {}).get("pages", {}).values():
            if "missing" not in p:
                live[p["title"]] = p["revisions"][0]["*"]

    print(f"Cibles trouvées sur le wiki : {len(live)}/{len(targets)}")
    ok = 0
    for title in targets:
        raw = live.get(title)
        if raw is None:
            print(f"  [MISS] {title} (page absente du wiki)")
            continue
        new_txt = transform_creature_page(raw)
        if not args.apply:
            print(f"  [PLAN] {title}: {len(raw):,} o -> {len(new_txt):,} o")
            continue

        for attempt in range(4):
            res = client.edit_page(
                title,
                new_txt,
                "Uniformisation des statistiques et compétences (affichage uniformisé avec tooltips au survol)",
            )
            if res.get("error", {}).get("code") == "ratelimited":
                wait = 25 * (attempt + 1)
                print(f"  [WAIT] {title}: ratelimited, pause {wait}s...")
                time.sleep(wait)
                continue
            status = res.get("edit", {}).get("result", res)
            print(f"  [OK]   {title}: {status} ({len(raw):,} o -> {len(new_txt):,} o)")
            if status == "Success":
                ok += 1
            break
        time.sleep(args.delay)

    if args.apply:
        print(f"\nTerminé : {ok}/{len(targets)} fiches de familiers mises à jour.")


if __name__ == "__main__":
    main()
