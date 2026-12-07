#!/usr/bin/env python3
"""
Step 2: Generate creature skill pages in Wiki FR format ({{Compétence Familier 5col}})
for all unique creature skills found in creature skill trees (skill_tree_id >= 1000),
preserving existing effect columns (Val1/Inc1/SgnAp1) from Wiki FR when present.
"""

import json
import re
import struct
import unicodedata
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RDB_DIR = BASE_DIR / "extracted/rdb"
OUT_DIR = BASE_DIR / "output/creatures/competences"
TAG_RE = re.compile(r"<[^>]+>")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("'", " ").replace("’", " ").replace("-", " ")
    return " ".join(s.split())


def safe_filename(name: str) -> str:
    # 'Carte:' is a reserved Fandom Interactive Maps namespace (ns=2900); use 'Carte <rest>' (ns=0)
    name = re.sub(r"^Carte\s*:\s*", "Carte ", name, flags=re.IGNORECASE)
    # On Linux, ':' is valid for other prefixes (e.g. "Unité : Gladiateur de la Mort")
    return re.sub(r'[\\/*?"<>|]', "_", name).strip()


def clean_tooltip(s: str) -> str:
    s = TAG_RE.sub("", s)
    if "#@detail@#" in s:
        s = s.split("#@detail@#", 1)[1]
    # Remove remaining #@placeholder@# tokens and trailing cooldown/effect tags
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


def parse_template_params(wikitext: str) -> dict[str, str]:
    params = {}
    for line in wikitext.splitlines():
        m = re.match(r"^\s*\|\s*([^=\|]+?)\s*=\s*(.*?)\s*$", line)
        if m:
            params[m.group(1).strip()] = m.group(2).strip()
    return params


def is_number(val: str) -> bool:
    if not val:
        return False
    try:
        float(val.replace(",", ".").strip())
        return True
    except ValueError:
        return False


def fmt_num(x: float) -> str:
    return str(int(round(x))) if abs(x - round(x)) < 1e-4 else f"{x:.2f}".rstrip("0").rstrip(".")


def infer_effect_from_rdb(s: dict) -> tuple[str, str, str, str] | None:
    """
    Infer (Entete3, Val1, Inc1, SgnAp1) from db_skill.rdb var[] for standard
    physical/magical attack creature skills so Val1/Inc1 are valid numbers.
    """
    et = s["effect_type"]
    v = s["var"]
    # Physical attack skills (EF_PHYSICAL_ATTACK* 30001..30017 or 101..152): var[0]=base_ratio, var[1]=per_lv_ratio
    if (30001 <= et <= 30017 or 101 <= et <= 152) and (v[0] > 0 or v[1] > 0) and v[0] < 50:
        lv1 = (v[0] + v[1]) * 100.0
        inc = v[1] * 100.0
        return ("Attaque", fmt_num(lv1), fmt_num(inc), "% Att.Phys")
    # Magical attack skills (201..273): var[0]=base_ratio, var[1]=per_lv_ratio (or var[2]/var[3] flat)
    if (201 <= et <= 273) and (v[0] > 0 or v[1] > 0) and v[0] < 50:
        lv1 = (v[0] + v[1]) * 100.0
        inc = v[1] * 100.0
        return ("Attaque", fmt_num(lv1), fmt_num(inc), "% Att.Mag")
    return None


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    trees = json.loads((DATA_DIR / "skilltrees.json").read_text(encoding="utf-8"))
    wiki_fr = json.loads((DATA_DIR / "wiki_fr_snapshot.json").read_text(encoding="utf-8"))

    skill_by_id = {s["id"]: s for s in skills}
    fr_pet_pages = {
        norm(t): {"title": t, "params": parse_template_params(info["wikitext"])}
        for t, info in wiki_fr["pet_skill_pages"].items()
    }

    # Gather all skills in creature trees (skill_tree_id >= 1000)
    creature_skill_meta: dict[int, dict] = {}
    for tid_str, entries in trees.items():
        tid = int(tid_str)
        if tid < 1000:
            continue
        evo = tid % 10 if tid < 10000 else 0
        for e in entries:
            sid = e["skill_id"]
            if sid <= 0 or sid not in skill_by_id:
                continue
            m = creature_skill_meta.setdefault(sid, {"max_lv": 1, "evo_by_lv": {}, "trees": set()})
            m["trees"].add(tid)
            if e["max_skill_lv"] > m["max_lv"]:
                m["max_lv"] = e["max_skill_lv"]
            if evo in (1, 2, 3):
                for lv in range(e["min_skill_lv"], e["max_skill_lv"] + 1):
                    prev = m["evo_by_lv"].get(lv)
                    if prev is None or evo < prev:
                        m["evo_by_lv"][lv] = evo

    # Also include all spiritual-pet random skills from db_summonrandomskill.rdb
    rand_path = RDB_DIR / "db_summonrandomskill.rdb"
    if rand_path.exists():
        rb = rand_path.read_bytes()
        rcnt = struct.unpack_from("<I", rb, 128)[0]
        for i in range(rcnt):
            vals = struct.unpack_from("<17i", rb, 132 + i * 68)
            scnt = vals[1]
            for sid in vals[2:2 + min(scnt, 15)]:
                if sid > 0 and sid in skill_by_id and sid not in creature_skill_meta:
                    nm = skill_by_id[sid].get("name_fr", "")
                    default_max = 15 if nm.startswith("Unité") else (5 if re.match(r"^Carte\s*:", nm, re.I) else 10)
                    creature_skill_meta[sid] = {"max_lv": default_max, "evo_by_lv": {}, "trees": set()}

    by_name: dict[str, tuple[dict, dict]] = {}
    for sid, meta in sorted(creature_skill_meta.items()):
        s = skill_by_id[sid]
        if not s["name_fr"] or s["is_valid"] != 1:
            continue
        nfr = norm(s["name_fr"])
        if nfr not in by_name or meta["max_lv"] > by_name[nfr][1]["max_lv"]:
            by_name[nfr] = (s, meta)

    manifest_rows = []
    counts = {"existant_maj": 0, "nouveau": 0, "tpl_5col": 0, "tpl_4col": 0}

    for nfr, (s, meta) in sorted(by_name.items(), key=lambda kv: kv[1][0]["name_fr"]):
        existing = fr_pet_pages.get(nfr)
        ex_p = existing["params"] if existing else {}
        status = "existant_maj" if existing else "nouveau"
        counts[status] += 1

        max_lv = min(meta["max_lv"], 30)
        mp_lv1 = max(0, s["cost_mp"] + s["cost_mp_per_skl"])
        mp_inc = max(0, s["cost_mp_per_skl"])
        cp_cost = s["need_jp"][0] if s["need_jp"] and 0 < s["need_jp"][0] <= 10 else 1

        # Determine Val1 / Inc1: prefer valid numeric existing FR wiki, else infer from RDB
        entete3 = ex_p.get("Entete3", "")
        sgn_av1 = ex_p.get("SgnAv1", "")
        val1 = ex_p.get("Val1", "").replace(",", ".").strip()
        inc1 = ex_p.get("Inc1", "").replace(",", ".").strip()
        sgn_ap1 = ex_p.get("SgnAp1", "")

        if not (is_number(val1) and is_number(inc1)):
            inferred = infer_effect_from_rdb(s)
            if inferred:
                entete3, val1, inc1, sgn_ap1 = inferred
                sgn_av1 = ""
            else:
                val1, inc1 = "", ""

        tooltip = clean_tooltip(s["tooltip_fr"]) or ex_p.get("libellé", "")

        reqs = {}
        last_evo = 1
        for lv in range(1, max_lv + 1):
            ev = meta["evo_by_lv"].get(lv, last_evo)
            if ev > last_evo:
                reqs[lv] = f"évo {ev}"
                last_evo = ev
            elif f"Req{lv}" in ex_p and ex_p[f"Req{lv}"]:
                reqs[lv] = ex_p[f"Req{lv}"]

        if is_number(val1) and is_number(inc1):
            counts["tpl_5col"] += 1
            lines = [
                f"<!-- Client FR 2021-04-05 | skill_id={s['id']} | EN={s['name_en']} | icon={s['icon_file']} -->",
                "{{Compétence Familier 5col",
                f"|Compétence = {s['name_fr']}",
                f"|libellé = {tooltip}",
                f"|incantation = {fmt_sec(s['delay_cast_cs']) if s['is_active'] else 'Passif'}",
                f"|réutilisation = {fmt_sec(s['delay_cooltime_cs']) if s['is_active'] else '-'}",
                "|Entete1 = Niveau",
                "|Entete2 = CP",
                f"|Entete3 = {entete3 or 'Effet'}",
                "|Entete4 = Coût en MP",
                "|Entete5 = Requis",
                f"|Niv = {max_lv}",
                f"|SgnAv1 = {sgn_av1}",
                f"|Val1 = {val1}",
                f"|Inc1 = {inc1}",
                f"|SgnAp1 = {sgn_ap1}",
                "|SgnAv2 = ",
                f"|Val2 = {mp_lv1}",
                f"|Inc2 = {mp_inc}",
                "|SgnAp2 = ",
                f"|CP = {cp_cost}",
            ]
        else:
            # Safe 4-column template (only numeric MP cost, zero empty #expr possible)
            counts["tpl_4col"] += 1
            lines = [
                f"<!-- Client FR 2021-04-05 | skill_id={s['id']} | EN={s['name_en']} | icon={s['icon_file']} -->",
                "{{Compétence Familier 4col",
                f"|Compétence = {s['name_fr']}",
                f"|libellé = {tooltip}",
                f"|incantation = {fmt_sec(s['delay_cast_cs']) if s['is_active'] else 'Passif'}",
                f"|réutilisation = {fmt_sec(s['delay_cooltime_cs']) if s['is_active'] else '-'}",
                "|Entete1 = Niveau",
                "|Entete2 = CP",
                "|Entete3 = Coût en MP",
                "|Entete4 = Requis",
                f"|Niv = {max_lv}",
                "|SgnAv = ",
                f"|Val1 = {mp_lv1}",
                f"|Inc1 = {mp_inc}",
                "|SgnAp =  MP",
                f"|CP = {cp_cost}",
            ]

        for lv in range(1, 31):
            lines.append(f"|Req{lv} = {reqs.get(lv, '')}")
        lines += [
            "}}",
            "[[Catégorie:Compétence]]",
            f"[[Catégorie:{'Compétence active' if s['is_active'] else 'Compétence passive'}]]",
        ]

        fname = f"{safe_filename(s['name_fr'])}.wiki"
        (OUT_DIR / fname).write_text("\n".join(lines) + "\n", encoding="utf-8")
        manifest_rows.append((s["id"], s["name_fr"], s["name_en"], "Actif" if s["is_active"] else "Passif", max_lv, status, fname))

    manifest_lines = [
        "# Manifeste — Compétences Créatures générées",
        "",
        f"- **Total généré** : **{len(manifest_rows)}** compétences uniques de créatures (`output/creatures/competences/`)",
        f"  - Existantes sur Wiki FR (mises à jour avec données client 2021) : **{counts['existant_maj']}**",
        f"  - Nouvelles sur Wiki FR : **{counts['nouveau']}**",
        f"  - Format `5col` (effet chiffré + MP) : **{counts['tpl_5col']}** | Format `4col` (MP seul, sans erreur `#expr`) : **{counts['tpl_4col']}**",
        "",
        "| ID | Compétence FR | Compétence EN | Type | Niv Max | Statut | Fichier |",
        "|---:|---|---|---|---:|---|---|",
    ]
    for r in manifest_rows:
        manifest_lines.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} | `{r[6]}` |")
    (OUT_DIR.parent / "MANIFEST.md").write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")
    print(f"Generated {len(manifest_rows)} creature skill pages: {counts}")


if __name__ == "__main__":
    main()
