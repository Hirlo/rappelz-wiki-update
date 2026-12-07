#!/usr/bin/env python3
"""
Chantier 5: Parse db_titleresource.rdb (341 titles) and compare against the existing
Titres page on Wiki Rappelz France to generate an idempotent block
(output/titres/sous_pages/Titres.wiki) adding all missing titles in the exact
existing table format, plus a full reference table (output/titres/Liste complète des titres.wiki).
"""

import json
import re
import struct
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
p02 = import_module("02_parse_rdb")
p15 = import_module("15_generate_equipment")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
OUT_DIR = BASE_DIR / "output/titres"
SUB_DIR = OUT_DIR / "sous_pages"
TAG_RE = re.compile(r"<[^>]+>")


def clean_str(s: str) -> str:
    s = TAG_RE.sub("", s)
    s = s.replace("\xa0", " ")
    return " ".join(s.split()).strip()


def norm_key(s: str) -> str:
    s = s.replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae").replace("Æ", "ae")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def fmt_stat(val: float) -> str:
    if abs(val) < 1e-4:
        return ""
    iv = int(round(val))
    return str(iv) if abs(val - iv) < 1e-2 else f"{val:.1f}"


def fetch_existing_titres_wikitext() -> str:
    url = "https://rappelzfrance.fandom.com/fr/api.php?" + urllib.parse.urlencode({
        "action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
        "titles": "Titres", "format": "json",
    })
    req = urllib.request.Request(url, headers={"User-Agent": "RappelzWikiSync/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode("utf-8"))
    page = next(iter(data["query"]["pages"].values()))
    txt = page.get("revisions", [{}])[0].get("slots", {}).get("main", {}).get("*", "")
    # Strip any previously appended CATALOGUE block before comparing
    txt = re.sub(r"<!-- CATALOGUE_DEBUT -->.*?<!-- CATALOGUE_FIN -->", "", txt, flags=re.S)
    return txt


def parse_titles(str_fr: dict[int, dict]) -> list[dict]:
    b = (RDB_DIR / "db_titleresource.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    fmt = "<4ib8h8f8f2iB2i"
    assert struct.calcsize(fmt) == 114
    titles = []
    for i in range(cnt):
        vals = struct.unpack_from(fmt, b, 132 + i * 114)
        tid, name_id, tt_id, st_id, rate = vals[:5]
        ot, ov1, ov2 = vals[5:13], vals[13:21], vals[21:29]
        eff_id, lflag, is_per, bper, eper = vals[29:34]
        if lflag != 0 and not (lflag & (1 << 7)):
            continue
        name = clean_str(str_fr.get(name_id, {}).get("value", ""))
        cond = clean_str(str_fr.get(tt_id, {}).get("value", ""))
        if not name or name.startswith("?") or "??" in name:
            continue

        # Extract the 7 base stats (bits 0..6) for flat opt_type 96, and other bonuses
        base = [0.0] * 7  # For, Vit, Agi, Dex, Int, Sag, Chance
        extras = []
        for t, v1, v2 in zip(ot, ov1, ov2):
            if t == 96 and v1 > 0 and abs(v2) > 1e-4:
                mask = int(round(v1))
                for bit_i in range(7):
                    if mask & (1 << bit_i):
                        base[bit_i] += v2
                rem_mask = mask & ~127
                if rem_mask:
                    lbl = p15.decode_bitmask(rem_mask, p15.BITMASK_FR)
                    sign = "+" if v2 > 0 else ""
                    extras.append(f"{lbl} {sign}{p15.fmt_num(v2)}")
            elif t == 98 and v1 > 0 and abs(v2) > 1e-4:
                mask = int(round(v1))
                pct = v2 * 100.0 if abs(v2) < 5 else v2
                lbl = p15.decode_bitmask(mask, p15.BITMASK_FR)
                sign = "+" if pct > 0 else ""
                extras.append(f"{lbl} {sign}{p15.fmt_num(pct)}%")

        titles.append({
            "id": tid,
            "name": name,
            "cond": cond or "—",
            "base": base,
            "bonus": ", ".join(extras),
        })
    return titles


def build_table(rows: list[dict]) -> list[str]:
    lines = [
        '{| border="0" cellpadding="1" cellspacing="1" class="article-table sortable" style="width:100%;"',
        '! scope="col" | Titre',
        '! scope="col" | Condition d\'acquisition',
        '! scope="col" | For',
        '! scope="col" | Vit',
        '! scope="col" | Agi',
        '! scope="col" | Dex',
        '! scope="col" | Int',
        '! scope="col" | Sag',
        '! scope="col" | Chance',
        '! scope="col" | Bonus',
    ]
    for r in rows:
        b = [fmt_stat(x) for x in r["base"]]
        lines.append("|-")
        lines.append(
            f"| {r['name']} || {r['cond']} "
            f"|| {b[0]} || {b[1]} || {b[2]} || {b[3]} || {b[4]} || {b[5]} || {b[6]} "
            f"|| {r['bonus']}"
        )
    lines.append("|}")
    return lines


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    titles = parse_titles(str_fr)

    existing_txt = fetch_existing_titres_wikitext()
    existing_norm = norm_key(existing_txt)
    missing = [t for t in titles if norm_key(t["name"]) not in existing_norm]

    # 1. Idempotent block for existing Titres page (only missing titles!)
    sub_lines = [
        "<!-- CATALOGUE_DEBUT -->",
        f"== Titres complémentaires ({len(missing)}) ==",
        "Les titres suivants complètent la liste ci-dessus (Devildom, créatures épiques, temps de jeu et événements).",
        "",
    ] + build_table(missing) + ["<!-- CATALOGUE_FIN -->"]
    (SUB_DIR / "Titres.wiki").write_text("\n".join(sub_lines) + "\n", encoding="utf-8")

    # 2. Full reference table (optional standalone)
    full_lines = [
        f"Cette page recense l'ensemble des '''{len(titles)} titres''' du jeu avec leurs conditions d'obtention et bonus de statistiques.",
        "",
        "Voir aussi : [[Titres]]",
        "",
    ] + build_table(titles) + ["", "[[Catégorie:Personnage]]"]
    (OUT_DIR / "Liste complète des titres.wiki").write_text("\n".join(full_lines) + "\n", encoding="utf-8")

    print(f"Parsed {len(titles)} FR titles; {len(missing)} missing from existing Titres page:")
    for m in missing:
        print(f"  - {m['name']} ({m['cond'][:60]})")


if __name__ == "__main__":
    main()
