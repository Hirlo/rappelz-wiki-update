#!/usr/bin/env python3
"""
36_phase6_final_cleanup.py
1. Redirects the 16 remaining legacy duplicate skill pages to their canonical Lua pages
   and migrates Position Défensive to {{#invoke:Compétences|fiche|Position\xa0Défensive}}.
2. Deletes the 3 broken redirects (Conventions, Modèle:Accueil/Box 1, Modèle:Accueil/Box 2).
3. Deletes all remaining 0-transclusion Modèle:Compétence/* templates (including format/présentation/contribuer once unused).
4. Purges stale cache on Epiques and Parchemin Parfait de Transfert d'Enchantement.
"""
import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

p34 = import_module("34_cleanup_unused_skill_templates")

BASE_DIR = Path(__file__).resolve().parent.parent

REDIRECTS = {
    "Aura Maitresse": "Créature Aura Maitresse",
    "Aura de Force": "Créature Aura de Force",
    "Bienfait du Kahuna Renforcé": "Bienfait du Kahuna",
    "Chance Naturelle Renforcée": "Chance Naturelle",
    "Créature Extraction HP": "Extraction de HP",
    "Créature Extraction de MP": "Extraction de MP",
    "Créature Intimidation": "Intimidation de Créature",
    "Créature Restauration": "Restauration de Créature",
    "Créature Transfert de Vie": "Transfert de Vie",
    "Eloquence": "Maîtrise de l'Eloquence",
    "Guérison Créature": "Guérison de Créature",
    "Neutralisation de Magies": "Neutralisation Magique",
    "Résurrection Créature": "Créature Résurrection",
    "Soin immédiat": "Soins Immédiats",
    "Union de la Force": "Union de Force",
    "Union d Intelligence": "Transmission d'Intelligence",
    "Union Psychique": "Transmission de Sagesse",
    "Entraînement de la Bête": "Contrôle de Créature",
}

BROKEN_REDIRECTS_TO_DELETE = [
    "Conventions",
    "Modèle:Accueil/Box 1",
    "Modèle:Accueil/Box 2",
]

PAGES_TO_PURGE = [
    "Epiques",
    "Parchemin Parfait de Transfert d'Enchantement",
]


def edit_page(wiki, csrf: str, title: str, text: str, summary: str) -> str:
    for attempt in range(5):
        res = wiki.post({
            "action": "edit",
            "title": title,
            "text": text,
            "summary": summary,
            "bot": 1,
            "token": csrf,
        })
        if res.get("edit", {}).get("result") == "Success":
            return "OK"
        code = res.get("error", {}).get("code", "")
        if code == "ratelimited":
            time.sleep(25 * (attempt + 1))
            continue
        return f"ERR({res})"
    return "ERR(max_retries)"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--delay", type=float, default=1.2)
    args = parser.parse_args()

    p34.load_env(BASE_DIR / ".env")
    wiki = p34.WikiClient()
    if not args.apply:
        print(f"DRY-RUN: would redirect {len(REDIRECTS)} pages, migrate Position Défensive, delete {len(BROKEN_REDIRECTS_TO_DELETE)} broken redirects, purge {len(PAGES_TO_PURGE)} pages, and delete unused Modèle:Compétence/*")
        return

    csrf = wiki.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    print("1. Redirecting 18 legacy skill pages...", flush=True)
    for src, dst in REDIRECTS.items():
        st = edit_page(wiki, csrf, src, f"#REDIRECT [[{dst}]]\n", f"Redirection vers la compétence canonique [[{dst}]]")
        print(f"  [REDIR] {src} -> {dst}: {st}", flush=True)
        time.sleep(args.delay)

    print("2. Migrating Position Défensive to Module:Compétences...", flush=True)
    st = edit_page(
        wiki,
        csrf,
        "Position Défensive",
        "{{#invoke:Compétences|fiche|Position\xa0Défensive}}\n\n[[Catégorie:Compétence]]\n[[Catégorie:Données des compétences]]\n",
        "Migration vers Module:Compétences",
    )
    print(f"  [MIGRATE] Position Défensive: {st}", flush=True)
    time.sleep(args.delay)

    print("3. Deleting 3 broken redirects...", flush=True)
    for title in BROKEN_REDIRECTS_TO_DELETE:
        st = p34.delete_page(wiki, csrf, title, "Nettoyage : redirection cassée")
        print(f"  [DEL] {title}: {st}", flush=True)
        time.sleep(args.delay)

    print("4. Purging stale cache pages...", flush=True)
    wiki.post({"action": "purge", "titles": "|".join(PAGES_TO_PURGE), "forcelinkupdate": 1})
    print("  [PURGE] Done.", flush=True)
    time.sleep(2.0)

    print("5. Re-checking and deleting remaining unused Modèle:Compétence/*...", flush=True)
    # Two passes: first deletes leaf templates, second deletes format/présentation/contribuer once 0 transclusions
    for pass_no in (1, 2):
        titles = p34.list_all_skill_templates(wiki)
        used = p34.batch_check_transclusions(wiki, titles)
        unused = [t for t in titles if not used[t] and t not in p34.PROTECTED]
        print(f"  Pass {pass_no}: {len(unused)} unused out of {len(titles)} remaining", flush=True)
        for t in unused:
            st = p34.delete_page(wiki, csrf, t, "Nettoyage : ancien modèle de compétence inutilisé (remplacé par Module:Compétences)")
            print(f"    [DEL] {t}: {st}", flush=True)
            time.sleep(args.delay)

    # Final check on broken files category
    cm = wiki.get({"action": "query", "list": "categorymembers", "cmtitle": "Catégorie:Pages avec des liens de fichiers brisés", "cmlimit": 100})
    rem = [x["title"] for x in cm["query"]["categorymembers"]]
    print(f"\nRemaining pages in Catégorie:Pages avec des liens de fichiers brisés: {len(rem)}", flush=True)
    for t in rem:
        print(f"  - {t}", flush=True)


if __name__ == "__main__":
    main()
