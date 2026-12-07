#!/usr/bin/env python3
"""
Phase 3 — Maillage interne (redirections des ~2 000+ liens rouges de stats/abréviations),
création des pages de catégories majeures, unification de `Catégorie:Equipements` -> `Catégorie:Équipements`,
catégorisation des pages clés orphelines et publication de `MediaWiki:Common.css`.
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
CSS_PATH = BASE_DIR / "output/navigation/MediaWiki_Common.css"


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def batch_exists(client, titles: list[str]) -> set[str]:
    existing = set()
    for i in range(0, len(titles), 45):
        batch = titles[i:i + 45]
        res = client.get({"action": "query", "titles": "|".join(batch)})
        for pid, p in res.get("query", {}).get("pages", {}).items():
            if int(pid) > 0 and "missing" not in p:
                existing.add(p["title"])
        time.sleep(0.1)
    return existing


def edit_with_retry(client, title: str, content: str, summary: str) -> tuple[str, dict]:
    for attempt in range(4):
        res = client.edit_page(title, content, summary)
        err = res.get("error", {}).get("code")
        if err == "ratelimited":
            wait = 25 * (attempt + 1)
            print(f"  [WAIT] {title}: ratelimited, pause {wait}s...")
            time.sleep(wait)
            continue
        if err:
            return f"ERROR:{err}", res
        return res.get("edit", {}).get("result", "Unknown"), res
    return "ERROR:ratelimited", {}


def main():
    parser = argparse.ArgumentParser(description="Phase 3: Redirects for red links, categories & Common.css")
    parser.add_argument("--apply", action="store_true", help="Apply changes on Fandom")
    parser.add_argument("--delay", type=float, default=2.2, help="Delay between edits")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    client = pub.MediaWikiClient(pub.API_URL)
    if args.apply:
        client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    else:
        print("=== DRY-RUN MODE (pass --apply to execute) ===")

    # 1. Redirects for top wanted pages (create ONLY if missing)
    wanted_redirects = {
        "MP": "Les Statistiques",
        "HP": "Les Statistiques",
        "Att.Phys": "Les Statistiques",
        "Att.Mag": "Les Statistiques",
        "Déf.Phys": "Les Statistiques",
        "Déf.Mag": "Les Statistiques",
        "HP Max": "Les Statistiques",
        "MP Max": "Les Statistiques",
        "AOE": "Les Statistiques",
        "DOT": "Les Statistiques",
        "Stats & Ability": "Les Statistiques",
        "Vit": "Les Statistiques",
        "Str": "Les Statistiques",
        "Int": "Les Statistiques",
        "Wis": "Les Statistiques",
        "Défense": "Les Statistiques",
        "Damage": "Les Statistiques",
        "Attaque Magique": "Les Statistiques",
        "Défense Magique": "Les Statistiques",
        "Taux de Critique": "Les Statistiques",
        "Pet": "Familiers",
        "EXP": "Table d'expérience",
        "Classe maître": "Races et Classes",
        "Magicien": "Races et Classes",
    }

    # 2. Top missing category pages (create ONLY if missing)
    categories_to_create = {
        "Catégorie:Compétence": "Ensemble des compétences de personnages et de créatures de Rappelz.\n\n[[Catégorie:Tout]]\n",
        "Catégorie:Compétence active": "Compétences actives utilisables en combat ou en soutien.\n\n[[Catégorie:Compétence]]\n",
        "Catégorie:Compétence passive": "Compétences passives conférant des bonus permanents.\n\n[[Catégorie:Compétence]]\n",
        "Catégorie:Skill data records": "Modèles de données structurées des compétences (`Modèle:Compétence/*`).\n\n[[Catégorie:Modèle]]\n",
        "Catégorie:Modèles présentation des compétences": "Modèles utilisés pour afficher les fiches et arbres de compétences.\n\n[[Catégorie:Modèle]]\n",
        "Catégorie:Quêtes": "Séries de quêtes et quêtes principales/secondaires de Rappelz.\n\n[[Catégorie:Tout]]\n",
        "Catégorie:Créatures": "Familiers, familiers spirituels, familiers ramasseurs, montures et boss.\n\n[[Catégorie:Tout]]\n",
        "Catégorie:Familier": "Pages dédiées aux familiers apprivoisables de Rappelz.\n\n[[Catégorie:Créatures]]\n",
        "Catégorie:Équipements": "Armes, armures, accessoires, décorations, sets et améliorations d'équipement.\n\n[[Catégorie:Tout]]\n",
        "Catégorie:Améliorations": "Enchantement, combinaisons, démontage, pierres d'âme et éveil d'équipement.\n\n[[Catégorie:Équipements]]\n",
        "Catégorie:Consommables": "Potions, parchemins, consommables et objets utilisables.\n\n[[Catégorie:Équipements]]\n",
        "Catégorie:Lieux": "Villes, zones, régions et donjons du monde de Rappelz.\n\n[[Catégorie:Tout]]\n",
        "Catégorie:Donjons": "Donjons et instances de Rappelz.\n\n[[Catégorie:Lieux]]\n",
        "Catégorie:Boss": "Boss de donjons, de terrain et d'instances.\n\n[[Catégorie:Créatures]]\n",
        "Catégorie:Races et Classes": "Races, classes, statistiques de base et arbres de compétences.\n\n[[Catégorie:Tout]]\n",
        "Catégorie:Guide": "Guides, tables d'expérience et références générales.\n\n[[Catégorie:Tout]]\n",
    }

    existing = batch_exists(client, list(wanted_redirects.keys()) + list(categories_to_create.keys()))

    edits: list[tuple[str, str, str]] = []
    for title, target in wanted_redirects.items():
        if title not in existing:
            edits.append((title, f"#REDIRECTION [[{target}]]", f"Phase 3 : redirection du lien rouge récurrent vers [[{target}]]"))

    for cat_title, content in categories_to_create.items():
        if cat_title not in existing:
            edits.append((cat_title, content, "Phase 3 : création de la page de catégorie manquante"))

    # 3. Unify Catégorie:Equipements -> Catégorie:Équipements
    eq_res = client.get({
        "action": "query",
        "list": "categorymembers",
        "cmtitle": "Catégorie:Equipements",
        "cmlimit": "100",
    })
    eq_pages = [m["title"] for m in eq_res.get("query", {}).get("categorymembers", [])]
    if eq_pages:
        content_res = client.get({
            "action": "query",
            "prop": "revisions",
            "rvprop": "content",
            "titles": "|".join(eq_pages),
        })
        for p in content_res.get("query", {}).get("pages", {}).values():
            t = p["title"]
            txt = p["revisions"][0]["*"]
            new_txt = re.sub(r"\[\[\s*Catégorie\s*:\s*Equipements(\s*\|[^\]]*)?\s*\]\]", r"[[Catégorie:Équipements\1]]", txt, flags=re.I)
            if new_txt != txt:
                edits.append((t, new_txt, "Phase 3 : unification Catégorie:Equipements -> Catégorie:Équipements"))

    # 4. Categorize key uncategorized pages
    cat_additions = {
        "Démontage": "Catégorie:Améliorations",
        "Enchantement de l'équipement": "Catégorie:Améliorations",
        "Améliorations": "Catégorie:Équipements",
        "Titres": "Catégorie:Guide",
        "Montures": "Catégorie:Créatures",
        "Communs-rares": "Catégorie:Créatures",
    }
    res = client.get({
        "action": "query",
        "prop": "revisions",
        "rvprop": "content",
        "titles": "|".join(cat_additions.keys()),
    })
    for p in res.get("query", {}).get("pages", {}).values():
        if "missing" in p:
            continue
        t = p["title"]
        cat = cat_additions[t]
        txt = p["revisions"][0]["*"]
        if f"[[{cat}" not in txt:
            new_txt = txt.rstrip() + f"\n\n[[{cat}]]\n"
            edits.append((t, new_txt, f"Phase 3 : ajout de [[{cat}]]"))

    # 5. MediaWiki:Common.css
    if CSS_PATH.exists():
        edits.append(("MediaWiki:Common.css", CSS_PATH.read_text(encoding="utf-8"), "Phase 3 : ajout de la feuille de style globale (tableaux, badges, thèmes clair/sombre)"))

    print(f"\nPlan d'action Phase 3 : {len(edits)} éditions/créations")
    for title, _, summary in edits:
        print(f"  [PLAN] {title} — {summary}")

    if not args.apply:
        return

    print("\nApplication en cours...")
    ok = 0
    for title, content, summary in edits:
        status, res = edit_with_retry(client, title, content, summary)
        if status.startswith("ERROR:"):
            info = res.get("error", {}).get("info", "")
            print(f"  [ERR]  {title}: {status} ({info})")
        else:
            print(f"  [OK]   {title}: {status}")
            if status == "Success":
                ok += 1
        time.sleep(args.delay)

    print(f"\nTerminé : {ok}/{len(edits)} éditions réussies.")


if __name__ == "__main__":
    main()
