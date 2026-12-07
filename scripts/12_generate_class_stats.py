#!/usr/bin/env python3
"""
Chantier 1 (n°7): Parse db_basicstat.rdb and generate:
  - data/basicstats.json (all 3,923 CreatureStat records)
  - output/classes/Stats de base des classes.wiki (sortable comparison tables for all 42 classes + Master classes)
"""

import json
import struct
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "output/classes"

RACE_BY_HUNDRED = {1: "Gaïa", 2: "Déva", 3: "Asura"}
TIER_BY_TEN = {0: "0 — Débutant", 1: "1 — Primaire", 2: "2 — Intermédiaire", 3: "3 — Classe Maître"}


def infer_tier(job_id: int) -> tuple[int, str]:
    rem = job_id % 100
    if rem == 0:
        return 0, "0 — Débutant"
    if rem < 10:
        return 1, "1 — Primaire"
    if rem < 20:
        return 2, "2 — Intermédiaire"
    return 3, "3 — Classe Maître"


def parse_basicstat_rdb(path: Path) -> dict[int, dict]:
    b = path.read_bytes()
    count = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    assert len(body) == count * 16, f"Unexpected db_basicstat.rdb size: {len(body)} != {count * 16}"
    result = {}
    for i in range(count):
        sid, st, vi, dx, ag, it, mn, lk = struct.unpack_from("<8h", body, i * 16)
        result[sid] = {
            "stat_id": sid,
            "str": st,
            "vit": vi,
            "dex": dx,
            "agi": ag,
            "int": it,
            "men": mn,
            "luk": lk,
            "total": st + vi + dx + ag + it + mn + lk,
        }
    return result


def build_table(rows: list[dict], include_tier: bool = True) -> list[str]:
    headers = ["Classe", "Race"]
    if include_tier:
        headers.append("Palier")
    headers += ["Force", "Vitalité", "Dextérité", "Agilité", "Intelligence", "Sagesse", "Chance", "Total"]
    lines = [
        '{| class="wikitable sortable" style="width:100%; text-align:center;"',
        "! " + " !! ".join(headers),
    ]
    for r in rows:
        s = r["stats"]
        cols = [f'style="text-align:left;" | [[{r["name_fr"]}]]', r["race"]]
        if include_tier:
            cols.append(r["tier_label"])
        cols += [
            str(s["str"]),
            str(s["vit"]),
            str(s["dex"]),
            str(s["agi"]),
            str(s["int"]),
            str(s["men"]),
            str(s["luk"]),
            f"'''{s['total']}'''",
        ]
        lines.append("|-")
        lines.append("| " + " || ".join(cols))
    lines.append("|}")
    return lines


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stats_map = parse_basicstat_rdb(RDB_DIR / "db_basicstat.rdb")
    (DATA_DIR / "basicstats.json").write_text(
        json.dumps({str(k): v for k, v in stats_map.items()}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    jobs = json.loads((DATA_DIR / "jobs.json").read_text(encoding="utf-8"))
    rows = []
    for j in sorted(jobs, key=lambda x: x["id"]):
        st = stats_map.get(j["stat_id"])
        if not st:
            continue
        race = RACE_BY_HUNDRED.get(j["id"] // 100, "Autre")
        tier_num, tier_label = infer_tier(j["id"])
        rows.append({
            "id": j["id"],
            "name_fr": j["name_fr"],
            "name_en": j["name_en"],
            "race": race,
            "tier": tier_num,
            "tier_label": tier_label,
            "stats": st,
        })

    master_rows = [r for r in rows if r["tier"] == 3]

    lines = [
        "Cette page présente les '''statistiques de base''' (Force, Vitalité, Dextérité, Agilité, Intelligence, Sagesse, Chance) des '''42 classes''' de Rappelz.",
        "",
        "Voir aussi : [[Races et Classes]]",
        "",
        f"== Comparatif des 15 Classes Maîtres ==",
        *build_table(master_rows, include_tier=False),
        "",
        f"== Toutes les classes ({len(rows)}) ==",
        *build_table(rows, include_tier=True),
        "",
        "[[Catégorie:Races et Classes]]",
    ]

    out_path = OUT_DIR / "Stats de base des classes.wiki"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Also generate per-class compact stat block for each of the 42 class pages
    per_class_dir = OUT_DIR / "par_classe"
    per_class_dir.mkdir(parents=True, exist_ok=True)
    for r in rows:
        s = r["stats"]
        block = "\n".join([
            "<!-- STATS_DE_BASE_DEBUT -->",
            "== Statistiques de base ==",
            '{| class="wikitable" style="text-align:center;"',
            "! Force !! Vitalité !! Dextérité !! Agilité !! Intelligence !! Sagesse !! Chance !! Total",
            "|-",
            f"| {s['str']} || {s['vit']} || {s['dex']} || {s['agi']} || {s['int']} || {s['men']} || {s['luk']} || '''{s['total']}'''",
            "|}",
            "''Voir le comparatif complet : [[Stats de base des classes]]''",
            "<!-- STATS_DE_BASE_FIN -->",
            "",
        ])
        (per_class_dir / f"{r['name_fr']}.wiki").write_text(block, encoding="utf-8")

    print(f"Parsed {len(stats_map)} basicstat records -> data/basicstats.json")
    print(f"Generated {out_path} ({len(rows)} classes, {len(master_rows)} master classes)")
    print(f"Generated {len(rows)} per-class stat blocks in {per_class_dir}")


if __name__ == "__main__":
    main()
