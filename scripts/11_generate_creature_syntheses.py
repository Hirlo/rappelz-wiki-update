#!/usr/bin/env python3
"""
Generate comprehensive creature skill synthesis pages for Wiki Rappelz France:
  1. output/creatures/syntheses/Liste des Unités de Familiers.wiki
  2. output/creatures/syntheses/Liste des Compétences de Ceinture.wiki
  3. output/creatures/syntheses/Index des Compétences de Familiers.wiki
"""

import io
import json
import re
import struct
import sys
import unicodedata
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
p01 = import_module("01_extract_data_index")

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RDB_DIR = BASE_DIR / "extracted/rdb"
GAME_DIR = Path("/data2/Rappelz/Rappelz_FR")
ICONS_DIR = BASE_DIR / "extracted/icons"
CREATURES_DIR = BASE_DIR / "output/creatures/competences"
OUT_DIR = BASE_DIR / "output/creatures/syntheses"
TAG_RE = re.compile(r"<[^>]+>")


def icon_filename(page: str) -> str:
    # Matches 08_extract_icons.py safe_filename() where ':' is replaced by '_'
    return re.sub(r'[\\/*?:"<>|]', "_", page).strip() + ".png"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("'", " ").replace("’", " ").replace("-", " ")
    return " ".join(s.split())


def wiki_page_title(name_fr: str) -> str:
    # Matches 07_generate_creature_skills.py safe_filename() (avoids reserved Carte: namespace)
    name = re.sub(r"^Carte\s*:\s*", "Carte ", name_fr, flags=re.IGNORECASE)
    return re.sub(r'[\\/*?"<>|]', "_", name).strip()


def clean_tooltip(s: str) -> str:
    s = TAG_RE.sub("", s)
    if "#@detail@#" in s:
        s = s.split("#@detail@#", 1)[1]
    s = re.sub(r"#@[^#]+@#", " ", s)
    return " ".join(s.split()).strip()


def fmt_sec(cs: int) -> str:
    if cs <= 0:
        return "Instantané"
    sec = cs / 100.0
    if sec >= 60 and sec % 60 == 0:
        return f"{int(sec // 60)} min"
    if sec == int(sec):
        return f"{int(sec)} s"
    return f"{sec:.1f} s"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    trees = json.loads((DATA_DIR / "skilltrees.json").read_text(encoding="utf-8"))
    skill_by_id = {s["id"]: s for s in skills}

    # Gather all creature skills from creature trees (>= 1000) AND db_summonrandomskill.rdb
    max_lv_by_sid: dict[int, int] = {}
    for tid_s, entries in trees.items():
        if int(tid_s) < 1000:
            continue
        for e in entries:
            sid = e["skill_id"]
            if sid in skill_by_id and skill_by_id[sid]["is_valid"] == 1 and skill_by_id[sid]["name_fr"]:
                max_lv_by_sid[sid] = max(max_lv_by_sid.get(sid, 1), e["max_skill_lv"])

    rand_path = RDB_DIR / "db_summonrandomskill.rdb"
    if rand_path.exists():
        rb = rand_path.read_bytes()
        rcnt = struct.unpack_from("<I", rb, 128)[0]
        for i in range(rcnt):
            vals = struct.unpack_from("<17i", rb, 132 + i * 68)
            scnt = vals[1]
            for sid in vals[2:2 + min(scnt, 15)]:
                if sid > 0 and sid in skill_by_id and skill_by_id[sid]["is_valid"] == 1 and skill_by_id[sid]["name_fr"]:
                    if sid not in max_lv_by_sid:
                        nm = skill_by_id[sid]["name_fr"]
                        max_lv_by_sid[sid] = 15 if nm.startswith("Unité") else (5 if re.match(r"^Carte\s*:", nm, re.I) else 10)

    # Deduplicate by normalized French name (keep highest max_lv)
    by_name: dict[str, tuple[dict, int]] = {}
    for sid, mlv in sorted(max_lv_by_sid.items()):
        s = skill_by_id[sid]
        n = norm(s["name_fr"])
        if n not in by_name or mlv > by_name[n][1]:
            by_name[n] = (s, mlv)

    all_creature_skills = sorted(by_name.values(), key=lambda x: x[0]["name_fr"])

    # Ensure every creature skill icon is extracted in extracted/icons/
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    data_entries = None
    newly_extracted = 0
    for s, _ in all_creature_skills:
        page = wiki_page_title(s["name_fr"])
        ico_fn = icon_filename(page)
        dst = ICONS_DIR / ico_fn
        if dst.exists():
            continue
        raw_icon = (s.get("icon_file") or "").strip()
        if not raw_icon:
            continue
        if data_entries is None:
            data_entries = {e["name"].lower(): e for e in p01.parse_data000((GAME_DIR / "data.000").read_bytes())}
        stem = Path(raw_icon).stem.lower()
        for ext in (".jpg", ".png", ".tga", ".dds"):
            ent = data_entries.get(stem + ext)
            if ent:
                with open(GAME_DIR / ent["data_file"], "rb") as f:
                    f.seek(ent["offset"])
                    raw = f.read(ent["size"])
                if not (raw.startswith(b"\xff\xd8") or raw.startswith(b"\x89PNG")):
                    raw = p01.xor_decode(raw)
                try:
                    Image.open(io.BytesIO(raw)).convert("RGBA").save(dst, format="PNG")
                    newly_extracted += 1
                    break
                except Exception:
                    pass
    if newly_extracted:
        print(f"Extracted {newly_extracted} newly needed creature skill icons into {ICONS_DIR}")

    def ico_cell(page: str) -> str:
        fn = icon_filename(page)
        return f"[[Fichier:{fn}|32px|link={page}]]" if (ICONS_DIR / fn).exists() else "—"

    def is_unite(s: dict, mlv: int) -> bool:
        return s["name_fr"].startswith("Unité") and mlv > 1 and s["delay_cast_cs"] > 0

    # 1. Liste des Unités de Familiers
    unites = [(s, mlv) for s, mlv in all_creature_skills if is_unite(s, mlv)]
    lines = [
        "Cette page recense l'ensemble des '''Unités de familiers''' (familiers classiques, uniques, épiques, reliques et esprits) de Rappelz.",
        "",
        "Voir aussi : [[Unités : Reliques et Esprits]] | [[Skill de famille]] | [[Liste des Compétences de Ceinture]]",
        "",
        '{| class="wikitable sortable" style="width:100%"',
        "! Icône !! Compétence !! Niv. Max !! Incantation !! Recharge !! Description",
    ]
    for s, mlv in unites:
        page = wiki_page_title(s["name_fr"])
        desc = clean_tooltip(s["tooltip_fr"])
        lines += [
            "|-",
            f"| {ico_cell(page)} || [[{page}]] || {mlv} || {fmt_sec(s['delay_cast_cs'])} || {fmt_sec(s['delay_cooltime_cs'])} || {desc}",
        ]
    lines += [
        "|}",
        "",
        "[[Catégorie:Créatures]]",
        "[[Catégorie:Compétence]]",
    ]
    (OUT_DIR / "Liste des Unités de Familiers.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 2. Liste des Compétences de Ceinture (Cartes)
    cartes = [(s, mlv) for s, mlv in all_creature_skills if re.match(r"^Carte\s*:", s["name_fr"], re.IGNORECASE)]
    lines = [
        "Cette page recense l'ensemble des '''compétences de ceinture (Cartes de familiers)''' débloquées aux niveaux 40 et 90 par les créatures.",
        "",
        "Voir aussi : [[Ceintures]] | [[Liste des Unités de Familiers]] | [[Index des Compétences de Familiers]]",
        "",
        '{| class="wikitable sortable" style="width:100%"',
        "! Icône !! Compétence !! Niv. Max !! Description",
    ]
    for s, mlv in cartes:
        page = wiki_page_title(s["name_fr"])
        desc = clean_tooltip(s["tooltip_fr"])
        lines += [
            "|-",
            f"| {ico_cell(page)} || [[{page}]] || {mlv} || {desc}",
        ]
    lines += [
        "|}",
        "",
        "[[Catégorie:Créatures]]",
        "[[Catégorie:Compétence]]",
    ]
    (OUT_DIR / "Liste des Compétences de Ceinture.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 3. Index complet des Compétences de Familiers (Actives & Passives hors Unités/Cartes)
    actives = [(s, mlv) for s, mlv in all_creature_skills if s["is_active"] and not is_unite(s, mlv) and not re.match(r"^Carte\s*:", s["name_fr"], re.IGNORECASE)]
    passives = [(s, mlv) for s, mlv in all_creature_skills if not s["is_active"] and not is_unite(s, mlv) and not re.match(r"^Carte\s*:", s["name_fr"], re.IGNORECASE)]
    lines = [
        f"Index complet des '''{len(all_creature_skills)} compétences de familiers''' de Rappelz.",
        "",
        "* [[Liste des Unités de Familiers]] ({} unités)".format(len(unites)),
        "* [[Liste des Compétences de Ceinture]] ({} compétences de ceinture)".format(len(cartes)),
        "* [[Skill de famille]] (compétences raciales niv. 20 et 120)",
        "* [[Unités : Reliques et Esprits]] (matrice des familiers spirituels)",
        "",
        f"== Compétences actives ({len(actives)}) ==",
        '{| class="wikitable sortable" style="width:100%"',
        "! Icône !! Compétence !! Niv. Max !! Incantation !! Recharge !! Description",
    ]
    for s, mlv in actives:
        page = wiki_page_title(s["name_fr"])
        desc = clean_tooltip(s["tooltip_fr"])
        lines += [
            "|-",
            f"| {ico_cell(page)} || [[{page}]] || {mlv} || {fmt_sec(s['delay_cast_cs'])} || {fmt_sec(s['delay_cooltime_cs'])} || {desc}",
        ]
    lines += [
        "|}",
        "",
        f"== Compétences passives ({len(passives)}) ==",
        '{| class="wikitable sortable" style="width:100%"',
        "! Icône !! Compétence !! Niv. Max !! Description",
    ]
    for s, mlv in passives:
        page = wiki_page_title(s["name_fr"])
        desc = clean_tooltip(s["tooltip_fr"])
        lines += [
            "|-",
            f"| {ico_cell(page)} || [[{page}]] || {mlv} || {desc}",
        ]
    lines += [
        "|}",
        "",
        "[[Catégorie:Créatures]]",
        "[[Catégorie:Compétence]]",
    ]
    (OUT_DIR / "Index des Compétences de Familiers.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Generated 3 creature synthesis pages in {OUT_DIR}:")
    print(f"  - Liste des Unités de Familiers.wiki ({len(unites)} unités)")
    print(f"  - Liste des Compétences de Ceinture.wiki ({len(cartes)} cartes)")
    print(f"  - Index des Compétences de Familiers.wiki ({len(actives)} actives, {len(passives)} passives)")


if __name__ == "__main__":
    main()
