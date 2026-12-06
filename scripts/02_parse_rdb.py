#!/usr/bin/env python3
"""
Phase 2: Parse extracted FR & EN .rdb files into clean structured JSON files:
  - data/strings_fr.json & data/strings_en.json
  - data/jobs.json
  - data/skills.json (with FR & EN names, tooltips, stats, icon names)
  - data/skilltrees.json (per skill_tree_id: skills, levels, job_lv, prereqs)
  - data/skilltreedisplay.json (per job_id: 5x9 grid matching {{Arbre de compétence}})
"""

import json
import re
import struct
from pathlib import Path

TAG_RE = re.compile(r"<[^>]+>")
BROKEN_VER_RE = re.compile(r"\(version:[^)]*\)>?", re.IGNORECASE)


def clean_tag(s: str) -> str:
    s = TAG_RE.sub("", s)
    s = BROKEN_VER_RE.sub("", s)
    return s.strip()

RDB_DIR = Path(__file__).resolve().parent.parent / "extracted/rdb"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def parse_string_rdb(path: Path, encoding: str = "cp1252") -> dict[int, dict]:
    b = path.read_bytes()
    count = struct.unpack_from("<I", b, 128)[0]
    pos = 132
    result = {}
    refs = []
    for _ in range(count):
        n_id, n_group, n_desc = struct.unpack_from("<iii", b, pos)
        pos += 12
        if n_desc < 0:
            # Negative n_desc means alias/reference to string ID (-n_desc), 0 payload bytes
            result[n_id] = {"group": n_group, "value": "", "ref": -n_desc}
            refs.append((n_id, -n_desc))
        else:
            desc_raw = b[pos:pos + n_desc]
            pos += n_desc
            desc_str = desc_raw.split(b"\x00", 1)[0].decode(encoding, errors="replace")
            result[n_id] = {"group": n_group, "value": desc_str}
    for n_id, ref_id in refs:
        if ref_id in result:
            result[n_id]["value"] = result[ref_id]["value"]
    assert pos == len(b), f"{path.name}: parsed {pos} != {len(b)}"
    return result


def parse_skill_rdb(path: Path) -> list[dict]:
    """
    Parse db_skill.rdb (827 bytes per record in 2021-04-05 client).
    Layout from SkillBase.h + SkillBaseFile.h (#pragma pack(push, 1)).
    """
    b = path.read_bytes()
    count = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    rec_size = len(body) // count
    assert rec_size * count == len(body), f"Unexpected db_skill.rdb size: {len(body)} / {count}"

    # Verify exact struct format against rec_size (827 bytes)
    # SkillBase (packed):
    #   uid(i), name_id(i), is_valid(b), elemental(b),
    #   is_active(b), is_spell_act(b), is_harmful(b), target_type(b), is_corpse(b), is_toggle(b),
    #   cancel_type(b), cancel_level(b),
    #   toggle_group(i), cast_range(i), valid_range(i),
    #   cost_hp(i), cost_hp_per_skl(i), cost_mp(i), cost_mp_per_skl(i), cost_mp_per_enhance(i),
    #   cost_hp_per(f), cost_hp_per_skl_per(f), cost_mp_per(f), cost_mp_per_skl_per(f),
    #   cost_havoc(i), cost_havoc_per_skl(i), cost_energy(i), cost_energy_per_skl(i),
    #   cost_exp(i), cost_exp_per_enhance(i), cost_jp(i), cost_jp_per_enhance(i),
    #   cost_item(i), item_count(i), cost_item_count_per_skl(i),
    #   need_level(i), need_hp(i), need_mp(i), need_havoc(i), need_havoc_burst(i),
    #   need_state_id(i), need_state_level(b), need_state_exhaust(b),
    #   vf_* (18 bytes),
    #   delay_cast(i), delay_cast_per_skl(i), delay_cast_mod_per_enhance(f),
    #   delay_common(i), delay_cooltime(i), delay_cooltime_per_skl(i), delay_cooltime_mod_per_enhance(f),
    #   cool_time_group_id(i),
    #   uf_* (6 bytes), tf_* (3 bytes),
    #   skill_lvup_limit(i), target(h), effect_type(h), skill_enchant_link_id(i),
    #   state_id(i), state_level_base(i), state_level_per_skl(f), state_level_per_enhance(f),
    #   state_second(i), state_second_per_skl(i), state_second_per_enhance(i),
    #   probability_on_hit(i), probability_inc_by_slv(i),
    #   hit_bonus(h), hit_bonus_enhance(h), percentage(h),
    #   hate_mod(f), hate_basic(i), hate_slv(f), hate_enhance(f),
    #   critical_bonus(i), critical_bonus_per_skl(i),
    #   var[20] (20f), need_jp[50] (50i), effect_flag(b)
    # SkillBaseEx:
    #   nTooltip_id(i), nIcon_id(i), icon_file_name(256s), is_projectile(b), projectile_speed(f), projectile_acceleration(f)
    fmt = (
        "<ii"       # uid, name_id (8)
        "bbbbbbbbbb"  # is_valid..cancel_level (10)
        "iiiiiiii"  # toggle_group..cost_mp_per_enhance (32)
        "ffff"      # cost_hp_per..cost_mp_per_skl_per (16)
        "iiiiiiiiiiiiiiiii"  # cost_havoc..need_state_id (17 ints = 68)
        "bb"        # need_state_level, need_state_exhaust (2)
        "18b"       # vf_* (18)
        "iifiiffi"  # delay_cast..cool_time_group_id (32)
        "6b3b"      # uf_*, tf_* (9)
        "ihhi"      # skill_lvup_limit, target, effect_type, skill_enchant_link_id (12)
        "iiffiiiii" # state_id..probability_inc_by_slv (36)
        "hhh"       # hit_bonus, hit_bonus_enhance, percentage (6)
        "fiff"      # hate_mod, hate_basic, hate_slv, hate_enhance (16)
        "ii"        # critical_bonus, critical_bonus_per_skl (8)
        "20f"       # var[20] (80)
        "50i"       # need_jp[50] (200)
        "b"         # effect_flag (1)
        "ii256sbff" # nTooltip_id, nIcon_id, icon_file_name[256], is_projectile, proj_speed, proj_accel (273)
    )
    calc_sz = struct.calcsize(fmt)
    assert calc_sz == rec_size, f"SkillBaseEx fmt size {calc_sz} != rec_size {rec_size}"

    skills = []
    for i in range(count):
        vals = struct.unpack_from(fmt, body, i * rec_size)
        it = iter(vals)
        uid = next(it)
        name_id = next(it)
        is_valid = next(it)
        elemental = next(it)
        is_active = next(it)
        is_spell_act = next(it)
        is_harmful = next(it)
        target_type = next(it)
        is_corpse = next(it)
        is_toggle = next(it)
        cancel_type = next(it)
        cancel_level = next(it)
        toggle_group = next(it)
        cast_range = next(it)
        valid_range = next(it)
        cost_hp = next(it)
        cost_hp_per_skl = next(it)
        cost_mp = next(it)
        cost_mp_per_skl = next(it)
        cost_mp_per_enhance = next(it)
        cost_hp_per = next(it)
        cost_hp_per_skl_per = next(it)
        cost_mp_per = next(it)
        cost_mp_per_skl_per = next(it)
        cost_havoc = next(it)
        cost_havoc_per_skl = next(it)
        cost_energy = next(it)
        cost_energy_per_skl = next(it)
        cost_exp = next(it)
        cost_exp_per_enhance = next(it)
        cost_jp = next(it)
        cost_jp_per_enhance = next(it)
        cost_item = next(it)
        item_count = next(it)
        cost_item_count_per_skl = next(it)
        need_level = next(it)
        need_hp = next(it)
        need_mp = next(it)
        need_havoc = next(it)
        need_havoc_burst = next(it)
        need_state_id = next(it)
        need_state_level = next(it)
        need_state_exhaust = next(it)
        vf = [next(it) for _ in range(18)]
        delay_cast = next(it)
        delay_cast_per_skl = next(it)
        delay_cast_mod_per_enhance = next(it)
        delay_common = next(it)
        delay_cooltime = next(it)
        delay_cooltime_per_skl = next(it)
        delay_cooltime_mod_per_enhance = next(it)
        cool_time_group_id = next(it)
        uf = [next(it) for _ in range(6)]
        tf = [next(it) for _ in range(3)]
        skill_lvup_limit = next(it)
        target = next(it)
        effect_type = next(it)
        skill_enchant_link_id = next(it)
        state_id = next(it)
        state_level_base = next(it)
        state_level_per_skl = next(it)
        state_level_per_enhance = next(it)
        state_second = next(it)
        state_second_per_skl = next(it)
        state_second_per_enhance = next(it)
        probability_on_hit = next(it)
        probability_inc_by_slv = next(it)
        hit_bonus = next(it)
        hit_bonus_enhance = next(it)
        percentage = next(it)
        hate_mod = next(it)
        hate_basic = next(it)
        hate_slv = next(it)
        hate_enhance = next(it)
        critical_bonus = next(it)
        critical_bonus_per_skl = next(it)
        var = [round(next(it), 4) for _ in range(20)]
        need_jp = [next(it) for _ in range(50)]
        effect_flag = next(it)
        tooltip_id = next(it)
        icon_id = next(it)
        icon_file_name = next(it).split(b"\x00", 1)[0].decode("latin1", errors="replace")
        is_projectile = next(it)
        projectile_speed = next(it)
        projectile_acceleration = next(it)

        skills.append({
            "id": uid,
            "name_id": name_id,
            "tooltip_id": tooltip_id,
            "icon_id": icon_id,
            "icon_file": icon_file_name,
            "is_valid": is_valid,
            "elemental": elemental,
            "is_active": is_active,
            "is_spell_act": is_spell_act,
            "is_harmful": is_harmful,
            "target_type": target_type,
            "is_corpse": is_corpse,
            "is_toggle": is_toggle,
            "cast_range": cast_range,
            "valid_range": valid_range,
            "cost_hp": cost_hp,
            "cost_hp_per_skl": cost_hp_per_skl,
            "cost_mp": cost_mp,
            "cost_mp_per_skl": cost_mp_per_skl,
            "cost_mp_per_enhance": cost_mp_per_enhance,
            "cost_mp_per": round(cost_mp_per, 4),
            "cost_mp_per_skl_per": round(cost_mp_per_skl_per, 4),
            "delay_cast_cs": delay_cast,  # centiseconds (100 = 1s)
            "delay_cast_per_skl_cs": delay_cast_per_skl,
            "delay_cast_mod_per_enhance": round(delay_cast_mod_per_enhance, 4),
            "delay_cooltime_cs": delay_cooltime,
            "delay_cooltime_per_skl_cs": delay_cooltime_per_skl,
            "delay_cooltime_mod_per_enhance": round(delay_cooltime_mod_per_enhance, 4),
            "uf": {"self": uf[0], "party": uf[1], "guild": uf[2], "neutral": uf[3], "purple": uf[4], "enemy": uf[5]},
            "tf": {"avatar": tf[0], "summon": tf[1], "monster": tf[2]},
            "vf_shield_only": vf[16],
            "vf_not_need_weapon": vf[17],
            "effect_type": effect_type,
            "state_id": state_id,
            "state_level_base": state_level_base,
            "state_level_per_skl": round(state_level_per_skl, 4),
            "state_level_per_enhance": round(state_level_per_enhance, 4),
            "state_second_cs": state_second,
            "state_second_per_skl_cs": state_second_per_skl,
            "state_second_per_enhance_cs": state_second_per_enhance,
            "var": var,
            "need_jp": need_jp,
        })
    return skills


def parse_skilltree_rdb(path: Path) -> dict[int, list[dict]]:
    """
    Parse db_skilltree.rdb (variable number of 64-byte SkillTree records per tree).
    Fields: skill_tree_id, skill_id, skill_group_id, min_skill_lv, max_skill_lv,
            lv, job_lv, jp_ratio(f), need_skill_id[3], need_skill_lv[3], min_enhance, max_enhance
    """
    b = path.read_bytes()
    count = struct.unpack_from("<I", b, 128)[0]
    pos = 132
    trees: dict[int, list[dict]] = {}
    fmt = "<iiiiiiifiiiiiiii"
    rec_sz = struct.calcsize(fmt)  # 64
    for _ in range(count):
        n_items = struct.unpack_from("<i", b, pos)[0]
        pos += 4
        entries = []
        tree_id = None
        for _ in range(n_items):
            vals = struct.unpack_from(fmt, b, pos)
            pos += rec_sz
            tree_id = vals[0]
            entries.append({
                "skill_tree_id": vals[0],
                "skill_id": vals[1],
                "skill_group_id": vals[2],
                "min_skill_lv": vals[3],
                "max_skill_lv": vals[4],
                "lv": vals[5],
                "job_lv": vals[6],
                "jp_ratio": round(vals[7], 4),
                "need_skill_id": [vals[8], vals[9], vals[10]],
                "need_skill_lv": [vals[11], vals[12], vals[13]],
                "min_enhance": vals[14],
                "max_enhance": vals[15],
            })
        if tree_id is not None:
            trees[tree_id] = entries
    assert pos == len(b), f"db_skilltree.rdb: parsed {pos} != {len(b)}"
    return trees


def parse_skilltreedisplay_rdb(path: Path) -> dict[int, list[dict]]:
    b = path.read_bytes()
    count = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    displays: dict[int, list[dict]] = {}
    for i in range(count):
        job_id, slot_v, s1, s2, s3, s4, s5 = struct.unpack_from("<7i", body, i * 28)
        displays.setdefault(job_id, []).append({
            "slot_v": slot_v,
            "skills": [s1, s2, s3, s4, s5],
        })
    for rows in displays.values():
        rows.sort(key=lambda r: r["slot_v"])
    return displays


def parse_job_rdb(path: Path) -> list[dict]:
    """
    Parse db_job.rdb (292 bytes per record):
      JobInfo (32 bytes): id(i), text_id(i), stati_id(i), job_class(b), job_depth(b),
                          up_lv(h), up_jlv(h), available_job[4](4h), [padding/skill_tree_id?]
      Let's unpack ints and inspect icon_file_name[256] at offset 36!
    """
    b = path.read_bytes()
    count = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    jobs = []
    # JobInfoEx: 292 bytes total; last 260 bytes are job_icon(i) + icon_file_name(256s)
    # First 32 bytes: id(i), text_id(i), stati_id(i), job_class(b), job_depth(b), up_lv(h), up_jlv(h),
    #                 available_job[4](4h), icon_id_unused?(h)... let's check via raw ints first!
    for i in range(count):
        rec = body[i * 292:(i + 1) * 292]
        job_id, text_id, stat_id = struct.unpack_from("<iii", rec, 0)
        job_class, job_depth, up_lv, up_jlv = struct.unpack_from("<bbhh", rec, 12)
        avail = list(struct.unpack_from("<4h", rec, 18))
        # bytes 26..36 -> check where job_icon is (offset 32)
        icon_name = rec[36:292].split(b"\x00", 1)[0].decode("latin1", errors="replace")
        jobs.append({
            "id": job_id,
            "text_id": text_id,
            "stat_id": stat_id,
            "job_class": job_class,
            "job_depth": job_depth,
            "up_lv": up_lv,
            "up_jlv": up_jlv,
            "available_job": avail,
            "icon_file": icon_name,
        })
    return jobs


def main():
    print("Parsing db_string_fr.rdb & db_string_en.rdb...")
    str_fr = parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    str_en = parse_string_rdb(RDB_DIR / "db_string_en.rdb")
    print(f"  FR strings: {len(str_fr)}, EN strings: {len(str_en)}")

    print("Parsing db_job.rdb...")
    jobs = parse_job_rdb(RDB_DIR / "db_job.rdb")
    for j in jobs:
        j["name_fr"] = str_fr.get(j["text_id"], {}).get("value", "")
        j["name_en"] = str_en.get(j["text_id"], {}).get("value", "")
    print(f"  Jobs: {len(jobs)}")
    for j in jobs[:10]:
        print(f"    [{j['id']:3d}] depth={j['job_depth']} FR={j['name_fr']!r:25s} EN={j['name_en']!r}")

    print("Parsing db_skill.rdb...")
    skills = parse_skill_rdb(RDB_DIR / "db_skill.rdb")
    skill_by_id = {}
    for s in skills:
        raw_fr = str_fr.get(s["name_id"], {}).get("value", "")
        raw_en = str_en.get(s["name_id"], {}).get("value", "")
        s["raw_name_fr"] = raw_fr
        s["raw_name_en"] = raw_en
        s["name_fr"] = clean_tag(raw_fr)
        s["name_en"] = clean_tag(raw_en)
        s["tooltip_fr"] = str_fr.get(s["tooltip_id"], {}).get("value", "")
        s["tooltip_en"] = str_en.get(s["tooltip_id"], {}).get("value", "")
        skill_by_id[s["id"]] = s
    print(f"  Skills: {len(skills)}")

    print("Parsing db_skilltree.rdb...")
    trees = parse_skilltree_rdb(RDB_DIR / "db_skilltree.rdb")
    print(f"  Skill trees: {len(trees)}")

    print("Parsing db_skilltreedisplay.rdb...")
    displays = parse_skilltreedisplay_rdb(RDB_DIR / "db_skilltreedisplay.rdb")
    print(f"  Skill tree displays (jobs): {len(displays)}")

    # Classify skills: player (in job displays/trees) vs creature (in non-job skilltrees) vs other
    job_ids = {j["id"] for j in jobs}
    player_skill_ids = set()
    for jid, rows in displays.items():
        if jid in job_ids:
            for r in rows:
                for sid in r["skills"]:
                    if sid > 0:
                        player_skill_ids.add(sid)
    for tid, entries in trees.items():
        if tid in job_ids:
            for e in entries:
                if e["skill_id"] > 0:
                    player_skill_ids.add(e["skill_id"])

    creature_skill_ids = set()
    for tid, entries in trees.items():
        if tid not in job_ids:
            for e in entries:
                if e["skill_id"] > 0:
                    creature_skill_ids.add(e["skill_id"])

    for s in skills:
        sid = s["id"]
        in_p = sid in player_skill_ids
        in_c = sid in creature_skill_ids
        if in_p and in_c:
            s["category"] = "both"
        elif in_p:
            s["category"] = "player"
        elif in_c:
            s["category"] = "creature"
        else:
            s["category"] = "other"

    from collections import Counter
    print("  Skill categories:", dict(Counter(s["category"] for s in skills)))

    # Sanity check: find "Bénédiction" and "Abattre"
    print("\n=== SANITY CHECK: Bénédiction & Abattre ===")
    for target_name in ("Bénédiction", "Abattre"):
        matches = [s for s in skills if s["name_fr"] == target_name]
        for s in matches[:3]:
            print(f"  [{s['category']:8s}] id={s['id']} FR={s['name_fr']!r} EN={s['name_en']!r} cast={s['delay_cast_cs']/100}s cool={s['delay_cooltime_cs']/100}s mp={s['cost_mp']}+{s['cost_mp_per_skl']}/lv icon={s['icon_file']}")

    print("\n=== SANITY CHECK: Templier skill tree display ===")
    templier_jobs = [j for j in jobs if "Templier" in j["name_fr"] or "Templar" in j["name_en"]]
    for tj in templier_jobs:
        print(f"  Job {tj['id']}: {tj['name_fr']} ({tj['name_en']})")
        for row in displays.get(tj["id"], []):
            names = [skill_by_id[sid]["name_fr"] if sid in skill_by_id else "" for sid in row["skills"]]
            print(f"    row {row['slot_v']}: {names}")

    # Save structured JSON files
    (DATA_DIR / "jobs.json").write_text(json.dumps(jobs, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "skills.json").write_text(json.dumps(skills, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "skilltrees.json").write_text(json.dumps({str(k): v for k, v in trees.items()}, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "skilltreedisplay.json").write_text(json.dumps({str(k): v for k, v in displays.items()}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nSaved jobs.json, skills.json, skilltrees.json, skilltreedisplay.json successfully!")


if __name__ == "__main__":
    main()
