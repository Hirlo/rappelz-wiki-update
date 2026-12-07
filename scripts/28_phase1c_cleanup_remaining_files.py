#!/usr/bin/env python3
"""
Phase 1c — Nettoyage des fichiers brisés restants :
  1. Corriger ` : ` -> ` - ` dans `|icon=` des 9 modèles de compétences contenant `:`
     (MediaWiki interdit `:` dans les noms de fichiers et les renomme automatiquement en `-` à l'upload).
  2. Supprimer les 20 anciens modèles `Modèle:Compétence/*` orphelins (0 transclusion) avec icône brisée.
  3. Corriger `{{Icone2|-}}` sur `La Fée Éthérée`.
  4. Purger les pages de classes/compétences impactées.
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


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


COLON_TEMPLATES = [
    "Enchantement d'Arme : Eau",
    "Enchantement d'Arme : Electricité",
    "Enchantement d'Arme : Feu",
    "Enchantement d'Arme : Terre",
    "Liens Sacrés : Armure Bestiale",
    "Liens Sacrés : Croyance Ultime",
    "Liens Sacrés : Destin Scellé",
    "Position Défensive : Chien de Chasse",
    "Position Défensive : Hyène",
]

ORPHAN_BROKEN_TEMPLATES = [
    "Modèle:Compétence/Avalanches de Pierres",
    "Modèle:Compétence/Bénédiction Massive d'Aura",
    "Modèle:Compétence/Bénédiction Massive de Psychique",
    "Modèle:Compétence/Compétence d attaque de Mystique",
    "Modèle:Compétence/Creature Soins",
    "Modèle:Compétence/Cross Block",
    "Modèle:Compétence/Crossbow Expert",
    "Modèle:Compétence/Eclair",
    "Modèle:Compétence/Entraînement d Archer",
    "Modèle:Compétence/Expert de l Arme à deux mains",
    "Modèle:Compétence/Expert des Double Epées",
    "Modèle:Compétence/Maitrîse Arbalète",
    "Modèle:Compétence/Maîtrise d Armes du Clerc",
    "Modèle:Compétence/Maîtrise de Spiracles",
    "Modèle:Compétence/Maîtrise des Armes du Mercenaire",
    "Modèle:Compétence/Mighty Eclat de Lumière",
    "Modèle:Compétence/Soins Wave",
    "Modèle:Compétence/Soins Wave Training",
    "Modèle:Compétence/Spiracle de Vitalité",
    "Modèle:Compétence/Spirit of Salvation",
]


def main():
    parser = argparse.ArgumentParser(description="Phase 1c: Fix colon icon links and delete orphan broken templates")
    parser.add_argument("--apply", action="store_true", help="Apply changes on Fandom")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between write calls")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    client = pub.MediaWikiClient(pub.API_URL)
    if args.apply:
        client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    else:
        print("=== DRY-RUN MODE (pass --apply to execute) ===")

    # 1. Fix colon icons in the 9 templates
    tpl_titles = [f"Modèle:Compétence/{n}" for n in COLON_TEMPLATES]
    res = client.get({"action": "query", "prop": "revisions", "rvprop": "content", "titles": "|".join(tpl_titles)})
    edits = []
    for p in res["query"]["pages"].values():
        if "missing" in p:
            continue
        t = p["title"]
        txt = p["revisions"][0]["*"]
        short = t.split("Modèle:Compétence/", 1)[1]
        fixed_icon = short.replace(" : ", " - ")
        new_txt = txt.replace(f"{short}.png", f"{fixed_icon}.png")
        if new_txt != txt:
            edits.append((t, new_txt, f"Phase 1c : correction nom d'icône ({short}.png -> {fixed_icon}.png)"))

    # 2. Fix {{Icone2|-}} on La Fée Éthérée
    r_fee = client.get({"action": "query", "prop": "revisions", "rvprop": "content", "titles": "La Fée Éthérée"})
    pfee = next(iter(r_fee["query"]["pages"].values()))
    if "missing" not in pfee:
        txt = pfee["revisions"][0]["*"]
        new_txt = txt.replace("{{Icone2|-}}", "—")
        if new_txt != txt:
            edits.append(("La Fée Éthérée", new_txt, "Phase 1c : correction appel cassé {{Icone2|-}}"))

    # 3. Double-check orphan templates really have 0 transclusions
    safe_deletes = []
    for t in ORPHAN_BROKEN_TEMPLATES:
        ei = client.get({"action": "query", "list": "embeddedin", "eititle": t, "eilimit": "5"})
        if not ei.get("query", {}).get("embeddedin"):
            safe_deletes.append(t)

    print(f"Éditions : {len(edits)}")
    for t, _, s in edits:
        print(f"  [EDIT] {t} — {s}")
    print(f"Suppressions (0 transclusion vérifiée) : {len(safe_deletes)}")
    for t in safe_deletes:
        print(f"  [DEL]  {t}")

    if not args.apply:
        return

    for t, content, summary in edits:
        for attempt in range(4):
            r = client.edit_page(t, content, summary)
            if r.get("error", {}).get("code") == "ratelimited":
                time.sleep(25 * (attempt + 1))
                continue
            print(f"  [EDIT] {t}: {r.get('edit', {}).get('result', r)}")
            break
        time.sleep(args.delay)

    for t in safe_deletes:
        for attempt in range(4):
            r = client.post({
                "action": "delete",
                "title": t,
                "reason": "Phase 1c : suppression d'ancien modèle de compétence orphelin (0 utilisation) à icône brisée",
                "token": client.csrf_token,
            })
            if r.get("error", {}).get("code") == "ratelimited":
                time.sleep(25 * (attempt + 1))
                continue
            print(f"  [DEL]  {t}: {'Success' if 'delete' in r else r}")
            break
        time.sleep(args.delay)

    # Purge affected class & skill pages
    to_purge = ["Mystique", "Chaman", "Druide", "Archidruide", "Héros", "Prédateur"] + COLON_TEMPLATES
    client.post({"action": "purge", "titles": "|".join(to_purge), "forcelinkupdate": "1"})
    print(f"Purgé : {len(to_purge)} pages.")


if __name__ == "__main__":
    main()
