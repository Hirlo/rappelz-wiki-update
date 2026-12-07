#!/usr/bin/env python3
"""
Chantier 6: Parse db_item.rdb (2026-11-12) and db_itemeffectresource.rdb (2025-04-29)
to generate idempotent enrichment blocks for existing wiki pages:
  - output/consommables/sous_pages/Les Cartes de Boss.wiki
  - output/consommables/sous_pages/Les consommables.wiki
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

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
OUT_DIR = BASE_DIR / "output/consommables"
SUB_DIR = OUT_DIR / "sous_pages"

# Only strip real formatting tags (<br>, <#hex>, <size:...>, <b>, etc.), NOT stat brackets like <Force : +50>
HTML_TAG_RE = re.compile(r"</?(?:b|i|u|br|size|color|font|hcenter|vcenter|left|right|shadow|#[\da-fA-F]{6}|version:[^>]*)[^>]*>", re.I)
INTERNAL_TAG_RE = re.compile(r"<(?:EVENT|event|3 days|For MENA|permanent|Permanent|28day|15days|30days|Village Caché|compagnon|version:)[^>]*>", re.I)


def clean_name(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    return " ".join(s.split()).strip()


def clean_tooltip(s: str) -> str:
    s = s.replace("#@bitset_text@#", "").replace("@#auto_tooltip#@", "").replace("#@itemname@#", "")
    s = re.sub(r"<br\s*/?>", " / ", s, flags=re.I)
    s = HTML_TAG_RE.sub("", s)
    # Replace stat brackets like <Force : +50> with "Force : +50 — " so MediaWiki won't interpret <...> as HTML
    s = re.sub(r"<([^<>]+)>", r"\1 — ", s)
    s = re.sub(r"#@[^#]+@#", "", s)
    s = re.sub(r"\s*/\s*(?:/\s*)+", " / ", s)
    s = " ".join(s.split()).strip(" /—")
    return s


def norm_key(s: str) -> str:
    s = s.replace("œ", "oe").replace("Œ", "oe")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def fetch_existing_wikitext(title: str) -> str:
    url = "https://rappelzfrance.fandom.com/fr/api.php?" + urllib.parse.urlencode({
        "action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
        "titles": title, "format": "json",
    })
    req = urllib.request.Request(url, headers={"User-Agent": "RappelzWikiSync/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode("utf-8"))
    page = next(iter(data["query"]["pages"].values()))
    txt = page.get("revisions", [{}])[0].get("slots", {}).get("main", {}).get("*", "")
    return re.sub(r"<!-- CATALOGUE_DEBUT -->.*?<!-- CATALOGUE_FIN -->", "", txt, flags=re.S)


def load_item_effects(str_fr: dict[int, dict]) -> dict[int, list[str]]:
    b = (RDB_DIR / "db_itemeffectresource.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    effs = defaultdict(list)
    for i in range(cnt):
        rec = b[132 + i * 181:132 + (i + 1) * 181]
        eid, ord_id, tt_id = struct.unpack_from("<3i", rec, 0)
        tt = clean_tooltip(str_fr.get(tt_id, {}).get("value", ""))
        if tt:
            effs[eid].append(tt)
    return effs


def main():
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    effs = load_item_effects(str_fr)

    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]

    boss_cards = []
    collections_by_offset = {}
    consumables_seen = {}

    for i in range(cnt):
        rec = body[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls = struct.unpack_from("<5i", rec, 0)
        eff_id = struct.unpack_from("<i", rec, 184)[0]
        tt_id = struct.unpack_from("<i", rec, 260)[0]
        raw_nm = str_fr.get(name_id, {}).get("value", "")
        nm = clean_name(raw_nm)
        if not nm or nm.startswith(("?", "test", "Test", "DEV", "GM")) or "??" in nm:
            continue

        # 1. Boss cards (grp 140) and Collections (grp 150)
        if grp == 140 and code >= 307001 and not INTERNAL_TAG_RE.search(raw_nm):
            min_lv = struct.unpack_from("<i", rec, 48)[0]
            boss_cards.append({
                "code": code,
                "name": nm,
                "min_lv": min_lv,
                "lore": clean_tooltip(str_fr.get(tt_id, {}).get("value", "")),
                "effect": " / ".join(effs.get(eff_id, [])),
            })
        elif grp == 150 and code >= 307201 and not INTERNAL_TAG_RE.search(raw_nm):
            collections_by_offset[code - 200] = " — ".join(effs.get(eff_id, []))

        # 2. Combat & utility consumables (itype == 3, grp in (80, 99))
        if itype == 3 and grp in (80, 99) and not INTERNAL_TAG_RE.search(raw_nm):
            nm_low = nm.lower()
            # Filter to genuine combat/utility consumables (exclude loot boxes, event tickets, quest tokens)
            if any(skip in nm_low for skip in ("boîte", "coffre", "sac ", "pack", "ticket", "coupon", "jeton", "clé", "clef", "cadeau", "œuf", "boite", "lot ", "caisse")):
                continue
            if any(k in nm_low for k in ("potion de transformation",)):
                continue
            if any(k in nm_low for k in ("potion", "élixir", "elixir", "parchemin", "économiseur", "economiseur", "fiole", "breuvage", "nourriture", "pain", "viande", "poisson", "gâteau", "bénédiction", "benediction", "larme", "eau ", "jus ", "soupe", "curry", "bonbon")):
                tt = clean_tooltip(str_fr.get(tt_id, {}).get("value", ""))
                # Trim trailing weight info ("Poids : ...")
                tt = re.sub(r"\s*/?\s*Poids\s*:.*$", "", tt, flags=re.I).strip(" /")
                if not tt or len(tt) < 8:
                    continue
                if "économiseur" in nm_low or "economiseur" in nm_low or "miraculeuse" in nm_low or "bénédiction" in nm_low or "benediction" in nm_low:
                    cat = "Économiseurs & Boosts XP/Butin"
                elif "parchemin" in nm_low:
                    cat = "Parchemins"
                elif "potion" in nm_low or "élixir" in nm_low or "elixir" in nm_low or "fiole" in nm_low or "breuvage" in nm_low:
                    cat = "Potions & Élixirs"
                else:
                    cat = "Nourritures & Autres"
                key = nm.lower()
                if key not in consumables_seen or len(tt) > len(consumables_seen[key]["desc"]):
                    consumables_seen[key] = {"name": nm, "cat": cat, "desc": tt[:220]}

    # Filter Boss Cards missing from existing Les Cartes de Boss page
    existing_bc = fetch_existing_wikitext("Les Cartes de Boss")
    existing_bc_norm = norm_key(existing_bc)
    missing_bc = []
    for bc in sorted(boss_cards, key=lambda x: x["code"]):
        short = re.sub(r"^\[Carte(?:\s+de)?\s+Boss\]\s*", "", bc["name"], flags=re.I)
        # Check main boss name token
        tokens = [norm_key(t) for t in re.split(r"[:,]", short) if len(norm_key(t)) >= 3]
        if not tokens or not any(tok in existing_bc_norm for tok in tokens):
            bc["collection"] = collections_by_offset.get(bc["code"], "—")
            missing_bc.append(bc)

    NEW_BC_IMAGES = {
        307059: "Game_image_card_phenixchaotique_guerrier.png",
        307060: "Game_image_card_phenixchaotique_magicien.png",
        307061: "Game_image_card_phenixchaotique_invocateur.png",
        307062: "Game_image_card_necron.png",
        307063: "Game_image_card_saragon.png",
        307064: "Game_image_card_karmos.png",
        307065: "Game_image_card_vulcain.png",
    }
    bc_lines = [
        "<!-- CATALOGUE_DEBUT -->",
        "=Cartes de Boss récentes=",
        "",
    ]
    for bc in missing_bc:
        short = re.sub(r"^\[Carte(?:\s+de)?\s+Boss\]\s*", "", bc["name"], flags=re.I).strip()
        ancre = re.sub(r"[^A-Za-z0-9À-ÿ]+", "", short)
        eff_txt = bc["effect"] or bc["lore"] or "—"
        lv_str = str(bc["min_lv"]) if bc["min_lv"] > 0 else "?"
        img_name = NEW_BC_IMAGES.get(bc["code"])
        bc_lines.append(f"==Carte de {short}==")
        if img_name:
            bc_lines.append(f"[[Fichier:{img_name}|frameless|right|80px]]")
        bc_lines += [
            f"* Niveau requis pour porter la carte : {lv_str}",
            f"* Effet : {eff_txt}",
            "",
            f"{{{{ancre|{ancre}|}}}}",
            f"===[Collection] {short} ===",
            "* Quantité de cartes requises : ?",
            f"* Effet : {bc['collection']}",
            "",
        ]
    bc_lines.append("<!-- CATALOGUE_FIN -->")
    (SUB_DIR / "Les Cartes de Boss.wiki").write_text("\n".join(bc_lines) + "\n", encoding="utf-8")

    # Build consumables catalogue block for Les consommables
    by_cat = defaultdict(list)
    for c in consumables_seen.values():
        by_cat[c["cat"]].append(c)
    cat_order = [
        "Potions & Élixirs",
        "Économiseurs & Boosts XP/Butin",
        "Parchemins",
        "Nourritures & Autres",
    ]
    cons_lines = [
        "<!-- CATALOGUE_DEBUT -->",
        f"== Catalogue complet des consommables ({len(consumables_seen)}) ==",
        "Liste récapitulative des potions, élixirs, parchemins, économiseurs et nourritures disponibles en jeu.",
        "",
    ]
    for cat in cat_order:
        rows = sorted(by_cat.get(cat, []), key=lambda x: x["name"])
        if not rows:
            continue
        cons_lines += [
            f"=== {cat} ({len(rows)}) ===",
            '{| class="wikitable sortable" style="width:100%;"',
            "! Nom !! Effet / Description",
        ]
        for r in rows:
            cons_lines.append("|-")
            cons_lines.append(f"| '''{r['name']}''' || {r['desc']}")
        cons_lines += ["|}", ""]
    cons_lines.append("<!-- CATALOGUE_FIN -->")
    (SUB_DIR / "Les consommables.wiki").write_text("\n".join(cons_lines) + "\n", encoding="utf-8")

    print(f"Generated Chantier 6 in {SUB_DIR}:")
    print(f"  - Les Cartes de Boss.wiki ({len(missing_bc)} nouvelles cartes de boss)")
    for bc in missing_bc:
        print(f"      * {bc['name']} | Coll: {bc['collection']}")
    print(f"  - Les consommables.wiki ({len(consumables_seen)} consommables en {len(cat_order)} catégories)")


if __name__ == "__main__":
    main()
