#!/usr/bin/env python3
"""
Phase 4: Cross-reference Client FR (2021-04) + Wiki FR + Wiki US (up to 2026)
and generate data/audit_report.md + data/skill_mapping.json.
"""

import json
import re
import unicodedata
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def norm(s: str) -> str:
    """Normalize skill/class name for matching (lowercase, strip accents/apostrophes/extra spaces)."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("'", " ").replace("’", " ").replace("-", " ")
    return " ".join(s.split())


def parse_template_params(wikitext: str) -> dict[str, str]:
    params = {}
    for line in wikitext.splitlines():
        m = re.match(r"^\s*\|\s*([^=\|]+?)\s*=\s*(.*?)\s*$", line)
        if m:
            params[m.group(1).strip()] = m.group(2).strip()
    return params


def parse_seconds(val: str) -> float | None:
    if not val:
        return None
    v = val.lower().replace(",", ".").strip()
    if v in ("instantané", "instant", "0", "0s", "0 s", "-"):
        return 0.0
    m = re.match(r"^([\d.]+)\s*(min|m|s|sec|h)?", v)
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2) or "s"
    if unit in ("min", "m"):
        return num * 60.0
    if unit == "h":
        return num * 3600.0
    return num


def main():
    jobs = json.loads((DATA_DIR / "jobs.json").read_text(encoding="utf-8"))
    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    trees = json.loads((DATA_DIR / "skilltrees.json").read_text(encoding="utf-8"))
    displays = json.loads((DATA_DIR / "skilltreedisplay.json").read_text(encoding="utf-8"))
    wiki_fr = json.loads((DATA_DIR / "wiki_fr_snapshot.json").read_text(encoding="utf-8"))
    wiki_us = json.loads((DATA_DIR / "wiki_us_snapshot.json").read_text(encoding="utf-8"))

    skill_by_id = {s["id"]: s for s in skills}
    job_by_id = {j["id"]: j for j in jobs}

    # Index FR templates by normalized name
    fr_tpls = {}
    fr_anomalies = {"double_prefix": [], "apostrophe_dupes": [], "english_named": []}
    seen_norm_fr: dict[str, list[str]] = {}
    for title, info in wiki_fr["skill_templates"].items():
        short = title.split("Modèle:Compétence/", 1)[-1]
        if short in ("présentation", "format", "doc") or short.endswith("/doc"):
            continue
        if short.startswith("Compétence/"):
            fr_anomalies["double_prefix"].append(title)
        n = norm(short)
        seen_norm_fr.setdefault(n, []).append(title)
        fr_tpls[n] = {"title": title, "short": short, "timestamp": info["timestamp"], "params": parse_template_params(info["wikitext"])}

    for n, titles in seen_norm_fr.items():
        if len(titles) > 1:
            fr_anomalies["apostrophe_dupes"].append(titles)

    # Index US templates by normalized EN name
    us_tpls = {}
    us_post_2021 = []
    for title, info in wiki_us["skill_templates"].items():
        short = title.split("Template:Skill/", 1)[-1]
        if short.endswith("/doc"):
            continue
        n = norm(short)
        params = parse_template_params(info["wikitext"])
        entry = {"title": title, "short": short, "timestamp": info["timestamp"], "params": params}
        us_tpls[n] = entry
        if info["timestamp"] >= "2021-04-06":
            us_post_2021.append(entry)

    # Check FR templates whose name matches an EN skill name (untranslated)
    en_skill_norms = {norm(s["name_en"]): s["name_fr"] for s in skills if s["name_en"] and s["name_fr"] and norm(s["name_en"]) != norm(s["name_fr"])}
    for n, entry in fr_tpls.items():
        if n in en_skill_norms:
            fr_anomalies["english_named"].append((entry["title"], en_skill_norms[n]))

    # 1. Audit 42 Class Skill Trees ({{Arbre de compétence}})
    fr_class_pages = {}
    for title, info in wiki_fr["class_tree_pages"].items():
        fr_class_pages[norm(title)] = {"title": title, "timestamp": info["timestamp"], "params": parse_template_params(info["wikitext"])}

    class_audit = []
    all_player_skill_ids = set()
    for j in sorted(jobs, key=lambda x: x["id"]):
        jid = str(j["id"])
        rows = displays.get(jid, [])
        client_skills = []
        for r in rows:
            for col_idx, sid in enumerate(r["skills"], start=1):
                if sid > 0 and sid in skill_by_id:
                    client_skills.append((col_idx, r["slot_v"], sid, skill_by_id[sid]["name_fr"]))
                    all_player_skill_ids.add(sid)

        page = fr_class_pages.get(norm(j["name_fr"]))
        filled_wiki = 0
        if page:
            for k, v in page["params"].items():
                if re.match(r"^SKILL[1-5][1-9]$", k) and v and v.upper() != "TEST":
                    filled_wiki += 1

        class_audit.append({
            "job_id": j["id"],
            "name_fr": j["name_fr"],
            "name_en": j["name_en"],
            "wiki_page": page["title"] if page else None,
            "client_skill_count": len(client_skills),
            "wiki_filled_slots": filled_wiki,
        })

    # 2. Audit Player Skills (Client FR 2021 vs Wiki FR vs Wiki US)
    player_skills_unique = {}
    for sid in sorted(all_player_skill_ids):
        s = skill_by_id[sid]
        if not s["name_fr"]:
            continue
        # Prefer active/valid skill id per name_fr (keep all IDs in list)
        nfr = norm(s["name_fr"])
        if nfr not in player_skills_unique:
            player_skills_unique[nfr] = s

    missing_player_fr = []
    outdated_player_fr = []
    matched_player_fr = []

    for nfr, s in sorted(player_skills_unique.items(), key=lambda kv: kv[1]["name_fr"]):
        fr_entry = fr_tpls.get(nfr)
        us_entry = us_tpls.get(norm(s["name_en"])) if s["name_en"] else None
        if not fr_entry:
            missing_player_fr.append({
                "id": s["id"],
                "name_fr": s["name_fr"],
                "name_en": s["name_en"],
                "in_us_wiki": bool(us_entry),
                "us_updated": us_entry["timestamp"][:10] if us_entry else "",
            })
        else:
            diffs = []
            # Compare cast & cool
            c_cast = round(s["delay_cast_cs"] / 100.0, 2)
            c_cool = round(s["delay_cooltime_cs"] / 100.0, 2)
            w_cast = parse_seconds(fr_entry["params"].get("cast", ""))
            w_cool = parse_seconds(fr_entry["params"].get("cool", ""))
            if w_cast is not None and abs(w_cast - c_cast) > 0.05:
                diffs.append(f"cast: wiki={w_cast}s vs client={c_cast}s")
            if w_cool is not None and abs(w_cool - c_cool) > 0.5:
                diffs.append(f"cool: wiki={w_cool}s vs client={c_cool}s")
            if us_entry and us_entry["timestamp"] >= "2021-04-06":
                diffs.append(f"US wiki édité le {us_entry['timestamp'][:10]}")
            if diffs:
                outdated_player_fr.append({
                    "id": s["id"],
                    "name_fr": s["name_fr"],
                    "name_en": s["name_en"],
                    "wiki_fr": fr_entry["title"],
                    "diffs": diffs,
                })
            else:
                matched_player_fr.append(s["name_fr"])

    # 3. Audit Creature Skills (Client FR 2021 vs Wiki FR 717 pet skill pages)
    fr_pet_pages_norm = {norm(title): title for title in wiki_fr["pet_skill_pages"].keys()}
    creature_skills_unique = {}
    for s in skills:
        if s["category"] == "creature" and s["name_fr"] and s["is_valid"] == 1:
            nfr = norm(s["name_fr"])
            if nfr not in creature_skills_unique:
                creature_skills_unique[nfr] = s

    missing_creature_fr = []
    present_creature_fr = []
    for nfr, s in sorted(creature_skills_unique.items(), key=lambda kv: kv[1]["name_fr"]):
        if nfr in fr_pet_pages_norm or nfr in fr_tpls:
            present_creature_fr.append(s["name_fr"])
        else:
            missing_creature_fr.append({
                "id": s["id"],
                "name_fr": s["name_fr"],
                "name_en": s["name_en"],
                "is_active": s["is_active"],
            })

    # Write Markdown audit report
    lines = [
        "# Rapport d'audit — Compétences Wiki Rappelz France",
        "",
        "## 1. Synthèse chiffrée",
        "",
        f"- **Classes (db_job.rdb)** : {len(jobs)} classes au total",
        f"  - Classes avec `{{{{Arbre de compétence}}}}` **vide ou quasi-vide (< 5 cases)** : **{sum(1 for c in class_audit if c['wiki_filled_slots'] < 5)} / {len(class_audit)}**",
        f"- **Compétences de personnages uniques (client FR 2021)** : **{len(player_skills_unique)}**",
        f"  - Présentes sur le Wiki FR (`Modèle:Compétence/*`) et cohérentes : **{len(matched_player_fr)}**",
        f"  - Présentes sur le Wiki FR mais **obsolètes / modifiées** (cast/cooldown différent ou Wiki US mis à jour après 2021) : **{len(outdated_player_fr)}**",
        f"  - **Manquantes sur le Wiki FR** : **{len(missing_player_fr)}** (dont {sum(1 for x in missing_player_fr if x['in_us_wiki'])} déjà documentées sur le Wiki US)",
        f"- **Compétences de créatures uniques valides (client FR 2021)** : **{len(creature_skills_unique)}**",
        f"  - Déjà présentes sur le Wiki FR : **{len(present_creature_fr)}** (sur {len(wiki_fr['pet_skill_pages'])} pages existantes)",
        f"  - **Manquantes sur le Wiki FR** : **{len(missing_creature_fr)}**",
        f"- **Wiki US (`Template:Skill/*`) mis à jour après avril 2021** : **{len(us_post_2021)}** modèles",
        "",
        "## 2. État des 42 arbres de compétences (`{{Arbre de compétence}}`)",
        "",
        "| ID | Classe FR | Classe EN | Page Wiki FR | Cases client (2021) | Cases remplies Wiki FR | Statut |",
        "|---:|---|---|---|---:|---:|---|",
    ]
    for c in class_audit:
        status = "✅ Complet" if c["wiki_filled_slots"] >= c["client_skill_count"] and c["client_skill_count"] > 0 else (
            "⚠️ Partiel" if c["wiki_filled_slots"] > 0 else "❌ Vide"
        )
        lines.append(
            f"| {c['job_id']} | {c['name_fr']} | {c['name_en']} | {c['wiki_page'] or '*(absente)*'} | {c['client_skill_count']} | {c['wiki_filled_slots']} | {status} |"
        )

    lines += [
        "",
        "## 3. Anomalies de nommage sur le Wiki FR (`Modèle:Compétence/*`)",
        "",
        f"- **Doublons d'apostrophes / casse ({len(fr_anomalies['apostrophe_dupes'])})** :",
    ]
    for grp in fr_anomalies["apostrophe_dupes"][:25]:
        lines.append(f"  - {'  ↔  '.join(grp)}")
    lines.append(f"- **Préfixes en double `Compétence/Compétence/` ({len(fr_anomalies['double_prefix'])})** :")
    for t in fr_anomalies["double_prefix"]:
        lines.append(f"  - `{t}`")
    lines.append(f"- **Modèles encore nommés en anglais ({len(fr_anomalies['english_named'])})** *(25 premiers)* :")
    for t, fr_name in sorted(fr_anomalies["english_named"])[:25]:
        lines.append(f"  - `{t}` → nom officiel FR : **{fr_name}**")

    lines += [
        "",
        f"## 4. Compétences de personnages à mettre à jour ({len(outdated_player_fr)} — 40 premières)",
        "",
        "| ID | Compétence FR | Compétence EN | Écarts détectés |",
        "|---:|---|---|---|",
    ]
    for item in outdated_player_fr[:40]:
        lines.append(f"| {item['id']} | {item['name_fr']} | {item['name_en']} | {'; '.join(item['diffs'])} |")

    lines += [
        "",
        f"## 5. Compétences de personnages manquantes sur le Wiki FR ({len(missing_player_fr)} — 40 premières)",
        "",
        "| ID | Compétence FR (officiel 2021) | Compétence EN | Sur Wiki US ? |",
        "|---:|---|---|---|",
    ]
    for item in missing_player_fr[:40]:
        us_str = f"Oui ({item['us_updated']})" if item["in_us_wiki"] else "Non"
        lines.append(f"| {item['id']} | {item['name_fr']} | {item['name_en']} | {us_str} |")

    lines += [
        "",
        f"## 6. Compétences de créatures manquantes sur le Wiki FR ({len(missing_creature_fr)} — 40 premières)",
        "",
        "| ID | Compétence FR (officiel 2021) | Compétence EN | Type |",
        "|---:|---|---|---|",
    ]
    for item in missing_creature_fr[:40]:
        t = "Actif" if item["is_active"] else "Passif"
        lines.append(f"| {item['id']} | {item['name_fr']} | {item['name_en']} | {t} |")

    report_path = DATA_DIR / "audit_report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Save machine-readable audit JSON
    (DATA_DIR / "audit_summary.json").write_text(
        json.dumps({
            "class_audit": class_audit,
            "missing_player_fr": missing_player_fr,
            "outdated_player_fr": outdated_player_fr,
            "missing_creature_fr": missing_creature_fr,
            "anomalies": fr_anomalies,
            "us_post_2021_count": len(us_post_2021),
        }, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"Wrote {report_path}")
    print("\n".join(lines[:18]))


if __name__ == "__main__":
    main()
