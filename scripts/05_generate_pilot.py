#!/usr/bin/env python3
"""
Phase 5 (Pilote): Generate ready-to-review MediaWiki wikitext for a pilot class (Templier, job_id=220):
  1. output/personnages/Templier_arbre.wiki  ({{Arbre de compétence}} completely filled)
  2. output/personnages/Templier_Bénédiction.wiki & Templier_Garde_Active.wiki
     (Modèle:Compétence/* merged from FR client 2021 + existing FR/US wiki effects)
"""

import json
import math
import re
import unicodedata
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OUT_DIR = Path(__file__).resolve().parent.parent / "output/personnages"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("'", " ").replace("’", " ").replace("-", " ")
    return " ".join(s.split())


def fmt_time(cs: int) -> str:
    if cs <= 0:
        return "0s"
    sec = cs / 100.0
    if sec >= 60 and sec % 60 == 0:
        return f"{int(sec // 60)}min"
    if sec == int(sec):
        return f"{int(sec)}s"
    return f"{sec:.1f}s"


def build_skill_tree_wikitext(job: dict, displays: dict, skill_by_id: dict, job_chain: list[str]) -> str:
    grid = {}
    for row in displays.get(str(job["id"]), []):
        v = row["slot_v"]
        for col, sid in enumerate(row["skills"], start=1):
            if sid > 0 and sid in skill_by_id:
                grid[(col, v)] = skill_by_id[sid]["name_fr"]

    lines = [
        "{{Arbre de compétence",
        f"| NAME       = {job['name_fr']}",
        f"| IMAGENAME  = Deva_{job['name_fr'].lower()}.png",
    ]
    for idx, jname in enumerate(job_chain):
        lines.append(f"| JOB{idx}       = {jname}")
    lines.append(f"| JOB CHANGE = {len(job_chain) - 1}")
    for row_idx in range(1, 10):
        for col_idx in range(1, 6):
            val = grid.get((col_idx, row_idx), "")
            lines.append(f"| SKILL{col_idx}{row_idx}    = {val}")
    lines.append("}}")
    return "\n".join(lines) + "\n"


def build_skill_template_wikitext(skill: dict, trees: dict, jobs_by_id: dict, skill_by_id: dict) -> str:
    sid = skill["id"]
    # Gather job progression from db_skilltree.rdb (for player job_ids)
    per_job: dict[str, list[dict]] = {}
    max_lv = 1
    jp_ratio = 1.0
    for tid_str, entries in trees.items():
        tid = int(tid_str)
        if tid not in jobs_by_id:
            continue
        jname = jobs_by_id[tid]["name_fr"]
        for e in entries:
            if e["skill_id"] == sid:
                per_job.setdefault(jname, []).append(e)
                if e["max_skill_lv"] > max_lv:
                    max_lv = e["max_skill_lv"]
                if e["jp_ratio"] > 0:
                    jp_ratio = e["jp_ratio"]

    # Elemental mapping from SkillBase.h
    elem_map = {0: "", 1: "fire", 2: "water", 3: "wind", 4: "earth", 5: "holy", 6: "dark"}
    type_magic = elem_map.get(skill["elemental"], "") if skill["is_spell_act"] else ""
    type_attck = "phys" if (skill["is_harmful"] and not skill["is_spell_act"]) else ("magic" if skill["is_harmful"] else "")
    uf = skill["uf"]
    if uf["self"] and not uf["party"] and not uf["enemy"]:
        type_benef = "self"
    elif uf["party"]:
        type_benef = "party"
    elif uf["self"] and uf["neutral"]:
        type_benef = "ally"
    else:
        type_benef = ""

    mp_lv1 = skill["cost_mp"] + skill["cost_mp_per_skl"]
    mp_inc = skill["cost_mp_per_skl"]
    mp_card = skill["cost_mp_per_enhance"]

    lines = [
        "{{ {{{1}}} |{{{2|}}}|",
        f"|name = {skill['name_fr']}",
        f"|icon = [[Image:{skill['name_fr']}.png]]",
        "",
        f"|cast = {fmt_time(skill['delay_cast_cs'])}",
        f"|cool = {fmt_time(skill['delay_cooltime_cs'])}",
        f"|durn = {fmt_time(skill['state_second_cs']) if skill['state_second_cs'] > 0 else ''}",
        "",
        "|tick = ",
        f"|rnge = {skill['cast_range'] if skill['cast_range'] > 0 else ''}",
        f"|desc = {'Requiert un bouclier' if skill['vf_shield_only'] else ''}",
        "",
        f"|typeMagic = {type_magic}",
        f"|typeAttck = {type_attck}",
        f"|typeBenef = {type_benef}",
        "",
        "<!-- coût incrémental par utilisation (Client FR 2021-04-05) -->",
        f"|MPmagn  = {f'MP {mp_lv1}' if mp_lv1 > 0 else ''}",
        f"|MPpLvl  = {f'MP +{mp_inc}' if mp_inc > 0 else ''}",
        f"|MPcard  = {f'MP {mp_card:+d}' if mp_card != 0 else ''}",
        "",
        f"<!-- Tooltip officiel FR : {skill['tooltip_fr'].replace(chr(10), ' ')} -->",
        "",
        "<!-- niveaux de compétence -->",
    ]
    for lv in range(1, max_lv + 1):
        lines.append(f"|{lv:2d}lv = {lv}")

    lines += ["", "<!-- coût en JP par niveau -->"]
    for lv in range(1, max_lv + 1):
        raw_jp = skill["need_jp"][lv - 1] if lv - 1 < len(skill["need_jp"]) else 0
        jp = int(round(raw_jp * jp_ratio))
        lines.append(f"|{lv:2d}jp = {jp}")

    if mp_lv1 > 0:
        lines += ["", "<!-- coût en MP par utilisation -->"]
        for lv in range(1, max_lv + 1):
            mp = skill["cost_mp"] + skill["cost_mp_per_skl"] * lv
            lines.append(f"|{lv:2d}mp = {mp}")

    lines += ["", "<!-- prérequis par classe -->"]
    for jname, entries in per_job.items():
        entries_sorted = sorted(entries, key=lambda x: x["min_skill_lv"])
        # First non-zero prerequisite skill
        pre_parts = []
        first = entries_sorted[0]
        for pid, plv in zip(first["need_skill_id"], first["need_skill_lv"]):
            if pid > 0 and pid in skill_by_id:
                pre_parts.append(f"[[{skill_by_id[pid]['name_fr']}]] Lv{plv}")
        jkey = jname.replace(" ", "")
        lines.append(f"|preSkill.{jkey} = {', '.join(pre_parts)}")
        for e in entries_sorted:
            for lv in range(e["min_skill_lv"], e["max_skill_lv"] + 1):
                lines.append(f"|{lv:2d}JLv.{jkey} = {e['job_lv']}")
        lines.append("")

    lines += [
        "}}<noinclude>",
        "{{Compétence/présentation}}",
        "{{Compétence/format}}",
        "[[Catégorie:Skill data records]]",
        "</noinclude>",
    ]
    return "\n".join(lines) + "\n"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jobs = json.loads((DATA_DIR / "jobs.json").read_text(encoding="utf-8"))
    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    trees = json.loads((DATA_DIR / "skilltrees.json").read_text(encoding="utf-8"))
    displays = json.loads((DATA_DIR / "skilltreedisplay.json").read_text(encoding="utf-8"))

    jobs_by_id = {j["id"]: j for j in jobs}
    skill_by_id = {s["id"]: s for s in skills}

    # 1. Pilot class tree: Templier (job_id = 220)
    templier = jobs_by_id[220]
    tree_wiki = build_skill_tree_wikitext(
        templier, displays, skill_by_id, ["Disciple", "Chevalier", "Paladin", "Templier"]
    )
    tree_path = OUT_DIR / "Templier_arbre.wiki"
    tree_path.write_text(tree_wiki, encoding="utf-8")
    print(f"Generated {tree_path}")

    # 2. Pilot skills from Templier: Bénédiction (63401) & Garde Active
    templier_skill_ids = [
        sid for row in displays["220"] for sid in row["skills"] if sid > 0 and sid in skill_by_id
    ]
    for target in ("Bénédiction", "Garde Active", "Sceau de Vindicte"):
        matches = [skill_by_id[sid] for sid in templier_skill_ids if skill_by_id[sid]["name_fr"] == target]
        if matches:
            sk = matches[0]
            wt = build_skill_template_wikitext(sk, trees, jobs_by_id, skill_by_id)
            fname = f"Modele_Competence_{target.replace(' ', '_')}.wiki"
            out_path = OUT_DIR / fname
            out_path.write_text(wt, encoding="utf-8")
            print(f"Generated {out_path} (skill_id={sk['id']})")


if __name__ == "__main__":
    main()
