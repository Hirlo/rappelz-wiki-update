#!/usr/bin/env python3
"""
Generate all 42 up-to-date (2026) clickable skill tree PNG images matching the EXACT
<imagemap> pixel coordinates of Modèle:Arbre de compétence on Wiki Rappelz France:
  - Canvas: 344 x 610 px (Rappelz dark UI theme)
  - Job tabs JOB0..JOB3: (15+i*29, 11) 23x23 px
  - Skill grid SKILL{c}{r} (c=1..5, r=1..9): (27+(c-1)*64, 46+(r-1)*64) 34x34 px
  - Prerequisite arrows drawn from db_skilltree.rdb (need_skill_id)
  - Icons read directly from /data2/Rappelz/Rappelz_FR/ (data.000..data.008)
"""

import io
import json
import re
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
ex01 = import_module("01_extract_data_index")

BASE_DIR = Path(__file__).resolve().parent.parent
SOURCE_DIR = Path("/data2/Rappelz/Rappelz_FR")
DATA_DIR = BASE_DIR / "data"
ARBRES_DIR = BASE_DIR / "output/personnages/arbres"
OUT_DIR = BASE_DIR / "extracted/tree_images"

CANVAS_W, CANVAS_H = 344, 610


def is_img(b: bytes) -> bool:
    return b[:2] == b"\xff\xd8" or b[:4] in (b"\x89PNG", b"DDS ") or b[:2] == b"BM"


class AssetLoader:
    def __init__(self, source_dir: Path):
        self.source_dir = source_dir
        entries = ex01.parse_data000((source_dir / "data.000").read_bytes())
        self.by_stem: dict[str, dict] = {}
        for e in entries:
            lname = e["name"].lower()
            if lname.endswith((".jpg", ".png", ".dds", ".tga")):
                stem = Path(lname).stem
                if stem not in self.by_stem or lname.endswith((".png", ".jpg")):
                    self.by_stem[stem] = e
        self._cache: dict[str, Image.Image | None] = {}

    def get_icon(self, icon_file: str, size: tuple[int, int]) -> Image.Image | None:
        if not icon_file:
            return None
        stem = Path(icon_file).stem.lower()
        key = f"{stem}:{size[0]}x{size[1]}"
        if key in self._cache:
            return self._cache[key]
        e = self.by_stem.get(stem)
        if not e:
            self._cache[key] = None
            return None
        with open(self.source_dir / e["data_file"], "rb") as pf:
            pf.seek(e["offset"])
            raw = pf.read(e["size"])
        blob = raw if is_img(raw) else ex01.xor_decode(raw)
        try:
            im = Image.open(io.BytesIO(blob)).convert("RGBA").resize(size, Image.Resampling.LANCZOS)
            self._cache[key] = im
            return im
        except Exception:
            self._cache[key] = None
            return None


def draw_arrow(draw: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, color=(210, 185, 110, 220)):
    draw.line([(x1, y1), (x2, y2)], fill=color, width=2)
    # Small arrowhead near (x2, y2)
    dx, dy = x2 - x1, y2 - y1
    if abs(dy) >= abs(dx):
        sign = 1 if dy > 0 else -1
        draw.polygon([(x2, y2), (x2 - 4, y2 - 6 * sign), (x2 + 4, y2 - 6 * sign)], fill=color)
    else:
        sign = 1 if dx > 0 else -1
        draw.polygon([(x2, y2), (x2 - 6 * sign, y2 - 4), (x2 - 6 * sign, y2 + 4)], fill=color)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jobs = json.loads((DATA_DIR / "jobs.json").read_text(encoding="utf-8"))
    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    trees = json.loads((DATA_DIR / "skilltrees.json").read_text(encoding="utf-8"))
    displays = json.loads((DATA_DIR / "skilltreedisplay.json").read_text(encoding="utf-8"))

    jobs_by_id = {j["id"]: j for j in jobs}
    jobs_by_name = {j["name_fr"].lower(): j for j in jobs}
    skill_by_id = {s["id"]: s for s in skills}

    # Map job_id -> tree_id (1..42) via Jaccard
    disp_sets = {
        int(jid_s): {sid for r in rows for sid in r["skills"] if sid > 0}
        for jid_s, rows in displays.items()
        if int(jid_s) in jobs_by_id
    }
    job_to_tree: dict[int, int] = {}
    for tid_s, entries in trees.items():
        tid = int(tid_s)
        if tid > 42:
            continue
        tset = {e["skill_id"] for e in entries if e["skill_id"] > 0}
        best_jid = max(disp_sets.keys(), key=lambda jid: len(tset & disp_sets[jid]) / max(1, len(tset | disp_sets[jid])))
        job_to_tree[best_jid] = tid

    loader = AssetLoader(SOURCE_DIR)
    generated = 0

    for j in sorted(jobs, key=lambda x: x["id"]):
        arbre_file = ARBRES_DIR / f"{j['name_fr']}.wiki"
        if not arbre_file.exists():
            continue
        wt = arbre_file.read_text(encoding="utf-8")
        m_img = re.search(r"^\| IMAGENAME\s*=\s*(.+)$", wt, re.M)
        imagename = m_img.group(1).strip() if m_img else f"{j['name_fr'].lower()}.png"

        # Job tabs JOB0..JOB3
        job_tabs = []
        for idx in range(4):
            mj = re.search(rf"^\| JOB{idx}\s*=\s*(.+)$", wt, re.M)
            job_tabs.append(mj.group(1).strip() if mj else "")

        # Create Rappelz dark UI background
        img = Image.new("RGBA", (CANVAS_W, CANVAS_H), (22, 24, 30, 255))
        draw = ImageDraw.Draw(img)

        # Outer border + top bar background
        draw.rectangle([0, 0, CANVAS_W - 1, CANVAS_H - 1], outline=(95, 86, 68, 255), width=2)
        draw.rectangle([2, 2, CANVAS_W - 3, 39], fill=(34, 37, 46, 255))
        draw.line([(2, 39), (CANVAS_W - 3, 39)], fill=(95, 86, 68, 255), width=1)

        # Draw subtle 5x9 empty slot frames
        for r in range(1, 10):
            for c in range(1, 6):
                x1 = 27 + (c - 1) * 64
                y1 = 46 + (r - 1) * 64
                draw.rectangle([x1 - 2, y1 - 2, x1 + 35, y1 + 35], fill=(28, 31, 38, 255), outline=(48, 52, 62, 255), width=1)

        # Draw JOB0..JOB3 tab icons
        for idx, jname in enumerate(job_tabs):
            if not jname or jname.lower() == "none":
                continue
            tx = 15 + idx * 29
            ty = 11
            is_cur = (jname.lower() == j["name_fr"].lower())
            border_col = (230, 195, 95, 255) if is_cur else (90, 95, 110, 255)
            draw.rectangle([tx - 1, ty - 1, tx + 23, ty + 23], fill=(40, 44, 54, 255), outline=border_col, width=2 if is_cur else 1)
            jobj = jobs_by_name.get(jname.lower())
            if jobj:
                jicon = loader.get_icon(jobj["icon_file"], (22, 22))
                if jicon:
                    img.paste(jicon, (tx, ty), jicon)

        # Map skill_id -> (col, row, cx, cy) for this job's display
        pos_by_sid: dict[int, tuple[int, int, int, int]] = {}
        for row in displays.get(str(j["id"]), []):
            r = row["slot_v"]
            for c, sid in enumerate(row["skills"], start=1):
                if sid > 0 and sid in skill_by_id:
                    x1 = 27 + (c - 1) * 64
                    y1 = 46 + (r - 1) * 64
                    pos_by_sid[sid] = (c, r, x1 + 17, y1 + 17)

        # Draw prerequisite arrows BEFORE icons so arrows sit cleanly under frames
        tid = job_to_tree.get(j["id"])
        if tid:
            drawn_edges = set()
            for e in trees.get(str(tid), []):
                sid = e["skill_id"]
                if sid not in pos_by_sid:
                    continue
                c2, r2, cx2, cy2 = pos_by_sid[sid]
                for pid in e["need_skill_id"]:
                    if pid in pos_by_sid and pid != sid and (pid, sid) not in drawn_edges:
                        drawn_edges.add((pid, sid))
                        c1, r1, cx1, cy1 = pos_by_sid[pid]
                        # Draw clean arrows only between adjacent slots (matches in-game Rappelz UI)
                        if c1 == c2 and r2 == r1 + 1:
                            draw_arrow(draw, cx1, cy1 + 19, cx2, cy2 - 20)
                        elif r1 == r2 and abs(c2 - c1) == 1:
                            dx = 19 if c2 > c1 else -19
                            draw_arrow(draw, cx1 + dx, cy1, cx2 - dx, cy2)

        # Paste skill icons at exact <imagemap> rect positions
        for sid, (c, r, cx, cy) in pos_by_sid.items():
            x1 = 27 + (c - 1) * 64
            y1 = 46 + (r - 1) * 64
            sk = skill_by_id[sid]
            sicon = loader.get_icon(sk["icon_file"], (34, 34))
            draw.rectangle([x1 - 2, y1 - 2, x1 + 35, y1 + 35], fill=(15, 16, 20, 255), outline=(145, 130, 95, 255), width=1)
            if sicon:
                img.paste(sicon, (x1, y1), sicon)

        out_path = OUT_DIR / imagename
        img.save(out_path, format="PNG")
        generated += 1

    print(f"Generated {generated} up-to-date 2026 skill tree PNGs in {OUT_DIR}")


if __name__ == "__main__":
    main()
