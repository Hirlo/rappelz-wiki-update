#!/usr/bin/env python3
"""
Chantier 7: Parse db_creatureenhance.rdb, db_pet.rdb / db_item.rdb (loot pets),
and db_summonrandomskill.rdb to generate:
  - output/familiers/Stadage.wiki
  - output/familiers/Familiers ramasseurs.wiki  (+ extracted/pet_icons/*.png)
  - output/familiers/Compétences aléatoires (Familiers Spirituels).wiki
"""

import io
import json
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
p18c = import_module("18c_generate_consumables_table")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
DATA_DIR = BASE_DIR / "data"
GAME_DIR = Path("/data2/Rappelz/Rappelz_FR")
OUT_DIR = BASE_DIR / "output/familiers"
SUB_DIR = OUT_DIR / "sous_pages"
PET_ICON_DIR = BASE_DIR / "extracted/pet_icons"


def generate_stadage_block():
    b = (RDB_DIR / "db_creatureenhance.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    rows = []
    for i in range(cnt):
        lv, amp, dur, slots, jp = struct.unpack_from("<hfhhh", b, 132 + i * 12)
        rows.append((lv, round(amp * 100, 1), dur, slots, jp))

    lines = [
        "<!-- CATALOGUE_DEBUT -->",
        "== Bonus par stade (S0 à S5) ==",
        '{| class="wikitable sortable" style="width:100%;"',
        "! Stade !! Bonus de stats !! Durabilité de carte !! Emplacements d'artefact/équipement !! Points de compétence (JP) bonus",
    ]
    for lv, amp, dur, slots, jp in rows:
        amp_str = f"+{int(round(amp))}%" if amp > 0 else "0%"
        dur_str = str(dur) if dur > 0 else "—"
        jp_str = f"+{jp}" if jp > 0 else "0"
        lines.append("|-")
        lines.append(
            f'| style="text-align:center;" | \'\'\'Stade {lv} (S{lv})\'\'\' '
            f'|| style="text-align:center;" | {amp_str} '
            f'|| style="text-align:center;" | {dur_str} '
            f'|| style="text-align:center;" | {slots} '
            f'|| style="text-align:center;" | {jp_str}'
        )
    lines += ["|}", "<!-- CATALOGUE_FIN -->"]
    (SUB_DIR / "Combinaisons de familiers.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Hub link on Familiers Spirituels
    fs_lines = [
        "<!-- CATALOGUE_DEBUT -->",
        "=[[Compétences aléatoires (Familiers Spirituels)]]=",
        "<!-- CATALOGUE_FIN -->",
    ]
    (SUB_DIR / "Familiers Spirituels.wiki").write_text("\n".join(fs_lines) + "\n", encoding="utf-8")

    # Links on Familiers
    fam_lines = [
        "<!-- CATALOGUE_DEBUT -->",
        "== Voir aussi ==",
        "* [[Familiers ramasseurs]]",
        "* [[Combinaisons de familiers]]",
        "* [[Familiers Spirituels]]",
        "* [[Table d'expérience des familiers]]",
        "* [[Index des Compétences de Familiers]]",
        "* [[Liste des Unités de Familiers]]",
        "<!-- CATALOGUE_FIN -->",
    ]
    (SUB_DIR / "Familiers.wiki").write_text("\n".join(fam_lines) + "\n", encoding="utf-8")
    return len(rows)


def generate_loot_pets(str_fr: dict, refs: list[str], entries: dict):
    PET_ICON_DIR.mkdir(parents=True, exist_ok=True)
    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]

    seen = {}
    for i in range(cnt):
        rec = body[i * 352:(i + 1) * 352]
        code, name_id, itype, grp, icls = struct.unpack_from("<5i", rec, 0)
        if itype != 6 or grp != 18:
            continue
        raw_nm = str_fr.get(name_id, {}).get("value", "")
        nm = p18.clean_name(raw_nm)
        if not nm or nm.startswith(("?", "test", "Test", "DEV", "GM")) or "??" in nm:
            continue
        icon_idx = struct.unpack_from("<H", rec, 258)[0]
        tt_id = struct.unpack_from("<i", rec, 260)[0]
        eff_br = p18c.format_effect_br(str_fr.get(tt_id, {}).get("value", ""))
        icon_stem = refs[icon_idx] if 0 < icon_idx < len(refs) else ""

        key = nm.lower()
        if key not in seen or (len(eff_br) > len(seen[key]["effect"]) and eff_br != "—"):
            seen[key] = {"name": nm, "effect": eff_br, "icon_stem": icon_stem}

    unique_stems = sorted({p["icon_stem"] for p in seen.values() if p["icon_stem"]})
    extracted_ok = set()
    for stem in unique_stems:
        fname = f"Icone_pet_{stem.lower()}.png"
        if p18c.extract_icon_png(entries, stem, PET_ICON_DIR / fname):
            extracted_ok.add(stem)

    pets = sorted(seen.values(), key=lambda x: x["name"])
    lines = [
        f"Les '''familiers ramasseurs''' (ou compagnons ramasseurs) ramassent automatiquement le butin (Rupys et objets) autour du personnage et peuvent octroyer divers bonus passifs. Cette page recense les '''{len(pets)} familiers ramasseurs''' du jeu.",
        "",
        "Voir aussi : [[Stadage]] | [[Table d'expérience des familiers]] | [[Les Cartes de Boss]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! style="width:6%;" | Icône !! style="width:28%;" | Nom !! style="width:66%;" | Description / Effet',
    ]
    for p in pets:
        ico = f"[[Fichier:Icone_pet_{p['icon_stem'].lower()}.png|frameless|34px]]" if p["icon_stem"] in extracted_ok else "—"
        lines.append("|-")
        lines.append(f'| style="text-align:center;" | {ico} || \'\'\'{p["name"]}\'\'\' || {p["effect"]}')
    lines += ["|}", "", "[[Catégorie:Créatures]]"]
    (OUT_DIR / "Familiers ramasseurs.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(pets), len(extracted_ok), len(unique_stems)


def generate_random_skills():
    skills_path = DATA_DIR / "skills.json"
    skills_raw = json.loads(skills_path.read_text(encoding="utf-8"))
    skills_by_id = {}
    if isinstance(skills_raw, list):
        for s in skills_raw:
            skills_by_id[s["id"]] = s
    else:
        for k, s in skills_raw.items():
            skills_by_id[int(k)] = s

    b = (RDB_DIR / "db_summonrandomskill.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    groups = []
    for i in range(cnt):
        vals = struct.unpack_from("<17i", b, 132 + i * 68)
        gid, scnt = vals[0], vals[1]
        sids = [x for x in vals[2:2 + min(scnt, 15)] if x > 0]
        if not sids:
            continue
        names = []
        seen_names = set()
        for sid in sids:
            sk = skills_by_id.get(sid)
            if sk and sk.get("name_fr"):
                nm = p18.clean_name(sk["name_fr"])
                if nm and not nm.startswith("?") and "??" not in nm:
                    page = re.sub(r"^Carte\s*:\s*", "Carte ", nm, flags=re.IGNORECASE)
                    page = re.sub(r'[\\/*?"<>|]', "_", page).strip()
                    if page.lower() not in seen_names:
                        seen_names.add(page.lower())
                        names.append(f"[[{page}]]")
        if names:
            groups.append((gid, names))

    lines = [
        f"Les '''familiers spirituels''' (apprivoisés avec des cartes d'âme : Combat rapproché, Distance, Magie, Soins, Défense) reçoivent aléatoirement leurs compétences parmi des groupes prédéfinis. Cette page recense les '''{len(groups)} groupes de compétences aléatoires''' possibles.",
        "",
        "Voir aussi : [[Index des Compétences de Familiers]] | [[Liste des Unités de Familiers]] | [[Stadage]]",
        "",
        '{| class="wikitable sortable" style="width:100%;"',
        '! style="width:10%;" | Groupe !! style="width:10%;" | Nb. compétences !! style="width:80%;" | Compétences possibles',
    ]
    for gid, names in sorted(groups):
        lines.append("|-")
        lines.append(f'| style="text-align:center;" | #{gid} || style="text-align:center;" | {len(names)} || {", ".join(names)}')
    lines += ["|}", "", "[[Catégorie:Créatures]]"]
    (OUT_DIR / "Compétences aléatoires (Familiers Spirituels).wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(groups)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    refs = p18c.load_item_refs()
    entries = {e["name"].lower(): e for e in p01.parse_data000((GAME_DIR / "data.000").read_bytes())}

    n_stad = generate_stadage_block()
    n_pets, n_ico, n_stems = generate_loot_pets(str_fr, refs, entries)
    n_rand = generate_random_skills()

    print(f"Generated Chantier 7 in {OUT_DIR}:")
    print(f"  - sous_pages/Combinaisons de familiers.wiki ({n_stad} paliers S0..S5)")
    print(f"  - sous_pages/Familiers Spirituels.wiki (lien Compétences aléatoires)")
    print(f"  - sous_pages/Familiers.wiki (liens Voir aussi)")
    print(f"  - Familiers ramasseurs.wiki ({n_pets} familiers, {n_ico}/{n_stems} icônes dans {PET_ICON_DIR})")
    print(f"  - Compétences aléatoires (Familiers Spirituels).wiki ({n_rand} groupes)")


if __name__ == "__main__":
    main()
