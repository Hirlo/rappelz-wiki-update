#!/usr/bin/env python3
"""
Chantier 2: Parse db_exp.rdb (2025-01-23) and db_summonexp.rdb (2023-12-29) and generate:
  - output/tables/Table d'expérience.wiki
  - output/tables/Table d'expérience des familiers.wiki
"""

import struct
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
OUT_DIR = BASE_DIR / "output/tables"


def fmt_int(n: int) -> str:
    if n <= 0:
        return "—"
    return f"{n:,}".replace(",", " ")


def generate_player_exp():
    b = (RDB_DIR / "db_exp.rdb").read_bytes()
    count = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    assert len(body) == count * 40

    rows = []
    for i in range(count):
        exp, jp0, jp1, jp2, jp3 = struct.unpack_from("<5q", body, i * 40)
        rows.append((i + 1, exp, jp0, jp1, jp2, jp3))

    # Keep all active levels with non-zero exp (up to level 300)
    exp_rows = [r for r in rows if r[1] > 0]
    jp_rows = [r for r in rows if any(r[2:])]

    lines = [
        "Cette page recense la '''table d'expérience des personnages''' (niveaux 1 à {}) ainsi que les '''coûts en JP par niveau de classe (CLv)''' pour chaque palier.".format(exp_rows[-1][0]),
        "",
        "Voir aussi : [[Table d'expérience des familiers]] | [[Stats de base des classes]]",
        "",
        "== Expérience par niveau (Personnages) ==",
        '{| class="wikitable sortable" style="text-align:right;"',
        "! Niveau !! XP cumulée !! XP pour le niveau suivant",
    ]
    prev_exp = 0
    for lv, exp, *_ in exp_rows:
        delta = exp - prev_exp
        lines.append("|-")
        lines.append(f'| style="text-align:center;" | {lv} || {fmt_int(exp)} || {fmt_int(delta)}')
        prev_exp = exp
    lines += [
        "|}",
        "",
        "== Coût en JP par niveau de classe (CLv) ==",
        '{| class="wikitable sortable" style="text-align:right;"',
        "! CLv !! Classe Débutant !! Classe Primaire !! Classe Intermédiaire !! Classe Maître",
    ]
    for lv, _, jp0, jp1, jp2, jp3 in jp_rows:
        lines.append("|-")
        lines.append(
            f'| style="text-align:center;" | {lv} || {fmt_int(jp0)} || {fmt_int(jp1)} || {fmt_int(jp2)} || {fmt_int(jp3)}'
        )
    lines += [
        "|}",
        "",
        "[[Catégorie:Guide]]",
    ]

    out = OUT_DIR / "Table d'expérience.wiki"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {out} ({len(exp_rows)} exp levels, {len(jp_rows)} CLv rows)")


def generate_pet_exp():
    b = (RDB_DIR / "db_summonexp.rdb").read_bytes()
    count = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    assert len(body) == count * 24

    rows = []
    for i in range(count):
        e_norm, e_grow, e_evo = struct.unpack_from("<3q", body, i * 24)
        if e_norm > 0:
            rows.append((i + 1, e_norm, e_grow, e_evo))

    lines = [
        f"Cette page recense la '''table d'expérience des familiers''' (niveaux 1 à {rows[-1][0]}), incluant l'expérience normale ainsi que les paliers de croissance et d'évolution.",
        "",
        "Voir aussi : [[Table d'expérience]] | [[Créatures]] | [[Familiers]]",
        "",
        "== Expérience par niveau (Familiers) ==",
        '{| class="wikitable sortable" style="text-align:right;"',
        "! Niveau !! XP normale (cumulée) !! XP pour le niveau suivant !! XP croissance !! XP évolution",
    ]
    prev_exp = 0
    for lv, e_norm, e_grow, e_evo in rows:
        delta = e_norm - prev_exp
        lines.append("|-")
        lines.append(
            f'| style="text-align:center;" | {lv} || {fmt_int(e_norm)} || {fmt_int(delta)} || {fmt_int(e_grow)} || {fmt_int(e_evo)}'
        )
        prev_exp = e_norm
    lines += [
        "|}",
        "",
        "[[Catégorie:Créatures]]",
        "[[Catégorie:Guide]]",
    ]

    out = OUT_DIR / "Table d'expérience des familiers.wiki"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {out} ({len(rows)} pet exp levels)")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generate_player_exp()
    generate_pet_exp()


if __name__ == "__main__":
    main()
