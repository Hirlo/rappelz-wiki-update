#!/usr/bin/env python3
"""
Script 45 : Extrait les détails complets de chaque PNJ actif FR :
1. Regroupement des 525 PNJ (data/npcs_fr.json) par nom unique (page commune pour multi-villes).
2. Quêtes par PNJ depuis db_quest.rdb + db_questlink.rdb (2026) : rôle (Début / Fin), niveau, EXP, JP, Rupys, objets.
3. Boutiques depuis MarketResource.rdu + scripts NPC_*.lua (open_market) croisés avec db_item.rdb (2026).
4. Dialogues officiels FR depuis scripts NPC_*.lua (dlg_title / dlg_text / dlg_menu) + db_string_fr.rdb (2026).

Produit data/npc_details.json.
"""

import importlib.util
import json
import pathlib
import re
import struct
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
RDB_DIR = ROOT / "extracted" / "rdb"
DATA_DIR = ROOT / "data"
LUA_DIRS = [
    pathlib.Path("/data2/Rappelz/Rappelz/Epic 7 Part 4/branches/Live"),
    pathlib.Path("/data2/Rappelz/Rappelz/Epic 7 Part 4/trunk"),
]
MARKET_RDU = pathlib.Path("/data2/Rappelz/Rappelz/Epic 7 Part 4/trunk/MarketResource.rdu")


def load_fr_strings() -> dict[int, str]:
    spec = importlib.util.spec_from_file_location("p2", ROOT / "scripts" / "02_parse_rdb.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    raw = mod.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    return {k: (v["value"] if isinstance(v, dict) else str(v)) for k, v in raw.items()}


def clean_str(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r"<BR\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</?(?:B|I|U|FONT|COLOR)[^>]*>", "", s, flags=re.I)
    s = re.sub(r"<#([0-9a-fA-F]{6})>", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"[ \t]+", " ", s).strip()


def load_items(strings: dict[int, str]) -> dict[int, dict]:
    """Parse db_item.rdb (2026, record size 352) : code, name, price, icon."""
    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    rsz = (len(b) - 132) // cnt
    items = {}
    for i in range(cnt):
        rec = b[132 + i * rsz : 132 + (i + 1) * rsz]
        code, name_id = struct.unpack_from("<2i", rec, 0)
        # price est à offset 124 (int32) ou 120 — vérifions dans ItemBase ou utilisons la position standard
        # Cherchons icon_file_name à la fin du record (256 bytes? non rsz=352)
        # Dans 18c / 35: let's unpack price from standard offset or check
        price = struct.unpack_from("<i", rec, 64)[0] if rsz >= 68 else 0
        nm = clean_str(strings.get(name_id, ""))
        if nm and not nm.startswith("?"):
            items[code] = {"code": code, "name": nm, "price": price}
    return items


def parse_market_rdu() -> dict[str, list[dict]]:
    """Parse MarketResource.rdu (format RC_RDU) -> {market_name: [{code, price_ratio, huntaholic_ratio}, ...]}."""
    b = MARKET_RDU.read_bytes()
    idx = b.find(b"huntaholic_ratio")
    # Sauter le descripteur de colonne huntaholic_ratio (16 + 1 + 10 = 27 octets -> trouvons le count int32 juste avant le 1er sort_id=1)
    # D'après notre inspection : offset 132 = count (uint32 = 4508), puis offset 136 = record 0
    pos = b.find(b"\x01\x00\x00\x00\x0b\x00deva_weapon") - 4
    cnt = struct.unpack_from("<I", b, pos)[0]
    pos += 4
    markets = defaultdict(list)
    for _ in range(cnt):
        sort_id = struct.unpack_from("<i", b, pos)[0]; pos += 4
        nlen = struct.unpack_from("<H", b, pos)[0]; pos += 2
        mname = b[pos : pos + nlen].decode("ascii", "replace"); pos += nlen
        code = struct.unpack_from("<i", b, pos)[0]; pos += 4
        # 16-byte SQL DECIMAL: 8 bytes header + uint64/uint32 mantissa
        pr_val = struct.unpack_from("<I", b, pos + 8)[0]; pos += 16
        hr_val = struct.unpack_from("<I", b, pos + 8)[0]; pos += 16
        markets[mname].append({
            "sort_id": sort_id,
            "code": code,
            "price_ratio": pr_val / 1000.0,
            "huntaholic_ratio": hr_val / 1000.0,
        })
    return dict(markets)


def parse_quests(strings: dict[int, str], items: dict[int, dict]) -> tuple[dict[int, dict], dict[int, list[dict]]]:
    """Parse db_quest.rdb (rsz=268) et db_questlink.rdb (rsz=11)."""
    qb = (RDB_DIR / "db_quest.rdb").read_bytes()
    qcnt = struct.unpack_from("<I", qb, 128)[0]
    qrsz = (len(qb) - 132) // qcnt
    quests = {}
    for i in range(qcnt):
        rec = qb[132 + i * qrsz : 132 + (i + 1) * qrsz]
        code, qtid, sumid, stid = struct.unpack_from("<4i", rec, 0)
        # nLimitLevel est à offset 24 (apres 4 ints=16, + nLimitBeginTime, nLimitEndTime = 24)
        lim_lv, lim_jlv, lim_max_lv = struct.unpack_from("<3i", rec, 24)
        # bIsRepeatable à offset 48 (bool 1 byte)
        repeatable = bool(rec[48])
        # nFavor, nExp, nJP, nHolicPoint, nGold sont juste avant DefaultReward (12 bytes) + 6*OptionalReward (72 bytes) + ...
        # Calcul exact depuis QuestBase.h (#pragma pack(1)):
        # 4*int(16) + 2*int(8) + 4*int(16) + int(4) + int(4) + int(4) + bool(1) + 2*int(8) + char(1) + int(4) + int(4) + 12*int(48) + 2*int(8)
        # = 16 + 8 + 16 + 12 + 1 + 8 + 1 + 8 + 48 + 8 = 126! Vérifions:
        favor, exp, jp, holic, gold = struct.unpack_from("<5i", rec, 132)
        def_item, def_lv, def_qty = struct.unpack_from("<3i", rec, 152)
        title = clean_str(strings.get(qtid, ""))
        if not title or title.startswith("?"):
            continue
        reward_item = items.get(def_item, {}).get("name", "") if def_item > 0 else ""
        quests[code] = {
            "id": code,
            "title": title,
            "min_lv": max(1, lim_lv),
            "repeatable": repeatable,
            "exp": exp,
            "jp": jp,
            "gold": gold,
            "reward_item": reward_item,
            "reward_qty": def_qty if reward_item else 0,
        }

    lb = (RDB_DIR / "db_questlink.rdb").read_bytes()
    lcnt = struct.unpack_from("<I", lb, 128)[0]
    npc_quests = defaultdict(dict)
    for i in range(lcnt):
        nid, qid, sf, pf, ef = struct.unpack_from("<2i3b", lb, 132 + i * 11)
        if qid not in quests:
            continue
        if qid not in npc_quests[nid]:
            npc_quests[nid][qid] = {"q": quests[qid], "start": bool(sf), "end": bool(ef)}
        else:
            npc_quests[nid][qid]["start"] |= bool(sf)
            npc_quests[nid][qid]["end"] |= bool(ef)

    out = {}
    for nid, qmap in npc_quests.items():
        lst = []
        for qid, info in qmap.items():
            q = dict(info["q"])
            if info["start"] and info["end"]:
                q["role"] = "Début & Fin"
            elif info["start"]:
                q["role"] = "Début"
            elif info["end"]:
                q["role"] = "Validation"
            else:
                continue
            lst.append(q)
        lst.sort(key=lambda x: (x["min_lv"], x["title"]))
        if lst:
            out[nid] = lst
    return quests, out


def parse_lua_scripts(strings: dict[int, str]) -> dict[str, dict]:
    """Parse tous les NPC_*.lua pour extraire par nom de fonction *_contact : dialogues, menus et marchés."""
    funcs = {}
    lua_files = []
    for d in LUA_DIRS:
        if d.exists():
            lua_files.extend(sorted(d.glob("NPC_*.lua")))

    # Regex pour découper les fonctions Lua
    fn_re = re.compile(r"function\s+([A-Za-z0-9_]+)\s*\([^)]*\)(.*?)(?=\nfunction\s+|\Z)", re.S)
    for fpath in lua_files:
        txt = fpath.read_text(encoding="latin-1", errors="replace")
        for m in fn_re.finditer(txt):
            fname = m.group(1)
            if fname in funcs:
                continue  # Priorité à branches/Live
            body = m.group(2)

            def resolve_refs(s: str) -> str:
                def repl(rm):
                    code = int(rm.group(1))
                    return clean_str(strings.get(code, ""))
                return re.sub(r"@(\d+)", repl, s)

            titles = [resolve_refs(x) for x in re.findall(r'dlg_title\s*\(\s*["\']([^"\']+)["\']', body)]
            texts = [resolve_refs(x) for x in re.findall(r'dlg_text\s*\(\s*["\']([^"\']+)["\']', body)]
            menus = [resolve_refs(x) for x in re.findall(r'dlg_menu\s*\(\s*["\']([^"\']+)["\']', body)]
            mkts = re.findall(r"open_market\s*\(\s*['\"]([^'\"]+)['\"]", body)

            # Nettoyer doublons et menus génériques "Fermer" / "Quitter"
            texts = [t for t in dict.fromkeys(texts) if t]
            menus = [mn for mn in dict.fromkeys(menus) if mn and mn.lower() not in ("fermer", "quitter", "retour", "annuler")]
            # Ignorer les boutiques flat_sum_* (anciennes versions sans cash) si une boutique normale existe
            clean_mkts = [mk for mk in dict.fromkeys(mkts) if not mk.startswith("flat_sum_")]
            if not clean_mkts and mkts:
                clean_mkts = list(dict.fromkeys(mkts))

            if texts or menus or clean_mkts:
                funcs[fname] = {
                    "titles": [t for t in dict.fromkeys(titles) if t],
                    "texts": texts,
                    "menus": menus,
                    "markets": clean_mkts,
                }
    return funcs


def merge_npc_name(title: str, name: str) -> str:
    """Fusionne titre/service et nom en un nom complet naturel (ex: 'Guide Sage', 'Responsable du Donjon', 'Reinke, chien de Jucci')."""
    t = (title or "").strip()
    n = (name or "").strip().lstrip("~ ").strip()
    if n.startswith(","):
        return f"{t}{n}" if t else n.lstrip(", ")
    if not t or t == "PNJ" or t.lower() in n.lower():
        return n
    return f"{t} {n}"


def safe_page_title(title: str, name: str) -> str:
    s = merge_npc_name(title, name)
    s = re.sub(r"[#<>\[\]|{}/]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def main():
    strings = load_fr_strings()
    items = load_items(strings)
    markets = parse_market_rdu()
    _, npc_quests = parse_quests(strings, items)
    lua_funcs = parse_lua_scripts(strings)

    print(f"Strings FR: {len(strings)}, Items: {len(items)}, Markets: {len(markets)}, Lua funcs: {len(lua_funcs)}")

    npcs = json.loads((DATA_DIR / "npcs_fr.json").read_text(encoding="utf-8"))
    grouped = defaultdict(list)
    for n in npcs:
        page_title = safe_page_title(n.get("title", ""), n["name"])
        if not page_title:
            continue
        grouped[page_title].append(n)

    fiches = []
    cnt_quests = 0
    cnt_markets = 0
    cnt_dialogs = 0

    for page_title, instances in sorted(grouped.items()):
        # Fusionner quêtes, boutiques et dialogues de toutes les instances
        q_by_id = {}
        mkt_names = []
        dlg_texts = []
        dlg_menus = []

        for inst in instances:
            nid = inst["id"]
            for q in npc_quests.get(nid, []):
                q_by_id[q["id"]] = q
            sc = inst.get("script", "")
            if sc and sc in lua_funcs:
                lf = lua_funcs[sc]
                for mk in lf["markets"]:
                    if mk not in mkt_names:
                        mkt_names.append(mk)
                for dt in lf["texts"]:
                    if dt not in dlg_texts:
                        dlg_texts.append(dt)
                for dm in lf["menus"]:
                    if dm not in dlg_menus:
                        dlg_menus.append(dm)

        # Résoudre les objets des boutiques
        shop_items = []
        seen_codes = set()
        for mk in mkt_names:
            for row in markets.get(mk, []):
                code = row["code"]
                if code in seen_codes or code not in items:
                    continue
                seen_codes.add(code)
                it = items[code]
                price = int(round(it["price"] * row["price_ratio"]))
                shop_items.append({
                    "code": code,
                    "name": it["name"],
                    "price": price,
                    "market": mk,
                })

        quests_list = sorted(q_by_id.values(), key=lambda x: (x["min_lv"], x["title"]))
        if quests_list:
            cnt_quests += 1
        if shop_items:
            cnt_markets += 1
        if dlg_texts or dlg_menus:
            cnt_dialogs += 1

        fiches.append({
            "page_title": page_title,
            "services": list(dict.fromkeys(i["service"] for i in instances if i.get("service"))),
            "category": instances[0]["category_label"],
            "instances": [
                {
                    "id": i["id"],
                    "zone": i["zone"],
                    "x": i["x"],
                    "y": i["y"],
                    "tile_x": i["tile_x"],
                    "tile_y": i["tile_y"],
                }
                for i in instances
            ],
            "quests": quests_list,
            "shop_items": shop_items,
            "dialogues": {
                "texts": dlg_texts[:5],
                "menus": dlg_menus[:12],
            },
        })

    out_path = DATA_DIR / "npc_details.json"
    out_path.write_text(json.dumps(fiches, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nFiches PNJ générées : {len(fiches)} (depuis {len(npcs)} instances)")
    print(f"  Avec quêtes     : {cnt_quests}")
    print(f"  Avec boutique   : {cnt_markets}")
    print(f"  Avec dialogues  : {cnt_dialogs}")


if __name__ == "__main__":
    main()
