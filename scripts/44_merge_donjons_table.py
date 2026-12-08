#!/usr/bin/env python3
"""
Script 44 : Fusionne les deux tableaux de la page [[Donjons]] en un seul tableau
triable unifié dans Module:Bestiaire/data + Module:Bestiaire (p.donjons), en croisant :
- Tableau 1 (accès/prérequis, horaires de siège, bienfait de possession, sous-sols, Cirque, Cavernes Ardentes)
- Tableau 2 (type, niveaux des monstres, boss principaux depuis les données 2026)
"""

import importlib.util
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_LUA = ROOT / "output" / "bestiaire" / "modules" / "Bestiaire__data.lua"
MOD_LUA = ROOT / "output" / "bestiaire" / "modules" / "Bestiaire.lua"

# Table unifiée complète (ordre de progression du jeu)
MERGED_DONJONS = [
    {
        "nom": "[[Le Temple du clair de lune|Temple du Clair de Lune]]",
        "dtype": "Donjon classique",
        "acces": "Niv. 10 (rec. 20–50)",
        "lv_min": 30, "lv_max": 63,
        "siege": "Sam. (1) / Dim. (2) 14h00 UTC<br>'''+2,5 %''' [[Humanoïde]]",
        "boss": "Abhuva (niv. 50)<br>Oforia (niv. 40)",
    },
    {
        "nom": "[[Les Mines Oubliées|Mines Oubliées]]",
        "dtype": "Donjon classique",
        "acces": "Niv. 35 (rec. 50–70)",
        "lv_min": 50, "lv_max": 73,
        "siege": "Sam. (1) / Dim. (2) 15h00 UTC<br>'''+2,5 %''' [[Mort-Vivant]]",
        "boss": "Etalleur de Cervelle-1 (niv. 70)<br>Taranida (niv. 70)<br>Cri Primal (niv. 60)",
    },
    {
        "nom": "[[La Vallée de cristal|Vallée de Cristal]]",
        "dtype": "Donjon classique",
        "acces": "Niv. 55 (rec. 70–90)",
        "lv_min": 50, "lv_max": 90,
        "siege": "Sam. (1) / Dim. (2) 16h00 UTC<br>'''+2,5 %''' [[Dragon]]",
        "boss": "Likirus (niv. 90)<br>Crustalino (niv. 80)",
    },
    {
        "nom": "[[La Vallée de cristal|Vallée de Cristal]] (Cachée)",
        "dtype": "Donjon caché",
        "acces": "Niv. 55 (Koala)",
        "lv_min": 70, "lv_max": 90,
        "siege": "—",
        "boss": "Likirus (niv. 90)<br>Cerveau d'Alien (niv. 89)<br>Draconide (niv. 85)<br>Crustalino (niv. 80)<br>Foreur de Cristal (niv. 80)<br>Vengeur Sombre (niv. 75)",
    },
    {
        "nom": "[[Le Plateau de Palmir|Plateau de Palmir]]",
        "dtype": "Donjon classique",
        "acces": "Niv. 70 (rec. 90–120)",
        "lv_min": 79, "lv_max": 120,
        "siege": "Sam. (1) / Dim. (2) 17h00 UTC<br>'''+2,5 %''' [[Démon]]",
        "boss": "Baphomet (niv. 120)<br>Takin (niv. 110)<br>Soulseeker (niv. 108)",
    },
    {
        "nom": "[[Le Plateau de Palmir|Plateau de Palmir]] (Caché)",
        "dtype": "Donjon caché",
        "acces": "Niv. 70 (Koala)",
        "lv_min": 90, "lv_max": 113,
        "siege": "—",
        "boss": "Takin (niv. 110)<br>Revenant Cauchemardesque (niv. 108)<br>Soulseeker (niv. 108)<br>Anubis (niv. 105)<br>Kingborn (niv. 105)<br>Cogneuse Hâtive (niv. 100)<br>''… et 3 autres''",
    },
    {
        "nom": "[[Les Ruines d'El Kassia|Ruines d'El Kassia]]",
        "dtype": "Donjon classique",
        "acces": "Niv. 105 (rec. 120–145)",
        "lv_min": 125, "lv_max": 145,
        "siege": "Sam. 23h00 UTC<br>'''+2,5 %''' [[Mécha]]",
        "boss": "Raa, Maître des Lieux (niv. 145)",
    },
    {
        "nom": "[[Les Ruines d'El Kassia|Ruines d'El Kassia]] (Caché)",
        "dtype": "Donjon caché",
        "acces": "Niv. 105 (Koala)",
        "lv_min": 125, "lv_max": 145,
        "siege": "—",
        "boss": "Raa, Maître des Lieux (niv. 145)",
    },
    {
        "nom": "[[Le Donjon Espoir|Donjon Espoir]]",
        "dtype": "Donjon de quête",
        "acces": "Niv. 138 + quêtes Espoir",
        "lv_min": 143, "lv_max": 185,
        "siege": "—",
        "boss": "Rêve Accompli de Lucian (niv. 175)<br>Imitation de la Sorcière Absolue (niv. 165)",
    },
    {
        "nom": "[[L'Antre des Dragons|Antre des Dragons]]",
        "dtype": "Donjon classique",
        "acces": "Niv. 120 (rec. 145+)",
        "lv_min": 130, "lv_max": 158,
        "siege": "Sam. 20h00 UTC<br>'''+3 %''' [[Esprit]]",
        "boss": "Furion (niv. 158)",
    },
    {
        "nom": "[[L'Antre de la Griffe-Noire|Antre de la Griffe-Noire]]",
        "dtype": "Donjon classique",
        "acces": "Niv. 130 (rec. 155+)",
        "lv_min": 155, "lv_max": 170,
        "siege": "Dim. 18h00 UTC<br>'''+3 %''' [[Bête]]",
        "boss": "Toktokkie (niv. 170)",
    },
    {
        "nom": "[[L'Antre de la Griffe-Noire|Antre de la Griffe-Noire]] (Caché)",
        "dtype": "Donjon caché",
        "acces": "Niv. 130 (Koala)",
        "lv_min": 158, "lv_max": 170,
        "siege": "—",
        "boss": "Toktokkie (niv. 170)",
    },
    {
        "nom": "[[Le Repaire de Brise-Dune|Repaire des Brise-Dune]]",
        "dtype": "Donjon classique",
        "acces": "Niv. 140 (rec. 160+)",
        "lv_min": 155, "lv_max": 190,
        "siege": "Sam. 21h00 UTC<br>'''+3 %''' [[Humanoïde]]",
        "boss": "Tamahakan (niv. 190)",
    },
    {
        "nom": "[[Le Repaire de Brise-Dune|Repaire des Brise-Dune]] (Caché)",
        "dtype": "Donjon caché",
        "acces": "Niv. 140 (Koala)",
        "lv_min": 165, "lv_max": 190,
        "siege": "—",
        "boss": "Tamahakan (niv. 190)",
    },
    {
        "nom": "[[Les Cavernes Ardentes]] (Solo)",
        "dtype": "Instance (Solo)",
        "acces": "Niv. 1+ (difficulté adaptative)",
        "lv_min": 1, "lv_max": 170,
        "siege": "—",
        "boss": "Vulcanos",
    },
    {
        "nom": "[[Le Repaire des Ours|Repaire des Ours]]",
        "dtype": "Instance",
        "acces": "Niv. 30+ (rec. 30–170+)",
        "lv_min": 10, "lv_max": 235,
        "siege": "—",
        "boss": "Ensorceleuse Alizea (niv. 45–180)<br>Grand Bonhomme de Neige (niv. 20–180)",
    },
    {
        "nom": "[[Cubric]]",
        "dtype": "Donjon Maître",
        "acces": "Niv. 148 + Classe Maître",
        "lv_min": 160, "lv_max": 185,
        "siege": "—",
        "boss": "Butkadah (niv. 185)<br>Butkadah Ressuscité (niv. 185)",
    },
    {
        "nom": "[[Le sous sol du Clair de Lune|Sous-sol du Clair de Lune]]",
        "dtype": "Sous-sol (Maître)",
        "acces": "Niv. 150 + Classe Maître",
        "lv_min": 150, "lv_max": 170,
        "siege": "—",
        "boss": "''Boss du Sous-sol du Clair de Lune''",
    },
    {
        "nom": "[[Le sous sol des Mines Oubliées|Sous-sol des Mines Oubliées]]",
        "dtype": "Sous-sol (Maître)",
        "acces": "Niv. 150 + Classe Maître",
        "lv_min": 150, "lv_max": 170,
        "siege": "—",
        "boss": "''Boss du Sous-sol des Mines Oubliées''",
    },
    {
        "nom": "[[Le sous sol de la Vallée de Cristal|Sous-sol de la Vallée de Cristal]]",
        "dtype": "Sous-sol (Maître)",
        "acces": "Niv. 150 + Classe Maître",
        "lv_min": 150, "lv_max": 170,
        "siege": "—",
        "boss": "''Boss du Sous-sol de la Vallée de Cristal''",
    },
    {
        "nom": "[[Le sous sol du Plateau de Palmir|Sous-sol du Plateau de Palmir]]",
        "dtype": "Sous-sol (Maître)",
        "acces": "Niv. 150 + Classe Maître",
        "lv_min": 150, "lv_max": 170,
        "siege": "—",
        "boss": "''Boss du Sous-sol du Plateau de Palmir''",
    },
    {
        "nom": "[[Le Cirque de l'Arachnide Ardente|Cirque de l'Arachnide Ardente]]",
        "dtype": "Donjon Maître",
        "acces": "Niv. 150 + Classe Maître",
        "lv_min": 150, "lv_max": 170,
        "siege": "—",
        "boss": "''Boss du Cirque''",
    },
    {
        "nom": "[[Le Monde Parallèle|Monde Parallèle]]",
        "dtype": "Donjon Maître",
        "acces": "Niv. 150+",
        "lv_min": 145, "lv_max": 200,
        "siege": "—",
        "boss": "Sorcière sans Cœur (niv. 200)<br>Esprit Draconique (niv. 190)<br>Furion Sanglant (niv. 190)<br>Takin Sanguinaire (niv. 190)<br>Tyran de la Mort Sacré (niv. 190)<br>Sorcière sans Pitié (niv. 180)<br>''… et 13 autres''",
    },
    {
        "nom": "[[L'île des Dieux Déchus|Île des Dieux Déchus]]",
        "dtype": "Zone / Donjon Maître",
        "acces": "Niv. 150+ (billet + quêtes Vulcanos)",
        "lv_min": 160, "lv_max": 201,
        "siege": "—",
        "boss": "Bellatrix (niv. 200–201)<br>Démon (niv. 200–201)<br>Gladias (niv. 200–201)<br>Helonia (niv. 200–201)<br>Julius (niv. 200–201)<br>Mark (niv. 200–201)<br>Behemoth (niv. 190)",
    },
    {
        "nom": "[[Les Anciennes Ruines|Anciennes Ruines]]",
        "dtype": "Donjon Maître",
        "acces": "Niv. 160 + Maître + quêtes Hecktor",
        "lv_min": 25, "lv_max": 210,
        "siege": "—",
        "boss": "Grand Maître Hector (niv. 210)<br>Golem de Cristal (niv. 190–205)<br>Meurtrier Sanguinaire (niv. 190–205)<br>Grand Maître Hecktor (niv. 200)<br>Bonhomme de Neige en Cristal (niv. 191)<br>Ombre d'Hector (niv. 185)<br>''… et 7 autres''",
    },
    {
        "nom": "[[Devildom]]",
        "dtype": "Donjon HL",
        "acces": "Niv. 175 + Maître + quêtes d'accès",
        "lv_min": 180, "lv_max": 225,
        "siege": "—",
        "boss": "Reviac, Maître de Devildom (niv. 225)<br>Blargon Ancestrale (niv. 220)<br>Champion de Reviac (niv. 220)<br>Démon Sylvain Ancestrale (niv. 220)<br>Golem de Magma (niv. 220)<br>Golem de Magma Ancestrale (niv. 220)<br>''… et 20 autres''",
    },
    {
        "nom": "[[Les Cavernes Ardentes]] (Groupe)",
        "dtype": "Donjon HL (200+)",
        "acces": "Niv. 200 + quêtes « Carbuncle Séculaire »",
        "lv_min": 200, "lv_max": 220,
        "siege": "—",
        "boss": "Vulcanos (Groupe)",
    },
    {
        "nom": "[[La_Forteresse_Céleste|La Forteresse Céleste]]",
        "dtype": "Donjon HL (200+)",
        "acces": "Niv. 200 + Maître + quêtes Forteresse",
        "lv_min": 215, "lv_max": 235,
        "siege": "—",
        "boss": "Squelette diabolique ressuscité (niv. 235)<br>Squelette du diable (niv. 235)<br>Chasseur de troll cruel (niv. 225)<br>Chasseur de troll aux yeux rouge (niv. 215)",
    },
    {
        "nom": "Le Labyrinthe des Éclairés",
        "dtype": "Donjon HL (200+)",
        "acces": "Niv. 200+",
        "lv_min": 220, "lv_max": 238,
        "siege": "—",
        "boss": "Garde Grade D (niv. 238)<br>Garde Grade C (niv. 235)<br>Garde Grade B (niv. 232)<br>Garde Grade A (niv. 230)",
    },
    {
        "nom": "Sous-Monde Crépusculaire",
        "dtype": "Donjon HL (200+)",
        "acces": "Niv. 200+",
        "lv_min": 200, "lv_max": 270,
        "siege": "—",
        "boss": "Phénix Chaotique (niv. 270)<br>Liste des chefs de Timru (niv. 265)<br>Nom Chaotique (niv. 260)<br>Race Chaotique (niv. 260)<br>Rampant Chaotique (niv. 260)<br>NOC Drago (niv. 250)<br>''… et 6 autres''",
    },
    {
        "nom": "Alcatraz (Vulcain)",
        "dtype": "Donjon HL (200+)",
        "acces": "Niv. 200+",
        "lv_min": 240, "lv_max": 280,
        "siege": "—",
        "boss": "Boucher de Vulcain (niv. 260–280)<br>L'alchimiste des ténèbres, Saragon (niv. 250–275)<br>L'ombre du faucheur, Necron (niv. 250–275)<br>La bête sanguinaire, Karmos (niv. 240–275)",
    },
]


def lua_esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def main():
    # 1. Mettre à jour Bestiaire__data.lua (remplacer uniquement la table donjons = { ... })
    data_txt = DATA_LUA.read_text(encoding="utf-8")
    lines = ["  donjons = {"]
    for d in MERGED_DONJONS:
        lines.append(
            f'    {{nom="{lua_esc(d["nom"])}", dtype="{lua_esc(d["dtype"])}", '
            f'acces="{lua_esc(d["acces"])}", lv_min={d["lv_min"]}, lv_max={d["lv_max"]}, '
            f'siege="{lua_esc(d["siege"])}", boss="{lua_esc(d["boss"])}"}},'
        )
    lines.append("  },")
    new_donjons_block = "\n".join(lines)

    new_data_txt, n = re.subn(
        r"  donjons = \{.*?\n  \},",
        new_donjons_block,
        data_txt,
        count=1,
        flags=re.S,
    )
    assert n == 1, "Impossible de trouver le bloc donjons = { ... } dans Bestiaire__data.lua"
    DATA_LUA.write_text(new_data_txt, encoding="utf-8")

    # 2. Mettre à jour Bestiaire.lua (p.donjons avec les 6 colonnes unifiées)
    mod_txt = MOD_LUA.read_text(encoding="utf-8")
    new_p_donjons = r"""-- {{#invoke:Bestiaire|donjons}}
function p.donjons(frame)
    local out = {
        '{| class="article-table sortable" style="width:100%; font-size:93%;"',
        '! Donjon / Instance !! Type !! Accès / Prérequis !! Niveaux des monstres !! Siège (UTC) & Bienfait !! Boss principaux'
    }

    for _, d in ipairs(data.donjons) do
        local sort_lv = string.format('%04d', d.lv_min)
        local lv_txt = (d.lv_min == d.lv_max) and tostring(d.lv_min) or (tostring(d.lv_min) .. '–' .. tostring(d.lv_max))
        local acces = d.acces or '—'
        local siege = d.siege or '—'
        out[#out + 1] = '|-'
        out[#out + 1] = '| ' .. d.nom
            .. ' || ' .. d.dtype
            .. ' || ' .. acces
            .. ' || data-sort-value="' .. sort_lv .. '" style="text-align:center;" | ' .. lv_txt
            .. ' || ' .. siege
            .. ' || ' .. d.boss
    end

    out[#out + 1] = '|}'
    return table.concat(out, '\n')
end"""

    new_mod_txt, n2 = re.subn(
        r"-- \{\{#invoke:Bestiaire\|donjons\}\}.*?^end",
        lambda _: new_p_donjons,
        mod_txt,
        count=1,
        flags=re.S | re.M,
    )
    assert n2 == 1, "Impossible de trouver p.donjons dans Bestiaire.lua"
    MOD_LUA.write_text(new_mod_txt, encoding="utf-8")

    # 3. Publier Module:Bestiaire/data, Module:Bestiaire et fusionner [[Donjons]]
    spec = importlib.util.spec_from_file_location("u", ROOT / "scripts" / "35_extract_and_upload_equip_icons.py")
    umod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(umod)
    umod.load_env(ROOT / ".env")
    wiki = umod.WikiUploader()
    wiki.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    tok = wiki.get({"action": "query", "meta": "tokens", "type": "csrf"})["query"]["tokens"]["csrftoken"]

    for title, path, summary in [
        ("Module:Bestiaire/data", DATA_LUA, "Fusion des données Donjons (accès, sièges, bienfaits, niveaux monstres, boss)"),
        ("Module:Bestiaire",      MOD_LUA,  "Tableau unifié à 6 colonnes dans p.donjons"),
    ]:
        res = wiki.post_form({
            "action": "edit",
            "title": title,
            "text": path.read_text(encoding="utf-8"),
            "summary": summary,
            "token": tok,
            "bot": "1",
        })
        print(f"{title:25s} ->", res.get("edit", {}).get("result") or res)

    # Lire [[Donjons]] actuelle et préserver la galerie CARTES_DONJONS
    r = wiki.get({"action": "query", "titles": "Donjons", "prop": "revisions", "rvprop": "content", "rvslots": "main"})
    cur = next(iter(r["query"]["pages"].values()))["revisions"][0]["slots"]["main"]["*"]
    m_gal = re.search(r"<!-- CARTES_DONJONS_DEBUT -->.*?<!-- CARTES_DONJONS_FIN -->", cur, flags=re.S)
    gal_block = m_gal.group(0) if m_gal else ""

    new_donjons_page = f"""== [[Donjons]] ==

Les '''donjons et instances''' de Rappelz permettent d'acquérir beaucoup plus d'expérience et des équipements rares (voir aussi [[Les Boss]] et [[Les Cartes de Boss]]). Cependant, les monstres y sont beaucoup plus forts, c'est pour cela qu'il est préférable d'y aller en groupe de 8 personnes au maximum.

Depuis l'épic 9.6, la possession d'un donjon (via les sièges du week-end, d'une durée de 2h) offre à toute la guilde un bienfait d'augmentation de dégâts face à un type de créatures.

== Tableau récapitulatif des Donjons ==
''Cliquez sur l'en-tête d'une colonne pour trier le tableau (niveau des monstres, type, etc.).''

{{{{#invoke:Bestiaire|donjons}}}}

== Donjons cachés (version « hard ») ==
Il est également possible d'accéder à une version cachée des donjons (de [[La Vallée de cristal]] au [[Le Repaire de Brise-Dune|Repaire de Brise-Dune]]) où les monstres sont plus puissants et fournissent davantage d'expérience et des butins plus rares que dans un donjon normal.

Les monstres y ont une barre de vie moindre, mais infligent de très gros saignements et débuffs. Pour y accéder, il faut trouver et tuer le '''koala''' qui patrouille dans la version normale du donjon : en mourant, il ouvre un portail vers la version cachée pendant 10 minutes (le koala ne peut pas être fragué ni assommé, et résiste aux sorts de contrôle).

''Note : si le joueur se déconnecte dans un donjon caché, à la reconnexion il est renvoyé à l'entrée de la version normale du donjon.''

{gal_block}

[[Catégorie:Lieux]]
"""
    res = wiki.post_form({
        "action": "edit",
        "title": "Donjons",
        "text": new_donjons_page,
        "summary": "Fusion des 2 tableaux en un seul tableau triable unifié (accès, niveaux, sièges, bienfaits, boss)",
        "token": tok,
        "bot": "1",
    })
    print("Donjons                   ->", res.get("edit", {}).get("result") or res)

    p = wiki.get({"action": "parse", "page": "Donjons", "prop": "text"})
    html = p["parse"]["text"]["*"]
    print(f"Verify Donjons: len={len(html)}, scribunto_err={'scribunto-error' in html}, tables={html.count('<table')}")


if __name__ == "__main__":
    main()
