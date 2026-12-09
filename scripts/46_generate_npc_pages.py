#!/usr/bin/env python3
"""
Script 46 : Génère les modules Lua pour les fiches PNJ :
- output/navigation/Module__PNJ__fiches.lua
- output/navigation/Module__PNJ__quetes.lua
- output/navigation/Module__PNJ__boutiques.lua
- Met à jour output/navigation/Module__PNJ__data.lua (avec page_title pour lien depuis Liste des PNJ)
- Met à jour output/navigation/Module__PNJ.lua (avec p.fiche et liens [[page_title|nom]] dans les tableaux)
"""

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_NAV = ROOT / "output" / "navigation"

CITY_TILES = {
    (9, 4):   "Carte:Horizon",
    (7, 3):   "Carte:Katan",
    (0, 0):   "Carte:Laksy",
    (8, 6):   "Carte:Rondo",
    (10, 3):  "Carte:Île des Apprentis",
    (13, 1):  "Carte:Village Caché",
    (1, 2):   "Carte:Domaine de Maître",
    (4, 1):   "Carte:Sous-Monde Crépusculaire",
    (6, 1):   "Carte:Cubric",
    (11, 2):  "Carte:Cale",
    (12, 4):  "Carte:Grand Bazar",
    (1, 3):   "Carte:Devildom",
    (1, 6):   "Carte:La Forteresse Céleste",
    (1, 1):   "Carte:Donjon Espoir",
    (5, 0):   "Carte:Repaire des Ours",
    (2, 7):   "Carte:Grande Forêt Sombre",
    (12, 9):  "Carte:Antre de la Griffe-Noire",
    (12, 10): "Carte:Antre des Dragons",
    (7, 0):   "Carte:Cimetière des Nécromanciens",
    (13, 6):  "Carte:Deuxième Mine Oubliée",
    (13, 5):  "Carte:Deuxième Vallée de Cristal",
    (12, 7):  "Carte:El Kassia",
    (4, 0):   "Carte:Labyrinthe des Éclairés",
    (12, 0):  "Carte:Monde Magique d'Halloween (1)",
    (10, 0):  "Carte:Monde Magique d'Halloween (2)",
    (13, 0):  "Carte:Première Mine Oubliée",
    (13, 3):  "Carte:Première Vallée de Cristal",
    (12, 8):  "Carte:Repaire de Brise-Dune",
    (13, 8):  "Carte:Sanctuaire de Palmir 1",
    (13, 9):  "Carte:Sanctuaire de Palmir 2",
    (13, 4):  "Carte:Temple du Clair de Lune 1",
    (13, 7):  "Carte:Temple du Clair de Lune 2",
}

LORE_NOTES = {
    "Historien Wantmytip": (
        "Ce PNJ exclusif à la version francophone rend hommage à '''Wantmytip''', "
        "joueur et créateur de contenu majeur de la communauté Rappelz FR "
        "(site communautaire ''Wantmytip'', ''History of Rappelz'', outils comme le ''Belt Builder'', guides et événements)."
    ),
    "Officier Sagaroth": (
        "Ce PNJ exclusif à la version francophone rend hommage à '''Sagaroth''', "
        "joueur et contributeur historique de la communauté Rappelz FR "
        "(administration technique et rédaction sur ''History of Rappelz'' / ''HofCrew'', radio et animation communautaire)."
    ),
    "Apprenti Prêtre Hirlorwin": (
        "Ce PNJ exclusif à la version francophone rend hommage à '''[[Utilisateur:Hirlorwin|Hirlorwin]]''', "
        "joueur et contributeur actif de la communauté Rappelz FR "
        "(guides, vidéos, wiki francophone, sites communautaires et événements en jeu)."
    ),
}


def lua_esc(s: str) -> str:
    return (
        str(s)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "")
    )


def main():
    fiches = json.loads((DATA_DIR / "npc_details.json").read_text(encoding="utf-8"))
    npcs = json.loads((DATA_DIR / "npcs_fr.json").read_text(encoding="utf-8"))
    world_json = json.loads((ROOT / "output" / "maps" / "Carte__Monde de Rappelz.json").read_text(encoding="utf-8"))
    world_ids = {int(m["id"]) for m in world_json["markers"]}

    # Mapping npc_id -> page_title
    id_to_page = {}
    for f in fiches:
        for inst in f["instances"]:
            id_to_page[inst["id"]] = f["page_title"]

    # 1. Mettre à jour Module__PNJ__data.lua (champ 2 = nom complet fusionné Service + Nom)
    data_lines = [
        "-- Données officielles FR des PNJ de Rappelz (généré automatiquement)",
        "-- Champs : {id, nom_complet, cat, zone, x, y, carte_ville, sur_monde, page_title}",
        "return {",
    ]
    for n in npcs:
        city_page = CITY_TILES.get((n["tile_x"], n["tile_y"]), "")
        on_world = 1 if n["id"] in world_ids else 0
        pt = id_to_page.get(n["id"], n["name"])
        data_lines.append(
            f'  {{{n["id"]}, "{lua_esc(pt)}", '
            f'"{lua_esc(n["category_label"])}", "{lua_esc(n["zone"])}", '
            f'{n["x"]}, {n["y"]}, "{lua_esc(city_page)}", {on_world}, "{lua_esc(pt)}"}},'
        )
    data_lines.append("}")
    (OUT_NAV / "Module__PNJ__data.lua").write_text("\n".join(data_lines) + "\n", encoding="utf-8")

    # 2. Générer Module__PNJ__fiches.lua
    f_lines = [
        "-- Fiches regroupées des PNJ FR 2026",
        "return {",
    ]
    for f in fiches:
        pt = lua_esc(f["page_title"])
        srv = lua_esc(" / ".join(f["services"]) if f["services"] else "PNJ")
        cat = lua_esc(f["category"])
        inst_parts = []
        for i in f["instances"]:
            cpage = CITY_TILES.get((i["tile_x"], i["tile_y"]), "")
            on_w = 1 if i["id"] in world_ids else 0
            inst_parts.append(f'{{{i["id"]}, "{lua_esc(i["zone"])}", {i["x"]}, {i["y"]}, "{lua_esc(cpage)}", {on_w}}}')
        dlg_t = ", ".join(f'"{lua_esc(t)}"' for t in f["dialogues"]["texts"])
        dlg_m = ", ".join(f'"{lua_esc(m)}"' for m in f["dialogues"]["menus"])
        note = lua_esc(LORE_NOTES.get(f["page_title"], ""))
        note_part = f', note="{note}"' if note else ""
        f_lines.append(
            f'  ["{pt}"] = {{srv="{srv}", cat="{cat}", '
            f'inst={{{", ".join(inst_parts)}}}, '
            f'texts={{{dlg_t}}}, menus={{{dlg_m}}}{note_part}}},'
        )
    f_lines.append("}")
    (OUT_NAV / "Module__PNJ__fiches.lua").write_text("\n".join(f_lines) + "\n", encoding="utf-8")

    # 3. Générer Module__PNJ__quetes.lua
    q_lines = [
        "-- Quêtes associées aux PNJ FR 2026",
        "return {",
    ]
    for f in fiches:
        if not f["quests"]:
            continue
        pt = lua_esc(f["page_title"])
        qparts = []
        for q in f["quests"]:
            rep = 1 if q["repeatable"] else 0
            qparts.append(
                f'{{"{lua_esc(q["title"])}", "{lua_esc(q["role"])}", {q["min_lv"]}, '
                f'{q["exp"]}, {q["jp"]}, {q["gold"]}, "{lua_esc(q["reward_item"])}", {q["reward_qty"]}, {rep}}}'
            )
        q_lines.append(f'  ["{pt}"] = {{{", ".join(qparts)}}},')
    q_lines.append("}")
    (OUT_NAV / "Module__PNJ__quetes.lua").write_text("\n".join(q_lines) + "\n", encoding="utf-8")

    # 4. Générer Module__PNJ__boutiques.lua
    b_lines = [
        "-- Objets vendus par les marchands PNJ",
        "return {",
    ]
    for f in fiches:
        if not f["shop_items"]:
            continue
        pt = lua_esc(f["page_title"])
        bparts = [f'{{"{lua_esc(it["name"])}", {it["price"]}}}' for it in f["shop_items"]]
        b_lines.append(f'  ["{pt}"] = {{{", ".join(bparts)}}},')
    b_lines.append("}")
    (OUT_NAV / "Module__PNJ__boutiques.lua").write_text("\n".join(b_lines) + "\n", encoding="utf-8")

    # 5. Mettre à jour Module__PNJ.lua
    module_lua = r"""local p = {}
local data = mw.loadData("Module:PNJ/data")

local function tblLen(t)
    if not t then return 0 end
    local n = 0
    for _ in ipairs(t) do n = n + 1 end
    return n
end

local function fmtNum(n)
    local s = tostring(math.floor(tonumber(n) or 0))
    local rev = s:reverse():gsub("(%d%d%d)", "%1 "):reverse()
    return rev:gsub("^ ", "")
end

local function makeMapLinksIds(id, cityMap, onWorld)
    local links = {}
    if cityMap and cityMap ~= "" then
        local url = tostring(mw.uri.fullUrl(cityMap, { marker = tostring(id) }))
        local label = cityMap:gsub("^Carte:", "")
        table.insert(links, "[" .. url .. " 📍 " .. label .. "]")
    end
    if onWorld == 1 then
        local url = tostring(mw.uri.fullUrl("Carte:Monde de Rappelz", { marker = tostring(id) }))
        local label = (cityMap and cityMap ~= "") and "Monde" or "📍 Carte du monde"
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
    table.insert(out, '! style="width:28%;" | Nom !! style="width:18%;" | Catégorie !! style="width:22%;" | Zone / Ville !! style="width:13%;" | Coordonnées !! class="unsortable" style="width:19%;" | Localisation')
    for _, row in ipairs(rows) do
        local pt = row[9] or row[2]
        local nameLink = "[[" .. pt .. "|" .. row[2] .. "]]"
        table.insert(out, "|-")
        table.insert(out, string.format(
            "| '''%s''' || %s || %s || <code>%d, %d</code> || %s",
            nameLink, row[3], row[4], row[5], row[6], makeMapLinksIds(row[1], row[7], row[8])
        ))
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

function p.liste(frame)
    local catFilter = frame.args.cat or frame.args.categorie or ""
    local zoneFilter = frame.args.zone or ""
    local rows = {}
    for _, row in ipairs(data) do
        local ok = true
        if catFilter ~= "" and row[3] ~= catFilter then
            ok = false
        end
        if zoneFilter ~= "" and not string.find(string.lower(row[4]), string.lower(zoneFilter), 1, true) then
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
        if string.find(string.lower(row[4]), zl, 1, true) then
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
        if row[7] == target then
            table.insert(rows, row)
        end
    end
    if #rows == 0 then
        return "''Aucun PNJ recensé pour cette carte.''"
    end
    return renderTable(rows)
end

function p.fiche(frame)
    local nom = frame.args[1] or frame.args.nom or mw.title.getCurrentTitle().text
    local fiches = mw.loadData("Module:PNJ/fiches")
    local f = fiches[nom]
    if not f then
        return "''Aucune fiche PNJ trouvée pour « " .. nom .. " ».''"
    end

    local out = {}
    table.insert(out, string.format(
        "{| class=\"wikitable\" style=\"float:right; margin:0 0 1em 1.5em; width:300px;\"\n! colspan=\"2\" style=\"text-align:center;\" | %s\n|-\n! Service || %s\n|-\n! Catégorie || %s\n|-\n! Présences || %d\n|}",
        nom, f.srv, f.cat, tblLen(f.inst)
    ))

    table.insert(out, "'''" .. nom .. "''' est un PNJ (''" .. f.srv .. "'') répertorié dans [[Liste des PNJ]].")

    -- Localisations
    table.insert(out, "\n== Localisation ==")
    table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
    table.insert(out, '! Zone / Ville !! Coordonnées !! class="unsortable" | Carte interactive')
    for _, inst in ipairs(f.inst) do
        table.insert(out, "|-")
        table.insert(out, string.format(
            "| %s || <code>%d, %d</code> || %s",
            inst[2], inst[3], inst[4], makeMapLinksIds(inst[1], inst[5], inst[6])
        ))
    end
    table.insert(out, "|}")

    -- Quêtes
    local quetesData = mw.loadData("Module:PNJ/quetes")
    local qs = quetesData[nom]
    local qCount = tblLen(qs)
    if qCount > 0 then
        table.insert(out, "\n== Quêtes proposées (" .. qCount .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! Quête !! Rôle !! Niv. min !! EXP !! CP !! Rupys !! Récompense')
        for _, q in ipairs(qs) do
            local titleTxt = q[1]
            if q[9] == 1 then
                titleTxt = titleTxt .. " ''(Répétable)''"
            end
            local rew = "—"
            if q[7] and q[7] ~= "" then
                rew = (q[8] > 1) and (tostring(q[8]) .. " × " .. q[7]) or q[7]
            end
            table.insert(out, "|-")
            table.insert(out, string.format(
                "| '''%s''' || %s || style=\"text-align:center;\" | %d || style=\"text-align:right;\" | %s || style=\"text-align:right;\" | %s || style=\"text-align:right;\" | %s || %s",
                titleTxt, q[2], q[3], fmtNum(q[4]), fmtNum(q[5]), fmtNum(q[6]), rew
            ))
        end
        table.insert(out, "|}")
    end

    -- Boutique
    local boutiquesData = mw.loadData("Module:PNJ/boutiques")
    local bs = boutiquesData[nom]
    local bCount = tblLen(bs)
    if bCount > 0 then
        table.insert(out, "\n== Objets vendus (" .. bCount .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! Objet !! Prix (Rupys)')
        for _, b in ipairs(bs) do
            table.insert(out, "|-")
            table.insert(out, string.format(
                "| '''%s''' || style=\"text-align:right;\" data-sort-value=\"%010d\" | %s",
                b[1], b[2], fmtNum(b[2])
            ))
        end
        table.insert(out, "|}")
    end

    -- Dialogues (repliés par défaut)
    local tCount = tblLen(f.texts)
    local mCount = tblLen(f.menus)
    if tCount > 0 or mCount > 0 then
        table.insert(out, "\n== Dialogues ==")
        table.insert(out, '<div class="mw-collapsible mw-collapsed" data-expandtext="Afficher les dialogues" data-collapsetext="Masquer les dialogues">')
        if tCount > 0 then
            for _, t in ipairs(f.texts) do
                table.insert(out, ": « ''" .. t:gsub("\n", "<br>") .. "'' »")
            end
        end
        if mCount > 0 then
            table.insert(out, "'''Options du menu :'''")
            for _, m in ipairs(f.menus) do
                table.insert(out, "* " .. m)
            end
        end
        table.insert(out, "</div>")
    end

    -- Anecdote / Origine communautaire
    if f.note and f.note ~= "" then
        table.insert(out, "\n== Anecdote / Origine ==")
        table.insert(out, f.note)
    end

    return table.concat(out, "\n")
end

return p
"""
    (OUT_NAV / "Module__PNJ.lua").write_text(module_lua, encoding="utf-8")

    for fn in ("Module__PNJ__data.lua", "Module__PNJ__fiches.lua", "Module__PNJ__quetes.lua", "Module__PNJ__boutiques.lua", "Module__PNJ.lua"):
        p = OUT_NAV / fn
        print(f"Généré {fn:30s} : {p.stat().st_size // 1024:3d} Ko")


if __name__ == "__main__":
    main()
