#!/usr/bin/env python3
"""
Chantier 8 (architecture dynamique Lua / Scribunto):
Parse db_quest.rdb, db_questlink.rdb, db_npcresource.rdb, and existing Wiki FR
zone metadata to generate:
  - output/quetes/modules/Quêtes__data.lua  -> Module:Quêtes/data (source unique des 956 quêtes)
  - output/quetes/modules/Quêtes.lua        -> Module:Quêtes (rendu dynamique index / série / hors_serie)
  - output/quetes/Quêtes.wiki               -> Page principale (6 colonnes via {{#invoke:Quêtes|index}})
  - output/quetes/series/*.wiki             -> 89 pages "Quêtes/Série : <Nom>" + "Quêtes/Hors série"
"""

import json
import re
import struct
import sys
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
p02 = import_module("02_parse_rdb")
p18 = import_module("18_generate_boss_cards_consumables")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
OUT_DIR = BASE_DIR / "output/quetes"
MOD_DIR = OUT_DIR / "modules"
SER_DIR = OUT_DIR / "series"

ZONE_KEYWORDS = [
    ("Île des Apprentis", ("île des apprentis", "ile des apprentis", "temple d'astraeus", "autel du crépuscule", "arbre de vie", "sistina")),
    ("Forteresse Céleste", ("forteresse céleste", "forteresse celeste", "squelette du diable", "chasseur de trolls")),
    ("Devildom", ("devildom", "yushiva", "reviac", "marduka", "golem de magma", "hagen", "cruel tula")),
    ("Alcatraz / Vulcain", ("vulcain", "saragon", "karmos", "necron", "alcatraz", "mithril")),
    ("Cité des Ruines", ("cité des ruines", "cite des ruines", "ville en ruine", "prêtre errant")),
    ("Île Perdue", ("île perdue", "ile perdue", "île voilée", "ile voilee", "île des dieux")),
    ("Rondo", ("rondo", "commandant khan")),
    ("Horizon", ("horizon", "holt")),
    ("Laksy", ("laksy", "largal")),
    ("Katan", ("katan", "sirkka")),
    ("Cirque", ("cirque", "arachnide ardente")),
    ("Sous-Sols", ("sous-sol", "sous sol", "cubric")),
    ("Palmir", ("palmir", "plateau de palmir")),
    ("El Kassia", ("el kassia", "kassia")),
    ("Donjon Espoir", ("espoir", "porteur d'espoir", "hecktor", "sorcière")),
    ("Cavernes Ardentes", ("cavernes ardentes", "vulcanos")),
    ("Village Caché", ("village caché", "village cache")),
]


def norm_key(s: str) -> str:
    s = s.replace("œ", "oe").replace("Œ", "oe")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def clean_npc_name(raw: str) -> str:
    return p18.clean_name(raw).strip(" ,")


def safe_page_title(name: str) -> str:
    # MediaWiki forbidden chars in page titles: # < > [ ] | { } /
    s = re.sub(r"[#<>\[\]|{}/]+", " ", name)
    return " ".join(s.split()).strip()


def lua_str(s: str) -> str:
    s = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "")
    return f'"{s}"'


def load_npcs(str_fr: dict) -> dict[int, str]:
    b = (RDB_DIR / "db_npcresource.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    npcs = {}
    for i in range(cnt):
        rec = b[132 + i * 997:132 + (i + 1) * 997]
        nid, title_id, name_id = struct.unpack_from("<3i", rec, 0)
        nm = clean_npc_name(str_fr.get(name_id, {}).get("value", ""))
        if nm and not nm.startswith("?") and "??" not in nm:
            npcs[nid] = nm
    return npcs


def load_quest_givers(npcs: dict[int, str]) -> dict[int, list[str]]:
    b = (RDB_DIR / "db_questlink.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    givers = defaultdict(list)
    for i in range(cnt):
        npc_id, q_id, start_f, prog_f, end_f = struct.unpack_from("<2i3b", b, 132 + i * 11)
        if start_f and npc_id in npcs:
            nm = npcs[npc_id]
            if nm not in givers[q_id]:
                givers[q_id].append(nm)
    return givers


def load_items(str_fr: dict) -> dict[int, str]:
    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    out = {}
    for i in range(cnt):
        code, name_id = struct.unpack_from("<2i", b, 132 + i * 352)
        nm = p18.clean_name(str_fr.get(name_id, {}).get("value", ""))
        if nm and not nm.startswith("?") and "??" not in nm:
            out[code] = nm
    return out


def fetch_existing_zone_map() -> tuple[str, dict[str, dict], dict[str, str]]:
    url = "https://rappelzfrance.fandom.com/fr/api.php?" + urllib.parse.urlencode({
        "action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
        "rvlimit": 10, "titles": "Quêtes", "format": "json",
    })
    req = urllib.request.Request(url, headers={"User-Agent": "RappelzWikiSync/1.0"})
    revs = next(iter(json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))["query"]["pages"].values())).get("revisions", [])
    txt = ""
    for r in revs:
        c = r["slots"]["main"]["*"]
        if "Île des apprentis" in c:
            txt = c
            break
    if not txt and revs:
        txt = revs[0]["slots"]["main"]["*"]
    txt = re.sub(r"<!-- CATALOGUE_DEBUT -->.*?<!-- CATALOGUE_FIN -->", "", txt, flags=re.S)

    m_list = re.search(r"^==\s*(?:Guides de quêtes dédiés|Liste détaillée)\s*==", txt, re.M)
    intro = txt[:m_list.start()].strip() if m_list else ""

    by_title = {}
    npc_to_zone = {}
    cur_section_zone = ""
    for line in txt.splitlines():
        s = line.strip()
        if s.startswith("!") and "||" not in s and not re.match(r"^!\s*(Niveau|Zone|PNJ|Titre|Commentaire|Exp|CP|R|BP)$", s, re.I):
            cand = s.lstrip("!").strip()
            if cand and len(cand) > 2:
                cur_section_zone = cand
        elif s.startswith("|") and "||" in s and not s.startswith("|-") and not s.startswith("|}"):
            cols = [c.strip() for c in s[1:].split("||")]
            if len(cols) >= 5:
                zone_c = re.sub(r"\[\[|\]\]", "", cols[1]).split("|")[-1].strip()
                npc_c = re.sub(r"\[\[|\]\]", "", cols[2]).split("|")[-1].strip()
                title_c = re.sub(r"\[\[|\]\]", "", cols[3]).split("|")[-1].strip()
                comm_c = cols[4].strip()
                zone_val = zone_c if zone_c and zone_c != "." else cur_section_zone
                tk = norm_key(title_c)
                if tk:
                    by_title[tk] = {"zone": zone_val, "npc": npc_c if npc_c != "." else "", "comment": comm_c if comm_c != "." else ""}
                nk = norm_key(npc_c)
                if nk and zone_val:
                    npc_to_zone[nk] = zone_val
    return intro, by_title, npc_to_zone


def infer_zone(name: str, summary: str, npc_list: list[str], ex: dict | None, npc_to_zone: dict[str, str]) -> str:
    if ex and ex.get("zone"):
        return ex["zone"]
    for npc in npc_list:
        z = npc_to_zone.get(norm_key(npc))
        if z:
            return z
    blob = (name + " " + summary).lower()
    for zname, kws in ZONE_KEYWORDS:
        if any(k in blob for k in kws):
            return zname
    return "—"


LUA_MODULE_CODE = r"""-- Module:Quêtes — Génération dynamique des tableaux de quêtes à partir de Module:Quêtes/data
local p = {}
local data = mw.loadData("Module:Quêtes/data")

local function fmtNum(n)
    if not n or n <= 0 then return "—" end
    local s = tostring(math.floor(n))
    return s:reverse():gsub("(%d%d%d)", "%1 "):reverse():gsub("^ ", "")
end

-- Tableau léger (6 colonnes) pour la page principale [[Quêtes]]
function p.index(frame)
    local nData = 0
    for _ in ipairs(data) do nData = nData + 1 end
    local out = {}
    table.insert(out, "Cette table regroupe l'ensemble des '''" .. nData .. " quêtes''' du jeu. Cliquez sur une '''Série''' (ou sur [[Quêtes/Hors série|Hors série]]) pour accéder au tableau détaillé avec prérequis et récompenses.")
    table.insert(out, "")
    table.insert(out, '{| class="article-table sortable" style="width:100%;"')
    table.insert(out, "! Niveau !! Zone !! PNJ !! Série !! Titre !! Commentaire")
    for _, q in ipairs(data) do
        local lvStr = (q.lv and q.lv > 0) and tostring(q.lv) or "1"
        local serCell
        if q.s_page and q.s_page ~= "" then
            serCell = 'data-sort-value="' .. q.s_sort .. '" | [[' .. q.s_page .. '|' .. q.s_lbl .. ']]'
        else
            serCell = 'data-sort-value="zzz" | [[Quêtes/Hors série|Hors série]]'
        end
        table.insert(out, "|-")
        table.insert(out,
            '| data-sort-value="' .. tostring(q.lv or 0) .. '" style="text-align:center;" | ' .. lvStr
            .. ' || ' .. q.zone
            .. ' || ' .. q.npc
            .. ' || ' .. serCell
            .. " || '''" .. q.name .. "'''"
            .. ' || ' .. q.comm
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

local function renderFullTable(rows)
    local out = {}
    table.insert(out, '{| class="article-table sortable" style="width:100%;"')
    table.insert(out, "! Étape !! Niveau !! Zone !! PNJ !! Titre !! Prérequis !! Commentaire !! Exp !! CP !! R !! BP !! Récompense fixe !! Récompense au choix")
    for _, q in ipairs(rows) do
        local lvStr = (q.lv and q.lv > 0) and tostring(q.lv) or "1"
        local stepStr = (q.step and q.step > 0) and (tostring(q.step) .. "/" .. tostring(q.total)) or "—"
        table.insert(out, "|-")
        table.insert(out,
            '| data-sort-value="' .. tostring(q.step or 999) .. '" style="text-align:center;" | ' .. stepStr
            .. ' || data-sort-value="' .. tostring(q.lv or 0) .. '" style="text-align:center;" | ' .. lvStr
            .. ' || ' .. q.zone
            .. ' || ' .. q.npc
            .. " || '''" .. q.name .. "'''"
            .. ' || ' .. q.pre
            .. ' || ' .. q.comm
            .. ' || data-sort-value="' .. tostring(q.exp or 0) .. '" style="text-align:right;" | ' .. fmtNum(q.exp)
            .. ' || data-sort-value="' .. tostring(q.cp or 0) .. '" style="text-align:right;" | ' .. fmtNum(q.cp)
            .. ' || data-sort-value="' .. tostring(q.r or 0) .. '" style="text-align:right;" | ' .. fmtNum(q.r)
            .. ' || data-sort-value="' .. tostring(q.bp or 0) .. '" style="text-align:right;" | ' .. fmtNum(q.bp)
            .. ' || ' .. q.rfix
            .. ' || ' .. q.ropt
        )
    end
    table.insert(out, "|}")
    return table.concat(out, "\n")
end

-- Tableau complet pour une série donnée : {{#invoke:Quêtes|serie|Nom de la série}}
function p.serie(frame)
    local target = mw.text.trim(frame.args[1] or "")
    local rows = {}
    for _, q in ipairs(data) do
        if q.s_name == target then
            table.insert(rows, q)
        end
    end
    table.sort(rows, function(a, b)
        if (a.step or 0) ~= (b.step or 0) then return (a.step or 0) < (b.step or 0) end
        if (a.lv or 0) ~= (b.lv or 0) then return (a.lv or 0) < (b.lv or 0) end
        return a.name < b.name
    end)
    if #rows == 0 then
        return "''Aucune quête trouvée pour la série « " .. target .. " ».''"
    end
    return "Cette série regroupe '''" .. #rows .. " quêtes'''. Retour à [[Quêtes]].\n\n" .. renderFullTable(rows)
end

-- Tableau complet pour les quêtes hors série : {{#invoke:Quêtes|hors_serie}}
function p.hors_serie(frame)
    local rows = {}
    for _, q in ipairs(data) do
        if not q.s_name or q.s_name == "" then
            table.insert(rows, q)
        end
    end
    table.sort(rows, function(a, b)
        if (a.lv or 0) ~= (b.lv or 0) then return (a.lv or 0) < (b.lv or 0) end
        return a.name < b.name
    end)
    return "Cette page regroupe les '''" .. #rows .. " quêtes indépendantes''' (non rattachées à une série). Retour à [[Quêtes]].\n\n" .. renderFullTable(rows)
end

return p
"""


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MOD_DIR.mkdir(parents=True, exist_ok=True)
    SER_DIR.mkdir(parents=True, exist_ok=True)
    # Clean old series files before regenerating
    for old in SER_DIR.glob("*.wiki"):
        old.unlink()

    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    npcs = load_npcs(str_fr)
    givers = load_quest_givers(npcs)
    items = load_items(str_fr)
    intro, existing_by_title, npc_to_zone = fetch_existing_zone_map()

    b = (RDB_DIR / "db_quest.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]

    qname_by_code = {}
    parents_by_code = {}
    children_by_code = defaultdict(list)
    for i in range(cnt):
        rec = b[132 + i * 268:132 + (i + 1) * 268]
        qcode, txt_id = struct.unpack_from("<2i", rec, 0)
        nm = p18.clean_name(str_fr.get(txt_id, {}).get("value", ""))
        if nm and not nm.startswith(("?", "test", "Test", "DEV", "GM")) and "??" not in nm:
            qname_by_code[qcode] = nm
            parents_by_code[qcode] = [x for x in struct.unpack_from("<3i", rec, 236) if x > 0]

    undirected = defaultdict(set)
    for qc, pars in parents_by_code.items():
        for par in pars:
            if par in qname_by_code:
                undirected[qc].add(par)
                undirected[par].add(qc)
                children_by_code[par].append(qc)

    series_info = {}
    series_pages = {}  # series_name -> wiki_page_title
    visited = set()
    for qc in sorted(qname_by_code):
        if qc in visited or qc not in undirected:
            continue
        comp = []
        queue = [qc]
        visited.add(qc)
        while queue:
            cur = queue.pop(0)
            comp.append(cur)
            for nb in undirected[cur]:
                if nb not in visited:
                    visited.add(nb)
                    queue.append(nb)
        if len(comp) < 2:
            continue
        comp_set = set(comp)
        roots = sorted([c for c in comp if not any(p in comp_set for p in parents_by_code.get(c, []))]) or [min(comp)]
        depth = {r: 1 for r in roots}
        q_bfs = list(roots)
        while q_bfs:
            cur = q_bfs.pop(0)
            for ch in children_by_code.get(cur, []):
                if ch in comp_set and depth.get(ch, 0) < depth[cur] + 1:
                    depth[ch] = depth[cur] + 1
                    q_bfs.append(ch)
        max_step = max(depth.values())
        s_name = safe_page_title(qname_by_code[roots[0]])
        s_page = f"Quêtes/Série : {s_name}"
        series_pages[s_name] = s_page
        for c in comp:
            series_info[c] = (s_name, s_page, depth.get(c, 1), max_step)

    quests = []
    seen = set()
    for i in range(cnt):
        rec = b[132 + i * 268:132 + (i + 1) * 268]
        qcode, txt_id, sum_id, st_id = struct.unpack_from("<4i", rec, 0)
        lim_b, lim_e, min_lv, min_jlv, max_lv, max_jlv = struct.unpack_from("<6i", rec, 16)
        favor, exp, jp, holic, gold = struct.unpack_from("<5i", rec, 132)
        def_item, def_lv, def_qty = struct.unpack_from("<3i", rec, 152)
        opt_rewards = []
        for k in range(6):
            oi, ol, oq = struct.unpack_from("<3i", rec, 164 + k * 12)
            if oi > 0 and oi in items:
                opt_rewards.append(f"{oq} × {items[oi]}" if oq > 1 else items[oi])

        name = p18.clean_name(str_fr.get(txt_id, {}).get("value", ""))
        if not name or name.startswith(("?", "test", "Test", "DEV", "GM")) or "??" in name:
            continue

        fore_ids = struct.unpack_from("<3i", rec, 236)
        fore_is_or = rec[248] != 0
        fore_names = list(dict.fromkeys(qname_by_code[x] for x in fore_ids if x > 0 and x in qname_by_code))
        if not fore_names:
            prereq_str = "—"
        elif len(fore_names) == 1:
            prereq_str = fore_names[0]
        elif fore_is_or:
            prereq_str = "<br>''ou'' ".join(fore_names)
        else:
            prereq_str = "<br>''et'' ".join(fore_names)

        raw_sum = str_fr.get(sum_id, {}).get("value", "")
        if any(tok in raw_sum for tok in ("r1>0", "r3>0", "r5>0", "#@r1", "#@m1", "#@random")):
            summary = "Quête aléatoire (objectifs tirés au hasard à l'acceptation)."
        else:
            summary = p18.clean_tooltip(raw_sum)
            if "de à ," in summary or "à , à ," in summary or "et de ." in summary:
                summary = "Quête aléatoire (objectifs tirés au hasard à l'acceptation)."
        npc_list = givers.get(qcode, [])
        ex = existing_by_title.get(norm_key(name))
        npc_str = "<br>".join(npc_list[:5]) if npc_list else (ex["npc"] if ex and ex["npc"] else "—")
        zone_str = infer_zone(name, summary, npc_list, ex, npc_to_zone)
        comm_str = summary[:200] if summary else (ex["comment"] if ex and ex["comment"] else "—")
        rew_fix = (f"{def_qty} × {items[def_item]}" if def_qty > 1 else items[def_item]) if (def_item > 0 and def_item in items) else "—"
        rew_opt = "<br>".join(dict.fromkeys(opt_rewards)) if opt_rewards else "—"

        dedup_key = (min_lv, norm_key(name), norm_key(npc_str))
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        s_info = series_info.get(qcode)
        if s_info:
            s_name, s_page, s_step, s_total = s_info
            s_lbl = f"{s_name} ({s_step}/{s_total})"
            s_sort = f"{s_name.lower()}_{s_step:03d}"
        else:
            s_name, s_page, s_step, s_total, s_lbl, s_sort = "", "", 0, 0, "", "zzz"

        quests.append({
            "lv": min_lv, "zone": zone_str, "npc": npc_str, "name": name,
            "s_name": s_name, "s_page": s_page, "s_lbl": s_lbl, "s_sort": s_sort,
            "step": s_step, "total": s_total, "pre": prereq_str, "comm": comm_str,
            "exp": exp, "cp": jp, "r": gold, "bp": holic if holic > 0 else favor,
            "rfix": rew_fix, "ropt": rew_opt,
        })

    quests.sort(key=lambda x: (x["lv"], x["zone"], x["s_sort"], x["name"]))

    # 1. Write Module:Quêtes/data (as Quêtes__data.lua -> publisher maps __ to /)
    data_lines = ["-- Données des quêtes de Rappelz (source unique pour Module:Quêtes)", "return {"]
    for q in quests:
        data_lines.append(
            "  {"
            f"lv={q['lv']}, zone={lua_str(q['zone'])}, npc={lua_str(q['npc'])}, name={lua_str(q['name'])}, "
            f"s_name={lua_str(q['s_name'])}, s_page={lua_str(q['s_page'])}, s_lbl={lua_str(q['s_lbl'])}, s_sort={lua_str(q['s_sort'])}, "
            f"step={q['step']}, total={q['total']}, pre={lua_str(q['pre'])}, comm={lua_str(q['comm'])}, "
            f"exp={q['exp']}, cp={q['cp']}, r={q['r']}, bp={q['bp']}, rfix={lua_str(q['rfix'])}, ropt={lua_str(q['ropt'])}"
            "},"
        )
    data_lines.append("}")
    (MOD_DIR / "Quêtes__data.lua").write_text("\n".join(data_lines) + "\n", encoding="utf-8")

    # 2. Write Module:Quêtes
    (MOD_DIR / "Quêtes.lua").write_text(LUA_MODULE_CODE.strip() + "\n", encoding="utf-8")

    # 3. Write main Quêtes.wiki (lightweight dynamic page!)
    main_lines = [
        intro or "Dans la version française de Rappelz, certaines quêtes répétables sont désignées par le préfixe [Défi] ou [Quotidien] / [Hebdomadaire].",
        "",
        "==Guides de quêtes dédiés==",
        '{| class="article-table" style="width:100%; text-align:center;"',
        "|-",
        "| [[Image:quetes créatures uniques.png|180px|link=Quêtes Défi des Créatures Uniques]]<br>'''[[Quêtes Défi des Créatures Uniques]]'''",
        "| [[Image:IlePerdue.png|180px|link=Quêtes Défi de l'Ile Perdue]]<br>'''[[Quêtes Défi de l'Ile Perdue]]'''",
        "| [[Image:quetes des sous-sols.png|180px|link=Quêtes Défi des Sous-Sols]]<br>'''[[Quêtes Défi des Sous-Sols]]'''",
        "| [[Image:circus.png|180px|link=Quêtes Défi du Cirque de l'Arachnide Ardente]]<br>'''[[Quêtes Défi du Cirque de l'Arachnide Ardente]]'''",
        "|}",
        "* '''[[Quêtes Défi Diverses]]'''",
        "* '''[[Donjon Maître : une trentaine de quêtes pour passer la Classe Maître|Quêtes Classe Maître (Donjon Maître)]]'''",
        "* '''[[Quêtes/Hors série|Quêtes hors série (indépendantes)]]'''",
        "",
        "==Liste détaillée==",
        "{{#invoke:Quêtes|index}}",
        "",
        "[[Catégorie:Quêtes]]",
    ]
    (OUT_DIR / "Quêtes.wiki").write_text("\n".join(main_lines) + "\n", encoding="utf-8")

    # 4. Write Quêtes/Hors série + all series pages (filename uses __ for / so Linux fs stays flat)
    (SER_DIR / "Quêtes__Hors série.wiki").write_text(
        "{{#invoke:Quêtes|hors_serie}}\n\n[[Catégorie:Quêtes]]\n", encoding="utf-8"
    )
    active_series = sorted({q["s_name"] for q in quests if q["s_name"]})
    for s_name in active_series:
        fname = f"Quêtes__Série : {s_name}.wiki"
        (SER_DIR / fname).write_text(
            f"{{{{#invoke:Quêtes|serie|{s_name}}}}}\n\n[[Catégorie:Quêtes]]\n", encoding="utf-8"
        )

    print(f"Generated dynamic Lua quest system in {OUT_DIR}:")
    print(f"  - Module:Quêtes/data ({len(quests)} quêtes, {(MOD_DIR / 'Quêtes__data.lua').stat().st_size} B)")
    print(f"  - Module:Quêtes ({(MOD_DIR / 'Quêtes.lua').stat().st_size} B)")
    print(f"  - Quêtes.wiki ({(OUT_DIR / 'Quêtes.wiki').stat().st_size} B)")
    print(f"  - {len(active_series)} pages de séries + 1 page Quêtes/Hors série dans {SER_DIR}")


if __name__ == "__main__":
    main()
