#!/usr/bin/env python3
"""
Script 40 : Génère :
1. Les 7 fichiers JSON Fandom Interactive Maps dans output/maps/ :
   - Carte__Monde de Rappelz.json
   - Carte__Horizon.json
   - Carte__Katan.json
   - Carte__Laksy.json
   - Carte__Rondo.json
   - Carte__Île des Apprentis.json
   - Carte__Village Caché.json
2. Le module Lua Module:PNJ/data et Module:PNJ dans output/navigation/
3. La page wiki Liste des PNJ.wiki dans output/navigation/
"""

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_MAPS = ROOT / "output" / "maps"
OUT_NAV = ROOT / "output" / "navigation"

CATEGORY_DEFS = [
    {"id": "teleporter",  "name": "Téléporteurs",                "color": "#38bdf8", "icon": "Icone_pnj_teleporteur.png"},
    {"id": "merchant",    "name": "Marchands & Équipements",     "color": "#f59e0b", "icon": "Icone_pnj_marchand.png"},
    {"id": "bank",        "name": "Banquiers & Hôtel des Ventes","color": "#eab308", "icon": "Icone_pnj_banquier.png"},
    {"id": "craft",       "name": "Forgerons & Artisans",        "color": "#f97316", "icon": "Icone_pnj_forgeron.png"},
    {"id": "pet",         "name": "Invocateurs & Familiers",     "color": "#a855f7", "icon": "Icone_pnj_invocateur.png"},
    {"id": "guild_class", "name": "Guildes & Classes",           "color": "#ec4899", "icon": "Icone_pnj_guilde.png"},
    {"id": "quest_guide", "name": "Guides & Quêtes",             "color": "#22c55e", "icon": "Icone_pnj_quete.png"},
    {"id": "other",       "name": "Autres PNJ",                  "color": "#94a3b8", "icon": "Icone_pnj_autre.png"},
]

CITY_TILES = {
    (9, 4):  "horizon",
    (7, 3):  "katan",
    (0, 0):  "laksy",
    (8, 6):  "rondo",
    (10, 3): "apprentis",
    (13, 1): "village_cache",
}


def world_to_map_xy(x: float, y: float, m: dict) -> tuple[float, float] | None:
    """Projette (x, y) monde vers [px, py] (origine bottom-left) sur la carte m, ou None si hors bornes."""
    if not (m["world_x_min"] <= x <= m["world_x_max"] and m["world_y_min"] <= y <= m["world_y_max"]):
        return None
    px = (x - m["world_x_min"]) * m["width"] / (m["world_x_max"] - m["world_x_min"])
    py = (y - m["world_y_min"]) * m["height"] / (m["world_y_max"] - m["world_y_min"])
    return (round(px, 1), round(py, 1))


def build_map_json(m: dict, npcs: list[dict], is_world: bool) -> tuple[dict, set[int]]:
    markers = []
    used_cats = set()
    included_ids = set()

    for n in npcs:
        if not is_world:
            if (n["tile_x"], n["tile_y"]) != (m["tile_x"], m["tile_y"]):
                continue
        pos = world_to_map_xy(n["x"], n["y"], m)
        if pos is None:
            continue
        used_cats.add(n["category"])
        included_ids.add(n["id"])
        desc = f"{n['service']} — {n['zone']} (X : {n['x']}, Y : {n['y']})"
        markers.append({
            "id": str(n["id"]),
            "categoryId": n["category"],
            "position": [pos[0], pos[1]],
            "popup": {
                "title": n["name"],
                "description": desc,
            },
        })

    cats = [c for c in CATEGORY_DEFS if c["id"] in used_cats]
    payload = {
        "mapImage": m["wiki_image"],
        "mapBounds": [[0, 0], [m["width"], m["height"]]],
        "coordinateOrder": "xy",
        "origin": "bottom-left",
        "useMarkerClustering": is_world,
        "categories": cats,
        "markers": markers,
    }
    return payload, included_ids


def lua_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").replace("\r", "")


def main():
    OUT_MAPS.mkdir(parents=True, exist_ok=True)
    OUT_NAV.mkdir(parents=True, exist_ok=True)

    npcs = json.loads((DATA_DIR / "npcs_fr.json").read_text(encoding="utf-8"))
    meta = json.loads((DATA_DIR / "maps_meta.json").read_text(encoding="utf-8"))
    maps = meta["maps"]

    # 1. Générer les 7 JSON Fandom Interactive Maps
    map_included: dict[str, set[int]] = {}
    for key, m in maps.items():
        is_world = (key == "world")
        payload, inc = build_map_json(m, npcs, is_world=is_world)
        map_included[key] = inc
        fname = f"Carte__{m['title']}.json"
        out_path = OUT_MAPS / fname
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON {fname:35s} : {len(payload['markers']):3d} marqueurs, {len(payload['categories'])} catégories")

    # 2. Générer Module:PNJ/data
    lua_lines = [
        "-- Données officielles FR des PNJ de Rappelz (généré automatiquement)",
        "-- Champs : {id, nom, service, cat, zone, x, y, carte_ville, sur_monde}",
        "return {",
    ]
    city_mapped = 0
    world_mapped = 0
    for n in npcs:
        ckey = CITY_TILES.get((n["tile_x"], n["tile_y"]))
        city_page = maps[ckey]["wiki_map_page"] if (ckey and n["id"] in map_included[ckey]) else ""
        on_world = 1 if n["id"] in map_included["world"] else 0
        if city_page:
            city_mapped += 1
        if on_world:
            world_mapped += 1
        lua_lines.append(
            f'  {{{n["id"]}, "{lua_escape(n["name"])}", "{lua_escape(n["service"])}", '
            f'"{lua_escape(n["category_label"])}", "{lua_escape(n["zone"])}", '
            f'{n["x"]}, {n["y"]}, "{lua_escape(city_page)}", {on_world}}},'
        )
    lua_lines.append("}")
    (OUT_NAV / "Module__PNJ__data.lua").write_text("\n".join(lua_lines) + "\n", encoding="utf-8")
    print(f"\nModule__PNJ__data.lua : {len(npcs)} PNJ ({city_mapped} sur carte de ville, {world_mapped} sur carte du monde)")

    # 3. Générer Module:PNJ
    module_lua = """local p = {}
local data = mw.loadData("Module:PNJ/data")

local function makeMapLinks(row)
    local id = row[1]
    local cityMap = row[8]
    local onWorld = row[9]
    local links = {}
    if cityMap ~= "" then
        local url = tostring(mw.uri.fullUrl(cityMap, { marker = tostring(id) }))
        local label = cityMap:gsub("^Carte:", "")
        table.insert(links, "[" .. url .. " 📍 " .. label .. "]")
    end
    if onWorld == 1 then
        local url = tostring(mw.uri.fullUrl("Carte:Monde de Rappelz", { marker = tostring(id) }))
        local label = (cityMap ~= "") and "Monde" or "📍 Carte du monde"
        table.insert(links, "[" .. url .. " " .. label .. "]")
    end
    if #links == 0 then
        return "—"
    end
    return table.concat(links, " · ")
end

local function renderTable(rows)
    local out = {}
    table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
    table.insert(out, '! style="width:20%;" | Nom !! style="width:20%;" | Service / Titre !! style="width:16%;" | Catégorie !! style="width:18%;" | Zone / Ville !! style="width:11%;" | Coordonnées !! class="unsortable" style="width:15%;" | Localisation')
    for _, row in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out, string.format(
            "| '''%s''' || %s || %s || %s || <code>%d, %d</code> || %s",
            row[2], row[3], row[4], row[5], row[6], row[7], makeMapLinks(row)
        ))
    end
    table.insert(out, "|}")
    return table.concat(out, "\\n")
end

function p.liste(frame)
    local catFilter = frame.args.cat or frame.args.categorie or ""
    local zoneFilter = frame.args.zone or ""
    local rows = {}
    for _, row in ipairs(data) do
        local ok = true
        if catFilter ~= "" and row[4] ~= catFilter then
            ok = false
        end
        if zoneFilter ~= "" and not string.find(string.lower(row[5]), string.lower(zoneFilter), 1, true) then
            ok = false
        end
        if ok then
            table.insert(rows, row)
        end
    end
    return renderTable(rows)
end

function p.zone(frame)
    local z = frame.args[1] or frame.args.zone or ""
    if z == "" then
        return "''Aucune zone spécifiée.''"
    end
    local rows = {}
    local zl = string.lower(z)
    for _, row in ipairs(data) do
        if string.find(string.lower(row[5]), zl, 1, true) then
            table.insert(rows, row)
        end
    end
    if #rows == 0 then
        return "''Aucun PNJ recensé pour cette zone.''"
    end
    return renderTable(rows)
end

function p.carte(frame)
    local c = frame.args[1] or frame.args.carte or ""
    if c == "" then
        return "''Aucune carte spécifiée.''"
    end
    local target = c:match("^Carte:") and c or ("Carte:" .. c)
    local rows = {}
    for _, row in ipairs(data) do
        if row[8] == target then
            table.insert(rows, row)
        end
    end
    if #rows == 0 then
        return "''Aucun PNJ recensé pour cette carte.''"
    end
    return renderTable(rows)
end

return p
"""
    (OUT_NAV / "Module__PNJ.lua").write_text(module_lua, encoding="utf-8")

    # 4. Générer Liste des PNJ.wiki
    wiki_page = f"""Cet inventaire recense les '''{len(npcs)} PNJ''' du jeu avec leur nom, leur type de service, leur zone et leurs coordonnées exactes. Cliquez sur un lien de la colonne '''Localisation''' pour ouvrir directement la carte interactive centrée sur le PNJ choisi.

== Cartes interactives ==
* '''[[Carte:Monde de Rappelz]]''' — Carte complète du continent de Gaïa ({len(map_included['world'])} PNJ géolocalisés)
* '''Cartes détaillées des villes principales''' :
** [[Carte:Horizon]] ({len(map_included['horizon'])} PNJ) · [[Carte:Katan]] ({len(map_included['katan'])} PNJ) · [[Carte:Laksy]] ({len(map_included['laksy'])} PNJ) · [[Carte:Rondo]] ({len(map_included['rondo'])} PNJ) · [[Carte:Île des Apprentis]] ({len(map_included['apprentis'])} PNJ) · [[Carte:Village Caché]] ({len(map_included['village_cache'])} PNJ)

== Inventaire complet des PNJ ==
''Astuce : cliquez sur l'en-tête d'une colonne (Nom, Service, Catégorie, Zone) pour trier le tableau.''

{{{{#invoke:PNJ|liste}}}}

[[Catégorie:PNJ]]
[[Catégorie:Guide]]
"""
    (OUT_NAV / "Liste des PNJ.wiki").write_text(wiki_page, encoding="utf-8")
    print("Généré : Module__PNJ.lua et Liste des PNJ.wiki")


if __name__ == "__main__":
    main()
