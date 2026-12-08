#!/usr/bin/env python3
"""
Script 43 : Ajoute les cartes officielles HD (Carte_Donjon_*.jpg) sur les pages de donjons
(directement visible sur Les Cavernes Ardentes qui n'avait aucune carte, et en bloc
repliable sur les autres donjons pour préserver leurs cartes annotées existantes),
ainsi que la liste des PNJ internes (Cubric, Devildom, Île des Dieux Déchus).
"""

import importlib.util
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent

# (titre_wiki, [(fichier_carte, légende), ...], zone_pnj_optionnelle, visible_par_defaut)
DUNGEON_PAGES = [
    (
        "Les Cavernes Ardentes",
        [("Carte_Donjon_Cavernes_Ardentes.jpg", "Carte officielle des Cavernes Ardentes (Antre de Vulcanos)")],
        None,
        True,
    ),
    (
        "Le Temple du clair de lune",
        [
            ("Carte_Donjon_Clair_de_Lune_1.jpg", "Temple du Clair de Lune 1 (officiel)"),
            ("Carte_Donjon_Clair_de_Lune_2.jpg", "Temple du Clair de Lune 2 (officiel)"),
        ],
        None,
        False,
    ),
    (
        "Les Mines Oubliées",
        [
            ("Carte_Donjon_Mines_Oubliees_1.jpg", "Première Mine Oubliée (officiel)"),
            ("Carte_Donjon_Mines_Oubliees_2.jpg", "Deuxième Mine Oubliée (officiel)"),
        ],
        None,
        False,
    ),
    (
        "La Vallée de cristal",
        [
            ("Carte_Donjon_Vallee_Cristal_1.jpg", "Première Vallée de Cristal (officiel)"),
            ("Carte_Donjon_Vallee_Cristal_2.jpg", "Deuxième Vallée de Cristal (officiel)"),
        ],
        None,
        False,
    ),
    (
        "Le Plateau de Palmir",
        [
            ("Carte_Donjon_Palmir_1.jpg", "Sanctuaire de Palmir 1 (officiel)"),
            ("Carte_Donjon_Palmir_2.jpg", "Sanctuaire de Palmir 2 (officiel)"),
        ],
        None,
        False,
    ),
    (
        "Les Ruines d'El Kassia",
        [("Carte_Donjon_El_Kassia.jpg", "Ruines d'El Kassia (officiel)")],
        None,
        False,
    ),
    (
        "L'Antre des Dragons",
        [("Carte_Donjon_Antre_Dragons.jpg", "Antre des Dragons (officiel)")],
        None,
        False,
    ),
    (
        "L'Antre de la Griffe-Noire",
        [("Carte_Donjon_Griffe_Noire.jpg", "Antre de la Griffe-Noire (officiel)")],
        None,
        False,
    ),
    (
        "Le Repaire de Brise-Dune",
        [("Carte_Donjon_Brise_Dune.jpg", "Repaire de Brise-Dune (officiel)")],
        None,
        False,
    ),
    (
        "Cubric",
        [("Carte_Donjon_Cubric.jpg", "Donjon Cubric (officiel)")],
        "Donjon Cubric",
        False,
    ),
    (
        "Le sous sol du Clair de Lune",
        [("Carte_Donjon_SousSol_Clair_de_Lune.jpg", "Sous-sol du Clair de Lune (officiel)")],
        None,
        False,
    ),
    (
        "Le sous sol des Mines Oubliées",
        [("Carte_Donjon_SousSol_Mines.jpg", "Sous-sol des Mines Oubliées (officiel)")],
        None,
        False,
    ),
    (
        "Le sous sol de la Vallée de Cristal",
        [("Carte_Donjon_SousSol_Cristal.jpg", "Sous-sol de la Vallée de Cristal (officiel)")],
        None,
        False,
    ),
    (
        "Le sous sol du Plateau de Palmir",
        [("Carte_Donjon_SousSol_Palmir.jpg", "Sous-sol du Plateau de Palmir (officiel)")],
        None,
        False,
    ),
    (
        "Le Cirque de l'Arachnide Ardente",
        [("Carte_Donjon_Cirque.jpg", "Cirque de l'Arachnide Ardente (officiel)")],
        None,
        False,
    ),
    (
        "Le Monde Parallèle",
        [("Carte_Donjon_Monde_Parallele.jpg", "Monde Parallèle (officiel)")],
        None,
        False,
    ),
    (
        "Les Anciennes Ruines",
        [("Carte_Donjon_Anciennes_Ruines.jpg", "Anciennes Ruines (officiel)")],
        None,
        False,
    ),
    (
        "Devildom",
        [("Carte_Donjon_Devildom.jpg", "Devildom (officiel)")],
        "Devildom",
        False,
    ),
    (
        "La Forteresse Céleste",
        [("Carte_Donjon_Forteresse_Celeste.jpg", "La Forteresse Céleste (officiel)")],
        None,
        False,
    ),
    (
        "L'île des Dieux Déchus",
        [],
        "Ile des Dieux Déchus",
        False,
    ),
]


def main():
    spec = importlib.util.spec_from_file_location("u", ROOT / "scripts" / "35_extract_and_upload_equip_icons.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.load_env(ROOT / ".env")
    wiki = mod.WikiUploader()
    wiki.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    tok = wiki.get({"action": "query", "meta": "tokens", "type": "csrf"})["query"]["tokens"]["csrftoken"]

    titles = [d[0] for d in DUNGEON_PAGES]
    r = wiki.get({
        "action": "query",
        "titles": "|".join(titles),
        "prop": "revisions",
        "rvprop": "content",
        "rvslots": "main",
    })
    by_title = {
        p["title"]: p["revisions"][0]["slots"]["main"]["*"]
        for p in r["query"]["pages"].values()
        if "missing" not in p
    }

    for title, maps, npc_zone, visible in DUNGEON_PAGES:
        txt = by_title.get(title)
        if txt is None:
            print(f"SKIP {title} (introuvable)")
            continue

        parts = ["<!-- CARTE_OFFICIELLE_DEBUT -->"]
        if maps:
            if visible:
                parts.append("== Carte du donjon ==")
                for fname, cap in maps:
                    parts.append(f"[[Fichier:{fname}|centré|vignette|550px|{cap}]]")
            else:
                parts.append("== Carte officielle du jeu ==")
                parts.append('<div class="mw-collapsible mw-collapsed" data-expandtext="Afficher la carte officielle" data-collapsetext="Masquer la carte officielle">')
                if len(maps) == 1:
                    fname, cap = maps[0]
                    parts.append(f"[[Fichier:{fname}|centré|vignette|550px|{cap}]]")
                else:
                    parts.append('<gallery mode="packed" heights="240">')
                    for fname, cap in maps:
                        parts.append(f"Fichier:{fname}|{cap}")
                    parts.append("</gallery>")
                parts.append("</div>")

        if npc_zone:
            parts.append("== PNJ du donjon ==")
            parts.append('<div class="mw-collapsible mw-collapsed" data-expandtext="Afficher les PNJ" data-collapsetext="Masquer les PNJ">')
            parts.append(f"{{{{#invoke:PNJ|zone|{npc_zone}}}}}")
            parts.append("</div>")

        parts.append("<!-- CARTE_OFFICIELLE_FIN -->")
        block = "\n".join(parts)

        if "<!-- CARTE_OFFICIELLE_DEBUT -->" in txt:
            new_txt = re.sub(
                r"<!-- CARTE_OFFICIELLE_DEBUT -->.*?<!-- CARTE_OFFICIELLE_FIN -->",
                block,
                txt,
                flags=re.S,
            )
        else:
            m = re.search(r"\n?\[\[Catégorie:", txt)
            if m:
                new_txt = txt[:m.start()].rstrip() + "\n\n" + block + "\n\n" + txt[m.start():].lstrip("\n")
            else:
                new_txt = txt.rstrip() + "\n\n" + block + "\n"

        if new_txt == txt:
            print(f"{title:38s} -> inchangé")
            continue

        res = wiki.post_form({
            "action": "edit",
            "title": title,
            "text": new_txt,
            "summary": "Ajout de la carte officielle du donjon" + (" et des PNJ internes" if npc_zone else ""),
            "token": tok,
            "bot": "1",
        })
        print(f"{title:38s} ->", res.get("edit", {}).get("result") or res)

    # Vérification rapide sans erreur Scribunto sur Cavernes Ardentes & Cubric
    for check_title in ("Les Cavernes Ardentes", "Cubric", "Devildom"):
        p = wiki.get({"action": "parse", "page": check_title, "prop": "text"})
        html = p["parse"]["text"]["*"]
        print(f"Verify {check_title:24s} : len={len(html):6d}, scribunto_err={'scribunto-error' in html}")


if __name__ == "__main__":
    main()
