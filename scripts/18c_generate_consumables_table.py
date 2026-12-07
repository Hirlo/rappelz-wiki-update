#!/usr/bin/env python3
"""
Generate the unified table version of "Les consommables" with icons, required level,
duration, and multi-line effects (<br>):
  - output/consommables/Les consommables.wiki
  - extracted/consumable_icons/<icon>.png (deduplicated official game icons)
"""

import io
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
p01 = import_module("01_extract_data_index")
p02 = import_module("02_parse_rdb")
p18 = import_module("18_generate_boss_cards_consumables")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
GAME_DIR = Path("/data2/Rappelz/Rappelz_FR")
OUT_PATH = BASE_DIR / "output/consommables/Les consommables.wiki"
ICON_DIR = BASE_DIR / "extracted/consumable_icons"

DURATION_RE = re.compile(
    r"(?:pendant|dur[ée]e\s*:?)\s*(\d+)\s*(secondes?|sec\.?|s\b|minutes?|min\.?|heures?|h\b|jours?|j\b)",
    re.I,
)


def load_item_refs() -> list[str]:
    b = (RDB_DIR / "db_item.ref").read_bytes()
    cnt, rec_sz = struct.unpack_from("<2I", b, 0)
    assert 8 + cnt * rec_sz == len(b)
    return [b[8 + i * rec_sz:8 + (i + 1) * rec_sz].split(b"\x00", 1)[0].decode("ascii", "ignore") for i in range(cnt)]


def fmt_duration(state_time: int, tooltip: str) -> str:
    if state_time > 0:
        if state_time >= 86400 and state_time % 86400 == 0:
            d = state_time // 86400
            return f"{d} j"
        if state_time >= 3600 and state_time % 3600 == 0:
            return f"{state_time // 3600} h"
        if state_time >= 60 and state_time % 60 == 0:
            return f"{state_time // 60} min"
        return f"{state_time} s"
    m = DURATION_RE.search(tooltip)
    if m:
        num, unit = m.group(1), m.group(2).lower()
        if unit.startswith("j"):
            return f"{num} j"
        if unit.startswith("h"):
            return f"{num} h"
        if unit.startswith("m"):
            return f"{num} min"
        return f"{num} s"
    return "—"


def format_effect_br(raw_tt: str) -> str:
    s = raw_tt.replace("#@bitset_text@#", "").replace("@#auto_tooltip#@", "").replace("#@itemname@#", "").replace('\\"', '"')
    # Remove trailing weight line
    s = re.sub(r"<br\s*/?>\s*(?:<[^>]+>)*\s*Poids\s*:.*$", "", s, flags=re.I | re.S)
    # Split on <br>
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = p18.HTML_TAG_RE.sub("", s)
    s = re.sub(r"<([^<>]+)>", r"\1", s)
    s = re.sub(r"#@[^#]+@#", "", s)
    parts = []
    for ln in s.splitlines():
        ln = " ".join(ln.split()).strip(" /—")
        if not ln or re.match(r"^(?:Poids\s*:|Consommable(?:\s*-\s*.*)?|Objet)$", ln, re.I):
            continue
        # Split distinct sentences (word >= 4 chars + . or ! + space + capital)
        for sp in re.split(r"(?<=[a-zà-ÿ]{4}[.!])\s+(?=[A-ZÀ-Ý])", ln):
            sp = sp.strip()
            if sp:
                parts.append(sp)
    return "<br>".join(parts) if parts else "—"


def extract_icon_png(entries: dict, icon_stem: str, dst: Path) -> bool:
    if dst.exists():
        return True
    for ext in (".jpg", ".png", ".tga", ".dds"):
        e = entries.get((icon_stem + ext).lower())
        if e:
            with open(GAME_DIR / e["data_file"], "rb") as f:
                f.seek(e["offset"])
                raw = f.read(e["size"])
            if not (raw.startswith(b"\xff\xd8") or raw.startswith(b"\x89PNG")):
                raw = p01.xor_decode(raw)
            try:
                img = Image.open(io.BytesIO(raw)).convert("RGBA")
                img.save(dst, format="PNG")
                return True
            except Exception:
                continue
    return False


def main():
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    refs = load_item_refs()
    entries = {e["name"].lower(): e for e in p01.parse_data000((GAME_DIR / "data.000").read_bytes())}

    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]

    consumables_seen = {}
    for i in range(cnt):
        rec = body[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls = struct.unpack_from("<5i", rec, 0)
        if itype != 3 or grp not in (80, 99):
            continue
        raw_nm = str_fr.get(name_id, {}).get("value", "")
        if p18.INTERNAL_TAG_RE.search(raw_nm):
            continue
        nm = p18.clean_name(raw_nm)
        if not nm or nm.startswith(("?", "test", "Test", "DEV", "GM")) or "??" in nm:
            continue
        nm_low = nm.lower()
        if any(skip in nm_low for skip in ("boîte", "coffre", "sac ", "pack", "ticket", "coupon", "jeton", "clé", "clef", "cadeau", "œuf", "boite", "lot ", "caisse", "potion de transformation")):
            continue
        if not any(k in nm_low for k in ("potion", "élixir", "elixir", "parchemin", "économiseur", "economiseur", "fiole", "breuvage", "nourriture", "pain", "viande", "poisson", "gâteau", "bénédiction", "benediction", "larme", "eau ", "jus ", "soupe", "curry", "bonbon")):
            continue

        min_lv = struct.unpack_from("<i", rec, 48)[0]
        state_time = struct.unpack_from("<i", rec, 204)[0]
        icon_idx = struct.unpack_from("<H", rec, 258)[0]
        tt_id = struct.unpack_from("<i", rec, 260)[0]
        raw_tt = str_fr.get(tt_id, {}).get("value", "")
        eff_br = format_effect_br(raw_tt)
        if eff_br == "—" or len(eff_br) < 8:
            continue

        icon_stem = refs[icon_idx] if 0 < icon_idx < len(refs) else ""
        dur = fmt_duration(state_time, eff_br)

        if "économiseur" in nm_low or "economiseur" in nm_low or "miraculeuse" in nm_low or "bénédiction" in nm_low or "benediction" in nm_low:
            cat = "Économiseurs & Boosts XP/Butin"
        elif "parchemin" in nm_low:
            cat = "Parchemins"
        elif "potion" in nm_low or "élixir" in nm_low or "elixir" in nm_low or "fiole" in nm_low or "breuvage" in nm_low:
            cat = "Potions & Élixirs"
        else:
            cat = "Nourritures & Autres"

        key = nm_low
        if key not in consumables_seen or len(eff_br) > len(consumables_seen[key]["effect"]):
            consumables_seen[key] = {
                "name": nm,
                "cat": cat,
                "min_lv": min_lv,
                "dur": dur,
                "effect": eff_br,
                "icon_stem": icon_stem,
            }

    # Extract unique icons
    unique_stems = sorted({c["icon_stem"] for c in consumables_seen.values() if c["icon_stem"]})
    extracted_ok = set()
    for stem in unique_stems:
        fname = f"Icone_cons_{stem.lower()}.png"
        if extract_icon_png(entries, stem, ICON_DIR / fname):
            extracted_ok.add(stem)

    by_cat = defaultdict(list)
    for c in consumables_seen.values():
        by_cat[c["cat"]].append(c)

    cat_order = [
        "Potions & Élixirs",
        "Économiseurs & Boosts XP/Butin",
        "Parchemins",
        "Nourritures & Autres",
    ]
    lines = [
        "== Présentation ==",
        f"Les '''consommables''' permettent de restaurer des PV/MP, d'augmenter temporairement les statistiques du personnage ou de ses créatures, ou d'accélérer la progression. Cette page recense les '''{len(consumables_seen)} consommables''' principaux du jeu.",
        "",
        "Voir aussi : [[Équipements]] | [[Améliorations]] | [[Les Cartes de Boss]]",
        "",
    ]
    for cat in cat_order:
        rows = sorted(by_cat.get(cat, []), key=lambda x: (x["min_lv"], x["name"]))
        if not rows:
            continue
        lines += [
            f"== {cat} ({len(rows)}) ==",
            '{| class="wikitable sortable" style="width:100%;"',
            '! style="width:5%;" | Icône !! style="width:24%;" | Nom !! style="width:8%;" | Niv. requis !! style="width:10%;" | Durée !! style="width:53%;" | Effet',
        ]
        for r in rows:
            if r["icon_stem"] in extracted_ok:
                ico = f"[[Fichier:Icone_cons_{r['icon_stem'].lower()}.png|frameless|34px]]"
            else:
                ico = "—"
            lv_str = str(r["min_lv"]) if r["min_lv"] > 0 else "1"
            lines.append("|-")
            lines.append(
                f'| style="text-align:center;" | {ico} '
                f'|| \'\'\'{r["name"]}\'\'\' '
                f'|| data-sort-value="{r["min_lv"]}" style="text-align:center;" | {lv_str} '
                f'|| style="text-align:center;" | {r["dur"]} '
                f'|| {r["effect"]}'
            )
        lines += ["|}", ""]
    lines.append("[[Catégorie:Consommables]]")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {OUT_PATH}: {len(consumables_seen)} consommables, {len(extracted_ok)}/{len(unique_stems)} icônes uniques dans {ICON_DIR}")


if __name__ == "__main__":
    main()
