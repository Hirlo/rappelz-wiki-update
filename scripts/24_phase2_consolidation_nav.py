#!/usr/bin/env python3
"""
Phase 2 — Consolidation éditoriale (doublons -> redirections vers les nouveaux titres),
mise à jour de la page d'accueil (`Wiki Rappelz France`) et de `MediaWiki:Wiki-navigation`.
Dry-run par défaut ; passer --apply pour exécuter sur Fandom.
"""

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

pub = import_module("09_publish_wiki")

BASE_DIR = Path(__file__).resolve().parent.parent
NAV_DIR = BASE_DIR / "output/navigation"


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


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
    parser = argparse.ArgumentParser(description="Phase 2: Consolidate duplicates, update main page & navigation")
    parser.add_argument("--apply", action="store_true", help="Apply changes on Fandom")
    parser.add_argument("--delay", type=float, default=2.2, help="Delay between edits")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    client = pub.MediaWikiClient(pub.API_URL)
    if args.apply:
        client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    else:
        print("=== DRY-RUN MODE (pass --apply to execute) ===")

    edits = [
        ("Les sets", "#REDIRECTION [[Sets d'équipements]]", "Phase 2 : redirection de l'ancienne page vers [[Sets d'équipements]]"),
        ("Niveaux", "#REDIRECTION [[Table d'expérience]]", "Phase 2 : redirection de l'ancienne page vers [[Table d'expérience]]"),
        ("Plafond d'expérience pour les familiers", "#REDIRECTION [[Table d'expérience des familiers]]", "Phase 2 : redirection de l'ancienne page vers [[Table d'expérience des familiers]]"),
        ("Boucles d'oreilles", "#REDIRECTION [[Boucles d'Oreilles]]", "Phase 2 : redirection vers [[Boucles d'Oreilles]] (correction lien menu)"),
        ("Wiki Rappelz France", (NAV_DIR / "Wiki Rappelz France.wiki").read_text(encoding="utf-8"), "Phase 2 : refonte de la page d'accueil avec accès aux nouveaux portails 2026"),
        ("MediaWiki:Wiki-navigation", (NAV_DIR / "MediaWiki_Wiki-navigation.wiki").read_text(encoding="utf-8"), "Phase 2 : mise à jour du menu de navigation (corrections orthographiques + nouveaux chantiers)"),
    ]

    for title, content, summary in edits:
        print(f"  [PLAN] {title} ({len(content)} o) — {summary}")

    if not args.apply:
        return

    print("\nApplication en cours...")
    for title, content, summary in edits:
        status, res = edit_with_retry(client, title, content, summary)
        if status.startswith("ERROR:"):
            info = res.get("error", {}).get("info", "")
            print(f"  [ERR]  {title}: {status} ({info})")
        else:
            print(f"  [OK]   {title}: {status}")
        time.sleep(args.delay)


if __name__ == "__main__":
    main()
