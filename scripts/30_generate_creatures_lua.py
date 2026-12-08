#!/usr/bin/env python3
"""
Génère et publie l'architecture Lua complète pour les familiers (statistiques + compétences avec tooltips) :
  - `MediaWiki:Common.css` (ajout des styles de tooltips au survol `.rz-skill-item` / `.rz-skill-tip`)
  - `Module:Créatures/skills` (dictionnaire dédupliqué des compétences avec icône vérifiée + tooltip FR)
  - `Module:Créatures/data` (stats par évolution + arbres de compétences des 44 familiers)
  - `Module:Créatures` (fonctions `stats`, `competences`, `comparatif`)
  - `Stats de base des familiers` (page comparative triable Évo 3 / Évo 2 / Évo 1)

Dry-run par défaut ; passer --apply pour publier sur Fandom.
"""

import argparse
import json
import os
import re
import struct
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

pub = import_module("09_publish_wiki")
p02 = import_module("02_parse_rdb")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "output/creatures_lua"
NAV_DIR = BASE_DIR / "output/navigation"

# Exact mapping: (Wiki FR page title, rarity label, (evo1_id, evo2_id, evo3_id))
CREATURE_SPECS = [
    # Basiques
    ("La Panthère", "Basique", (2301, 2302, 2303)),
    ("La Tortue", "Basique", (2201, 2202, 2203)),
    ("Le Volatile", "Basique", (2101, 2102, 2103)),
    # Communs
    ("L'Orc", "Commun", (2501, 2502, 2503)),
    ("La Fée bleue", "Commun", (1021, 1022, 1023)),
    ("La Fée des Forêts", "Commun", (10567, 10568, 10569)),
    ("La Fée rouge", "Commun", (1011, 1012, 1013)),
    ("La Sirène", "Commun", (1301, 1302, 1303)),
    ("Le Craken", "Commun", (3501, 3502, 3503)),
    ("Le Loup Bleu", "Commun", (2901, 2902, 2903)),
    ("Le Lydian", "Commun", (4601, 4602, 4603)),
    ("Le Squelette", "Commun", (2401, 2402, 2403)),
    ("Le Yeti", "Commun", (1801, 1802, 1803)),
    # Communs-rares
    ("L'Homme-faucon", "Commun-rare", (1201, 1202, 1203)),
    ("La Harpie", "Commun-rare", (3301, 3302, 3303)),
    ("La Licorne Blanche", "Commun-rare", (3901, 3902, 3903)),
    ("La Licorne Noire", "Commun-rare", (4001, 4002, 4003)),
    ("La Salamandre", "Commun-rare", (1901, 1902, 1903)),
    # Rares
    ("Enny Rose la possédée", "Rare", (4401, 4402, 4403)),
    ("L'Ange", "Rare", (2001, 2002, 2003)),
    ("L'Eimus", "Rare", (3401, 3402, 3403)),
    ("La Kainen", "Rare", (4301, 4302, 4303)),
    ("La Tafari", "Rare", (3601, 3602, 3603)),
    ("Le Centaure", "Rare", (1701, 1702, 1703)),
    ("Le Joker", "Rare", (4201, 4202, 4203)),
    # Légendaires
    ("L'Araignée Cauchemardesque", "Légendaire", (10582, 10583, 10584)),
    ("Le Cerbère", "Légendaire", (2801, 2802, 2803)),
    ("Le Cube", "Légendaire", (4501, 4502, 4503)),
    ("Le Génie", "Légendaire", (3701, 3702, 3703)),
    ("Le Génie Mystique", "Légendaire", (3801, 3802, 3803)),
    # Uniques
    ("La Fée des Vents", "Unique", (10570, 10571, 10572)),
    ("La Fée Éthérée", "Unique", (10564, 10565, 10566)),
    ("La Mécanymphe", "Unique", (4901, 4902, 4903)),
    ("Le Baphomet", "Unique", (4701, 4702, 4703)),
    ("Le Boucher", "Unique", (4801, 4802, 4803)),
    ("Le Carbuncle", "Unique", (3201, 3202, 3203)),
    ("Le Dragon", "Unique", (2701, 2702, 2703)),
    ("Le Golem de Cristal", "Unique", (10573, 10574, 10575)),
    ("Le Meurtrier Sanguinaire", "Unique", (10576, 10577, 10578)),
    ("Le Minotaure", "Unique", (5101, 5102, 5103)),
    ("Le Pick", "Unique", (5201, 5202, 5203)),
    ("Le Tyran de la mort", "Unique", (10543, 10544, 10545)),
    # Épiques
    ("Grand Maître Hector", "Épique", (10579, 10580, 10581)),
    ("Le Gladiateur de la mort", "Épique", (10561, 10562, 10563)),
]

TOOLTIP_CSS_BLOCK = """
/* Tooltips de compétences créatures (pure CSS, survol / focus) */
.mw-parser-output table.rz-skills-table td {
    overflow: visible;
    vertical-align: top;
}
.rz-skill-item {
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    margin: 2px 8px 3px 0;
    padding: 2px 5px;
    border-radius: 4px;
    background: rgba(128, 128, 128, 0.08);
    vertical-align: middle;
}
.rz-skill-item:hover {
    background: rgba(128, 128, 128, 0.18);
}
.rz-skill-meta {
    font-size: 0.8em;
    opacity: 0.78;
}
.rz-skill-stage {
    font-size: 0.75em;
    font-weight: 700;
    padding: 0 4px;
    border-radius: 3px;
    background: rgba(255, 152, 0, 0.22);
    color: #ff9800;
}
.rz-skill-tip {
    visibility: hidden;
    opacity: 0;
    pointer-events: none;
    position: absolute;
    left: 0;
    bottom: calc(100% + 6px);
    z-index: 9999;
    width: 300px;
    max-width: 80vw;
    padding: 8px 10px;
    border-radius: 6px;
    background: var(--theme-page-background-color, #1e1f24);
    color: var(--theme-page-text-color, #f0f0f0);
    border: 1px solid var(--theme-accent-color, #6c8ebf);
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.45);
    font-size: 0.84em;
    line-height: 1.4;
    text-align: left;
    white-space: normal;
    transition: opacity 0.12s ease;
}
.rz-skill-tip-title {
    font-weight: 700;
    margin-bottom: 4px;
    display: block;
}
.rz-skill-tip-meta {
    display: block;
    margin-top: 5px;
    padding-top: 4px;
    border-top: 1px solid rgba(128, 128, 128, 0.3);
    font-size: 0.9em;
    opacity: 0.85;
}
.rz-skill-item:hover .rz-skill-tip,
.rz-skill-item:focus-within .rz-skill-tip {
    visibility: visible;
    opacity: 1;
}
"""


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
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").replace("\r", "") + '"'


def clean_evo_name(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s or "").strip()
    return s


def clean_tooltip(raw: str) -> str:
    if not raw:
        return ""
    # In Rappelz tooltips, the actual effect description is inside <#ffffcc>...<#ffffff>
    m = re.search(r"<#ffffcc>(.*?)(?:<#ffffff>|\Z)", raw, flags=re.I | re.S)
    s = m.group(1) if m else re.sub(r"^.*?(?:<BR>|<br\s*/?>)", "", raw, count=1, flags=re.I)
    # Remove all engine/color/layout tags & placeholders
    s = re.sub(r"<OFFSET:\d+>", " ", s, flags=re.I)
    s = re.sub(r"<#[^>]+>", "", s)
    s = re.sub(r"</?(?:B|I|size:[^>]+)>", "", s, flags=re.I)
    s = re.sub(r"#@[a-zA-Z0-9_]+@#", "", s)
    s = re.sub(r"@#[a-zA-Z0-9_]+#@", "", s)
    s = re.sub(r"<BR>|<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > 260:
        s = s[:257].rsplit(" ", 1)[0] + "…"
    return s


def fmt_sec(val) -> str:
    if not val or val <= 0:
        return ""
    # In db_skill.rdb, cast/cool are in centiseconds (100 = 1s)
    sec = val / 100.0
    if sec >= 60 and sec % 60 == 0:
        return f"{int(sec // 60)} min"
    if sec == int(sec):
        return f"{int(sec)} s"
    return f"{sec:.1f}".replace(".", ",") + " s"


def fetch_existing_wiki_images(client) -> dict[str, str]:
    """Return {lowercase_name_with_spaces: exact_wiki_filename} for all images on Wiki FR."""
    imgs = {}
    cont = {}
    while True:
        res = client.get({"action": "query", "list": "allimages", "ailimit": "500", **cont})
        for im in res.get("query", {}).get("allimages", []):
            name = im["name"]
            imgs[name.replace("_", " ").lower()] = name.replace("_", " ")
        if "continue" in res:
            cont = res["continue"]
        else:
            break
    return imgs


def norm_key(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.lower().replace(":", " ").replace("-", " ").replace("_", " ").replace("'", " ").split())


def main():
    parser = argparse.ArgumentParser(description="Generate & publish Module:Créatures and Stats de base des familiers")
    parser.add_argument("--apply", action="store_true", help="Publish to Fandom")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between edits")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    client = pub.MediaWikiClient(pub.API_URL)

    print("1. Chargement des données RDB & JSON...")
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    stats_map = json.loads((DATA_DIR / "basicstats.json").read_text(encoding="utf-8"))
    trees_map = json.loads((DATA_DIR / "skilltrees.json").read_text(encoding="utf-8"))
    skills_list = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    skills_by_id = {s["id"]: s for s in skills_list}

    # Parse db_creature.rdb
    b = (RDB_DIR / "db_creature.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    crea_by_id = {}
    for i in range(cnt):
        rec = body[i * 942:(i + 1) * 942]
        cid, mid, name_id = struct.unpack_from("<3i", rec, 0)
        stat_id = struct.unpack_from("<i", rec, 33)[0]
        form = struct.unpack_from("<i", rec, 94)[0]
        crea_by_id[cid] = {
            "id": cid,
            "name_fr": clean_evo_name(str_fr.get(name_id, {}).get("value", "")),
            "stat_id": stat_id,
            "form": form,
        }

    # Parse db_creatureenhance.rdb for stadage bonus reminder
    be = (RDB_DIR / "db_creatureenhance.rdb").read_bytes()
    ecnt = struct.unpack_from("<I", be, 128)[0]
    stadage_amps = []
    for i in range(ecnt):
        lv, amp, dur, slots, jp = struct.unpack_from("<hfhhh", be, 132 + i * 12)
        if lv > 0:
            stadage_amps.append(f"S{lv} : +{int(round(amp * 100))} %")

    print("2. Récupération de la liste des images existantes sur Wiki FR (pour éviter tout lien d'icône brisé)...")
    wiki_imgs = fetch_existing_wiki_images(client)
    wiki_imgs_norm = {norm_key(Path(k).stem): v for k, v in wiki_imgs.items() if k.endswith(".png")}
    print(f"   {len(wiki_imgs)} images indexées.")

    def find_wiki_icon(skill_name: str) -> str:
        # Try exact .png, then colon->hyphen .png, then normalized .png
        for cand in (
            f"{skill_name}.png",
            f"{skill_name.replace(' : ', ' - ')}.png",
            f"{skill_name.replace(':', '-')}.png",
        ):
            hit = wiki_imgs.get(cand.lower())
            if hit:
                return hit
        hit = wiki_imgs_norm.get(norm_key(skill_name))
        return hit or ""

    # 3. Build creatures data + deduplicated skill dict
    referenced_skills: dict[int, dict] = {}
    creatures_data = []

    for page_title, rarity, evo_ids in CREATURE_SPECS:
        evos = []
        for idx, cid in enumerate(evo_ids, 1):
            c = crea_by_id.get(cid)
            if not c:
                continue
            st = stats_map.get(str(c["stat_id"]), {})
            raw_tree = trees_map.get(str(cid), [])

            # Deduplicate skills per evo: keep earliest lv, highest max_skill_lv, earliest min_enhance
            by_sid = {}
            for e in raw_tree:
                sid = e["skill_id"]
                s = skills_by_id.get(sid)
                if not s or not s.get("name_fr") or s.get("is_valid", 1) == 0:
                    continue
                nm = s["name_fr"].strip()
                if not nm or nm.startswith("?") or "??" in nm:
                    continue
                lv = int(e.get("job_lv") or e.get("lv") or 1)
                mx = int(e.get("max_skill_lv") or 1)
                enh = int(e.get("min_enhance") or 0)
                if sid not in by_sid:
                    by_sid[sid] = {"lv": lv, "sid": sid, "mx": mx, "enh": enh}
                else:
                    by_sid[sid]["lv"] = min(by_sid[sid]["lv"], lv)
                    by_sid[sid]["mx"] = max(by_sid[sid]["mx"], mx)
                    by_sid[sid]["enh"] = min(by_sid[sid]["enh"], enh)

                if sid not in referenced_skills:
                    referenced_skills[sid] = {
                        "n": nm,
                        "p": 0 if s.get("is_active") else 1,
                        "ic": find_wiki_icon(nm),
                        "d": clean_tooltip(s.get("tooltip_fr") or ""),
                        "ct": fmt_sec(s.get("delay_cast_cs", 0)),
                        "cd": fmt_sec(s.get("delay_cooltime_cs", 0)),
                    }

            sk_sorted = sorted(by_sid.values(), key=lambda x: (x["lv"], x["enh"], referenced_skills[x["sid"]]["n"]))
            evos.append({
                "evo": idx,
                "n": c["name_fr"] or page_title,
                "st": {
                    "str": st.get("str", 0),
                    "vit": st.get("vit", 0),
                    "dex": st.get("dex", 0),
                    "agi": st.get("agi", 0),
                    "int": st.get("int", 0),
                    "men": st.get("men", 0),
                    "luk": st.get("luk", 0),
                    "tot": st.get("total", 0),
                },
                "sk": sk_sorted,
            })
        creatures_data.append({"page": page_title, "r": rarity, "evos": evos})

    print(f"3. {len(creatures_data)} familiers construits, {len(referenced_skills)} compétences uniques référencées.")
    with_ic = sum(1 for v in referenced_skills.values() if v["ic"])
    print(f"   Icônes vérifiées sur le wiki : {with_ic}/{len(referenced_skills)}")

    # 4. Serialize Module:Créatures/skills
    sk_lines = ["return {"]
    for sid in sorted(referenced_skills):
        s = referenced_skills[sid]
        sk_lines.append(
            f"  [{sid}] = {{ n={lua_str(s['n'])}, p={s['p']}, ic={lua_str(s['ic'])}, ct={lua_str(s['ct'])}, cd={lua_str(s['cd'])}, d={lua_str(s['d'])} }},"
        )
    sk_lines.append("}")
    skills_lua = "\n".join(sk_lines) + "\n"

    # 5. Serialize Module:Créatures/data
    dt_lines = ["return {"]
    for c in creatures_data:
        dt_lines.append(f"  {{ page={lua_str(c['page'])}, r={lua_str(c['r'])}, evos={{")
        for ev in c["evos"]:
            st = ev["st"]
            st_lua = f"{{str={st['str']},vit={st['vit']},dex={st['dex']},agi={st['agi']},int={st['int']},men={st['men']},luk={st['luk']},tot={st['tot']}}}"
            sk_parts = [f"{{{k['lv']},{k['sid']},{k['mx']},{k['enh']}}}" for k in ev["sk"]]
            dt_lines.append(f"    {{ evo={ev['evo']}, n={lua_str(ev['n'])}, st={st_lua}, sk={{{','.join(sk_parts)}}} }},")
        dt_lines.append("  }},")
    dt_lines.append("}")
    data_lua = "\n".join(dt_lines) + "\n"

    # 6. Build Module:Créatures renderer
    stadage_note = " • ".join(stadage_amps)
    mod_lua = """-- Module:Créatures — Statistiques et tableaux de compétences uniformisés des familiers
local p = {}

local RARITY_ORDER = {
    ["Basique"] = 1, ["Commun"] = 2, ["Commun-rare"] = 3,
    ["Rare"] = 4, ["Légendaire"] = 5, ["Unique"] = 6, ["Épique"] = 7,
}

local function findCreature(name)
    local data = mw.loadData("Module:Créatures/data")
    local target = mw.ustring.lower(mw.text.trim(name or ""))
    for _, c in ipairs(data) do
        if mw.ustring.lower(c.page) == target then
            return c
        end
    end
    return nil
end

-- {{#invoke:Créatures|stats|La Tortue}}
function p.stats(frame)
    local name = frame.args[1] or mw.title.getCurrentTitle().text
    local c = findCreature(name)
    if not c then
        return "''Données de statistiques introuvables pour « " .. name .. " ».''"
    end
    local out = {
        '{| class="wikitable" style="width:100%; text-align:center;"',
        '! Évolution !! style="text-align:left;" | Nom !! Force !! Vitalité !! Dextérité !! Agilité !! Intelligence !! Sagesse !! Chance !! Total',
    }
    for _, ev in ipairs(c.evos) do
        local s = ev.st
        table.insert(out, "|-")
        table.insert(out,
            "| Évo " .. ev.evo
            .. ' || style="text-align:left;" | ' .. "'''" .. ev.n .. "'''"
            .. " || " .. s.str .. " || " .. s.vit .. " || " .. s.dex .. " || " .. s.agi
            .. " || " .. s.int .. " || " .. s.men .. " || " .. s.luk
            .. " || '''" .. s.tot .. "'''"
        )
    end
    table.insert(out, "|}")
    table.insert(out, "''Bonus de stadage sur les statistiques (voir [[Combinaisons de familiers]]) : __STADAGE_NOTE__. Voir aussi [[Stats de base des familiers]].''")
    return table.concat(out, "\\n")
end

local function renderSkillChip(entry, skDict)
    local sid, mx, enh = entry[2], entry[3], entry[4]
    local s = skDict[sid]
    if not s then return "" end
    local parts = {}
    if s.ic ~= "" then
        table.insert(parts, "[[Fichier:" .. s.ic .. "|26px|link=" .. s.n .. "]]")
    end
    table.insert(parts, "[[" .. s.n .. "]]")
    if mx and mx > 1 then
        table.insert(parts, '<span class="rz-skill-meta">(Niv. ' .. mx .. ")</span>")
    end
    if enh and enh > 0 then
        table.insert(parts, '<span class="rz-skill-stage">S' .. enh .. "</span>")
    end

    -- Hover tooltip content
    local tipParts = { '<span class="rz-skill-tip-title">' .. s.n .. (s.p == 1 and " (Passif)" or " (Actif)") .. "</span>" }
    if s.d ~= "" then
        table.insert(tipParts, mw.text.nowiki(s.d))
    end
    local meta = {}
    if mx and mx > 0 then table.insert(meta, "Niv. max : " .. mx) end
    if enh and enh > 0 then table.insert(meta, "Stade requis : S" .. enh) end
    if s.ct ~= "" then table.insert(meta, "Incant. : " .. s.ct) end
    if s.cd ~= "" then table.insert(meta, "Recharge : " .. s.cd) end
    if #meta > 0 then
        table.insert(tipParts, '<span class="rz-skill-tip-meta">' .. table.concat(meta, " • ") .. "</span>")
    end
    table.insert(parts, '<span class="rz-skill-tip">' .. table.concat(tipParts, "") .. "</span>")
    return '<span class="rz-skill-item">' .. table.concat(parts, " ") .. "</span>"
end

-- {{#invoke:Créatures|competences|La Tortue}}
function p.competences(frame)
    local name = frame.args[1] or mw.title.getCurrentTitle().text
    local c = findCreature(name)
    if not c then
        return "''Arbre de compétences introuvable pour « " .. name .. " ».''"
    end
    local skDict = mw.loadData("Module:Créatures/skills")
    local out = {
        "''Passez la souris sur une compétence pour afficher son effet, ou cliquez sur son nom pour ouvrir sa fiche détaillée.''",
        "",
    }
    for _, ev in ipairs(c.evos) do
        local hasSkills = false
        for _ in ipairs(ev.sk) do hasSkills = true break end
        if hasSkills then
            table.insert(out, "=== Évolution " .. ev.evo .. " — " .. ev.n .. " ===")
            table.insert(out, '{| class="wikitable rz-skills-table" style="width:100%;"')
            table.insert(out, '! style="width:9%; text-align:center;" | Niv. requis !! style="width:45%;" | Actif !! style="width:46%;" | Passif')

            local levels = {}
            local byLv = {}
            for _, entry in ipairs(ev.sk) do
                local lv = entry[1]
                local s = skDict[entry[2]]
                if s then
                    if not byLv[lv] then
                        byLv[lv] = { act = {}, pas = {} }
                        table.insert(levels, lv)
                    end
                    local chip = renderSkillChip(entry, skDict)
                    if s.p == 1 then
                        table.insert(byLv[lv].pas, chip)
                    else
                        table.insert(byLv[lv].act, chip)
                    end
                end
            end
            table.sort(levels)
            for _, lv in ipairs(levels) do
                table.insert(out, "|-")
                table.insert(out,
                    '| style="text-align:center; font-weight:bold;" | ' .. lv
                    .. " || " .. table.concat(byLv[lv].act, " ")
                    .. " || " .. table.concat(byLv[lv].pas, " ")
                )
            end
            table.insert(out, "|}")
            table.insert(out, "")
        end
    end
    return table.concat(out, "\\n")
end

-- {{#invoke:Créatures|comparatif|evo=3}}
function p.comparatif(frame)
    local evoIdx = tonumber(frame.args.evo or frame.args[1] or "3") or 3
    local data = mw.loadData("Module:Créatures/data")
    local out = {
        '{| class="wikitable sortable" style="width:100%; text-align:center;"',
        '! style="text-align:left;" | Familier !! Rareté !! style="text-align:left;" | Nom (Évo ' .. evoIdx .. ') !! Force !! Vitalité !! Dextérité !! Agilité !! Intelligence !! Sagesse !! Chance !! Total',
    }
    for _, c in ipairs(data) do
        local ev = c.evos[evoIdx]
        if ev then
            local s = ev.st
            local rOrder = RARITY_ORDER[c.r] or 9
            table.insert(out, "|-")
            table.insert(out,
                '| style="text-align:left;" | [[' .. c.page .. "]]"
                .. ' || data-sort-value="' .. rOrder .. '" | ' .. c.r
                .. ' || style="text-align:left;" | ' .. ev.n
                .. " || " .. s.str .. " || " .. s.vit .. " || " .. s.dex .. " || " .. s.agi
                .. " || " .. s.int .. " || " .. s.men .. " || " .. s.luk
                .. " || '''" .. s.tot .. "'''"
            )
        end
    end
    table.insert(out, "|}")
    return table.concat(out, "\\n")
end

-- {{#invoke:Créatures|index}}
function p.index(frame)
    local skills = mw.loadData("Module:Créatures/skills")
    local actives, passives, seenA, seenP = {}, {}, {}, {}
    for _, sk in pairs(skills) do
        local nm = sk.n or ""
        if nm ~= "" and not nm:find("^__") then
            if sk.p == 1 then
                if not seenP[nm] then
                    seenP[nm] = true
                    table.insert(passives, sk)
                end
            else
                if not seenA[nm] then
                    seenA[nm] = true
                    table.insert(actives, sk)
                end
            end
        end
    end
    table.sort(actives, function(a, b) return a.n < b.n end)
    table.sort(passives, function(a, b) return a.n < b.n end)

    local total = #actives + #passives
    local out = {
        "Index complet des '''" .. total .. " compétences de familiers''' de Rappelz.",
        "",
        "* [[Liste des Unités de Familiers]]",
        "* [[Liste des Compétences de Ceinture]]",
        "* [[Skill de famille]] (compétences raciales niv. 20 et 120)",
        "* [[Unités : Reliques et Esprits]] (matrice des familiers spirituels)",
        "",
        "== Compétences actives (" .. #actives .. ") ==",
        '{| class="wikitable sortable" style="width:100%;"',
        '! class="unsortable" style="width:4%;" | Icône !! style="width:22%;" | Compétence !! style="width:10%;" | Incantation !! style="width:10%;" | Recharge !! style="width:54%;" | Description',
    }
    for _, sk in ipairs(actives) do
        local ic = (sk.ic and sk.ic ~= "") and ("[[Fichier:" .. sk.ic .. "|32px|link=" .. sk.n .. "]]") or "—"
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. ic
            .. " || [[" .. sk.n .. "]]"
            .. ' || style="text-align:center;" | ' .. ((sk.ct and sk.ct ~= "") and sk.ct or "Instantané")
            .. ' || style="text-align:center;" | ' .. ((sk.cd and sk.cd ~= "") and sk.cd or "—")
            .. " || " .. (sk.d or "")
        )
    end
    table.insert(out, "|}")
    table.insert(out, "")
    table.insert(out, "== Compétences passives (" .. #passives .. ") ==")
    table.insert(out, '{| class="wikitable sortable" style="width:100%;"')
    table.insert(out, '! class="unsortable" style="width:4%;" | Icône !! style="width:24%;" | Compétence !! style="width:72%;" | Description')
    for _, sk in ipairs(passives) do
        local ic = (sk.ic and sk.ic ~= "") and ("[[Fichier:" .. sk.ic .. "|32px|link=" .. sk.n .. "]]") or "—"
        table.insert(out, "|-")
        table.insert(out,
            '| style="text-align:center;" | ' .. ic
            .. " || [[" .. sk.n .. "]]"
            .. " || " .. (sk.d or "")
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\\n")
end

return p
""".replace("__STADAGE_NOTE__", stadage_note)

    # 7. Comparative page: Stats de base des familiers
    comp_page = """Cette page présente le comparatif des '''statistiques de base''' (Force, Vitalité, Dextérité, Agilité, Intelligence, Sagesse, Chance) des '''44 familiers''' de Rappelz, pour chacune de leurs trois évolutions.

* Voir aussi : [[Familiers]] • [[Combinaisons de familiers]] • [[Table d'expérience des familiers]] • [[Ferme aux créatures]] • [[Stats de base des classes]]

== Comparatif — Évolution 3 ==
{{#invoke:Créatures|comparatif|evo=3}}

== Comparatif — Évolution 2 ==
{{#invoke:Créatures|comparatif|evo=2}}

== Comparatif — Évolution 1 ==
{{#invoke:Créatures|comparatif|evo=1}}

[[Catégorie:Créatures]]
[[Catégorie:Familier]]
[[Catégorie:Guide]]
"""

    # 8. Update MediaWiki_Common.css with tooltip styles
    css_path = NAV_DIR / "MediaWiki_Common.css"
    css_txt = css_path.read_text(encoding="utf-8")
    if ".rz-skill-tip" not in css_txt:
        css_txt = css_txt.rstrip() + "\n" + TOOLTIP_CSS_BLOCK
        css_path.write_text(css_txt, encoding="utf-8")

    # Save generated files
    (OUT_DIR / "Module__Créatures__skills.lua").write_text(skills_lua, encoding="utf-8")
    (OUT_DIR / "Module__Créatures__data.lua").write_text(data_lua, encoding="utf-8")
    (OUT_DIR / "Module__Créatures.lua").write_text(mod_lua, encoding="utf-8")
    (OUT_DIR / "Stats de base des familiers.wiki").write_text(comp_page, encoding="utf-8")

    targets = [
        ("MediaWiki:Common.css", css_txt, "Ajout des styles CSS pour les tooltips au survol des compétences de créatures"),
        ("Module:Créatures/skills", skills_lua, "Données des compétences de créatures (icônes vérifiées et effets FR)"),
        ("Module:Créatures/data", data_lua, "Données des 44 familiers (statistiques par évolution et arbres de compétences)"),
        ("Module:Créatures", mod_lua, "Module d'affichage uniformisé des statistiques et compétences de familiers avec tooltips"),
        ("Stats de base des familiers", comp_page, "Création du comparatif des statistiques de base des 44 familiers"),
    ]

    for title, content, _ in targets:
        print(f"  [GEN] {title} ({len(content):,} o)")

    if not args.apply:
        print("=== DRY-RUN MODE (pass --apply to publish) ===")
        return

    client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    for title, content, summary in targets:
        res = client.edit_page(title, content, summary)
        print(f"  [OK] {title}: {res.get('edit', {}).get('result', res)}")
        time.sleep(args.delay)

    # Link Stats de base des familiers from Wiki Rappelz France & MediaWiki:Wiki-navigation
    home_path = NAV_DIR / "Wiki Rappelz France.wiki"
    home_txt = home_path.read_text(encoding="utf-8")
    if "[[Stats de base des familiers]]" not in home_txt:
        home_txt = home_txt.replace(
            "* [[Table d'expérience des familiers]]",
            "* [[Stats de base des familiers]] • [[Table d'expérience des familiers]]",
        )
        home_path.write_text(home_txt, encoding="utf-8")
        r = client.edit_page("Wiki Rappelz France", home_txt, "Ajout du lien vers [[Stats de base des familiers]]")
        print(f"  [OK] Wiki Rappelz France: {r.get('edit', {}).get('result', r)}")
        time.sleep(args.delay)

    nav_path = NAV_DIR / "MediaWiki_Wiki-navigation.wiki"
    nav_txt = nav_path.read_text(encoding="utf-8")
    if "***Stats de base des familiers" not in nav_txt:
        nav_txt = nav_txt.replace("***Statistiques de base", "***Stats de base des familiers")
        nav_path.write_text(nav_txt, encoding="utf-8")
        r = client.edit_page("MediaWiki:Wiki-navigation", nav_txt, "Lien vers Stats de base des familiers dans le menu")
        print(f"  [OK] MediaWiki:Wiki-navigation: {r.get('edit', {}).get('result', r)}")


if __name__ == "__main__":
    main()
