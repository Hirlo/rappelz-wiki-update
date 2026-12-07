#!/usr/bin/env python3
"""
Generate a unified sortable table version of the complete "Les Cartes de Boss" page:
  - output/consommables/Les Cartes de Boss.wiki
  - extracted/boss_cards_sq/Icone_carte_boss_<slug>.png (61 uniform 48x48 square icons)

Preserves the intro, <imagemap>, and collection summary table at the top,
then renders all 54 existing boss cards + 7 new boss cards (61 total) in one
clean sortable table:
  Icone carrée + Nom (sans "Carte de") | Niveau requis | Effets (<br>) | Qté collection | Effet de la collection
"""

import io
import json
import re
import struct
import sys
import unicodedata
import urllib.parse
import urllib.request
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
OUT_PATH = BASE_DIR / "output/consommables/Les Cartes de Boss.wiki"
SQ_DIR = BASE_DIR / "extracted/boss_cards_sq"

NEW_BC_CODES = [307059, 307060, 307061, 307062, 307063, 307064, 307065]

# Direct mapping for existing cards whose wiki image was missing (codes 307045..307058)
EXISTING_307_BY_IMG = {
    "game_image_card_ent.png": 307045,
    "game_image_card_crueltula.png": 307046,
    "game_image_card_lion.png": 307047,
    "game_image_card_barga.png": 307048,
    "game_image_card_craken.png": 307049,
    "game_image_card_foretmalefique.png": 307050,
    "game_image_card_meurtriermalefique.png": 307051,
    "game_image_card_gargouilledepierre.png": 307052,
    "game_image_card_golemdemagma.png": 307053,
    "game_image_card_hagenfurieux.png": 307054,
    "game_image_card_reviacmaléfique.png": 307055,
    "game_image_card_chasseurtrollyeuxrouges.png": 307056,
    "game_image_card_squelettemalefique.png": 307058,
}


def strip_carte_prefix(name: str) -> str:
    s = name.strip()
    s = re.sub(r"^\[Carte(?:\s+de)?\s+Boss\]\s*", "", s, flags=re.I)
    s = re.sub(r"^Carte\s+(?:de\s+la\s+|de\s+l['’]|des\s+|du\s+|de\s+|d['’])", "", s, flags=re.I)
    return s.strip()


def make_slug(name: str) -> str:
    s = name.replace("œ", "oe").replace("Œ", "oe")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def split_effects_br(text: str) -> str:
    """Put <br> between each distinct effect / sentence without breaking abbreviations or PV/MP."""
    if not text:
        return "—"
    text = text.replace("\r\n", "\n")
    parts = []
    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        line = re.sub(r"^\*+\s*", "", line)
        line = re.sub(r"^Effets?\s*:\s*", "", line, flags=re.I).strip()
        if not line:
            continue
        # Split on " / " (spaces around slash), " — ", or full sentence end (word >= 4 chars + . or ! + space + capital)
        sub_parts = re.split(r"\s+/\s+|\s+—\s+|(?<=[a-zà-ÿ]{4}[.!])\s+(?=[A-ZÀ-Ý])", line)
        for sp in sub_parts:
            sp = sp.strip(" /—")
            if sp:
                parts.append(sp)
    return "<br>".join(parts) if parts else "—"


def make_square_png(raw: bytes, dst: Path, size: int = 48):
    img = Image.open(io.BytesIO(raw)).convert("RGBA")
    w, h = img.size
    if w != h:
        side = min(w, h)
        # Top-weighted crop so boss face/upper body stays centered
        x0 = (w - side) // 2
        y0 = max(0, min((h - side) // 6, h - side))
        img = img.crop((x0, y0, x0 + side, y0 + side))
    if img.size != (size, size):
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    img.save(dst, format="PNG")


def extract_from_data(entries: dict, fname: str) -> bytes | None:
    e = entries.get(fname.lower())
    if not e:
        return None
    with open(GAME_DIR / e["data_file"], "rb") as f:
        f.seek(e["offset"])
        raw = f.read(e["size"])
    if not (raw.startswith(b"\xff\xd8") or raw.startswith(b"\x89PNG")):
        raw = p01.xor_decode(raw)
    return raw


def download_wiki_file(wiki_fname: str) -> bytes | None:
    ua = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    try:
        url = "https://rappelzfrance.fandom.com/fr/api.php?" + urllib.parse.urlencode({
            "action": "query", "titles": f"File:{wiki_fname}",
            "prop": "imageinfo", "iiprop": "url", "format": "json",
        })
        req = urllib.request.Request(url, headers={"User-Agent": ua})
        data = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
        page = next(iter(data["query"]["pages"].values()))
        ii = page.get("imageinfo")
        if not ii:
            return None
        img_url = ii[0]["url"]
        return urllib.request.urlopen(urllib.request.Request(img_url, headers={"User-Agent": ua, "Referer": "https://rappelzfrance.fandom.com/"}), timeout=20).read()
    except Exception as ex:
        print(f"  [WARN] download failed for {wiki_fname}: {ex}")
        return None


def parse_existing_cards(txt: str) -> tuple[str, list[dict], list[str]]:
    txt = re.sub(r"<!-- CATALOGUE_DEBUT -->.*?<!-- CATALOGUE_FIN -->", "", txt, flags=re.S)
    cats = re.findall(r"\[\[Catégorie:[^\]]+\]\]", txt)
    txt_no_cats = re.sub(r"\[\[Catégorie:[^\]]+\]\]", "", txt)

    m_first = re.search(r"^==[^=]+==\s*$", txt_no_cats, re.M)
    assert m_first, "Could not find first ==...== section"
    intro = txt_no_cats[:m_first.start()].rstrip()
    body = txt_no_cats[m_first.start():]
    body = re.sub(r"^=[^=\n][^=\n]*=\s*$", "", body, flags=re.M)
    chunks = re.split(r"(?m)^==([^=]+)==\s*$", body)

    cards = []
    for idx in range(1, len(chunks), 2):
        raw_title = chunks[idx].strip()
        sec = chunks[idx + 1] if idx + 1 < len(chunks) else ""
        if not raw_title:
            continue
        name = strip_carte_prefix(raw_title)

        m_coll = re.search(r"^===\s*\[Collection\][^=]*===\s*$", sec, re.M | re.I)
        card_part = sec[:m_coll.start()] if m_coll else sec
        coll_part = sec[m_coll.end():] if m_coll else ""

        anchors = re.findall(r"\{\{ancre\|[^}]+\}\}", sec, re.I)
        card_part_clean = re.sub(r"\{\{ancre\|[^}]+\}\}", "", card_part, flags=re.I)

        m_img = re.search(r"\[\[(?:Fichier|File|Image):([^|\]]+)", card_part_clean, re.I)
        img_file = m_img.group(1).strip() if m_img else ""
        card_part_clean = re.sub(r"\[\[(?:Fichier|File|Image):[^\]]+\]\]", "", card_part_clean, flags=re.I)

        m_lv = re.search(r"Niveau\s+requis[^:]*:\s*([^\n]+)", card_part_clean, re.I)
        level = m_lv.group(1).strip() if m_lv else "?"

        eff_lines = []
        for ln in card_part_clean.splitlines():
            s = ln.strip()
            if not s or re.match(r"^\*?\s*(?:Niveau\s+requis|S['’]obtient\s+sur)", s, re.I):
                continue
            eff_lines.append(s)
        effects_br = split_effects_br("\n".join(eff_lines))

        m_qty = re.search(r"Quantit[ée]\s+de\s+cartes\s+requises\s*:\s*([^\n]+)", coll_part, re.I)
        coll_qty = m_qty.group(1).strip() if m_qty else "—"

        coll_eff_lines = []
        for ln in coll_part.splitlines():
            s = ln.strip()
            if not s or re.match(r"^\*?\s*Quantit[ée]", s, re.I) or re.match(r"\{\{ancre\|", s, re.I):
                continue
            coll_eff_lines.append(s)
        coll_eff_br = split_effects_br("\n".join(coll_eff_lines))

        code_307 = None
        if "chasseur de trolls cruels" in name.lower():
            code_307 = 307057
        elif img_file.lower().replace(" ", "_") in EXISTING_307_BY_IMG:
            code_307 = EXISTING_307_BY_IMG[img_file.lower().replace(" ", "_")]

        cards.append({
            "name": name,
            "orig_img": img_file,
            "code_307": code_307,
            "anchors": "".join(anchors),
            "level": level,
            "effects": effects_br,
            "coll_qty": coll_qty,
            "coll_eff": coll_eff_br,
        })
    return intro, cards, cats


def load_new_cards() -> list[dict]:
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    effs = p18.load_item_effects(str_fr)
    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]

    collections = {}
    raw_cards = []
    for i in range(cnt):
        rec = body[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls = struct.unpack_from("<5i", rec, 0)
        eff_id = struct.unpack_from("<i", rec, 184)[0]
        min_lv = struct.unpack_from("<i", rec, 48)[0]
        raw_nm = str_fr.get(name_id, {}).get("value", "")
        nm = p18.clean_name(raw_nm)
        if grp == 140 and code in NEW_BC_CODES:
            raw_cards.append((code, nm, min_lv, " / ".join(effs.get(eff_id, []))))
        elif grp == 150 and (code - 200) in NEW_BC_CODES:
            collections[code - 200] = " / ".join(effs.get(eff_id, []))

    out = []
    for code, nm, min_lv, eff_txt in sorted(raw_cards):
        short = strip_carte_prefix(nm)
        ancre = re.sub(r"[^A-Za-z0-9À-ÿ]+", "", short)
        coll_raw = collections.get(code, "—")
        coll_br = split_effects_br(coll_raw.replace(", ", " / "))
        out.append({
            "name": short,
            "orig_img": "",
            "code_307": code,
            "anchors": f"{{{{ancre|{ancre}|}}}}",
            "level": str(min_lv) if min_lv > 0 else "?",
            "effects": split_effects_br(eff_txt),
            "coll_qty": "?",
            "coll_eff": coll_br,
        })
    return out


def main():
    SQ_DIR.mkdir(parents=True, exist_ok=True)
    entries = {e["name"].lower(): e for e in p01.parse_data000((GAME_DIR / "data.000").read_bytes())}

    url = "https://rappelzfrance.fandom.com/fr/api.php?" + urllib.parse.urlencode({
        "action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
        "titles": "Les Cartes de Boss", "format": "json",
    })
    req = urllib.request.Request(url, headers={"User-Agent": "RappelzWikiSync/1.0"})
    txt = next(iter(json.loads(urllib.request.urlopen(req, timeout=15).read())["query"]["pages"].values()))["revisions"][0]["slots"]["main"]["*"]

    intro, existing_cards, cats = parse_existing_cards(txt)
    new_cards = load_new_cards()
    all_cards = existing_cards + new_cards

    # Generate uniform 48x48 square PNG for every single boss card
    ok_imgs = 0
    for c in all_cards:
        slug = make_slug(c["name"])
        sq_name = f"Icone_carte_boss_{slug}.png"
        dst = SQ_DIR / sq_name
        raw = None
        if c["code_307"]:
            raw = extract_from_data(entries, f"icon_card_creature_{c['code_307']}.jpg")
        if raw is None and c["orig_img"]:
            raw = extract_from_data(entries, c["orig_img"].replace(" ", "_"))
        if raw is None and c["orig_img"]:
            raw = download_wiki_file(c["orig_img"])
        if raw:
            make_square_png(raw, dst, size=48)
            c["sq_img"] = sq_name
            ok_imgs += 1
        else:
            c["sq_img"] = c["orig_img"]
            print(f"  [WARN] No image found for {c['name']} (orig={c['orig_img']!r})")

    lines = [
        intro,
        "",
        f"== Liste des cartes de Boss ({len(all_cards)}) ==",
        '{| class="wikitable sortable" style="width:100%;"',
        '! style="width:15%;" | Carte !! style="width:6%;" | Niv. !! style="width:44%;" | Effets !! style="width:8%;" | Qté coll. !! style="width:27%;" | Effet de la collection',
    ]
    for c in all_cards:
        img_part = f"[[Fichier:{c['sq_img']}|frameless|48px]]<br>" if c["sq_img"] else ""
        name_cell = f"{c['anchors']}{img_part}'''{c['name']}'''"
        m_num = re.search(r"\d+", c["level"])
        lv_sort = f'data-sort-value="{m_num.group(0)}" ' if m_num else ""
        lines.append("|-")
        lines.append(
            f'| style="text-align:center;" | {name_cell} '
            f'|| {lv_sort}style="text-align:center;" | {c["level"]} '
            f'|| {c["effects"]} '
            f'|| style="text-align:center;" | {c["coll_qty"]} '
            f'|| {c["coll_eff"]}'
        )
    lines.append("|}")
    lines += ["", *(sorted(set(cats)) if cats else ["[[Catégorie:Équipements]]"])]

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {OUT_PATH}: {len(all_cards)} cards, {ok_imgs}/{len(all_cards)} square 48x48 icons in {SQ_DIR}")


if __name__ == "__main__":
    main()
