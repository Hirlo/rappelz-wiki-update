#!/usr/bin/env python3
"""
Step 3:
  1. Fetch the list of all 1,920 existing image filenames on Wiki Rappelz France (via API).
  2. Identify all player & creature skills whose icon (<Nom FR>.png / .jpg) is missing on the wiki.
  3. Extract their raw icon assets (.jpg/.dds/.tga/.png) from Rappelz_FR.zip (data.001..008).
  4. Convert them to .png via Pillow into extracted/icons/<Nom FR>.png + write MANIFEST.md.
"""

import io
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module
ex01 = import_module("01_extract_data_index")

ZIP_PATH = Path("/data2/Rappelz/Rappelz_FR.zip")
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
ICONS_DIR = Path(__file__).resolve().parent.parent / "extracted/icons"
FR_API = "https://rappelzfrance.fandom.com/fr/api.php"
USER_AGENT = "RappelzWikiFRSync/1.0 (icon audit)"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("'", " ").replace("’", " ").replace("-", " ").replace("_", " ")
    return " ".join(s.split())


def safe_filename(name: str) -> str:
    return re.sub(r'[\\/*?"<>|]', "_", name).strip()


def fetch_existing_wiki_images() -> set[str]:
    """Return exact lowercase filenames (with spaces normalized to '_', preserving accents/apostrophes/extension)."""
    existing = set()
    aicontinue = None
    while True:
        params = {"action": "query", "list": "allimages", "ailimit": 500, "format": "json"}
        if aicontinue:
            params["aicontinue"] = aicontinue
        url = f"{FR_API}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for img in data.get("query", {}).get("allimages", []):
            existing.add(img["name"].replace(" ", "_").lower())
        aicontinue = data.get("continue", {}).get("aicontinue")
        if not aicontinue:
            break
        time.sleep(0.2)
    return existing


def main():
    ICONS_DIR.mkdir(parents=True, exist_ok=True)

    print("1. Fetching existing images from Wiki Rappelz France...")
    existing_imgs = fetch_existing_wiki_images()
    print(f"   Existing unique image stems on Wiki FR: {len(existing_imgs)}")

    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    trees = json.loads((DATA_DIR / "skilltrees.json").read_text(encoding="utf-8"))
    displays = json.loads((DATA_DIR / "skilltreedisplay.json").read_text(encoding="utf-8"))
    skill_by_id = {s["id"]: s for s in skills}

    # Collect all relevant skill IDs (player displays + creature trees >= 1000)
    target_skills: dict[str, dict] = {}
    for rows in displays.values():
        for r in rows:
            for sid in r["skills"]:
                if sid in skill_by_id and skill_by_id[sid]["name_fr"] and skill_by_id[sid]["icon_file"]:
                    s = skill_by_id[sid]
                    target_skills.setdefault(norm(s["name_fr"]), s)
    for tid_str, entries in trees.items():
        if int(tid_str) >= 1000:
            for e in entries:
                sid = e["skill_id"]
                if sid in skill_by_id and skill_by_id[sid]["is_valid"] == 1 and skill_by_id[sid]["name_fr"] and skill_by_id[sid]["icon_file"]:
                    s = skill_by_id[sid]
                    target_skills.setdefault(norm(s["name_fr"]), s)

    # Match EXACT <Nom FR>.png filename (case-insensitive, spaces -> '_') so .jpg or missing-apostrophe files don't mask missing .pngs
    missing_skills = [
        s for s in target_skills.values()
        if f"{safe_filename(s['name_fr'])}.png".replace(" ", "_").lower() not in existing_imgs
        and not (ICONS_DIR / f"{safe_filename(s['name_fr'])}.png").exists()
    ]
    print(f"   Total target unique skills: {len(target_skills)}, missing icons on Wiki FR: {len(missing_skills)}")

    # Parse data.000 to locate the icon files
    print("2. Indexing data.000 for icon files...")
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        entries = ex01.parse_data000(zf.read("data.000"))
        # Map lowercase stem (and full lowercase name) -> entry
        entry_by_stem: dict[str, dict] = {}
        for e in entries:
            lname = e["name"].lower()
            if lname.endswith((".jpg", ".dds", ".png", ".tga")):
                stem = Path(lname).stem
                # Prefer .jpg or .png over .dds if both exist
                if stem not in entry_by_stem or lname.endswith((".png", ".jpg")):
                    entry_by_stem[stem] = e

        # Group needed extractions by data_file
        needed_by_pack: dict[str, dict[str, list[dict]]] = {}  # pack -> {enc_name: [skills]}
        entry_by_enc: dict[str, dict] = {}
        not_found = []

        for s in missing_skills:
            icon_stem = Path(s["icon_file"]).stem.lower()
            e = entry_by_stem.get(icon_stem)
            if not e:
                not_found.append(s)
                continue
            pack = e["data_file"]
            entry_by_enc[e["enc_name"]] = e
            needed_by_pack.setdefault(pack, {}).setdefault(e["enc_name"], []).append(s)

        print(f"   Matched {len(missing_skills) - len(not_found)} skills to {len(entry_by_enc)} unique icon files ({len(not_found)} not found in data.000)")

        converted = 0
        failed = 0
        manifest_rows = []

        for pack_name, enc_map in sorted(needed_by_pack.items()):
            items_sorted = sorted((entry_by_enc[enc] for enc in enc_map.keys()), key=lambda x: x["offset"])
            print(f"   Streaming {len(items_sorted)} icons from {pack_name}...")
            with zf.open(pack_name, "r") as pf:
                cur_pos = 0
                for item in items_sorted:
                    skip = item["offset"] - cur_pos
                    while skip > 0:
                        chunk = pf.read(min(skip, 4 * 1024 * 1024))
                        if not chunk:
                            raise EOFError(f"Unexpected EOF in {pack_name}")
                        skip -= len(chunk)
                        cur_pos += len(chunk)
                    raw_blob = pf.read(item["size"])
                    cur_pos += len(raw_blob)

                    # Detect if plain image or XOR-encoded (JPEG starts with FFD8, PNG 89504E47, DDS 'DDS ')
                    def is_img(b: bytes) -> bool:
                        return b[:2] == b"\xff\xd8" or b[:4] in (b"\x89PNG", b"DDS ") or b[:2] == b"BM"

                    img_bytes = raw_blob if is_img(raw_blob) else ex01.xor_decode(raw_blob)
                    try:
                        im = Image.open(io.BytesIO(img_bytes))
                        im = im.convert("RGBA")
                        for s in enc_map[item["enc_name"]]:
                            out_name = f"{safe_filename(s['name_fr'])}.png"
                            im.save(ICONS_DIR / out_name, format="PNG")
                            converted += 1
                            manifest_rows.append((s["id"], s["name_fr"], item["name"], out_name))
                    except Exception as ex:
                        failed += len(enc_map[item["enc_name"]])

        manifest_lines = [
            "# Manifeste — Icônes de compétences extraites (PNG)",
            "",
            f"- **Icônes converties en PNG** : **{converted}** (`extracted/icons/`)",
            f"- **Introuvables dans data.000** : **{len(not_found)}**",
            f"- **Erreurs de décodage image** : **{failed}**",
            "",
            "| Skill ID | Compétence FR | Fichier source client | Fichier PNG généré |",
            "|---:|---|---|---|",
        ]
        for r in sorted(manifest_rows, key=lambda x: x[1]):
            manifest_lines.append(f"| {r[0]} | {r[1]} | `{r[2]}` | `{r[3]}` |")
        (ICONS_DIR / "MANIFEST.md").write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")
        print(f"\nDone! Converted {converted} icons to PNG (failed={failed}, not_found={len(not_found)}).")


if __name__ == "__main__":
    main()
