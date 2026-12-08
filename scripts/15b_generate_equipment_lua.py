#!/usr/bin/env python3
"""
Generate dynamic Lua / Scribunto modules for Équipements (single source of truth):
  - output/equipements/modules/Équipements.lua            -> Module:Équipements
  - output/equipements/modules/Équipements__armes.lua     -> Module:Équipements/armes
  - output/equipements/modules/Équipements__armures.lua   -> Module:Équipements/armures
  - output/equipements/modules/Équipements__accessoires.lua -> Module:Équipements/accessoires
  - output/equipements/modules/Équipements__sets.lua      -> Module:Équipements/sets

And updates the 18 idempotent subpage blocks in output/equipements/sous_pages/
to call {{#invoke:Équipements|...}} instead of duplicating static wikitables.
"""

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
p02 = import_module("02_parse_rdb")
p15 = import_module("15_generate_equipment")
p18 = import_module("18_generate_boss_cards_consumables")
p35 = import_module("35_extract_and_upload_equip_icons")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
EQUIP_ICON_DIR = BASE_DIR / "extracted/equip_icons"
OUT_DIR = BASE_DIR / "output/equipements"
MOD_DIR = OUT_DIR / "modules"
SUB_DIR = OUT_DIR / "sous_pages"

WEAPON_CAT_BY_CLS = {
    101: "Épées", 102: "Épées", 96: "Épées",
    105: "Haches", 113: "Haches", 95: "Haches",
    106: "Masses", 107: "Masses",
    104: "Lances",
    111: "Batons", 112: "Batons",
    103: "Dagues", 98: "Dagues",
    108: "Arcs", 109: "Arcs",
    110: "Arbalètes",
}

ARMOR_CAT_BY_GRP = {
    2: "Armures", 3: "Boucliers", 4: "Casques", 5: "Gants",
    6: "Bottes", 7: "Ceintures", 8: "Capes",
}

ACC_CAT_BY_CLS = {
    301: "Bagues", 302: "Boucles d'Oreilles", 303: "Colliers",
    304: "Lunettes / Visage", 305: "Masques", 300: "Autres accessoires",
}


def lua_str(s: str) -> str:
    s = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "")
    return f'"{s}"'


LUA_EQUIP_MODULE = r"""-- Module:Équipements — Génération dynamique des tableaux d'armes, armures, accessoires et sets
local p = {}

local function tlen(t)
    local n = 0
    for _ in ipairs(t) do n = n + 1 end
    return n
end

local function filterRows(data, cat)
    if not cat or cat == "" then return data end
    local res = {}
    for _, row in ipairs(data) do
        if row.cat == cat then table.insert(res, row) end
    end
    return res
end

local function iconCell(ic)
    if ic and ic ~= "" then
        return "[[Fichier:" .. ic .. "|frameless|32px|link=]]"
    end
    return ""
end

-- {{#invoke:Équipements|armes}} ou {{#invoke:Équipements|armes|Épées}}
function p.armes(frame)
    local cat = mw.text.trim(frame.args[1] or "")
    local data = mw.loadData("Module:Équipements/armes")
    local rows = filterRows(data, cat)
    local title = (cat ~= "") and ("Liste des " .. mw.ustring.lower(cat)) or "Liste des armes"
    local out = {
        "== " .. title .. " (" .. tlen(rows) .. ") ==",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! Rang !! Niv. !! Type !! Nom !! Att.Phys !! Att.Mag !! Vit.Att !! Emplacements',
    }
    for _, w in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(w.ic)
            .. ' || style="text-align:center;" | R' .. w.r
            .. ' || style="text-align:center;" | ' .. w.lv
            .. ' || ' .. w.tp
            .. ' || ' .. w.n
            .. ' || style="text-align:right;" | ' .. w.pa
            .. ' || style="text-align:right;" | ' .. w.ma
            .. ' || style="text-align:right;" | ' .. w.as
            .. ' || style="text-align:center;" | ' .. w.sk
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|armures}} ou {{#invoke:Équipements|armures|Boucliers}}
function p.armures(frame)
    local cat = mw.text.trim(frame.args[1] or "")
    local data = mw.loadData("Module:Équipements/armures")
    local rows = filterRows(data, cat)
    local title = (cat ~= "") and ("Liste des " .. mw.ustring.lower(cat)) or "Liste des armures et pièces de défense"
    local out = {
        "== " .. title .. " (" .. tlen(rows) .. ") ==",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! Rang !! Niv. !! Catégorie !! Nom !! Déf.Phys !! Déf.Mag !! Emplacements',
    }
    for _, a in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(a.ic)
            .. ' || style="text-align:center;" | R' .. a.r
            .. ' || style="text-align:center;" | ' .. a.lv
            .. ' || ' .. a.tp
            .. ' || ' .. a.n
            .. ' || style="text-align:right;" | ' .. a.pd
            .. ' || style="text-align:right;" | ' .. a.md
            .. ' || style="text-align:center;" | ' .. a.sk
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|accessoires}} ou {{#invoke:Équipements|accessoires|Bagues}}
function p.accessoires(frame)
    local cat = mw.text.trim(frame.args[1] or "")
    local data = mw.loadData("Module:Équipements/accessoires")
    local rows = filterRows(data, cat)
    local title = (cat ~= "") and ("Liste des " .. mw.ustring.lower(cat)) or "Liste des accessoires"
    local out = {
        "== " .. title .. " (" .. tlen(rows) .. ") ==",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! Rang !! Niv. !! Type !! Nom !! Statistiques de base',
    }
    for _, a in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(a.ic)
            .. ' || style="text-align:center;" | R' .. a.r
            .. ' || style="text-align:center;" | ' .. a.lv
            .. ' || ' .. a.tp
            .. ' || ' .. a.n
            .. ' || ' .. a.st
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|sets}} ou {{#invoke:Équipements|sets|gear}} / {{#invoke:Équipements|sets|acc}}
function p.sets(frame)
    local mode = mw.text.trim(frame.args[1] or "")
    local data = mw.loadData("Module:Équipements/sets")
    local gear, acc = {}, {}
    for _, s in ipairs(data) do
        if s.kind == "gear" then table.insert(gear, s) else table.insert(acc, s) end
    end
    local out = {}
    local colors = {"#ebf0fa", "#d6e0f5"}
    local markX = 'style="background:#333333; color:#ffffff; text-align:center;" | x'

    if mode == "" or mode == "gear" then
        table.insert(out, "== Sets d'équipements — Armures & Armes (" .. #gear .. ") ==")
        table.insert(out, "''Légende : '''C*''' = Casque, '''A*''' = Armure, '''G*''' = Gants, '''B*''' = Bottes, '''Arme''' = Arme / Bouclier.''")
        table.insert(out, "")
        table.insert(out, '{| class="mw-datatable" cellspacing="1" cellpadding="2" border="1" style="width:100%; border-collapse:collapse;"')
        table.insert(out, "|-")
        table.insert(out, '! rowspan="2" | Set || rowspan="2" | Niv. || rowspan="2" | Bonus || colspan="5" | Équipements requis')
        table.insert(out, "|-")
        table.insert(out, "! C* !! A* !! G* !! B* !! Arme")
        for i, s in ipairs(gear) do
            local bg = colors[((i - 1) % 2) + 1]
            local rspan = tlen(s.rows)
            for ri, row in ipairs(s.rows) do
                local cM = row.c and markX or ""
                local aM = row.a and markX or ""
                local gM = row.g and markX or ""
                local bM = row.b and markX or ""
                local wM = row.w and markX or ""
                table.insert(out, "|-")
                if ri == 1 then
                    table.insert(out,
                        '| rowspan="' .. rspan .. '" style="background:' .. bg .. ';" | \'\'\'' .. s.n .. '\'\'\''
                        .. ' || rowspan="' .. rspan .. '" style="text-align:center;" | ' .. s.lv
                        .. ' || ' .. row.bon
                        .. ' || ' .. cM .. ' || ' .. aM .. ' || ' .. gM .. ' || ' .. bM .. ' || ' .. wM
                    )
                else
                    table.insert(out, "| " .. row.bon .. " || " .. cM .. " || " .. aM .. " || " .. gM .. " || " .. bM .. " || " .. wM)
                end
            end
        end
        table.insert(out, "|}")
        if mode == "" then table.insert(out, "") end
    end

    if mode == "" or mode == "acc" then
        table.insert(out, "== Sets d'accessoires et bijoux (" .. #acc .. ") ==")
        table.insert(out, '{| class="mw-datatable" cellspacing="1" cellpadding="2" border="1" style="width:100%; border-collapse:collapse;"')
        table.insert(out, "|-")
        table.insert(out, "! Set !! Niv. !! Pièces !! Bonus !! Accessoires du set")
        for i, s in ipairs(acc) do
            local bg = colors[((i - 1) % 2) + 1]
            local rspan = tlen(s.rows)
            for ri, row in ipairs(s.rows) do
                table.insert(out, "|-")
                if ri == 1 then
                    table.insert(out,
                        '| rowspan="' .. rspan .. '" style="background:' .. bg .. ';" | \'\'\'' .. s.n .. '\'\'\''
                        .. ' || rowspan="' .. rspan .. '" style="text-align:center;" | ' .. s.lv
                        .. ' || style="text-align:center;" | ' .. row.pc
                        .. ' || ' .. row.bon
                        .. ' || rowspan="' .. rspan .. '" | ' .. s.pcs
                    )
                else
                    table.insert(out, '| style="text-align:center;" | ' .. row.pc .. ' || ' .. row.bon)
                end
            end
        end
        table.insert(out, "|}")
    end

    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|legendaires}}
function p.legendaires(frame)
    local data = mw.loadData("Module:Équipements/legendaires")
    local out = {
        "Cette page recense les '''" .. tlen(data) .. " armes légendaires''' (à effet spécial) de Rappelz, triables par type, rang, niveau ou statistiques.",
        "",
        "Voir aussi : [[Les armes]] | [[Armes]] | [[Les sets]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! Type !! Nom !! Rang !! Niv. !! Att.Phys !! Att.Mag !! Effet spécial !! Stats bonus',
    }
    for _, w in ipairs(data) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(w.ic)
            .. " || " .. w.tp
            .. " || '''" .. w.n .. "'''"
            .. ' || data-sort-value="' .. w.r .. '" style="text-align:center;" | R' .. w.r
            .. ' || data-sort-value="' .. w.lv .. '" style="text-align:center;" | ' .. w.lv
            .. ' || style="text-align:right;" | ' .. w.pa
            .. ' || style="text-align:right;" | ' .. w.ma
            .. " || " .. w.eff
            .. " || " .. w.st
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|spallieres}}
function p.spallieres(frame)
    local data = mw.loadData("Module:Équipements/spallieres")
    local sacs, ailes = {}, {}
    for _, sp in ipairs(data) do
        if sp.cat == "ailes" then
            table.insert(ailes, sp)
        else
            table.insert(sacs, sp)
        end
    end
    local out = {
        "Cette page recense les '''" .. tlen(data) .. " spallières, sacs et ailes dorsales''' de Rappelz avec leurs statistiques et effets spéciaux.",
        "",
        "Voir aussi : [[Décorations]] | [[Armures]] | [[Accessoires]]",
        "",
    }
    local function addTable(heading, rows)
        table.insert(out, "== " .. heading .. " (" .. tlen(rows) .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! class="unsortable" style="width:4%;" | Icône !! style="width:24%;" | Nom !! style="width:36%;" | Statistiques !! style="width:36%;" | Effet spécial')
        for _, sp in ipairs(rows) do
            table.insert(out, "|-")
            table.insert(out,
                '| style="text-align:center;" | ' .. iconCell(sp.ic)
                .. " || '''" .. sp.n .. "'''"
                .. " || " .. sp.st
                .. " || " .. sp.eff
            )
        end
        table.insert(out, "|}")
        table.insert(out, "")
    end
    addTable("Spallières, sacs et armes dorsales", sacs)
    addTable("Ailes et plumes dorsales", ailes)
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|sacs}}
function p.sacs(frame)
    local data = mw.loadData("Module:Équipements/sacs")
    local inv, deco = {}, {}
    for _, s in ipairs(data) do
        if s.cat == "deco" then table.insert(deco, s) else table.insert(inv, s) end
    end
    local out = {
        "Cette page recense les '''" .. tlen(data) .. " sacs''' de Rappelz (sacs d'inventaire augmentant le poids maximal et sacs décoratifs à statistiques).",
        "",
        "Voir aussi : [[Les spallières]] | [[Décorations]] | [[Accessoires]]",
        "",
    }
    local function addTable(heading, rows)
        table.insert(out, "== " .. heading .. " (" .. tlen(rows) .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! class="unsortable" style="width:4%;" | Icône !! style="width:28%;" | Nom !! style="width:14%;" | Poids max !! style="width:30%;" | Statistiques !! style="width:24%;" | Effet spécial')
        for _, s in ipairs(rows) do
            table.insert(out, "|-")
            table.insert(out,
                '| style="text-align:center;" | ' .. iconCell(s.ic)
                .. " || '''" .. s.n .. "'''"
                .. ' || data-sort-value="' .. s.w .. '" style="text-align:center;" | +' .. s.w
                .. " || " .. s.st
                .. " || " .. s.eff
            )
        end
        table.insert(out, "|}")
        table.insert(out, "")
    end
    addTable("Sacs d'inventaire", inv)
    addTable("Sacs décoratifs à statistiques", deco)
    return table.concat(out, "\n")
end

-- {{#invoke:Équipements|emblemes}}
function p.emblemes(frame)
    local data = mw.loadData("Module:Équipements/emblemes")
    local out = {
        "Cette page recense les '''" .. tlen(data) .. " emblèmes''' de Rappelz avec leurs statistiques et effets spéciaux.",
        "",
        "Voir aussi : [[Accessoires]] | [[Les spallières]] | [[Décorations]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! style="width:30%;" | Nom !! style="width:34%;" | Statistiques !! style="width:32%;" | Effet spécial',
    }
    for _, e in ipairs(data) do
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. iconCell(e.ic)
            .. " || '''" .. e.n .. "'''"
            .. " || " .. e.st
            .. " || " .. e.eff
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

return p
"""


def main():
    MOD_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    items = p15.parse_items(str_fr)
    sets = p15.parse_sets(str_fr)
    code_to_icon = p35.build_code_to_icon()
    available_icons = {p.name.lower(): p.name for p in EQUIP_ICON_DIR.glob("*.png")} if EQUIP_ICON_DIR.exists() else {}

    def get_wiki_icon(code: int) -> str:
        stem = code_to_icon.get(code, "")
        if not stem:
            return ""
        wn = p35.equip_wiki_filename(stem)
        return available_icons.get(wn.lower(), "")

    # 1. Module:Équipements/armes
    weapons = p15.dedup_items([it for it in items if it["group"] == 1 and it["class"] in p15.WEAPON_CLASS_FR])
    w_lines = ["-- Données des armes de Rappelz", "return {"]
    for w in weapons:
        pa = p15.fmt_num(w["stats"][11][0]) if 11 in w["stats"] else "—"
        ma = p15.fmt_num(w["stats"][12][0]) if 12 in w["stats"] else "—"
        aspd = p15.fmt_num(w["stats"][14][0]) if 14 in w["stats"] else "—"
        ic = get_wiki_icon(w["code"])
        w_lines.append(
            f"  {{ic={lua_str(ic)}, r={w['rank']}, lv={w['min_lv']}, cat={lua_str(WEAPON_CAT_BY_CLS[w['class']])}, "
            f"tp={lua_str(p15.WEAPON_CLASS_FR[w['class']])}, n={lua_str(w['name'])}, "
            f"pa={lua_str(pa)}, ma={lua_str(ma)}, as={lua_str(aspd)}, sk={w['socket']}}},"
        )
    w_lines.append("}")
    (MOD_DIR / "Équipements__armes.lua").write_text("\n".join(w_lines) + "\n", encoding="utf-8")

    # 2. Module:Équipements/armures
    armors = p15.dedup_items([it for it in items if it["group"] in p15.ARMOR_GROUP_FR])
    a_lines = ["-- Données des armures et pièces de défense de Rappelz", "return {"]
    for a in armors:
        pd = p15.fmt_num(a["stats"][15][0]) if 15 in a["stats"] else "—"
        md = p15.fmt_num(a["stats"][16][0]) if 16 in a["stats"] else "—"
        cat = ARMOR_CAT_BY_GRP[a["group"]]
        subcls = p15.ARMOR_SUBCLASS_FR.get(a["class"], cat)
        ic = get_wiki_icon(a["code"])
        a_lines.append(
            f"  {{ic={lua_str(ic)}, r={a['rank']}, lv={a['min_lv']}, cat={lua_str(cat)}, tp={lua_str(subcls)}, "
            f"n={lua_str(a['name'])}, pd={lua_str(pd)}, md={lua_str(md)}, sk={a['socket']}}},"
        )
    a_lines.append("}")
    (MOD_DIR / "Équipements__armures.lua").write_text("\n".join(a_lines) + "\n", encoding="utf-8")

    # 3. Module:Équipements/accessoires
    accs = p15.dedup_items([it for it in items if it["group"] in (9, 10) and it["class"] in p15.ACC_CLASS_FR])
    c_lines = ["-- Données des accessoires de Rappelz", "return {"]
    for a in accs:
        stat_parts = [f"{p15.OPT_TYPE_FR.get(k, f'Stat #{k}')} +{p15.fmt_num(v[0])}" for k, v in a["stats"].items()]
        ic = get_wiki_icon(a["code"])
        c_lines.append(
            f"  {{ic={lua_str(ic)}, r={a['rank']}, lv={a['min_lv']}, cat={lua_str(ACC_CAT_BY_CLS[a['class']])}, "
            f"tp={lua_str(p15.ACC_CLASS_FR[a['class']])}, n={lua_str(a['name'])}, "
            f"st={lua_str(', '.join(stat_parts) or '—')}}},"
        )
    c_lines.append("}")
    (MOD_DIR / "Équipements__accessoires.lua").write_text("\n".join(c_lines) + "\n", encoding="utf-8")

    # 4. Module:Équipements/sets (same filtering as 15_generate_equipment.py)
    items_by_set = defaultdict(list)
    items_lv_by_set = defaultdict(list)
    for it in items:
        if it["set_id"] > 0:
            items_by_set[it["set_id"]].append(it["name"])
            if it["min_lv"] > 0:
                items_lv_by_set[it["set_id"]].append(it["min_lv"])

    sets_by_id = defaultdict(list)
    for s in sets:
        if s["name"] or s["bonuses"]:
            sets_by_id[s["set_id"]].append(s)

    for sid in list(sets_by_id.keys()):
        entries = sets_by_id[sid]
        set_name = next((e["name"] for e in entries if e["name"]), "")
        piece_names = items_by_set.get(sid, [])
        if any("ToutDouxBinks" in p or "mask of chaos" in p.lower() for p in piece_names):
            del sets_by_id[sid]
            continue
        if "??" in set_name:
            if not piece_names:
                del sets_by_id[sid]
            elif any("Hansel et Gretel" in p for p in piece_names):
                for e in entries:
                    e["name"] = "Set de Hansel et Gretel"
            else:
                del sets_by_id[sid]

    s_lines = ["-- Données des sets d'équipements et d'accessoires de Rappelz", "return {"]
    for sid, entries in sorted(sets_by_id.items()):
        has_gear = any((e["part_flag"] & 63) != 0 for e in entries)
        kind = "gear" if has_gear else "acc"
        set_name = next((e["name"] for e in entries if e["name"]), f"Set #{sid}")
        min_lvs = items_lv_by_set.get(sid, [])
        lv_str = str(min(min_lvs)) if min_lvs else "—"
        piece_names = sorted(set(items_by_set.get(sid, [])))
        pcs_str = ", ".join(piece_names[:8]) + ("…" if len(piece_names) > 8 else "") if piece_names else "—"
        ordered = sorted(entries, key=lambda x: (x["pieces"], x["part_flag"]))
        row_strs = []
        for e in ordered:
            pf = e["part_flag"]
            bon = "<br>".join(e["bonuses"]) if e["bonuses"] else (e["tooltip"] or "Bonus spécial (effet de set)")
            pc = f"{e['pieces']} pièces" if e["pieces"] > 0 else "Complet"
            row_strs.append(
                f"{{bon={lua_str(bon)}, pc={lua_str(pc)}, "
                f"c={'true' if (pf & 8) else 'false'}, a={'true' if (pf & 4) else 'false'}, "
                f"g={'true' if (pf & 16) else 'false'}, b={'true' if (pf & 32) else 'false'}, "
                f"w={'true' if (pf & 3) else 'false'}}}"
            )
        s_lines.append(
            f"  {{kind={lua_str(kind)}, n={lua_str(set_name)}, lv={lua_str(lv_str)}, "
            f"pcs={lua_str(pcs_str)}, rows={{{', '.join(row_strs)}}}}},"
        )
    s_lines.append("}")
    (MOD_DIR / "Équipements__sets.lua").write_text("\n".join(s_lines) + "\n", encoding="utf-8")

    # 5. Module:Équipements/legendaires (36 legendary weapons with full db_itemeffectresource stats & proc values)
    import re as _re
    import struct as _struct
    effs = p18.load_item_effects(str_fr)

    # Parse db_tenacity.rdb states so we can decode exact numeric values of triggered weapon procs/auras
    tb = (RDB_DIR / "db_tenacity.rdb").read_bytes()
    tcnt = _struct.unpack_from("<I", tb, 128)[0]
    trec_sz = (len(tb) - 132) // tcnt
    state_desc = {}
    for i in range(tcnt):
        trec = tb[132 + i * trec_sz:132 + (i + 1) * trec_sz]
        sid, txt_id, _ = _struct.unpack_from("<3i", trec, 0)
        setype = _struct.unpack_from("<i", trec, 72)[0]
        sds = _struct.unpack_from("<20d", trec, 80)
        snm = p18.clean_name(str_fr.get(txt_id, {}).get("value", ""))
        detail = None
        if setype == 1:  # flat param A/B
            m_a, v_a = int(round(sds[0])), (sds[1] if abs(sds[1]) > 1e-4 else sds[2])
            m_b, v_b = int(round(sds[6])), (sds[7] if abs(sds[7]) > 1e-4 else sds[8])
            if m_a > 0 and abs(v_a) > 1e-4:
                lbl = p15.decode_bitmask(m_a, p15.BITMASK_FR)
                sign = "+" if v_a > 0 else ""
                detail = f"{lbl} {sign}{p15.fmt_num(v_a)}"
            elif m_b > 0 and abs(v_b) > 1e-4:
                lbl = p15.decode_bitmask(m_b, p15.BITMASK_B_FR)
                sign = "+" if v_b > 0 else ""
                detail = f"{lbl} {sign}{p15.fmt_num(v_b)}"
        elif setype == 2:  # pct amplify A/B
            m_a, v_a = int(round(sds[0])), (sds[1] if abs(sds[1]) > 1e-4 else sds[2])
            if m_a > 0 and abs(v_a) > 1e-4:
                lbl = p15.decode_bitmask(m_a, p15.BITMASK_FR)
                pct = v_a * 100.0 if abs(v_a) < 5 else v_a
                sign = "+" if pct > 0 else ""
                detail = f"{lbl} {sign}{p15.fmt_num(pct)}%"
        elif setype == 74 and (abs(sds[1]) > 1e-4 or abs(sds[3]) > 1e-4):
            pct = (sds[1] or sds[3]) * 100.0
            detail = f"Dégâts +{p15.fmt_num(pct)}%"
        state_desc[sid] = detail or snm

    # Parse numeric bonus stats (effect_type == 2) & ALL proc/passive values from db_itemeffectresource.rdb
    eb = (RDB_DIR / "db_itemeffectresource.rdb").read_bytes()
    ecnt = _struct.unpack_from("<I", eb, 128)[0]
    eff_stats = defaultdict(list)
    eff_proc_notes = defaultdict(list)
    for i in range(ecnt):
        erec = eb[132 + i * 181:132 + (i + 1) * 181]
        eid, ord_id, tt_id = _struct.unpack_from("<3i", erec, 0)
        etype = _struct.unpack_from("<H", erec, 13)[0]
        ds = _struct.unpack_from("<20d", erec, 17)
        if etype == 2:
            for k in range(0, 18, 3):
                ot_k = int(round(ds[k]))
                if ot_k in (96, 97, 98, 99) and ds[k + 1] > 0 and abs(ds[k + 2]) > 1e-4:
                    v1_k, v2_k = ds[k + 1], ds[k + 2]
                    tbl = p15.BITMASK_FR if ot_k in (96, 98) else p15.BITMASK_B_FR
                    lbl = p15.decode_bitmask(int(round(v1_k)), tbl)
                    if ot_k in (96, 97):
                        sign = "+" if v2_k > 0 else ""
                        eff_stats[eid].append(f"{lbl} {sign}{p15.fmt_num(v2_k)}")
                    else:
                        pct = v2_k * 100.0 if abs(v2_k) < 5 else v2_k
                        sign = "+" if pct > 0 else ""
                        eff_stats[eid].append(f"{lbl} {sign}{p15.fmt_num(pct)}%")
        elif etype in (40, 42):
            hp_s, mp_s, ratio = int(round(ds[0])), int(round(ds[2])), int(round(ds[6]))
            parts = [x for x in (f"{hp_s} HP" if hp_s > 0 else "", f"{mp_s} MP" if mp_s > 0 else "") if x]
            if parts:
                r_txt = f", {ratio}% de chance" if 0 < ratio <= 100 else ""
                eff_proc_notes[eid].append(f"Vole {' / '.join(parts)}{r_txt}")
        elif etype == 41:
            hp_p, mp_p, ratio = ds[0], ds[2], int(round(ds[6]))
            parts = []
            if hp_p > 0:
                parts.append(f"{p15.fmt_num(hp_p * 100 if hp_p < 5 else hp_p)}% dégâts en HP")
            if mp_p > 0:
                parts.append(f"{p15.fmt_num(mp_p * 100 if mp_p < 5 else mp_p)}% dégâts en MP")
            if parts:
                r_txt = f", {ratio}% de chance" if 0 < ratio <= 100 else ""
                eff_proc_notes[eid].append(f"Absorbe {' / '.join(parts)}{r_txt}")
        elif etype == 34:
            hp_c, mp_c = int(round(ds[0])), int(round(ds[2]))
            parts = [x for x in (f"+{hp_c} HP" if hp_c > 0 else "", f"+{mp_c} MP" if mp_c > 0 else "") if x]
            if parts:
                eff_proc_notes[eid].append(f"Sur critique : {' / '.join(parts)}")
        elif etype in (36, 37, 38, 39, 3201, 3207):
            sid_p, dur_s, prob = int(round(ds[0])), int(round(ds[4])), int(round(ds[6]))
            s_txt = state_desc.get(sid_p, "")
            if s_txt:
                meta = []
                if dur_s > 0:
                    meta.append(f"{dur_s} s")
                if 0 < prob < 100:
                    meta.append(f"{prob}% de chance")
                eff_proc_notes[eid].append(f"{s_txt} ({', '.join(meta)})" if meta else s_txt)
        elif etype == 10001:  # Aura
            aura_sid = int(round(ds[3])) or int(round(ds[0]))
            s_txt = state_desc.get(aura_sid, "")
            if s_txt:
                eff_proc_notes[eid].append(f"Aura : {s_txt}")
        elif etype == 116:  # Racial damage bonus
            p_pct = int(round(ds[1] * 100)) if ds[1] > 0 else 0
            m_pct = int(round(ds[3] * 100)) if ds[3] > 0 else 0
            if p_pct and m_pct:
                eff_proc_notes[eid].append(f"Dégâts Phys. +{p_pct}% / Mag. +{m_pct}%")
            elif p_pct:
                eff_proc_notes[eid].append(f"Dégâts Phys. +{p_pct}%")
            elif m_pct:
                eff_proc_notes[eid].append(f"Dégâts Mag. +{m_pct}%")
        elif etype == 86 and abs(ds[0]) > 1e-4:
            eff_proc_notes[eid].append(f"Menace {p15.fmt_num(ds[0] * 100)}%")
        elif etype == 91 and abs(ds[0]) > 1e-4:
            eff_proc_notes[eid].append(f"Coût MP {p15.fmt_num(ds[0] * 100)}%")
        elif etype == 46 and ds[0] > 0:
            eff_proc_notes[eid].append(f"Dégâts subis -{p15.fmt_num(ds[0] * 100)}%")
        elif etype == 201:
            if ds[0] > 0:
                eff_proc_notes[eid].append(f"Taux de butin +{p15.fmt_num(ds[0] * 100)}%")
            if ds[4] > 0:
                eff_proc_notes[eid].append(f"XP créatures invoquées +{p15.fmt_num(ds[4] * 100)}%")

    ib = (RDB_DIR / "db_item.rdb").read_bytes()
    icnt = _struct.unpack_from("<I", ib, 128)[0]
    ibody = ib[132:]
    leg_seen = {}
    for i in range(icnt):
        rec = ibody[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls, set_id, set_part, rank = _struct.unpack_from("<8i", rec, 0)
        if grp != 1 or icls not in p15.WEAPON_CLASS_FR:
            continue
        eff_id = _struct.unpack_from("<i", rec, 184)[0]
        if eff_id <= 0:
            continue
        nm = p18.clean_name(str_fr.get(name_id, {}).get("value", ""))
        if not nm or nm.startswith(("?", "test", "Test", "DEV", "GM")) or "??" in nm:
            continue
        min_lv = _struct.unpack_from("<i", rec, 48)[0]
        if min_lv <= 0 or "Apprenti Forgeron" in nm:
            continue
        bt = _struct.unpack_from("<4h", rec, 104)
        bv1 = _struct.unpack_from("<4f", rec, 112)
        bmap = {t: v for t, v in zip(bt, bv1) if t > 0 and abs(v) > 1e-4}
        pa = p15.fmt_num(bmap[11]) if 11 in bmap else "—"
        ma = p15.fmt_num(bmap[12]) if 12 in bmap else "—"

        ot = _struct.unpack_from("<4h", rec, 144)
        ov1 = _struct.unpack_from("<4f", rec, 152)
        ov2 = _struct.unpack_from("<4f", rec, 168)
        bon = [p15.format_opt_bonus(t, v1, v2) for t, v1, v2 in zip(ot, ov1, ov2)]
        bon = [x for x in bon if x] + eff_stats.get(eff_id, [])

        # Filter out raw English dev notes in db_itemeffectresource
        raw_effs = effs.get(eff_id, [])
        clean_effs = []
        for ef in raw_effs:
            for part in _re.split(r"\s*/\s*", ef):
                part = part.strip()
                if not part:
                    continue
                if _re.match(r"^(?:Strength|Dexterity|Wisdom|Intelligence|Vitality|Agility|Luck|HP|MP|P\.Atk|M\.Atk|Decrease|Increase|Cast Spd|Atk Spd|Ignore|Max HP|Max MP)", part, _re.I):
                    continue
                clean_effs.append(part)
        for pn in eff_proc_notes.get(eff_id, []):
            clean_effs.append(f"''({pn})''")
        eff_str = "<br>".join(dict.fromkeys(clean_effs)) if clean_effs else "—"
        st_str = "<br>".join(dict.fromkeys(bon)) if bon else "—"

        key = (nm.lower(), rank, icls)
        if key not in leg_seen or len(eff_str) > len(leg_seen[key]["eff"]):
            leg_seen[key] = {
                "ic": get_wiki_icon(code),
                "r": rank, "lv": min_lv, "tp": p15.WEAPON_CLASS_FR[icls],
                "n": nm, "pa": pa, "ma": ma, "eff": eff_str, "st": st_str,
            }

    leg_rows = sorted(leg_seen.values(), key=lambda x: (x["tp"], x["r"], x["lv"], x["n"]))
    l_lines = ["-- Données des armes légendaires (effets spéciaux) de Rappelz", "return {"]
    for w in leg_rows:
        l_lines.append(
            f"  {{ic={lua_str(w['ic'])}, r={w['r']}, lv={w['lv']}, tp={lua_str(w['tp'])}, n={lua_str(w['n'])}, "
            f"pa={lua_str(w['pa'])}, ma={lua_str(w['ma'])}, eff={lua_str(w['eff'])}, st={lua_str(w['st'])}}},"
        )
    l_lines.append("}")
    (MOD_DIR / "Équipements__legendaires.lua").write_text("\n".join(l_lines) + "\n", encoding="utf-8")

    # Standalone dynamic page Les armes légendaires.wiki
    (OUT_DIR / "Les armes légendaires.wiki").write_text(
        "{{#invoke:Équipements|legendaires}}\n\n[[Catégorie:Armes]]\n[[Catégorie:Équipements]]\n",
        encoding="utf-8",
    )

    # 5b. Module:Équipements/spallieres (grp=110, cls=607)
    sp_seen = {}
    for i in range(icnt):
        rec = ibody[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls, set_id, set_part, rank = _struct.unpack_from("<8i", rec, 0)
        if grp != 110 or icls != 607:
            continue
        raw_nm = str_fr.get(name_id, {}).get("value", "")
        if p18.INTERNAL_TAG_RE.search(raw_nm):
            continue
        nm = p18.clean_name(raw_nm)
        if not nm or nm.startswith(("?", "test", "Test", "DEV", "GM")) or "??" in nm:
            continue
        eff_id = _struct.unpack_from("<i", rec, 184)[0]
        bt = _struct.unpack_from("<4h", rec, 104)
        bv1 = _struct.unpack_from("<4f", rec, 112)
        ot = _struct.unpack_from("<4h", rec, 144)
        ov1 = _struct.unpack_from("<4f", rec, 152)
        ov2 = _struct.unpack_from("<4f", rec, 168)
        st_list = []
        for t, v in zip(bt, bv1):
            if t > 0 and abs(v) > 1e-4:
                st_list.append(f"{p15.OPT_TYPE_FR.get(t, f'Stat #{t}')} +{p15.fmt_num(v)}")
        for t, v1, v2 in zip(ot, ov1, ov2):
            s_opt = p15.format_opt_bonus(t, v1, v2)
            if s_opt and not s_opt.startswith("Stat #"):
                st_list.append(s_opt)
        st_list += eff_stats.get(eff_id, [])

        raw_effs = effs.get(eff_id, [])
        clean_effs = []
        for ef in raw_effs:
            for part in _re.split(r"\s*/\s*", ef):
                part = part.strip()
                if not part:
                    continue
                if _re.match(r"^(?:Strength|Dexterity|Wisdom|Intelligence|Vitality|Agility|Luck|HP|MP|P\.Atk|M\.Atk|Decrease|Increase|Cast Spd|Atk Spd|Ignore|Max HP|Max MP)", part, _re.I):
                    continue
                if "— ep" in part.lower() or "ep7" in part.lower():
                    continue
                clean_effs.append(part)
        for pn in eff_proc_notes.get(eff_id, []):
            clean_effs.append(f"''({pn})''")

        st_str = "<br>".join(dict.fromkeys(st_list)) if st_list else "—"
        eff_str = "<br>".join(dict.fromkeys(clean_effs)) if clean_effs else "—"
        score = len(st_list) * 2 + (3 if clean_effs else 0) + (1 if eff_id > 0 else 0)
        cat = "ailes" if any(k in nm.lower() for k in ("aile", "plume", "cape")) else "sacs"
        key = nm.lower()
        if key not in sp_seen or score > sp_seen[key]["score"]:
            sp_seen[key] = {
                "ic": get_wiki_icon(code),
                "cat": cat,
                "n": nm,
                "st": st_str,
                "eff": eff_str,
                "score": score,
            }

    sp_rows = sorted(sp_seen.values(), key=lambda x: (x["cat"], x["n"].lower()))
    sp_lines = ["-- Données des spallières, sacs et ailes dorsales de Rappelz", "return {"]
    for sp in sp_rows:
        sp_lines.append(
            f"  {{ic={lua_str(sp['ic'])}, cat={lua_str(sp['cat'])}, n={lua_str(sp['n'])}, "
            f"st={lua_str(sp['st'])}, eff={lua_str(sp['eff'])}}},"
        )
    sp_lines.append("}")
    (MOD_DIR / "Équipements__spallieres.lua").write_text("\n".join(sp_lines) + "\n", encoding="utf-8")
    (OUT_DIR / "Les spallières.wiki").write_text(
        "{{#invoke:Équipements|spallieres}}\n\n[[Catégorie:Équipements]]\n[[Catégorie:Décorations]]\n",
        encoding="utf-8",
    )

    # 5c. Module:Équipements/sacs (grp=17 inventory bags, grp=19 decorative stat bags)
    sac_seen = {}
    for i in range(icnt):
        rec = ibody[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls, set_id, set_part, rank = _struct.unpack_from("<8i", rec, 0)
        if itype != 1 or grp not in (17, 19):
            continue
        raw_nm = str_fr.get(name_id, {}).get("value", "")
        if p18.INTERNAL_TAG_RE.search(raw_nm):
            continue
        nm = p18.clean_name(raw_nm)
        if not nm or nm.startswith(("?", "test", "Test", "DEV", "GM")) or "??" in nm or _re.match(r"^\d+\s*bag$", nm, _re.I):
            continue
        eff_id = _struct.unpack_from("<i", rec, 184)[0]
        bt = _struct.unpack_from("<4h", rec, 104)
        bv1 = _struct.unpack_from("<4f", rec, 112)
        ot = _struct.unpack_from("<4h", rec, 144)
        ov1 = _struct.unpack_from("<4f", rec, 152)
        ov2 = _struct.unpack_from("<4f", rec, 168)
        weight_val = 0
        st_list = []
        for t, v in zip(bt, bv1):
            if t > 0 and abs(v) > 1e-4:
                if t == 25:  # Poids Max
                    weight_val = max(weight_val, int(round(v)))
                else:
                    st_list.append(f"{p15.OPT_TYPE_FR.get(t, f'Stat #{t}')} +{p15.fmt_num(v)}")
        for t, v1, v2 in zip(ot, ov1, ov2):
            s_opt = p15.format_opt_bonus(t, v1, v2)
            if s_opt and not s_opt.startswith("Stat #"):
                m_w = _re.match(r"^Poids Max \+(\d+)$", s_opt)
                if m_w:
                    weight_val = max(weight_val, int(m_w.group(1)))
                else:
                    st_list.append(s_opt)
        st_list += eff_stats.get(eff_id, [])
        clean_effs = []
        for ef in effs.get(eff_id, []):
            ef_s = ef.strip()
            if not ef_s or ef_s.lower() == "empty" or "aura for " in ef_s.lower() or ef_s.endswith(("Per", "Fixed")):
                continue
            clean_effs.append(ef_s)
        for pn in eff_proc_notes.get(eff_id, []):
            clean_effs.append(f"''({pn})''")
        st_str = "<br>".join(dict.fromkeys(st_list)) if st_list else "—"
        eff_str = "<br>".join(dict.fromkeys(clean_effs)) if clean_effs else "—"
        cat = "deco" if grp == 19 else "inv"
        score = weight_val + len(st_list) * 100 + (50 if clean_effs else 0)
        key = (nm.lower(), cat)
        if key not in sac_seen or score > sac_seen[key]["score"]:
            sac_seen[key] = {
                "ic": get_wiki_icon(code), "cat": cat, "n": nm,
                "w": weight_val, "st": st_str, "eff": eff_str, "score": score,
            }

    sac_rows = sorted(sac_seen.values(), key=lambda x: (x["cat"], x["w"], x["n"].lower()))
    sac_lines = ["-- Données des sacs de Rappelz", "return {"]
    for s in sac_rows:
        sac_lines.append(
            f"  {{ic={lua_str(s['ic'])}, cat={lua_str(s['cat'])}, n={lua_str(s['n'])}, "
            f"w={s['w']}, st={lua_str(s['st'])}, eff={lua_str(s['eff'])}}},"
        )
    sac_lines.append("}")
    (MOD_DIR / "Équipements__sacs.lua").write_text("\n".join(sac_lines) + "\n", encoding="utf-8")
    (OUT_DIR / "Les sacs.wiki").write_text(
        "{{#invoke:Équipements|sacs}}\n\n[[Catégorie:Équipements]]\n",
        encoding="utf-8",
    )

    # 5d. Module:Équipements/emblemes (grp=25)
    emb_seen = {}
    for i in range(icnt):
        rec = ibody[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls, set_id, set_part, rank = _struct.unpack_from("<8i", rec, 0)
        if itype != 1 or grp != 25:
            continue
        raw_nm = str_fr.get(name_id, {}).get("value", "")
        if p18.INTERNAL_TAG_RE.search(raw_nm):
            continue
        nm = p18.clean_name(raw_nm)
        if not nm or nm.startswith(("?", "test", "Test", "DEV", "GM")) or "??" in nm or "ME Event" in nm:
            continue
        eff_id = _struct.unpack_from("<i", rec, 184)[0]
        bt = _struct.unpack_from("<4h", rec, 104)
        bv1 = _struct.unpack_from("<4f", rec, 112)
        ot = _struct.unpack_from("<4h", rec, 144)
        ov1 = _struct.unpack_from("<4f", rec, 152)
        ov2 = _struct.unpack_from("<4f", rec, 168)
        st_list = []
        for t, v in zip(bt, bv1):
            if t > 0 and abs(v) > 1e-4:
                st_list.append(f"{p15.OPT_TYPE_FR.get(t, f'Stat #{t}')} +{p15.fmt_num(v)}")
        for t, v1, v2 in zip(ot, ov1, ov2):
            s_opt = p15.format_opt_bonus(t, v1, v2)
            if s_opt and not s_opt.startswith("Stat #"):
                st_list.append(s_opt)
        st_list += eff_stats.get(eff_id, [])
        clean_effs = []
        for ef in effs.get(eff_id, []):
            ef_s = ef.strip()
            if not ef_s or ef_s.lower() == "empty" or "— ep" in ef_s.lower():
                continue
            clean_effs.append(ef_s)
        for pn in eff_proc_notes.get(eff_id, []):
            clean_effs.append(f"''({pn})''")
        st_str = "<br>".join(dict.fromkeys(st_list)) if st_list else "—"
        eff_str = "<br>".join(dict.fromkeys(clean_effs)) if clean_effs else "—"
        score = len(st_list) * 2 + (3 if clean_effs else 0) + (1 if eff_id > 0 else 0)
        key = nm.lower()
        if key not in emb_seen or score > emb_seen[key]["score"]:
            emb_seen[key] = {
                "ic": get_wiki_icon(code), "n": nm,
                "st": st_str, "eff": eff_str, "score": score,
            }

    emb_rows = sorted(emb_seen.values(), key=lambda x: (0 if (x["st"] != "—" or x["eff"] != "—") else 1, x["n"].lower()))
    emb_lines = ["-- Données des emblèmes de Rappelz", "return {"]
    for e in emb_rows:
        emb_lines.append(
            f"  {{ic={lua_str(e['ic'])}, n={lua_str(e['n'])}, "
            f"st={lua_str(e['st'])}, eff={lua_str(e['eff'])}}},"
        )
    emb_lines.append("}")
    (MOD_DIR / "Équipements__emblemes.lua").write_text("\n".join(emb_lines) + "\n", encoding="utf-8")
    (OUT_DIR / "Les emblèmes.wiki").write_text(
        "{{#invoke:Équipements|emblemes}}\n\n[[Catégorie:Équipements]]\n",
        encoding="utf-8",
    )

    # 6. Module:Équipements
    (MOD_DIR / "Équipements.lua").write_text(LUA_EQUIP_MODULE.strip() + "\n", encoding="utf-8")

    # 6. Replace the 18 static subpage blocks with lightweight 1-line {{#invoke:Équipements|...}} calls!
    subpage_invokes = {
        "Épées": "{{#invoke:Équipements|armes|Épées}}",
        "Haches": "{{#invoke:Équipements|armes|Haches}}",
        "Masses": "{{#invoke:Équipements|armes|Masses}}",
        "Lances": "{{#invoke:Équipements|armes|Lances}}",
        "Batons": "{{#invoke:Équipements|armes|Batons}}",
        "Dagues": "{{#invoke:Équipements|armes|Dagues}}",
        "Arcs": "{{#invoke:Équipements|armes|Arcs}}",
        "Arbalètes": "{{#invoke:Équipements|armes|Arbalètes}}",
        "Boucliers": "{{#invoke:Équipements|armures|Boucliers}}",
        "Casques": "{{#invoke:Équipements|armures|Casques}}",
        "Gants": "{{#invoke:Équipements|armures|Gants}}",
        "Bottes": "{{#invoke:Équipements|armures|Bottes}}",
        "Ceintures": "{{#invoke:Équipements|armures|Ceintures}}",
        "Capes": "{{#invoke:Équipements|armures|Capes}}",
        "Bagues": "{{#invoke:Équipements|accessoires|Bagues}}",
        "Boucles d'Oreilles": "{{#invoke:Équipements|accessoires|Boucles d'Oreilles}}",
        "Colliers": "{{#invoke:Équipements|accessoires|Colliers}}",
        "Les sets": "{{#invoke:Équipements|sets}}",
    }
    for page_name, invoke_call in subpage_invokes.items():
        (SUB_DIR / f"{page_name}.wiki").write_text(
            f"<!-- CATALOGUE_DEBUT -->\n{invoke_call}\n<!-- CATALOGUE_FIN -->\n",
            encoding="utf-8",
        )

    print(f"Generated dynamic Lua equipment system in {MOD_DIR}:")
    print(f"  - Module:Équipements ({(MOD_DIR / 'Équipements.lua').stat().st_size} B)")
    print(f"  - Module:Équipements/armes ({len(weapons)} armes)")
    print(f"  - Module:Équipements/armures ({len(armors)} pièces)")
    print(f"  - Module:Équipements/accessoires ({len(accs)} accessoires)")
    print(f"  - Module:Équipements/sets ({len(sets_by_id)} sets)")
    print(f"  - 18 blocs légers {{#invoke:Équipements|...}} mis à jour dans {SUB_DIR}")


if __name__ == "__main__":
    main()
