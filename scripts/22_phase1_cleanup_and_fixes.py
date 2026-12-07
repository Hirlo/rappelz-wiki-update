#!/usr/bin/env python3
"""
Phase 1.1 — Nettoyage technique & corrections d'erreurs sur Wiki Rappelz France.
Dry-run par défaut ; passer --apply pour exécuter sur Fandom.

Actions :
  1. Rediriger les anciennes pages de compétences (sans apostrophe / noms EN) qui appellent
     un Modèle:Compétence/* supprimé vers la page canonique FR existante.
  2. Purger `Bac a sable` (dépassement d'inclusions de modèles + ~65 modèles cassés).
  3. Corriger les 2 doubles redirections (`Modèle:Ligne CPF`, `Modèle:Requis CPF` -> `Modèle:Ln CF4c`).
  4. Supprimer les 3 redirections cassées (`Modèle:Accueil/Box 1`, `Modèle:Accueil/Box 2`, `Conventions`)
     et la page de test vide (`Page test Compétence Familier 5 colonnes`).
  5. Rediriger `Mobs et Boss` (dépassement de fonctions parser coûteuses) vers `Les Boss`.
  6. Forcer le recalcul (purge/forcelinkupdate) des 3 pages restées en cache dans
     `Pages utilisant des arguments dupliqués dans les appels de modèle`.
"""

import argparse
import json
import os
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

pub = import_module("09_publish_wiki")

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODELES_DIR = BASE_DIR / "output/personnages/modeles"
CREATURES_DIR = BASE_DIR / "output/creatures/competences"


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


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
        time.sleep(0.1)
    return existing


def main():
    parser = argparse.ArgumentParser(description="Phase 1.1: Technical cleanup & fixes on Wiki Rappelz FR")
    parser.add_argument("--apply", action="store_true", help="Apply changes on Fandom (default: dry-run)")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay in seconds between write calls")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    client = pub.MediaWikiClient(pub.API_URL)

    if args.apply:
        user = os.environ.get("WIKI_BOT_USER", "")
        pwd = os.environ.get("WIKI_BOT_PASS", "")
        if not user or not pwd:
            print("ERROR: WIKI_BOT_USER / WIKI_BOT_PASS missing.", file=sys.stderr)
            sys.exit(1)
        client.login(user, pwd)
    else:
        print("=== DRY-RUN MODE (pass --apply to execute) ===")

    # Build canonical skill maps
    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    en_to_fr = {
        norm(s["name_en"]): s["name_fr"]
        for s in skills
        if s.get("name_en") and s.get("name_fr") and norm(s["name_en"]) != norm(s["name_fr"])
    }
    canonical_names = {p.stem for p in MODELES_DIR.glob("*.wiki")} | {p.stem for p in CREATURES_DIR.glob("*.wiki")}
    canonical_by_norm = {norm(n): n for n in canonical_names}

    # Manual overrides for known spelling variants
    manual_map = {
        "Vague Percante": "Vague Perçante",
        "Resurrection": "Résurrection",
        "Assassin Impact": en_to_fr.get(norm("Assassin Impact"), ""),
        "Assassin Weapon Mastery": en_to_fr.get(norm("Assassin Weapon Mastery"), ""),
    }

    # 1. Fetch all Wantedtemplates and find broken mainspace skill pages
    wt = []
    cont = {}
    while True:
        res = client.get({"action": "query", "list": "querypage", "qppage": "Wantedtemplates", "qplimit": "500", **cont})
        wt.extend(res.get("query", {}).get("querypage", {}).get("results", []))
        if "continue" in res:
            cont = res["continue"]
        else:
            break

    edits: list[tuple[str, str, str]] = []  # (title, new_content, summary)
    deletes: list[tuple[str, str]] = []     # (title, reason)

    candidate_redirects: dict[str, str] = {}
    unresolved_wt: list[tuple[str, list[str]]] = []

    for item in wt:
        t = item["title"]
        if not t.startswith("Modèle:Compétence/"):
            continue
        short = t.split("Modèle:Compétence/", 1)[1]
        ei = client.get({"action": "query", "list": "embeddedin", "eititle": t, "einamespace": "0", "eilimit": "50"})
        pages = [p["title"] for p in ei.get("query", {}).get("embeddedin", []) if p["title"] != "Bac a sable"]
        if not pages:
            continue

        # Find canonical FR target
        target = manual_map.get(short) or canonical_by_norm.get(norm(short)) or en_to_fr.get(norm(short))
        if target and norm(target) in canonical_by_norm:
            target = canonical_by_norm[norm(target)]

        for page in pages:
            if target and target != page:
                candidate_redirects[page] = target
            else:
                unresolved_wt.append((t, pages))

    # Verify all redirect targets actually exist on the live wiki
    existing_targets = batch_exists(client, list(set(candidate_redirects.values())))
    for page, target in sorted(candidate_redirects.items()):
        if target in existing_targets:
            edits.append((
                page,
                f"#REDIRECTION [[{target}]]",
                f"Nettoyage Phase 1 : redirection de l'ancienne page cassée vers [[{target}]]",
            ))
        else:
            unresolved_wt.append((f"Modèle:Compétence/{page} -> {target} (target missing)", [page]))

    # 2. Purge Bac a sable
    edits.append((
        "Bac a sable",
        "Cette page sert de bac à sable pour tester le wikitexte et les modèles.\n",
        "Nettoyage Phase 1 : purge du bac à sable (dépassement d'inclusions de modèles)",
    ))

    # 3. Fix double redirects
    for tpl in ("Modèle:Ligne CPF", "Modèle:Requis CPF"):
        edits.append((
            tpl,
            "#REDIRECTION [[Modèle:Ln CF4c]]",
            "Nettoyage Phase 1 : correction de double redirection vers [[Modèle:Ln CF4c]]",
        ))

    # 4. Redirect Mobs et Boss -> Les Boss (fixes expensive parser function limit error)
    edits.append((
        "Mobs et Boss",
        "#REDIRECTION [[Les Boss]]",
        "Nettoyage Phase 1 : remplacement de l'ancienne page en erreur de limite parser par une redirection vers [[Les Boss]]",
    ))

    # 5. Delete broken redirects & empty test page
    for title, reason in [
        ("Modèle:Accueil/Box 1", "Nettoyage Phase 1 : redirection cassée vers un modèle inexistant"),
        ("Modèle:Accueil/Box 2", "Nettoyage Phase 1 : redirection cassée vers un modèle inexistant"),
        ("Conventions", "Nettoyage Phase 1 : redirection cassée vers Aide:Conventions inexistant"),
        ("Page test Compétence Familier 5 colonnes", "Nettoyage Phase 1 : page de test vide"),
    ]:
        deletes.append((title, reason))

    # 6. Purge cached duplicate-arg pages
    purges = ["Bienfait du Kahuna Renforcé", "Chance Naturelle Renforcée", "Eloquence"]

    print(f"\nPlan d'action Phase 1.1 :")
    print(f"  - Éditions / redirections : {len(edits)}")
    for title, content, summary in edits:
        first = content.splitlines()[0]
        print(f"      [EDIT] {title} -> {first}")
    print(f"  - Suppressions : {len(deletes)}")
    for title, reason in deletes:
        print(f"      [DEL]  {title} ({reason})")
    print(f"  - Purges cache : {purges}")
    if unresolved_wt:
        print(f"  - Non résolus ({len(unresolved_wt)}) :")
        for u in unresolved_wt:
            print(f"      [?] {u}")

    if not args.apply:
        return

    print("\nApplication en cours...")
    ok_edit = 0
    for title, content, summary in edits:
        for attempt in range(4):
            res = client.edit_page(title, content, summary)
            err = res.get("error", {}).get("code")
            if err == "ratelimited":
                wait = 25 * (attempt + 1)
                print(f"  [WAIT] {title}: ratelimited, pause {wait}s...")
                time.sleep(wait)
                continue
            status = res.get("edit", {}).get("result", res)
            print(f"  [EDIT] {title}: {status}")
            if status == "Success":
                ok_edit += 1
            break
        time.sleep(args.delay)

    ok_del = 0
    for title, reason in deletes:
        res = client.post({
            "action": "delete",
            "title": title,
            "reason": reason,
            "token": client.csrf_token,
        })
        if "delete" in res:
            print(f"  [DEL]  {title}: Success")
            ok_del += 1
        else:
            print(f"  [DEL]  {title}: {res}")
        time.sleep(args.delay)

    # Purge + null edit for duplicate args cache
    res = client.post({
        "action": "purge",
        "titles": "|".join(purges),
        "forcelinkupdate": "1",
    })
    print(f"  [PURGE] {purges}: {res.get('purge', res)}")

    print(f"\nTerminé : {ok_edit}/{len(edits)} éditions, {ok_del}/{len(deletes)} suppressions.")


if __name__ == "__main__":
    main()
