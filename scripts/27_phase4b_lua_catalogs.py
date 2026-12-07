#!/usr/bin/env python3
"""
Phase 4b — Migration Lua des 3 derniers grands catalogues statiques :
  - `Les consommables` (232 Ko) -> `Module:Consommables` + `Module:Consommables/data`
  - `Décorations` (122 Ko)      -> `Module:Décorations` + `Module:Décorations/data`
  - `Combinaisons` (72 Ko)      -> `Module:Combinaisons` + `Module:Combinaisons/data`
Dry-run par défaut ; passer --apply pour publier sur Fandom.
"""

import argparse
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

pub = import_module("09_publish_wiki")

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_LUA = BASE_DIR / "output/lua_catalogs"


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def lua_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "") + '"'


def parse_consumables(wiki_text: str) -> list[tuple[str, list[dict]]]:
    sections = []
    cur_sec = None
    cur_rows = []
    for line in wiki_text.splitlines():
        m = re.match(r"^==\s*(.+?)\s*\(\d+\)\s*==$", line)
        if m:
            if cur_sec is not None:
                sections.append((cur_sec, cur_rows))
            cur_sec = m.group(1)
            cur_rows = []
            continue
        if cur_sec and line.startswith("| ") and "||" in line:
            parts = [p.strip() for p in line[1:].split("||")]
            if len(parts) >= 5:
                # Extract icon filename
                im = re.search(r"\[\[Fichier:([^|\]]+)", parts[0])
                icon = im.group(1) if im else ""
                name = re.sub(r"^'''|'''$", "", parts[1]).strip()
                lv_m = re.search(r"data-sort-value=\"(\d+)\"[^|]*\|\s*(.+)$", parts[2])
                lv_sort, lv_disp = (lv_m.group(1), lv_m.group(2).strip()) if lv_m else ("0", parts[2].split("|")[-1].strip())
                dur = parts[3].split("|")[-1].strip()
                eff = " || ".join(parts[4:]).strip()
                cur_rows.append({"i": icon, "n": name, "ls": lv_sort, "l": lv_disp, "d": dur, "e": eff})
    if cur_sec is not None:
        sections.append((cur_sec, cur_rows))
    return sections


def parse_decorations(wiki_text: str) -> list[dict]:
    rows = []
    for line in wiki_text.splitlines():
        if line.startswith("| ") and "||" in line:
            parts = [p.strip() for p in line[1:].split("||")]
            if len(parts) >= 3:
                rows.append({"s": parts[0], "n": parts[1], "st": " || ".join(parts[2:])})
    return rows


def parse_combinaisons(wiki_text: str) -> list[tuple[str, list[dict]]]:
    sections = []
    cur_sec = None
    cur_rows = []
    for line in wiki_text.splitlines():
        m = re.match(r"^==\s*(.+?)\s*\(\d+\)\s*==$", line)
        if m:
            if cur_sec is not None:
                sections.append((cur_sec, cur_rows))
            cur_sec = m.group(1)
            cur_rows = []
            continue
        if cur_sec and line.startswith("| ") and "||" in line:
            parts = [p.strip() for p in line[1:].split("||")]
            if len(parts) >= 3:
                res = re.sub(r"^'''|'''$", "", parts[0]).strip()
                rate = parts[1].split("|")[-1].strip()
                mats = " || ".join(parts[2:]).strip()
                cur_rows.append({"r": res, "t": rate, "m": mats})
    if cur_sec is not None:
        sections.append((cur_sec, cur_rows))
    return sections


def build_consumables_lua(sections):
    data_lines = ["return {"]
    for sec, rows in sections:
        data_lines.append(f"  {{ s = {lua_str(sec)}, rows = {{")
        for r in rows:
            data_lines.append(
                f"    {{ i={lua_str(r['i'])}, n={lua_str(r['n'])}, ls={lua_str(r['ls'])}, l={lua_str(r['l'])}, d={lua_str(r['d'])}, e={lua_str(r['e'])} }},"
            )
        data_lines.append("  }},")
    data_lines.append("}")
    data_lua = "\n".join(data_lines) + "\n"

    mod_lua = """-- Module:Consommables — Rendu dynamique du catalogue des consommables
local p = {}

function p.render(frame)
    local sections = mw.loadData("Module:Consommables/data")
    local out = {}
    for _, sec in ipairs(sections) do
        local cnt = 0
        for _ in ipairs(sec.rows) do cnt = cnt + 1 end
        table.insert(out, "== " .. sec.s .. " (" .. cnt .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, '! style="width:5%;" | Icône !! style="width:24%;" | Nom !! style="width:8%;" | Niv. requis !! style="width:10%;" | Durée !! style="width:53%;" | Effet')
        for _, r in ipairs(sec.rows) do
            local ic = (r.i ~= "") and ("[[Fichier:" .. r.i .. "|frameless|34px]]") or ""
            table.insert(out, "|-")
            table.insert(out,
                '| style="text-align:center;" | ' .. ic
                .. " || '''" .. r.n .. "'''"
                .. ' || data-sort-value="' .. r.ls .. '" style="text-align:center;" | ' .. r.l
                .. ' || style="text-align:center;" | ' .. r.d
                .. " || " .. r.e
            )
        end
        table.insert(out, "|}")
        table.insert(out, "")
    end
    return table.concat(out, "\\n")
end

return p
"""
    total = sum(len(r) for _, r in sections)
    page_wiki = f"""== Présentation ==
Les '''consommables''' permettent de restaurer des PV/MP, d'augmenter temporairement les statistiques du personnage ou de ses créatures, ou d'accélérer la progression. Cette page recense les '''{total} consommables''' principaux du jeu (généré dynamiquement via [[Module:Consommables]]).

* Voir aussi : [[Équipements]] • [[Améliorations]] • [[Les Cartes de Boss]]

{{{{#invoke:Consommables|render}}}}

[[Catégorie:Consommables]]
"""
    return mod_lua, data_lua, page_wiki


def build_decorations_lua(rows):
    data_lines = ["return {"]
    for r in rows:
        data_lines.append(f"  {{ s={lua_str(r['s'])}, n={lua_str(r['n'])}, st={lua_str(r['st'])} }},")
    data_lines.append("}")
    data_lua = "\n".join(data_lines) + "\n"

    mod_lua = """-- Module:Décorations — Rendu dynamique du catalogue des décorations et costumes
local p = {}

function p.render(frame)
    local rows = mw.loadData("Module:Décorations/data")
    local out = {
        '{| class="wikitable sortable" style="width:100%;"',
        "! Emplacement !! Nom !! Statistiques",
    }
    for _, r in ipairs(rows) do
        table.insert(out, "|-")
        table.insert(out, "| " .. r.s .. " || " .. r.n .. " || " .. r.st)
    end
    table.insert(out, "|}")
    return table.concat(out, "\\n")
end

return p
"""
    page_wiki = f"""Cette page recense les '''{len(rows)} décorations et costumes''' disponibles dans Rappelz (généré dynamiquement via [[Module:Décorations]]).

* Voir aussi : [[Équipements]] • [[Armures]] • [[Accessoires]] • [[Sets d'équipements]]

{{{{#invoke:Décorations|render}}}}

[[Catégorie:Équipements]]
"""
    return mod_lua, data_lua, page_wiki


def build_combinaisons_lua(sections):
    data_lines = ["return {"]
    for sec, rows in sections:
        data_lines.append(f"  {{ s = {lua_str(sec)}, rows = {{")
        for r in rows:
            data_lines.append(f"    {{ r={lua_str(r['r'])}, t={lua_str(r['t'])}, m={lua_str(r['m'])} }},")
        data_lines.append("  }},")
    data_lines.append("}")
    data_lua = "\n".join(data_lines) + "\n"

    mod_lua = """-- Module:Combinaisons — Rendu dynamique des recettes de combinaison
local p = {}

function p.render(frame)
    local sections = mw.loadData("Module:Combinaisons/data")
    local out = {}
    for _, sec in ipairs(sections) do
        local cnt = 0
        for _ in ipairs(sec.rows) do cnt = cnt + 1 end
        table.insert(out, "== " .. sec.s .. " (" .. cnt .. ") ==")
        table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
        table.insert(out, "! Résultat !! Taux !! Matériaux requis")
        for _, r in ipairs(sec.rows) do
            table.insert(out, "|-")
            table.insert(out, "| '''" .. r.r .. "''' || " .. 'style="text-align:center;" | ' .. r.t .. " || " .. r.m)
        end
        table.insert(out, "|}")
        table.insert(out, "")
    end
    return table.concat(out, "\\n")
end

return p
"""
    total = sum(len(r) for _, r in sections)
    page_wiki = f"""Cette page recense les '''{total} recettes de combinaison''' disponibles dans la fenêtre de combinaison de Rappelz, classées par catégorie (généré dynamiquement via [[Module:Combinaisons]]).

* Voir aussi : [[Améliorations]] • [[Enchantement de l'équipement]] • [[Démontage]]

{{{{#invoke:Combinaisons|render}}}}

[[Catégorie:Améliorations]]
"""
    return mod_lua, data_lua, page_wiki


def main():
    parser = argparse.ArgumentParser(description="Phase 4b: Migrate Consommables, Décorations, Combinaisons to Lua")
    parser.add_argument("--apply", action="store_true", help="Publish modules and pages on Fandom")
    parser.add_argument("--delay", type=float, default=0.5, help="Delay between edits")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    OUT_LUA.mkdir(parents=True, exist_ok=True)

    cons_sec = parse_consumables((BASE_DIR / "output/consommables/Les consommables.wiki").read_text(encoding="utf-8"))
    deco_rows = parse_decorations((BASE_DIR / "output/equipements/Décorations.wiki").read_text(encoding="utf-8"))
    comb_sec = parse_combinaisons((BASE_DIR / "output/ameliorations/Combinaisons.wiki").read_text(encoding="utf-8"))

    c_mod, c_data, c_page = build_consumables_lua(cons_sec)
    d_mod, d_data, d_page = build_decorations_lua(deco_rows)
    k_mod, k_data, k_page = build_combinaisons_lua(comb_sec)

    targets = [
        ("Module:Consommables/data", c_data, "Phase 4b : données Lua des consommables"),
        ("Module:Consommables", c_mod, "Phase 4b : module Lua de rendu des consommables"),
        ("Les consommables", c_page, "Phase 4b : migration vers Module:Consommables"),
        ("Module:Décorations/data", d_data, "Phase 4b : données Lua des décorations"),
        ("Module:Décorations", d_mod, "Phase 4b : module Lua de rendu des décorations"),
        ("Décorations", d_page, "Phase 4b : migration vers Module:Décorations"),
        ("Module:Combinaisons/data", k_data, "Phase 4b : données Lua des combinaisons"),
        ("Module:Combinaisons", k_mod, "Phase 4b : module Lua de rendu des combinaisons"),
        ("Combinaisons", k_page, "Phase 4b : migration vers Module:Combinaisons"),
    ]

    for title, content, _ in targets:
        fname = title.replace(":", "__").replace("/", "__") + (".lua" if title.startswith("Module:") else ".wiki")
        (OUT_LUA / fname).write_text(content, encoding="utf-8")
        print(f"  [GEN] {title} ({len(content):,} o)")

    if not args.apply:
        print("=== DRY-RUN MODE (pass --apply to publish) ===")
        return

    client = pub.MediaWikiClient(pub.API_URL)
    client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    for title, content, summary in targets:
        for attempt in range(4):
            res = client.edit_page(title, content, summary)
            if res.get("error", {}).get("code") == "ratelimited":
                wait = 25 * (attempt + 1)
                print(f"  [WAIT] {title}: ratelimited, pause {wait}s...")
                time.sleep(wait)
                continue
            print(f"  [OK] {title}: {res.get('edit', {}).get('result', res)}")
            break
        time.sleep(args.delay)


if __name__ == "__main__":
    main()
