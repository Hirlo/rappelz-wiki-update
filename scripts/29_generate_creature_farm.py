#!/usr/bin/env python3
"""
Phase 5 — Génère et publie la page `Ferme aux créatures` à partir de `extracted/rdb/db_creaturefarm.rdb`,
et ajoute le lien dans `Wiki Rappelz France` et `MediaWiki:Wiki-navigation`.
Dry-run par défaut ; passer --apply pour publier sur Fandom.
"""

import argparse
import os
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

pub = import_module("09_publish_wiki")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_PATH = BASE_DIR / "extracted/rdb/db_creaturefarm.rdb"
OUT_PATH = BASE_DIR / "output/familiers/Ferme aux créatures.wiki"


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def build_wikitext() -> str:
    b = RDB_PATH.read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    rows = [struct.unpack_from("<4B", b, 132 + i * 4) for i in range(cnt)]

    # Extract cost matrix (form 1..3 x enhance_level 0..5) from rate 0 (verified identical across all 7 rarities)
    cost = {}
    for rate, form, enh, tkt in rows:
        if rate == 0:
            cost[(form, enh)] = tkt

    evo_labels = {
        1: "Évolution 1 (Basique / Niv. 1–50)",
        2: "Évolution 2 (Niv. 50–100)",
        3: "Évolution 3 (Niv. 100+)",
    }

    lines = [
        "La '''Ferme aux créatures''' permet de confier vos [[Familiers|familiers]] à un PNJ afin qu'ils gagnent passivement de l'expérience sans être invoqués en combat (données issues de <code>db_creaturefarm.rdb</code>).",
        "",
        "* Voir aussi : [[Familiers]] • [[Table d'expérience des familiers]] • [[Combinaisons de familiers]] • [[Familiers ramasseurs]]",
        "",
        "== Coût en tickets de Ferme ==",
        "Le nombre de '''tickets de Ferme''' requis pour déposer une créature dépend de son '''évolution''' (Évo 1 à Évo 3) et de son '''stade de combinaison''' (S0 à S5). Il est identique quelle que soit la rareté de la créature (de [[Basiques|Basique]] à [[Epiques|Épique]]).",
        "",
        '{| class="wikitable" style="width:100%; text-align:center;"',
        '! style="text-align:left;" | Évolution !! S0 !! S1 !! S2 !! S3 !! S4 !! S5',
    ]
    for form in (1, 2, 3):
        vals = " || ".join(f"'''{cost[(form, s)]}'''" for s in range(6))
        lines.append("|-")
        lines.append(f'| style="text-align:left;" | {evo_labels[form]} || {vals}')
    lines.extend([
        "|}",
        "",
        "== Fonctionnement général ==",
        "* Les créatures placées à la Ferme consomment un ticket (durée standard 1 jour ou 7 jours selon le type de billet) et accumulent de l'expérience en continu.",
        "* Le niveau maximal atteignable à la Ferme dépend du niveau de votre personnage et des limites d'évolution de la créature (voir [[Table d'expérience des familiers]]).",
        "* Plus une créature est évoluée et stadée (S1 → S5), plus son coût en tickets augmente.",
        "",
        "[[Catégorie:Créatures]]",
        "[[Catégorie:Familier]]",
        "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Generate and publish Ferme aux créatures")
    parser.add_argument("--apply", action="store_true", help="Publish to Fandom")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    wiki = build_wikitext()
    OUT_PATH.write_text(wiki, encoding="utf-8")
    print(f"[GEN] {OUT_PATH} ({len(wiki)} o)")

    if not args.apply:
        print("=== DRY-RUN MODE (pass --apply to publish) ===")
        return

    client = pub.MediaWikiClient(pub.API_URL)
    client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])

    r = client.edit_page("Ferme aux créatures", wiki, "Phase 5 : création de la page Ferme aux créatures depuis db_creaturefarm.rdb")
    print("[OK] Ferme aux créatures:", r.get("edit", {}).get("result", r))
    time.sleep(1.0)

    # Link in Wiki Rappelz France & MediaWiki:Wiki-navigation
    home_path = BASE_DIR / "output/navigation/Wiki Rappelz France.wiki"
    home_txt = home_path.read_text(encoding="utf-8")
    if "[[Ferme aux créatures]]" not in home_txt:
        home_txt = home_txt.replace("* [[Familiers ramasseurs]]", "* [[Familiers ramasseurs]] • [[Ferme aux créatures]]")
        home_path.write_text(home_txt, encoding="utf-8")
        rh = client.edit_page("Wiki Rappelz France", home_txt, "Phase 5 : ajout du lien vers [[Ferme aux créatures]]")
        print("[OK] Wiki Rappelz France:", rh.get("edit", {}).get("result", rh))
        time.sleep(1.0)

    nav_path = BASE_DIR / "output/navigation/MediaWiki_Wiki-navigation.wiki"
    nav_txt = nav_path.read_text(encoding="utf-8")
    if "***Ferme aux créatures" not in nav_txt:
        nav_txt = nav_txt.replace("***Combinaisons de familiers", "***Combinaisons de familiers\n***Ferme aux créatures")
        nav_path.write_text(nav_txt, encoding="utf-8")
        rn = client.edit_page("MediaWiki:Wiki-navigation", nav_txt, "Phase 5 : ajout de Ferme aux créatures dans le menu")
        print("[OK] MediaWiki:Wiki-navigation:", rn.get("edit", {}).get("result", rn))


if __name__ == "__main__":
    main()
