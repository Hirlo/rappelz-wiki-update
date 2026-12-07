#!/usr/bin/env python3
"""
Chantier 4: Parse db_enhance.rdb, db_enhanceeffect.rdb (RC_RDU), db_combineres.rdb,
and db_decompose.rdb to generate:
  - output/ameliorations/sous_pages/Enchantement de l'équipement.wiki  (idempotent block)
  - output/ameliorations/sous_pages/Améliorations.wiki                 (idempotent block)
  - output/ameliorations/Combinaisons.wiki                             (standalone page)
  - output/ameliorations/Démontage.wiki                                (standalone page)
"""

import re
import statistics
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
p01 = import_module("01_extract_data_index")
p02 = import_module("02_parse_rdb")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
OUT_DIR = BASE_DIR / "output/ameliorations"
SUB_DIR = OUT_DIR / "sous_pages"
TAG_RE = re.compile(r"<[^>]+>")

EFF_STAT_FR = {
    11: "Att.Phys",
    12: "Att.Mag",
    15: "Déf.Phys",
    16: "Déf.Mag",
    18: "Vit.Dépl",
    19: "Blocage%",
    21: "Déf.Blocage",
    30: "HP Max",
}

EQUIP_CAT_ORDER = [
    ("Armes à 1 main (Phys.)", lambda g, c: g == 1 and c in (101, 103, 106, 113)),
    ("Armes à 2 mains (Phys.)", lambda g, c: g == 1 and c in (102, 104, 105, 107, 108, 109, 110)),
    ("Bâtons (Mag.)", lambda g, c: g == 1 and c in (111, 112)),
    ("Armures", lambda g, c: g == 2),
    ("Boucliers", lambda g, c: g == 3),
    ("Casques", lambda g, c: g == 4),
    ("Gants", lambda g, c: g == 5),
    ("Bottes", lambda g, c: g == 6),
    ("Capes", lambda g, c: g == 8),
]

ITEM_GROUP_FR = {
    1: "Arme", 2: "Armure", 3: "Bouclier", 4: "Casque", 5: "Gants", 6: "Bottes",
    7: "Ceinture", 8: "Cape", 9: "Accessoire / Équipement", 10: "Accessoire",
    11: "Carte de compétence", 12: "Consommable", 13: "Carte de créature",
    15: "Pierre d'âme", 21: "Objet",
}

GRADE_FR = {
    0: "Normal", 1: "Rare", 2: "Légendaire", 3: "Unique",
    11: "Éthéré (Normal)", 12: "Éthéré (Rare)",
}

CREATURE_TIER_FR = {
    1: "Basique", 2: "Commun", 3: "Rare", 4: "Légendaire", 5: "Unique",
}


def clean_str(s: str) -> str:
    s = TAG_RE.sub("", s)
    s = re.sub(r"#@[^#]+@#", " ", s)
    return " ".join(s.split()).strip()


def fmt_num(x: float) -> str:
    if abs(x - round(x)) < 0.05:
        return f"{int(round(x)):,}".replace(",", " ")
    return f"{x:.1f}".replace(".", ",")


def fmt_pct(x: float) -> str:
    if x <= 0:
        return "—"
    if abs(x - round(x)) < 0.05:
        return f"{int(round(x))}%"
    return f"{x:.1f}%".replace(".", ",")


def load_items(str_fr: dict[int, dict]) -> dict[int, dict]:
    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    items = {}
    for i in range(cnt):
        rec = body[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls, set_id, set_part, rank = struct.unpack_from("<8i", rec, 0)
        name = clean_str(str_fr.get(name_id, {}).get("value", ""))
        items[code] = {"code": code, "name": name, "type": itype, "group": grp, "class": icls, "rank": rank}
    return items


def parse_enhance_rates(items: dict[int, dict]) -> list[dict]:
    b = (RDB_DIR / "db_enhance.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    curves = {}
    for i in range(cnt):
        vals = struct.unpack_from("<i3b2i20f", b, 132 + i * 95)
        eid, etype, fail_res, max_enh, lflag, need_item = vals[:6]
        # Keep only France / Europe curves (LOCAL_INFO_FRANCE = 1 << 7 = 128, or universal 0)
        if lflag != 0 and not (lflag & (1 << 7)):
            continue
        pcts = tuple(round(x * 100.0, 1) for x in vals[6:])
        if not any(p > 0 for p in pcts):
            continue
        it = items.get(need_item)
        nm = it["name"] if it and it["name"] else ""
        if not nm or nm.startswith("?"):
            continue
        # Normalize rank prefix [II]..[VII] to group identical cube curves
        norm = re.sub(r"^\[[IVX]+\]\s*", "", nm)
        norm = norm.replace("de Défense", "de Force / Défense").replace("de Force", "de Force / Défense")
        norm = norm.replace("de Force / Défense / Défense", "de Force / Défense")
        key = (norm, pcts)
        if key not in curves:
            curves[key] = {"label": norm, "examples": set(), "pcts": pcts}
        curves[key]["examples"].add(nm)
    # Deduplicate by keeping the clearest representative per (label, pcts), sorted cleanly
    rows = list(curves.values())
    rows.sort(key=lambda r: (
        0 if "Force / Défense" in r["label"] else 1 if "Accessoire" in r["label"] else 2 if "Compétence" in r["label"] else 3,
        r["label"],
        -sum(r["pcts"]),
    ))
    return rows


def parse_enhance_effects(items: dict[int, dict]) -> list[dict]:
    raw = (RDB_DIR / "db_enhanceeffect.rdb").read_bytes()
    b = raw if raw.startswith(b"RC_RDU") else p01.xor_decode(raw)
    idx = b.find(b"PK_EnhanceEffectResource")
    data_off = None
    for off in range(idx + 24, idx + 120):
        rem = len(b) - off
        if rem % 208 == 0:
            nrows = rem // 208
            if struct.unpack_from("<I", b, off - 4)[0] == nrows:
                data_off = off
                break
    assert data_off is not None, "Could not locate RC_RDU data offset in db_enhanceeffect.rdb"
    nrows = (len(b) - data_off) // 208

    # Group cumulative sums at milestones (+5, +10, +15, +20, +21..+25) by (cat, rank, eff_id)
    buckets = defaultdict(list)
    for r in range(nrows):
        row = struct.unpack_from("<ihh25d", b, data_off + r * 208)
        sid, sub_id, eff_id = row[:3]
        vals = row[3:]
        if eff_id not in EFF_STAT_FR or not any(v > 0 for v in vals):
            continue
        it = items.get(sid)
        if not it or not it["name"] or it["name"].startswith("?") or not (2 <= it["rank"] <= 7):
            continue
        # Pick primary stat per category
        cat_name = None
        for cname, pred in EQUIP_CAT_ORDER:
            if pred(it["group"], it["class"]):
                cat_name = cname
                break
        if not cat_name:
            continue
        # Keep only primary stat for weapons/armors to stay concise
        if cat_name.startswith("Armes") and eff_id != 11:
            continue
        if cat_name.startswith("Bâtons") and eff_id != 12:
            continue
        if cat_name in ("Armures", "Casques", "Gants", "Bottes", "Capes") and eff_id != 15:
            continue
        if cat_name == "Boucliers" and eff_id not in (21, 15):
            continue
        # Cumulative totals
        cum = []
        s = 0.0
        for v in vals:
            s += v
            cum.append(s)
        buckets[(cat_name, it["rank"], eff_id)].append(cum)

    summary = []
    cat_idx = {c[0]: i for i, c in enumerate(EQUIP_CAT_ORDER)}
    for (cat_name, rank, eff_id), cums in sorted(buckets.items(), key=lambda x: (cat_idx[x[0][0]], x[0][1], x[0][2])):
        # Use median across items of that rank/category
        med = [statistics.median(c[i] for c in cums) for i in range(25)]
        has_25 = any(c[24] > c[19] + 0.1 for c in cums)
        med25 = [statistics.median(c[i] for c in cums if c[24] > c[19] + 0.1) for i in range(20, 25)] if has_25 else None
        summary.append({
            "cat": cat_name,
            "rank": rank,
            "stat": EFF_STAT_FR[eff_id],
            "count": len(cums),
            "m5": med[4], "m10": med[9], "m15": med[14], "m20": med[19],
            "m21": med25[0] if med25 else None,
            "m22": med25[1] if med25 else None,
            "m23": med25[2] if med25 else None,
            "m24": med25[3] if med25 else None,
            "m25": med25[4] if med25 else None,
        })
    return summary


def describe_material(types: tuple[int, ...], vals: tuple[int, ...], items: dict[int, dict]) -> str | None:
    pairs = [(t, v) for t, v in zip(types, vals) if t > 0]
    if not pairs:
        return None
    item_id = None
    qty = 1
    parts = []
    for t, v in pairs:
        if t == 3:  # MIX_CHECK_ITEM_ID
            item_id = v
        elif t in (10, 15):  # COUNT / COUNT_GE
            qty = v
        elif t == 1:
            parts.append(ITEM_GROUP_FR.get(v, f"Groupe #{v}"))
        elif t == 4:
            parts.append(f"Rang {v}")
        elif t == 8:
            parts.append(f"+{v}")
        elif t == 18:
            parts.append(GRADE_FR.get(v, f"Qualité {v}"))
        elif t == 35:
            parts.append(f"Créature {CREATURE_TIER_FR.get(v, f'Rang {v}')}")
    if item_id is not None:
        it = items.get(item_id)
        nm = it["name"] if it and it["name"] else ""
        if not nm or nm.startswith("?") or "??" in nm:
            return None
        extra = f" ({', '.join(parts)})" if parts else ""
        return f"{qty} × {nm}{extra}" if qty > 1 else f"{nm}{extra}"
    if parts:
        lbl = " ".join(parts)
        return f"{qty} × {lbl}" if qty > 1 else lbl
    return None


def parse_combinations(items: dict[int, dict]) -> dict[str, list[dict]]:
    b = (RDB_DIR / "db_combineres.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    seen = set()
    by_cat = defaultdict(list)

    for i in range(cnt):
        rec = body[i * 436:(i + 1) * 436]
        vals = struct.unpack_from("<19i", rec, 0)
        cid, mtype = vals[0], vals[1]
        if mtype not in (601, 602):  # CREATE_ITEM, REPLACE_WITH
            continue
        mv = vals[2:8]
        sub_cnt = vals[8]
        out_id = mv[0]
        it = items.get(out_id)
        if not it or not it["name"] or it["name"].startswith(("?", "test", "Test", "DEV", "GM")) or "??" in it["name"]:
            continue
        rate = mv[2] if 0 < mv[2] <= 100 else 100
        out_qty = mv[1] if 1 <= mv[1] <= 999 else 1

        mats = []
        m_main = describe_material(vals[9:19:2], vals[10:19:2], items)
        if m_main:
            mats.append(m_main)
        valid = True
        for s_idx in range(min(sub_cnt, 9)):
            off = 76 + s_idx * 40
            st = struct.unpack_from("<5i", rec, off)
            sv = struct.unpack_from("<5i", rec, off + 20)
            if any(t == 3 for t in st):
                m_sub = describe_material(st, sv, items)
                if m_sub is None:
                    valid = False
                    break
                mats.append(m_sub)
            else:
                m_sub = describe_material(st, sv, items)
                if m_sub:
                    mats.append(m_sub)
        if not valid or not mats:
            continue

        out_label = f"{out_qty} × {it['name']}" if out_qty > 1 else it["name"]
        mats_str = " + ".join(mats)
        dedup_key = (out_label, rate, mats_str)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        grp = it["group"]
        nm_low = it["name"].lower()
        if "cube" in nm_low or "pierre" in nm_low or "poudre" in nm_low or "fragment" in nm_low or "cristal" in nm_low or "acier" in nm_low:
            cat = "Cubes, Pierres & Matériaux"
        elif grp in (1, 2, 3, 4, 5, 6, 8):
            cat = "Armes & Armures"
        elif grp in (7, 9, 10):
            cat = "Accessoires & Ceintures"
        elif grp in (11, 13):
            cat = "Cartes de Compétences & Créatures"
        else:
            cat = "Consommables & Autres"
        by_cat[cat].append({"result": out_label, "rate": rate, "mats": mats_str})

    for cat in by_cat:
        by_cat[cat].sort(key=lambda x: (x["result"], x["mats"]))
    return by_cat


def parse_decompose(items: dict[int, dict]) -> list[dict]:
    b = (RDB_DIR / "db_decompose.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    rows = []
    for i in range(cnt):
        vals = struct.unpack_from("<19i", body, i * 76)
        did, dtype, price = vals[0], vals[1], vals[2]
        rate, out_id, qmin, qmax = vals[3], vals[4], vals[5], vals[6]
        mat_pairs = [(t, v) for t, v in zip(vals[9::2], vals[10::2]) if t > 0]

        # Describe target item
        src_parts = []
        for t, v in mat_pairs:
            if t == 1:
                src_parts.append(ITEM_GROUP_FR.get(v, f"Groupe #{v}"))
            elif t == 3:
                nm = items.get(v, {}).get("name", f"Objet #{v}")
                src_parts.append(nm)
            elif t == 4:
                src_parts.append(f"Équipement Rang {v}")
            elif t == 18:
                src_parts.append(f"({GRADE_FR.get(v, f'Qualité {v}')})")
            elif t == 35:
                src_parts.append(f"({CREATURE_TIER_FR.get(v, f'Rang {v}')})")
        src_str = " ".join(src_parts) or f"Recette #{did}"

        # Describe output
        if out_id > 0 and out_id in items and items[out_id]["name"]:
            out_str = items[out_id]["name"]
        elif out_id == -3000942:
            out_str = "Poudre d'Acier / Acier (matériau d'équipement)"
        elif out_id == -3000944:
            out_str = "Matériau d'équipement éthéré"
        elif out_id == -3000391:
            out_str = "Matériau d'accessoire"
        elif -3002005 <= out_id <= -3002001:
            tier = abs(out_id) - 3002000
            out_str = f"Essence / Poudre d'âme de créature ({CREATURE_TIER_FR.get(tier, f'Rang {tier}')})"
        else:
            out_str = f"Matériau de démontage (#{abs(out_id)})"

        qty_str = f"{qmin}" if qmin == qmax else f"{qmin} à {qmax}"
        price_str = f"{price:,} Rupys".replace(",", " ") if price > 0 else "Gratuit"
        rows.append({
            "id": did,
            "src": src_str,
            "price": price_str,
            "rate": f"{rate}%",
            "out": out_str,
            "qty": qty_str,
        })
    return rows


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    items = load_items(str_fr)

    # 1. Enchantement de l'équipement (idempotent block)
    rates = parse_enhance_rates(items)
    effects = parse_enhance_effects(items)

    enh_lines = [
        "<!-- CATALOGUE_DEBUT -->",
        "== Taux de réussite d'enchantement (+1 à +20) ==",
        "Les taux ci-dessous correspondent aux chances de réussite par palier selon le type de cube utilisé.",
        "",
        '{| class="wikitable sortable" style="width:100%; font-size:90%;"',
        "! Type de cube !! +1 !! +2 !! +3 !! +4 !! +5 !! +6 !! +7 !! +8 !! +9 !! +10 !! +11 !! +12 !! +13 !! +14 !! +15 !! +16 !! +17 !! +18 !! +19 !! +20",
    ]
    for r in rates:
        cols = [fmt_pct(x) for x in r["pcts"][:20]]
        enh_lines.append("|-")
        enh_lines.append(f"| '''{r['label']}''' || " + " || ".join(f'style="text-align:center;" | {c}' for c in cols))
    enh_lines += [
        "|}",
        "",
        "== Gains cumulés d'enchantement (+5 à +25) par rang et type d'équipement ==",
        "Valeurs médianes cumulées de la statistique principale gagnée grâce à l'enchantement. Au-delà de '''+20''', les équipements de haut rang (notamment Rang 7) bénéficient d'une progression fortement accélérée jusqu'à '''+25'''.",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        "! Catégorie !! Rang !! Stat !! +5 !! +10 !! +15 !! +20 !! +21 !! +22 !! +23 !! +24 !! +25",
    ]
    for e in effects:
        enh_lines.append("|-")
        c21_25 = [fmt_num(e[k]) if e[k] is not None else "—" for k in ("m21", "m22", "m23", "m24", "m25")]
        enh_lines.append(
            f"| {e['cat']} || style=\"text-align:center;\" | R{e['rank']} || {e['stat']} "
            f"|| style=\"text-align:right;\" | +{fmt_num(e['m5'])} "
            f"|| style=\"text-align:right;\" | +{fmt_num(e['m10'])} "
            f"|| style=\"text-align:right;\" | +{fmt_num(e['m15'])} "
            f"|| style=\"text-align:right;\" | +{fmt_num(e['m20'])} "
            + " ".join(f'|| style="text-align:right;" | {("+" + c) if c != "—" else "—"}' for c in c21_25)
        )
    enh_lines += ["|}", "<!-- CATALOGUE_FIN -->"]
    (SUB_DIR / "Enchantement de l'équipement.wiki").write_text("\n".join(enh_lines) + "\n", encoding="utf-8")

    # 2. Améliorations hub (idempotent block)
    hub_lines = [
        "<!-- CATALOGUE_DEBUT -->",
        "=[[Combinaisons]]=",
        "",
        "=[[Démontage]]=",
        "<!-- CATALOGUE_FIN -->",
    ]
    (SUB_DIR / "Améliorations.wiki").write_text("\n".join(hub_lines) + "\n", encoding="utf-8")

    # 3. Combinaisons.wiki (standalone page)
    combos = parse_combinations(items)
    total_combos = sum(len(v) for v in combos.values())
    cat_order = [
        "Cubes, Pierres & Matériaux",
        "Armes & Armures",
        "Accessoires & Ceintures",
        "Cartes de Compétences & Créatures",
        "Consommables & Autres",
    ]
    comb_lines = [
        f"Cette page recense les '''{total_combos} recettes de combinaison''' disponibles dans la fenêtre de combinaison de Rappelz, classées par catégorie.",
        "",
        "Voir aussi : [[Améliorations]] | [[Enchantement de l'équipement]] | [[Démontage]]",
        "",
    ]
    for cat in cat_order:
        rows = combos.get(cat, [])
        if not rows:
            continue
        comb_lines += [
            f"== {cat} ({len(rows)}) ==",
            '{| class="wikitable sortable" style="width:100%;"',
            "! Résultat !! Taux !! Matériaux requis",
        ]
        for r in rows:
            comb_lines.append("|-")
            comb_lines.append(f"| '''{r['result']}''' || style=\"text-align:center;\" | {r['rate']}% || {r['mats']}")
        comb_lines += ["|}", ""]
    comb_lines.append("[[Catégorie:Améliorations]]")
    (OUT_DIR / "Combinaisons.wiki").write_text("\n".join(comb_lines) + "\n", encoding="utf-8")

    # 4. Démontage.wiki (standalone page)
    decomps = parse_decompose(items)
    dec_lines = [
        f"Le '''démontage''' permet de déconstruire des équipements, cartes de créatures ou matériaux afin de récupérer des composants d'artisanat. Cette page recense les '''{len(decomps)} formules de démontage''' disponibles.",
        "",
        "Voir aussi : [[Améliorations]] | [[Combinaisons]] | [[Enchantement de l'équipement]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        "! Objet démonté !! Coût !! Taux !! Résultat obtenu !! Quantité",
    ]
    for d in decomps:
        dec_lines.append("|-")
        dec_lines.append(
            f"| {d['src']} || style=\"text-align:right;\" | {d['price']} || style=\"text-align:center;\" | {d['rate']} || {d['out']} || style=\"text-align:center;\" | {d['qty']}"
        )
    dec_lines += ["|}", "", "[[Catégorie:Améliorations]]"]
    (OUT_DIR / "Démontage.wiki").write_text("\n".join(dec_lines) + "\n", encoding="utf-8")

    print(f"Generated Chantier 4 in {OUT_DIR}:")
    print(f"  - sous_pages/Enchantement de l'équipement.wiki ({len(rates)} courbes, {len(effects)} lignes +1..+25)")
    print(f"  - sous_pages/Améliorations.wiki (hub links)")
    print(f"  - Combinaisons.wiki ({total_combos} recettes)")
    print(f"  - Démontage.wiki ({len(decomps)} formules)")


if __name__ == "__main__":
    main()
