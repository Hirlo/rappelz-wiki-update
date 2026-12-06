#!/usr/bin/env python3
"""
Generate comprehensive creature skill synthesis pages for Wiki Rappelz France:
  1. output/creatures/syntheses/Liste des Unités de Familiers.wiki
  2. output/creatures/syntheses/Liste des Compétences de Ceinture.wiki
  3. output/creatures/syntheses/Index des Compétences de Familiers.wiki
"""

import json
import re
import unicodedata
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CREATURES_DIR = BASE_DIR / "output/creatures/competences"
OUT_DIR = BASE_DIR / "output/creatures/syntheses"
TAG_RE = re.compile(r"<[^>]+>")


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

    # Gather all creature skills from creature trees (>= 1000) with max_lv
    max_lv_by_sid: dict[int, int] = {}
    for tid_s, entries in trees.items():
        if int(tid_s) < 1000:
            continue
        for e in entries:
            sid = e["skill_id"]
            if sid in skill_by_id and skill_by_id[sid]["is_valid"] == 1 and skill_by_id[sid]["name_fr"]:
                max_lv_by_sid[sid] = max(max_lv_by_sid.get(sid, 1), e["max_skill_lv"])

    # Deduplicate by normalized French name (keep highest max_lv)
    by_name: dict[str, tuple[dict, int]] = {}
    for sid, mlv in sorted(max_lv_by_sid.items()):
        s = skill_by_id[sid]
        n = norm(s["name_fr"])
        if n not in by_name or mlv > by_name[n][1]:
            by_name[n] = (s, mlv)

    all_creature_skills = sorted(by_name.values(), key=lambda x: x[0]["name_fr"])

    # 1. Liste des Unités de Familiers
    unites = [(s, mlv) for s, mlv in all_creature_skills if s["name_fr"].startswith("Unité")]
    lines = [
        "Cette page recense l'ensemble des '''Unités de familiers''' (familiers classiques, uniques, épiques, reliques et esprits) issues des données du client officiel FR (2021).",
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
            f"| [[Fichier:{page}.png|32px|link={page}]] || [[{page}]] || {mlv} || {fmt_sec(s['delay_cast_cs'])} || {fmt_sec(s['delay_cooltime_cs'])} || {desc}",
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
            f"| [[Fichier:{page}.png|32px|link={page}]] || [[{page}]] || {mlv} || {desc}",
        ]
    lines += [
        "|}",
        "",
        "[[Catégorie:Créatures]]",
        "[[Catégorie:Compétence]]",
    ]
    (OUT_DIR / "Liste des Compétences de Ceinture.wiki").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 3. Index complet des Compétences de Familiers (Actives & Passives hors Unités/Cartes)
    actives = [(s, mlv) for s, mlv in all_creature_skills if s["is_active"] and not s["name_fr"].startswith("Unité") and not re.match(r"^Carte\s*:", s["name_fr"], re.IGNORECASE)]
    passives = [(s, mlv) for s, mlv in all_creature_skills if not s["is_active"] and not s["name_fr"].startswith("Unité") and not re.match(r"^Carte\s*:", s["name_fr"], re.IGNORECASE)]
    lines = [
        f"Index complet des '''{len(all_creature_skills)} compétences de familiers''' recensées dans le client officiel FR.",
        "",
        "* [[Liste des Unités de Familiers]] ({} unités)".format(len(unites)),
        "* [[Liste des Compétences de Ceinture]] ({} compétences de ceinture)".format(len(cartes)),
        "* [[Skill de famille]] (compétences raciales niv. 20 et 120)",
        "* [[Unités : Reliques et Esprits]] (matrice des familiers spirituels)",
        "",
        f"== Compétences actives ({len(actives)}) ==",
        '{| class="wikitable sortable" style="width:100%"',
        "! Compétence !! Niv. Max !! Incantation !! Recharge !! Description",
    ]
    for s, mlv in actives:
        page = wiki_page_title(s["name_fr"])
        desc = clean_tooltip(s["tooltip_fr"])
        lines += [
            "|-",
            f"| [[{page}]] || {mlv} || {fmt_sec(s['delay_cast_cs'])} || {fmt_sec(s['delay_cooltime_cs'])} || {desc}",
        ]
    lines += [
        "|}",
        "",
        f"== Compétences passives ({len(passives)}) ==",
        '{| class="wikitable sortable" style="width:100%"',
        "! Compétence !! Niv. Max !! Description",
    ]
    for s, mlv in passives:
        page = wiki_page_title(s["name_fr"])
        desc = clean_tooltip(s["tooltip_fr"])
        lines += [
            "|-",
            f"| [[{page}]] || {mlv} || {desc}",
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
