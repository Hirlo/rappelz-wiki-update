#!/usr/bin/env python3
"""
Chantier 3: Parse db_item.rdb (2026-11-12) and db_setitemeffectresource.rdb (2025-02-19)
and generate 5 comprehensive equipment pages for Wiki Rappelz France:
  - output/equipements/Armes.wiki
  - output/equipements/Armures.wiki
  - output/equipements/Accessoires.wiki
  - output/equipements/Décorations.wiki
  - output/equipements/Sets d'équipements.wiki
"""

import json
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
p02 = import_module("02_parse_rdb")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
OUT_DIR = BASE_DIR / "output/equipements"
TAG_RE = re.compile(r"<[^>]+>")

WEAPON_CLASS_FR = {
    101: "Épée à 1 main",
    102: "Épée à 2 mains",
    103: "Dague",
    104: "Lance",
    105: "Hache à 2 mains",
    106: "Masse à 1 main",
    107: "Masse à 2 mains",
    108: "Arc long",
    109: "Arc court",
    110: "Arbalète",
    111: "Bâton à 1 main",
    112: "Bâton à 2 mains",
    113: "Hache à 1 main",
    95: "Double hache",
    96: "Double épée",
    98: "Double dague",
}

ARMOR_GROUP_FR = {
    2: "Armures",
    3: "Boucliers",
    4: "Casques",
    5: "Gants",
    6: "Bottes",
    7: "Ceintures",
    8: "Capes",
}

ARMOR_SUBCLASS_FR = {
    200: "Commune",
    201: "Guerrier",
    202: "Chasseur",
    203: "Magicien",
    204: "Invocateur",
    210: "Bouclier",
    220: "Casque",
    230: "Communes", 231: "Guerrier", 232: "Chasseur", 233: "Magicien", 234: "Invocateur",
    240: "Communs", 241: "Guerrier", 242: "Chasseur", 243: "Magicien", 244: "Invocateur",
    250: "Commune", 251: "Guerrier", 252: "Chasseur", 253: "Magicien", 254: "Invocateur",
    260: "Commune", 261: "Guerrier", 262: "Chasseur", 263: "Magicien", 264: "Invocateur",
}

ACC_CLASS_FR = {
    300: "Autre accessoire",
    301: "Bague",
    302: "Boucle d'oreille",
    303: "Collier",
    304: "Lunettes / Visage",
    305: "Masque",
}

DECO_CLASS_FR = {
    600: "Arme", 601: "Bouclier", 602: "Armure / Costume", 603: "Casque / Chapeau",
    604: "Gants", 605: "Bottes", 606: "Cape / Ailes", 607: "Épaules", 608: "Coiffure",
    609: "Épée 1M", 610: "Épée 2M", 611: "Dague", 612: "Lance", 613: "Hache 2M",
    614: "Masse 1M", 615: "Masse 2M", 616: "Arc long", 617: "Arc court",
    618: "Arbalète", 619: "Bâton 1M", 620: "Bâton 2M", 621: "Hache 1M",
}

# Item base_type / opt_type codes (ITEM_EFFECT_PASSIVE)
OPT_TYPE_FR = {
    11: "Att.Phys",
    12: "Att.Mag",
    13: "Précision",
    14: "Vit.Att",
    15: "Déf.Phys",
    16: "Déf.Mag",
    17: "Esquive",
    18: "Vit.Dépl",
    19: "Blocage%",
    20: "Poids Max",
    21: "Déf.Blocage",
    22: "Vit.Incant",
    23: "Préc.Mag",
    24: "Rés.Mag",
    25: "Vit.Recharge",
    26: "Empl. Ceinture",
    27: "Chaos Max",
    30: "HP Max",
    31: "MP Max",
    33: "Régén.MP",
    34: "Portée",
    50: "Force",
    51: "Vitalité",
    52: "Agilité",
    53: "Dextérité",
    54: "Intelligence",
    55: "Sagesse",
    56: "Chance",
    57: "Toutes stats",
}


def clean_str(s: str) -> str:
    s = TAG_RE.sub("", s)
    s = re.sub(r"#@[^#]+@#", " ", s)
    return " ".join(s.split()).strip()


def fmt_num(x: float) -> str:
    return str(int(round(x))) if abs(x - round(x)) < 1e-2 else f"{x:.1f}"


def parse_items(str_fr: dict[int, dict]) -> list[dict]:
    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    assert len(body) == cnt * 352
    items = []
    for i in range(cnt):
        rec = body[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls, set_id, set_part, rank, lv, enh, sock = struct.unpack_from("<11i", rec, 0)
        min_lv, max_lv = struct.unpack_from("<2i", rec, 48)
        base_types = struct.unpack_from("<4h", rec, 104)
        base_v1 = struct.unpack_from("<4f", rec, 112)
        base_v2 = struct.unpack_from("<4f", rec, 128)
        name = clean_str(str_fr.get(name_id, {}).get("value", ""))
        if not name or name.startswith(("?", "test", "Test", "DEV", "GM")):
            continue
        stats = {}
        for bt, v1, v2 in zip(base_types, base_v1, base_v2):
            if bt > 0 and abs(v1) > 1e-4:
                stats[bt] = (v1, v2)
        items.append({
            "code": code,
            "name": name,
            "type": itype,
            "group": grp,
            "class": icls,
            "set_id": set_id,
            "set_part": set_part,
            "rank": rank,
            "socket": sock,
            "min_lv": min_lv,
            "stats": stats,
        })
    return items


# Bitmask A for opt_type 96 (INC_PARAMETER_A flat) & 98 (AMP_PARAMETER_A %)
BITMASK_FR = {
    1 << 0: "Force", 1 << 1: "Vitalité", 1 << 2: "Agilité", 1 << 3: "Dextérité",
    1 << 4: "Intelligence", 1 << 5: "Sagesse", 1 << 6: "Chance",
    1 << 7: "Att.Phys", 1 << 8: "Att.Mag", 1 << 9: "Déf.Phys", 1 << 10: "Déf.Mag",
    1 << 11: "Vit.Att", 1 << 12: "Vit.Incant", 1 << 13: "Vit.Dépl",
    1 << 14: "Précision", 1 << 15: "Préc.Mag", 1 << 16: "Taux Crit.",
    1 << 17: "Blocage%", 1 << 18: "Déf.Blocage", 1 << 19: "Esquive",
    1 << 20: "Rés.Mag", 1 << 21: "HP Max", 1 << 22: "MP Max", 1 << 23: "SP Max",
    1 << 24: "Régén.HP", 1 << 25: "Régén.MP", 1 << 26: "Régén.SP",
    1 << 27: "Régén.HP%", 1 << 28: "Régén.MP%", 1 << 29: "Force Crit.",
    1 << 30: "Poids Max",
}

# Bitmask B for opt_type 97 (INC_PARAMETER_B flat) & 99 (AMP_PARAMETER_B %)
BITMASK_B_FR = {
    1 << 0: "Rés. Neutre", 1 << 1: "Rés. Feu", 1 << 2: "Rés. Eau", 1 << 3: "Rés. Vent",
    1 << 4: "Rés. Terre", 1 << 5: "Rés. Lumière", 1 << 6: "Rés. Ombre",
    1 << 8: "Portée", 1 << 9: "Blocage Parfait",
    1 << 10: "Ignore Déf.Phys", 1 << 11: "Ignore Déf.Mag",
    1 << 12: "Pénétration Phys.", 1 << 13: "Pénétration Mag.",
    1 << 14: "Dégâts Neutre", 1 << 15: "Dégâts Feu", 1 << 16: "Dégâts Eau",
    1 << 17: "Dégâts Vent", 1 << 18: "Dégâts Terre", 1 << 19: "Dégâts Lumière", 1 << 20: "Dégâts Ombre",
    1 << 28: "Force Crit.", 1 << 29: "Arrêt Régén.HP", 1 << 30: "Arrêt Régén.MP",
}


def decode_bitmask(mask: int, table: dict[int, str] = BITMASK_FR) -> str:
    if table is BITMASK_FR and mask == 127:
        return "Toutes stats de base"
    if table is BITMASK_FR and mask == 63:
        return "For/Vit/Agi/Dex/Int/Sag"
    parts = [lbl for bit, lbl in table.items() if mask & bit]
    return " / ".join(parts) if parts else f"Mask#{mask}"


def format_opt_bonus(t: int, v1: float, v2: float) -> str | None:
    if t <= 0:
        return None
    if t == 96 and v1 > 0 and abs(v2) > 1e-4:
        return f"{decode_bitmask(int(round(v1)), BITMASK_FR)} +{fmt_num(v2)}"
    if t == 97 and v1 > 0 and abs(v2) > 1e-4:
        return f"{decode_bitmask(int(round(v1)), BITMASK_B_FR)} +{fmt_num(v2)}"
    if t == 98 and v1 > 0 and abs(v2) > 1e-4:
        pct = v2 * 100.0 if abs(v2) < 5 else v2
        return f"{decode_bitmask(int(round(v1)), BITMASK_FR)} +{fmt_num(pct)}%"
    if t == 99 and v1 > 0 and abs(v2) > 1e-4:
        pct = v2 * 100.0 if abs(v2) < 5 else v2
        return f"{decode_bitmask(int(round(v1)), BITMASK_B_FR)} +{fmt_num(pct)}%"
    if abs(v1) > 1e-4:
        label = OPT_TYPE_FR.get(t, f"Stat #{t}")
        return f"{label} +{fmt_num(v1)}"
    return None


def parse_sets(str_fr: dict[int, dict]) -> list[dict]:
    b = (RDB_DIR / "db_setitemeffectresource.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    assert len(body) == cnt * 164
    fmt = "<4i 4h 4d 4d 4h 4d 4d i"
    assert struct.calcsize(fmt) == 164
    sets = []
    for i in range(cnt):
        vals = struct.unpack_from(fmt, body, i * 164)
        set_id, part_id, text_id, tooltip_id = vals[:4]
        bt, bv1, bv2 = vals[4:8], vals[8:12], vals[12:16]
        ot, ov1, ov2 = vals[16:20], vals[20:24], vals[24:28]
        name = clean_str(str_fr.get(text_id, {}).get("value", ""))
        tooltip = clean_str(str_fr.get(tooltip_id, {}).get("value", ""))
        bonuses = []
        for t, v1, v2 in list(zip(bt, bv1, bv2)) + list(zip(ot, ov1, ov2)):
            txt = format_opt_bonus(t, v1, v2)
            if txt:
                bonuses.append(txt)
        sets.append({
            "set_id": set_id,
            "part_flag": part_id,
            "pieces": bin(part_id).count("1") if part_id > 0 else 0,
            "name": name,
            "tooltip": tooltip,
            "bonuses": bonuses,
        })
    return sets


def dedup_items(items: list[dict]) -> list[dict]:
    """Deduplicate identical (name, rank, class) keeping highest base stat or lowest code."""
    seen = {}
    for it in items:
        key = (it["name"].lower(), it["rank"], it["class"])
        if key not in seen or len(it["stats"]) > len(seen[key]["stats"]):
            seen[key] = it
    return sorted(seen.values(), key=lambda x: (x["rank"], x["min_lv"], x["name"]))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    items = parse_items(str_fr)
    sets = parse_sets(str_fr)

    # 1. Armes.wiki
    weapons = dedup_items([it for it in items if it["group"] == 1 and it["class"] in WEAPON_CLASS_FR])
    lines = [
        f"Cette page recense les '''{len(weapons)} armes''' disponibles dans Rappelz, classées par rang, niveau requis et type d'arme.",
        "",
        "Voir aussi : [[Équipements]] | [[Armures]] | [[Accessoires]] | [[Sets d'équipements]] | [[Améliorations]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        "! Rang !! Niv. !! Type !! Nom !! Att.Phys !! Att.Mag !! Vit.Att !! Emplacements",
    ]
    for w in weapons:
        patk = fmt_num(w["stats"][11][0]) if 11 in w["stats"] else "—"
        matk = fmt_num(w["stats"][12][0]) if 12 in w["stats"] else "—"
        aspd = fmt_num(w["stats"][14][0]) if 14 in w["stats"] else "—"
        lines.append("|-")
        lines.append(
            f'| style="text-align:center;" | R{w["rank"]} || style="text-align:center;" | {w["min_lv"]} || {WEAPON_CLASS_FR[w["class"]]} || {w["name"]} || style="text-align:right;" | {patk} || style="text-align:right;" | {matk} || style="text-align:right;" | {aspd} || style="text-align:center;" | {w["socket"]}'
        )
    lines += ["|}", "", "[[Catégorie:Équipements]]"]
    (OUT_DIR / "Armes.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 2. Armures.wiki (groups 2..8)
    armors = dedup_items([it for it in items if it["group"] in ARMOR_GROUP_FR])
    lines = [
        f"Cette page recense les '''{len(armors)} pièces d'armure et protections''' de Rappelz (armures, boucliers, casques, gants, bottes, ceintures et capes).",
        "",
        "Voir aussi : [[Équipements]] | [[Armes]] | [[Accessoires]] | [[Sets d'équipements]]",
        "",
    ]
    for grp_id, grp_label in ARMOR_GROUP_FR.items():
        sub = [a for a in armors if a["group"] == grp_id]
        lines += [
            f"== {grp_label} ({len(sub)}) ==",
            '{| class="wikitable sortable" style="width:100%;"',
            "! Rang !! Niv. !! Catégorie !! Nom !! Déf.Phys !! Déf.Mag !! Emplacements",
        ]
        for a in sub:
            pdef = fmt_num(a["stats"][15][0]) if 15 in a["stats"] else "—"
            mdef = fmt_num(a["stats"][16][0]) if 16 in a["stats"] else "—"
            subcls = ARMOR_SUBCLASS_FR.get(a["class"], grp_label)
            lines.append("|-")
            lines.append(
                f'| style="text-align:center;" | R{a["rank"]} || style="text-align:center;" | {a["min_lv"]} || {subcls} || {a["name"]} || style="text-align:right;" | {pdef} || style="text-align:right;" | {mdef} || style="text-align:center;" | {a["socket"]}'
            )
        lines += ["|}", ""]
    lines.append("[[Catégorie:Équipements]]")
    (OUT_DIR / "Armures.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 3. Accessoires.wiki (group 9)
    accs = dedup_items([it for it in items if it["group"] == 9])
    lines = [
        f"Cette page recense les '''{len(accs)} accessoires''' de Rappelz (bagues, boucles d'oreilles, colliers, lunettes et masques).",
        "",
        "Voir aussi : [[Équipements]] | [[Armes]] | [[Armures]] | [[Sets d'équipements]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        "! Rang !! Niv. !! Type !! Nom !! Statistiques de base",
    ]
    for a in accs:
        stat_parts = [f"{OPT_TYPE_FR.get(k, f'Stat #{k}')} +{fmt_num(v[0])}" for k, v in a["stats"].items()]
        lines.append("|-")
        lines.append(
            f'| style="text-align:center;" | R{a["rank"]} || style="text-align:center;" | {a["min_lv"]} || {ACC_CLASS_FR.get(a["class"], "Accessoire")} || {a["name"]} || {", ".join(stat_parts) or "—"}'
        )
    lines += ["|}", "", "[[Catégorie:Équipements]]"]
    (OUT_DIR / "Accessoires.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 4. Décorations.wiki (group 110)
    decos = dedup_items([it for it in items if it["group"] == 110])
    lines = [
        f"Cette page recense les '''{len(decos)} décorations et costumes''' disponibles dans Rappelz.",
        "",
        "Voir aussi : [[Équipements]] | [[Armures]] | [[Accessoires]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        "! Emplacement !! Nom !! Statistiques",
    ]
    for d in decos:
        stat_parts = [f"{OPT_TYPE_FR.get(k, f'Stat #{k}')} +{fmt_num(v[0])}" for k, v in d["stats"].items()]
        lines.append("|-")
        lines.append(f'| {DECO_CLASS_FR.get(d["class"], "Décoration")} || {d["name"]} || {", ".join(stat_parts) or "Cosmétique"}')
    lines += ["|}", "", "[[Catégorie:Équipements]]"]
    (OUT_DIR / "Décorations.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 5. Sets d'équipements.wiki
    items_by_set = defaultdict(list)
    for it in items:
        if it["set_id"] > 0:
            items_by_set[it["set_id"]].append(it["name"])

    sets_by_id = defaultdict(list)
    for s in sets:
        if s["name"] or s["bonuses"]:
            sets_by_id[s["set_id"]].append(s)

    # Filter out untranslated/exclusive tournament sets and empty corrupted-Korean sets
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

    lines = [
        f"Cette page recense les '''{len(sets_by_id)} sets d'équipements''' de Rappelz et leurs bonus de panoplie.",
        "",
        "Voir aussi : [[Équipements]] | [[Armes]] | [[Armures]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        "! Set !! Pièces !! Bonus de panoplie !! Équipements du set",
    ]
    for sid, entries in sorted(sets_by_id.items()):
        set_name = next((e["name"] for e in entries if e["name"]), f"Set #{sid}")
        piece_names = sorted(set(items_by_set.get(sid, [])))
        pieces_str = ", ".join(piece_names[:10]) + ("…" if len(piece_names) > 10 else "")
        for e in sorted(entries, key=lambda x: x["pieces"]):
            bonus_str = ", ".join(e["bonuses"]) or e["tooltip"] or "—"
            pcount = f"{e['pieces']} pièces" if e["pieces"] > 0 else "Complet"
            lines.append("|-")
            lines.append(f"| '''{set_name}''' || style=\"text-align:center;\" | {pcount} || {bonus_str} || {pieces_str or '—'}")
    lines += ["|}", "", "[[Catégorie:Équipements]]"]
    (OUT_DIR / "Sets d'équipements.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Generated 5 equipment pages in {OUT_DIR}:")
    print(f"  - Armes.wiki ({len(weapons)} armes)")
    print(f"  - Armures.wiki ({len(armors)} pièces)")
    print(f"  - Accessoires.wiki ({len(accs)} accessoires)")
    print(f"  - Décorations.wiki ({len(decos)} décorations)")
    print(f"  - Sets d'équipements.wiki ({len(sets_by_id)} sets)")

    # 6. Also generate idempotent table blocks for the 17 existing wiki subpages
    # (preserves existing prose on Épées, Haches, Masses, Boucliers, Casques, Bagues, Colliers, etc.)
    sub_dir = OUT_DIR / "sous_pages"
    sub_dir.mkdir(parents=True, exist_ok=True)

    weapon_subpages = {
        "Épées": (101, 102, 96),
        "Haches": (105, 113, 95),
        "Masses": (106, 107),
        "Lances": (104,),
        "Batons": (111, 112),
        "Dagues": (103, 98),
        "Arcs": (108, 109),
        "Arbalètes": (110,),
    }
    for page_name, cls_ids in weapon_subpages.items():
        sub = [w for w in weapons if w["class"] in cls_ids]
        blines = [
            "<!-- CATALOGUE_DEBUT -->",
            f"== Liste des {page_name.lower()} ({len(sub)}) ==",
            '{| class="wikitable sortable" style="width:100%;"',
            "! Rang !! Niv. !! Type !! Nom !! Att.Phys !! Att.Mag !! Vit.Att !! Emplacements",
        ]
        for w in sub:
            patk = fmt_num(w["stats"][11][0]) if 11 in w["stats"] else "—"
            matk = fmt_num(w["stats"][12][0]) if 12 in w["stats"] else "—"
            aspd = fmt_num(w["stats"][14][0]) if 14 in w["stats"] else "—"
            blines.append("|-")
            blines.append(
                f'| style="text-align:center;" | R{w["rank"]} || style="text-align:center;" | {w["min_lv"]} || {WEAPON_CLASS_FR[w["class"]]} || {w["name"]} || style="text-align:right;" | {patk} || style="text-align:right;" | {matk} || style="text-align:right;" | {aspd} || style="text-align:center;" | {w["socket"]}'
            )
        blines += ["|}", "<!-- CATALOGUE_FIN -->"]
        (sub_dir / f"{page_name}.wiki").write_text("\n".join(blines) + "\n", encoding="utf-8")

    armor_subpages = {
        "Boucliers": 3,
        "Casques": 4,
        "Gants": 5,
        "Bottes": 6,
        "Ceintures": 7,
        "Capes": 8,
    }
    for page_name, grp_id in armor_subpages.items():
        sub = [a for a in armors if a["group"] == grp_id]
        blines = [
            "<!-- CATALOGUE_DEBUT -->",
            f"== Liste des {page_name.lower()} ({len(sub)}) ==",
            '{| class="wikitable sortable" style="width:100%;"',
            "! Rang !! Niv. !! Catégorie !! Nom !! Déf.Phys !! Déf.Mag !! Emplacements",
        ]
        for a in sub:
            pdef = fmt_num(a["stats"][15][0]) if 15 in a["stats"] else "—"
            mdef = fmt_num(a["stats"][16][0]) if 16 in a["stats"] else "—"
            subcls = ARMOR_SUBCLASS_FR.get(a["class"], page_name)
            blines.append("|-")
            blines.append(
                f'| style="text-align:center;" | R{a["rank"]} || style="text-align:center;" | {a["min_lv"]} || {subcls} || {a["name"]} || style="text-align:right;" | {pdef} || style="text-align:right;" | {mdef} || style="text-align:center;" | {a["socket"]}'
            )
        blines += ["|}", "<!-- CATALOGUE_FIN -->"]
        (sub_dir / f"{page_name}.wiki").write_text("\n".join(blines) + "\n", encoding="utf-8")

    acc_subpages = {
        "Bagues": 301,
        "Boucles d'Oreilles": 302,
        "Colliers": 303,
    }
    for page_name, cls_id in acc_subpages.items():
        sub = [a for a in accs if a["class"] == cls_id]
        blines = [
            "<!-- CATALOGUE_DEBUT -->",
            f"== Liste des {page_name.lower()} ({len(sub)}) ==",
            '{| class="wikitable sortable" style="width:100%;"',
            "! Rang !! Niv. !! Nom !! Statistiques de base",
        ]
        for a in sub:
            stat_parts = [f"{OPT_TYPE_FR.get(k, f'Stat #{k}')} +{fmt_num(v[0])}" for k, v in a["stats"].items()]
            blines.append("|-")
            blines.append(f'| style="text-align:center;" | R{a["rank"]} || style="text-align:center;" | {a["min_lv"]} || {a["name"]} || {", ".join(stat_parts) or "—"}')
        blines += ["|}", "<!-- CATALOGUE_FIN -->"]
        (sub_dir / f"{page_name}.wiki").write_text("\n".join(blines) + "\n", encoding="utf-8")

    # Split sets into 2 clean matrices: armor/weapon sets vs accessory/other sets
    items_lv_by_set = defaultdict(list)
    for it in items:
        if it["set_id"] > 0 and it["min_lv"] > 0:
            items_lv_by_set[it["set_id"]].append(it["min_lv"])

    armor_sets = []
    acc_sets = []
    for sid, entries in sorted(sets_by_id.items()):
        has_gear = any((e["part_flag"] & 63) != 0 for e in entries)
        if has_gear:
            armor_sets.append((sid, entries))
        else:
            acc_sets.append((sid, entries))

    row_colors = ("#ebf0fa", "#d6e0f5")
    mark_x = 'style="background:#333333; color:#ffffff; text-align:center;" | x'

    set_blines = [
        "<!-- CATALOGUE_DEBUT -->",
        f"== Sets d'équipements — Armures & Armes ({len(armor_sets)}) ==",
        "''Légende : '''C*''' = Casque, '''A*''' = Armure, '''G*''' = Gants, '''B*''' = Bottes, '''Arme''' = Arme / Bouclier.''",
        "",
        '{| class="mw-datatable" cellspacing="1" cellpadding="2" border="1" style="width:100%; border-collapse:collapse;"',
        "|-",
        '! rowspan="2" | Set || rowspan="2" | Niv. || rowspan="2" | Bonus || colspan="5" | Équipements requis',
        "|-",
        "! C* !! A* !! G* !! B* !! Arme",
    ]
    for idx_set, (sid, entries) in enumerate(armor_sets):
        set_name = next((e["name"] for e in entries if e["name"]), f"Set #{sid}")
        min_lvs = items_lv_by_set.get(sid, [])
        lv_str = str(min(min_lvs)) if min_lvs else "—"
        bg = row_colors[idx_set % 2]
        ordered = sorted(entries, key=lambda x: (x["pieces"], x["part_flag"]))
        rspan = len(ordered)
        for row_i, e in enumerate(ordered):
            pf = e["part_flag"]
            c_m = mark_x if (pf & 8) else ""
            a_m = mark_x if (pf & 4) else ""
            g_m = mark_x if (pf & 16) else ""
            b_m = mark_x if (pf & 32) else ""
            w_m = mark_x if (pf & 3) else ""
            bonus_str = "<br>".join(e["bonuses"]) if e["bonuses"] else (e["tooltip"] or "Bonus spécial (effet de set)")
            set_blines.append("|-")
            if row_i == 0:
                set_blines.append(
                    f'| rowspan="{rspan}" style="background:{bg};" | \'\'\'{set_name}\'\'\' || rowspan="{rspan}" style="text-align:center;" | {lv_str} || {bonus_str} || {c_m} || {a_m} || {g_m} || {b_m} || {w_m}'
                )
            else:
                set_blines.append(f"| {bonus_str} || {c_m} || {a_m} || {g_m} || {b_m} || {w_m}")
    set_blines += [
        "|}",
        "",
        f"== Sets d'accessoires et bijoux ({len(acc_sets)}) ==",
        '{| class="mw-datatable" cellspacing="1" cellpadding="2" border="1" style="width:100%; border-collapse:collapse;"',
        "|-",
        "! Set !! Niv. !! Pièces !! Bonus !! Accessoires du set",
    ]
    for idx_set, (sid, entries) in enumerate(acc_sets):
        set_name = next((e["name"] for e in entries if e["name"]), f"Set #{sid}")
        min_lvs = items_lv_by_set.get(sid, [])
        lv_str = str(min(min_lvs)) if min_lvs else "—"
        piece_names = sorted(set(items_by_set.get(sid, [])))
        pieces_str = ", ".join(piece_names[:8]) + ("…" if len(piece_names) > 8 else "")
        bg = row_colors[idx_set % 2]
        ordered = sorted(entries, key=lambda x: (x["pieces"], x["part_flag"]))
        rspan = len(ordered)
        for row_i, e in enumerate(ordered):
            pcount = f"{e['pieces']} pièces" if e["pieces"] > 0 else "Complet"
            bonus_str = "<br>".join(e["bonuses"]) if e["bonuses"] else (e["tooltip"] or "Bonus spécial (effet de set)")
            set_blines.append("|-")
            if row_i == 0:
                set_blines.append(
                    f'| rowspan="{rspan}" style="background:{bg};" | \'\'\'{set_name}\'\'\' || rowspan="{rspan}" style="text-align:center;" | {lv_str} || style="text-align:center;" | {pcount} || {bonus_str} || rowspan="{rspan}" | {pieces_str or "—"}'
                )
            else:
                set_blines.append(f'| style="text-align:center;" | {pcount} || {bonus_str}')
    set_blines += ["|}", "<!-- CATALOGUE_FIN -->"]
    (sub_dir / "Les sets.wiki").write_text("\n".join(set_blines) + "\n", encoding="utf-8")

    print(f"Generated {len(weapon_subpages) + len(armor_subpages) + len(acc_subpages) + 1} subpage blocks in {sub_dir} (Les sets: {len(armor_sets)} gear + {len(acc_sets)} acc)")


if __name__ == "__main__":
    main()
