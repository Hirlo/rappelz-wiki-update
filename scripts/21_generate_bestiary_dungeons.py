#!/usr/bin/env python3
"""
Chantier 9 (architecture dynamique Lua / Scribunto) :
Parse db_monster.rdb, db_dungeonresource.rdb, db_worldlocation.rdb et db_string_fr.rdb
pour générer :
  - output/bestiaire/modules/Bestiaire__data.lua  -> Module:Bestiaire/data
  - output/bestiaire/modules/Bestiaire.lua        -> Module:Bestiaire
  - output/bestiaire/Les Boss.wiki                -> Page dédiée "Les Boss"
  - output/bestiaire/sous_pages/Donjons.wiki      -> Bloc CATALOGUE pour la page "Donjons"
"""

import re
import struct
import sys
from collections import defaultdict
from importlib import import_module
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
p02 = import_module("02_parse_rdb")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
OUT_DIR = BASE_DIR / "output/bestiaire"
MOD_DIR = OUT_DIR / "modules"
SUB_DIR = OUT_DIR / "sous_pages"

TAG_RE = re.compile(r"<[^>]*>")

RACE_FR = {
    0: "Autre",
    1: "Bête",
    2: "Humanoïde",
    3: "Esprit",
    4: "Ange",
    5: "Démon",
    6: "Mécha",
    7: "Dragon",
    8: "Mort-Vivant",
    9: "Humain",
    11: "Végétal / Esprit",
    12: "Insecte",
}

BAD_NAME_SUBSTRS = (
    "test",
    "scarecrow",
    "summon scroll",
    "dummy",
    "totem d'effroi",
    "numéro ",
    "pet_",
    "npc_",
    "gm_",
    "debug",
    "unused",
    "cœur du donjon",
    "coeur du donjon",
    "pierre sacrée",
    "roc changeant",
    "sanctuaire des dragons",
    "de ullr",
)

BAD_EXACT_NAMES = {
    "bombe",
    "soldat de",
}

BAD_LOC_SUBSTRS = (
    "donjon instancié",
    "test",
    "arène - proximité",
)

# Mapping des balises de donjons de l'Île Perdue avant nettoyage des <...>
RAW_LOC_MAP = {
    "Donjon de l'Ile Perdue<Temple of Lost Souls>": "Antre de la Griffe-Noire",
    "Donjon de l'Ile Perdue<Temple of the Exile>": "Repaire des Brise-Dune",
    "Donjon de l'Ile Perdue": "Antre des Dragons",
    "Donjon Caché de l'Ile Perdue<Temple of Lost Souls>": "Antre de la Griffe-Noire (Caché)",
    "Donjon Caché de l'Ile Perdue<Temple of the Exile>": "Repaire des Brise-Dune (Caché)",
    "Donjon Caché de l'Ile Perdue": "Antre des Dragons (Caché)",
}

# Normalisation légère des noms de zones pour regroupement propre
LOC_NORMALIZE = {
    "Ile des Apprentis": "Île des Apprentis",
    "Ile Perdue": "Île Perdue",
    "Ile des Dieux Déchus": "Île des Dieux Déchus",
    "Donjon Cubric": "Cubric",
    "Sanctuaire de Palmir": "Plateau de Palmir",
    "Sanctuaire de Palmir Caché": "Plateau de Palmir (Caché)",
    "Sombre Sous-Monde": "Sous-Monde Crépusculaire",
    "Alcatraz": "Alcatraz (Vulcain)",
}

# Classification des donjons connus (pour la vue Donjons 2026)
DUNGEON_DEFS = [
    ("Temple du Clair de Lune", "Donjon classique", "[[Le Temple du clair de lune|Temple du Clair de Lune]]"),
    ("Mines Oubliées", "Donjon classique", "[[Les Mines Oubliées|Mines Oubliées]]"),
    ("Vallée de Cristal", "Donjon classique", "[[La Vallée de cristal|Vallée de Cristal]]"),
    ("Vallée de Cristal Cachée", "Donjon caché", "[[La Vallée de cristal|Vallée de Cristal]] (Cachée)"),
    ("Plateau de Palmir", "Donjon classique", "[[Le Plateau de Palmir|Plateau de Palmir]]"),
    ("Plateau de Palmir (Caché)", "Donjon caché", "[[Le Plateau de Palmir|Plateau de Palmir]] (Caché)"),
    ("El Kassia", "Donjon classique", "[[Les Ruines d'El Kassia|Ruines d'El Kassia]]"),
    ("El Kassia Caché", "Donjon caché", "[[Les Ruines d'El Kassia|Ruines d'El Kassia]] (Caché)"),
    ("Espoir", "Donjon de quête", "[[Le Donjon Espoir|Donjon Espoir]]"),
    ("Antre des Dragons", "Donjon classique", "[[L'Antre des Dragons|Antre des Dragons]]"),
    ("Antre des Dragons (Caché)", "Donjon caché", "[[L'Antre des Dragons|Antre des Dragons]] (Caché)"),
    ("Antre de la Griffe-Noire", "Donjon classique", "[[L'Antre de la Griffe-Noire|Antre de la Griffe-Noire]]"),
    ("Antre de la Griffe-Noire (Caché)", "Donjon caché", "[[L'Antre de la Griffe-Noire|Antre de la Griffe-Noire]] (Caché)"),
    ("Repaire des Brise-Dune", "Donjon classique", "[[Le Repaire de Brise-Dune|Repaire des Brise-Dune]]"),
    ("Repaire des Brise-Dune (Caché)", "Donjon caché", "[[Le Repaire de Brise-Dune|Repaire des Brise-Dune]] (Caché)"),
    ("Cubric", "Donjon Maître", "[[Cubric]]"),
    ("Repaire des Ours", "Instance", "[[Le Repaire des Ours|Repaire des Ours]]"),
    ("Monde Parallèle", "Donjon Maître", "[[Le Monde Parallèle|Monde Parallèle]]"),
    ("Anciennes Ruines", "Donjon Maître", "[[Les Anciennes Ruines|Anciennes Ruines]]"),
    ("Île des Dieux Déchus", "Zone / Donjon Maître", "[[L'île des Dieux Déchus|Île des Dieux Déchus]]"),
    ("Devildom", "Donjon HL", "[[Devildom]]"),
    ("Le labyrinthe des Éclairés", "Donjon HL", "Le Labyrinthe des Éclairés"),
    ("Forteresse Céleste", "Donjon HL (200+)", "[[La_Forteresse_Céleste|La Forteresse Céleste]]"),
    ("Sous-Monde Crépusculaire", "Donjon HL (200+)", "Sous-Monde Crépusculaire"),
    ("Alcatraz (Vulcain)", "Donjon HL (200+)", "Alcatraz (Vulcain)"),
]

DUNGEON_LOC_NAMES = {d[0] for d in DUNGEON_DEFS}


def clean_text(s: str) -> str:
    if not s:
        return ""
    s = TAG_RE.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def lua_str(s: str) -> str:
    s = str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "")
    return f'"{s}"'


def norm_loc(raw_loc: str) -> str:
    if raw_loc in RAW_LOC_MAP:
        return RAW_LOC_MAP[raw_loc]
    loc = clean_text(raw_loc)
    return LOC_NORMALIZE.get(loc, loc)


def classify_boss(mtype: int, grade: int, loc: str) -> str:
    low_loc = loc.lower()
    if "évènement" in low_loc or "evènement" in low_loc or "noël" in low_loc or "halloween" in low_loc:
        return "event"
    if "uniquement pour les quêtes" in low_loc:
        return "quete"
    if "caché" in low_loc or "cachée" in low_loc:
        return "donjon_cache"
    if mtype == 13 or (mtype == 9 and loc not in DUNGEON_LOC_NAMES):
        return "terrain"
    if mtype in (14, 15, 16) or loc in DUNGEON_LOC_NAMES:
        return "donjon"
    if mtype in (4, 12):
        return "miniboss"
    return "donjon" if grade >= 5 else "terrain"


def main():
    MOD_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)

    raw_strings = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    strings = {k: v["value"] for k, v in raw_strings.items()}

    # Parse db_monster.rdb
    all_mobs = []
    with open(RDB_DIR / "db_monster.rdb", "rb") as f:
        f.seek(128)
        cnt = struct.unpack("<I", f.read(4))[0]
        for _ in range(cnt):
            rec = f.read(552)
            ints = struct.unpack_from("<25i", rec, 0)
            fight_type = struct.unpack_from("<i", rec, 548)[0]
            raw_name = strings.get(ints[2], "")
            raw_loc = strings.get(ints[3], "")
            lv = ints[10]
            race_id = ints[11]
            mtype = ints[18]
            grade = ints[19]

            if not raw_name or raw_name.startswith("?") or lv <= 0:
                continue
            low_raw = raw_name.lower()
            if any(b in low_raw for b in BAD_NAME_SUBSTRS):
                continue

            name = clean_text(raw_name)
            loc = norm_loc(raw_loc)
            if not name or name.startswith("?") or len(name) < 2 or name.lower() in BAD_EXACT_NAMES:
                continue
            if any(b in loc.lower() for b in BAD_LOC_SUBSTRS):
                continue

            all_mobs.append({
                "name": name,
                "loc": loc,
                "lv": lv,
                "race": RACE_FR.get(race_id, "Autre"),
                "mtype": mtype,
                "grade": grade,
                "fight": fight_type,
            })

    # 1. Group bosses by (name, loc) so multi-tier bosses (e.g. Alcatraz 250-275) are clean single rows
    boss_groups = defaultdict(list)
    for m in all_mobs:
        is_boss = (
            m["grade"] >= 5
            or (m["grade"] == 4 and m["mtype"] in (9, 12, 13, 14, 15, 16))
            or (m["mtype"] == 4 and m["loc"] == "Repaire des Ours")
        )
        if not is_boss:
            continue
        # Exclure objets de siège (race Autre) et invocations niv. 1
        if m["race"] == "Autre" or m["lv"] <= 1:
            continue
        # Exclude generic low-level trash accidentally flagged grade=5 on Ile des Apprentis
        if m["loc"] == "Île des Apprentis" and m["mtype"] == 5:
            continue
        if not m["loc"]:
            continue
        boss_groups[(m["name"], m["loc"])].append(m)

    boss_list = []
    for (name, loc), entries in boss_groups.items():
        lvs = sorted({e["lv"] for e in entries})
        lv_min, lv_max = lvs[0], lvs[-1]
        # pick most common race & highest grade/mtype
        race = max({e["race"] for e in entries}, key=lambda r: sum(1 for e in entries if e["race"] == r))
        best = max(entries, key=lambda e: (e["grade"], e["mtype"], e["lv"]))
        cat = classify_boss(best["mtype"], best["grade"], loc)
        boss_list.append({
            "name": name,
            "loc": loc,
            "lv_min": lv_min,
            "lv_max": lv_max,
            "race": race,
            "cat": cat,
        })

    boss_list.sort(key=lambda b: (b["lv_min"], b["lv_max"], b["loc"], b["name"]))

    # 2. Build Dungeon & Endgame summary from all_mobs + boss_list
    mobs_by_loc = defaultdict(list)
    for m in all_mobs:
        if m["loc"]:
            mobs_by_loc[m["loc"]].append(m)

    bosses_by_loc = defaultdict(list)
    for b in boss_list:
        bosses_by_loc[b["loc"]].append(b)

    dungeon_rows = []
    for loc_key, dtype, wiki_label in DUNGEON_DEFS:
        mobs = mobs_by_loc.get(loc_key, [])
        # Trier les boss du plus haut niveau au plus bas pour afficher les boss finaux en premier
        loc_bosses = sorted(bosses_by_loc.get(loc_key, []), key=lambda b: (-b["lv_max"], -b["lv_min"], b["name"]))
        if not mobs and not loc_bosses:
            continue
        all_lvs = [m["lv"] for m in mobs if m["lv"] > 1] or [b["lv_min"] for b in loc_bosses]
        lv_min = min(all_lvs) if all_lvs else 0
        lv_max = max(all_lvs) if all_lvs else 0
        # Format top bosses (up to 6 distinct names)
        b_labels = []
        for b in loc_bosses:
            lv_txt = f"{b['lv_min']}" if b["lv_min"] == b["lv_max"] else f"{b['lv_min']}–{b['lv_max']}"
            b_labels.append(f"{b['name']} (niv. {lv_txt})")
        if len(b_labels) > 7:
            rem = len(b_labels) - 6
            shown = b_labels[:6] + [f"''… et {rem} autre{'s' if rem > 1 else ''}''"]
        else:
            shown = b_labels
        dungeon_rows.append({
            "nom": wiki_label,
            "type": dtype,
            "lv_min": lv_min,
            "lv_max": lv_max,
            "boss": "<br>".join(shown) if shown else "—",
            "nb_boss": len(loc_bosses),
        })

    # 3. Write Module:Bestiaire/data
    lua_lines = [
        "-- Données du Bestiaire (Boss et Donjons) — générées automatiquement",
        "return {",
        "  boss = {",
    ]
    for b in boss_list:
        lua_lines.append(
            f"    {{lv_min={b['lv_min']}, lv_max={b['lv_max']}, nom={lua_str(b['name'])}, "
            f"loc={lua_str(b['loc'])}, race={lua_str(b['race'])}, cat={lua_str(b['cat'])}}},"
        )
    lua_lines.append("  },")
    lua_lines.append("  donjons = {")
    for d in dungeon_rows:
        lua_lines.append(
            f"    {{nom={lua_str(d['nom'])}, dtype={lua_str(d['type'])}, "
            f"lv_min={d['lv_min']}, lv_max={d['lv_max']}, nb_boss={d['nb_boss']}, boss={lua_str(d['boss'])}}},"
        )
    lua_lines.append("  },")
    lua_lines.append("}")
    (MOD_DIR / "Bestiaire__data.lua").write_text("\n".join(lua_lines) + "\n", encoding="utf-8")

    # 4. Write Module:Bestiaire (using tlen instead of # for mw.loadData compatibility!)
    mod_lua = r'''-- Module:Bestiaire — rendu dynamique des tableaux de Boss et Donjons
local p = {}
local data = mw.loadData('Module:Bestiaire/data')

local CAT_LABELS = {
    donjon = 'Boss de Donjon',
    donjon_cache = 'Boss de Donjon Caché',
    terrain = 'Boss de Terrain',
    miniboss = 'Mini-Boss',
    quete = 'Boss de Quête',
    event = "Boss d'Événement",
}

local function fmt_lv(b)
    if b.lv_min == b.lv_max then
        return tostring(b.lv_min)
    end
    return tostring(b.lv_min) .. '–' .. tostring(b.lv_max)
end

-- {{#invoke:Bestiaire|boss|cat=donjon}} (cat optionnel : donjon, donjon_cache, terrain, miniboss, quete, event, ou vide = tous)
function p.boss(frame)
    local args = frame.args or {}
    local filter_cat = args.cat or args[1] or ''
    local filter_set = nil
    if filter_cat ~= '' then
        filter_set = {}
        for part in mw.text.gsplit(filter_cat, ',', true) do
            filter_set[mw.text.trim(part)] = true
        end
    end

    local out = {
        '{| class="article-table sortable" style="width:100%; font-size:95%;"',
        '! Niv. !! Nom !! Zone / Donjon !! Race !! Catégorie'
    }

    local count = 0
    for _, b in ipairs(data.boss) do
        if not filter_set or filter_set[b.cat] then
            count = count + 1
            local sort_lv = string.format('%04d', b.lv_min)
            out[#out + 1] = '|-'
            out[#out + 1] = '| data-sort-value="' .. sort_lv .. '" style="text-align:center;" | ' .. fmt_lv(b)
                .. ' || \'\'\'' .. b.nom .. '\'\'\''
                .. ' || ' .. b.loc
                .. ' || ' .. b.race
                .. ' || ' .. (CAT_LABELS[b.cat] or b.cat)
        end
    end

    if count == 0 then
        out[#out + 1] = '|-'
        out[#out + 1] = '| colspan="5" style="text-align:center;" | Aucun boss répertorié dans cette catégorie.'
    end

    out[#out + 1] = '|}'
    return table.concat(out, '\n')
end

-- {{#invoke:Bestiaire|donjons}}
function p.donjons(frame)
    local out = {
        '{| class="article-table sortable" style="width:100%; font-size:95%;"',
        '! Donjon / Instance !! Type !! Niveaux des monstres !! Boss principaux'
    }

    for _, d in ipairs(data.donjons) do
        local sort_lv = string.format('%04d', d.lv_min)
        local lv_txt = (d.lv_min == d.lv_max) and tostring(d.lv_min) or (tostring(d.lv_min) .. '–' .. tostring(d.lv_max))
        out[#out + 1] = '|-'
        out[#out + 1] = '| ' .. d.nom
            .. ' || ' .. d.dtype
            .. ' || data-sort-value="' .. sort_lv .. '" style="text-align:center;" | ' .. lv_txt
            .. ' || ' .. d.boss
    end

    out[#out + 1] = '|}'
    return table.concat(out, '\n')
end

return p
'''
    (MOD_DIR / "Bestiaire.lua").write_text(mod_lua, encoding="utf-8")

    # 5. Write Les Boss.wiki
    cat_counts = defaultdict(int)
    for b in boss_list:
        cat_counts[b["cat"]] += 1

    les_boss_wiki = f"""Cette page répertorie les principaux '''Boss''' de Rappelz, classés par catégorie et par niveau, avec leur zone ou donjon d'apparition et leur race.

* Voir aussi : [[Donjons]] • [[Les Cartes de Boss]]

== Boss de Donjon et d'Instance ({cat_counts['donjon']}) ==
{{{{#invoke:Bestiaire|boss|cat=donjon}}}}

== Boss de Donjons Cachés ({cat_counts['donjon_cache']}) ==
{{{{#invoke:Bestiaire|boss|cat=donjon_cache}}}}

== Boss de Terrain et Mini-Boss ({cat_counts['terrain'] + cat_counts['miniboss']}) ==
{{{{#invoke:Bestiaire|boss|cat=terrain,miniboss}}}}

== Boss de Quête ({cat_counts['quete']}) ==
{{{{#invoke:Bestiaire|boss|cat=quete}}}}

== Boss d'Événements ({cat_counts['event']}) ==
{{{{#invoke:Bestiaire|boss|cat=event}}}}

[[Catégorie:Monstres]]
[[Catégorie:Boss]]
"""
    (OUT_DIR / "Les Boss.wiki").write_text(les_boss_wiki, encoding="utf-8")

    # 6. Write Donjons.wiki block (for CATALOGUE_DEBUT/FIN injection into existing Donjons page)
    donjons_block = """<!-- CATALOGUE_DEBUT -->
== Récapitulatif des Donjons et de leurs Boss ==
Ce tableau récapitule l'ensemble des donjons et instances (y compris les contenus très haut niveau : '''Devildom''', '''La Forteresse Céleste''', '''Sous-Monde Crépusculaire''' et '''Alcatraz''') ainsi que les tranches de niveaux des monstres et les principaux boss rencontrés.

Pour la liste complète des boss (donjons, donjons cachés, boss de terrain et quêtes), voir '''[[Les Boss]]''' ainsi que '''[[Les Cartes de Boss]]'''.

{{#invoke:Bestiaire|donjons}}
<!-- CATALOGUE_FIN -->"""
    (SUB_DIR / "Donjons.wiki").write_text(donjons_block + "\n", encoding="utf-8")

    print(f"Généré {len(boss_list)} boss uniques ({dict(cat_counts)}) et {len(dungeon_rows)} donjons/instances.")
    print(f"  - {MOD_DIR / 'Bestiaire__data.lua'}")
    print(f"  - {MOD_DIR / 'Bestiaire.lua'}")
    print(f"  - {OUT_DIR / 'Les Boss.wiki'}")
    print(f"  - {SUB_DIR / 'Donjons.wiki'}")


if __name__ == "__main__":
    main()
