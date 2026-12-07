#!/usr/bin/env python3
"""
Phase 1.2 — Résorption des fichiers brisés (`Pages avec des liens de fichiers brisés`).
Dry-run par défaut ; passer --apply pour téléverser les icônes manquantes et corriger les appels cassés.

Stratégie :
  1. Liste les fichiers manquants sur le wiki live depuis `Catégorie:Pages avec des liens de fichiers brisés`.
  2. Pour chaque fichier `.png` manquant :
     a) S'il correspond à un fichier déjà extrait dans `extracted/icons/` (ex. `:` remplacé par `_` sur disque),
        le téléverse directement sous le nom exact attendu par le wiki.
     b) Sinon, cherche la compétence correspondante dans `data/skills.json` (par nom FR ou EN normalisé),
        extrait son `icon_file` depuis `/data2/Rappelz/Rappelz_FR.zip`, le convertit en PNG et le téléverse.
"""

import argparse
import io
import json
import os
import sys
import time
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

pub = import_module("09_publish_wiki")
ex01 = import_module("01_extract_data_index")

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ICONS_DIR = BASE_DIR / "extracted/icons"
ZIP_PATH = Path("/data2/Rappelz/Rappelz_FR.zip")


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace(":", " ").replace("_", " ").replace("'", " ").replace("’", " ").replace("-", " ")
    return " ".join(s.split())


def collect_missing_files(client) -> Counter:
    pages = []
    cont = {}
    while True:
        res = client.get({
            "action": "query",
            "list": "categorymembers",
            "cmtitle": "Catégorie:Pages avec des liens de fichiers brisés",
            "cmlimit": "500",
            **cont,
        })
        pages.extend([m["title"] for m in res.get("query", {}).get("categorymembers", [])])
        if "continue" in res:
            cont = res["continue"]
        else:
            break

    missing_counts: Counter = Counter()
    for i in range(0, len(pages), 20):
        batch = pages[i:i + 20]
        res = client.get({
            "action": "query",
            "prop": "images",
            "titles": "|".join(batch),
            "imlimit": "500",
        })
        all_imgs = set()
        page_imgs = {}
        for p in res.get("query", {}).get("pages", {}).values():
            imgs = [im["title"] for im in p.get("images", [])]
            page_imgs[p["title"]] = imgs
            all_imgs.update(imgs)

        missing_imgs = set()
        img_list = sorted(all_imgs)
        for j in range(0, len(img_list), 50):
            sub = img_list[j:j + 50]
            ires = client.get({"action": "query", "prop": "imageinfo", "titles": "|".join(sub)})
            for pid, ip in ires.get("query", {}).get("pages", {}).items():
                if int(pid) < 0 or "missing" in ip or not ip.get("imageinfo"):
                    missing_imgs.add(ip["title"])

        for imgs in page_imgs.values():
            for im in imgs:
                if im in missing_imgs:
                    missing_counts[im] += 1

    return missing_counts


def extract_zip_icons_batch(zip_path: Path, needed_stems: set[str]) -> dict[str, bytes]:
    """Extract all requested icon stems from Rappelz_FR.zip and return {stem_lower: png_bytes}."""
    results: dict[str, bytes] = {}
    with zipfile.ZipFile(zip_path, "r") as zf:
        entries = ex01.parse_data000(zf.read("data.000"))
        entry_by_stem: dict[str, dict] = {}
        for e in entries:
            lname = e["name"].lower()
            if lname.endswith((".jpg", ".dds", ".png", ".tga")):
                stem = Path(lname).stem
                if stem not in entry_by_stem or lname.endswith((".png", ".jpg")):
                    entry_by_stem[stem] = e

        by_pack: dict[str, list[tuple[str, dict]]] = {}
        for st in needed_stems:
            e = entry_by_stem.get(st.lower())
            if e:
                by_pack.setdefault(e["data_file"], []).append((st.lower(), e))

        for pack_name, items in sorted(by_pack.items()):
            # Deduplicate by offset
            items.sort(key=lambda x: x[1]["offset"])
            with zf.open(pack_name, "r") as pf:
                cur_pos = 0
                cache_offset: dict[int, bytes] = {}
                for st, item in items:
                    off = item["offset"]
                    if off in cache_offset:
                        results[st] = cache_offset[off]
                        continue
                    skip = off - cur_pos
                    while skip > 0:
                        chunk = pf.read(min(skip, 4 * 1024 * 1024))
                        if not chunk:
                            break
                        skip -= len(chunk)
                        cur_pos += len(chunk)
                    raw_blob = pf.read(item["size"])
                    cur_pos += len(raw_blob)
                    is_img = raw_blob[:2] in (b"\xff\xd8", b"BM") or raw_blob[:4] in (b"\x89PNG", b"DDS ")
                    img_bytes = raw_blob if is_img else ex01.xor_decode(raw_blob)
                    im = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
                    buf = io.BytesIO()
                    im.save(buf, format="PNG")
                    png_bytes = buf.getvalue()
                    cache_offset[off] = png_bytes
                    results[st] = png_bytes
    return results


def main():
    parser = argparse.ArgumentParser(description="Phase 1.2: Upload missing skill icons to fix broken file links")
    parser.add_argument("--apply", action="store_true", help="Upload missing icons to Fandom")
    parser.add_argument("--delay", type=float, default=1.2, help="Delay between uploads")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    client = pub.MediaWikiClient(pub.API_URL)
    if args.apply:
        client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    else:
        print("=== DRY-RUN MODE (pass --apply to upload) ===")

    print("1. Scan des fichiers brisés sur le wiki live...")
    missing = collect_missing_files(client)
    print(f"   {len(missing)} fichiers manquants uniques ({sum(missing.values())} références)")

    # Local icons map
    local_icons = {p.name: p for p in ICONS_DIR.glob("*.png")}
    local_by_norm = {norm(p.stem): p for p in ICONS_DIR.glob("*.png")}

    # Skills map (FR and EN -> icon_file)
    skills = json.loads((DATA_DIR / "skills.json").read_text(encoding="utf-8"))
    skill_icon_by_norm: dict[str, str] = {}
    for s in skills:
        ic = s.get("icon_file")
        if not ic:
            continue
        if s.get("name_fr"):
            skill_icon_by_norm.setdefault(norm(s["name_fr"]), ic)
        if s.get("name_en"):
            skill_icon_by_norm.setdefault(norm(s["name_en"]), ic)

    # Plan uploads: (wiki_filename, source_type, source_ref, count)
    plan = []
    still_missing = []
    for full_title, cnt in missing.most_common():
        bare = full_title.replace("Fichier:", "")
        if bare in (".jpg", "-.png"):
            still_missing.append((cnt, bare, "syntaxe vide dans wikitexte"))
            continue
        ext = Path(bare).suffix.lower()
        stem = Path(bare).stem
        if ext != ".png":
            # Only upload PNGs for .png requests (avoid uploading PNG bytes under .jpg/.gif name)
            still_missing.append((cnt, bare, f"extension {ext}"))
            continue
        if bare in local_icons:
            plan.append((bare, "local", local_icons[bare], cnt))
        elif norm(stem) in local_by_norm:
            plan.append((bare, "local", local_by_norm[norm(stem)], cnt))
        elif norm(stem) in skill_icon_by_norm:
            plan.append((bare, "zip", skill_icon_by_norm[norm(stem)], cnt))
        else:
            still_missing.append((cnt, bare, "introuvable dans RDB/icons"))

    print(f"\nPlan de téléversement : {len(plan)} icônes PNG (couvrant {sum(x[3] for x in plan)} références de pages)")
    for bare, src_type, ref, cnt in plan:
        print(f"  [{src_type:5s}] ({cnt:2d}x) {bare}  <=  {ref.name if isinstance(ref, Path) else ref}")

    print(f"\nNon résolus automatiquement : {len(still_missing)} fichiers")
    for cnt, bare, why in still_missing[:20]:
        print(f"  ({cnt:2d}x) {bare} ({why})")

    if not args.apply:
        return

    # Extract needed zip icons in one streaming pass
    needed_stems = {ref for _, src_type, ref, _ in plan if src_type == "zip"}
    zip_pngs: dict[str, bytes] = {}
    if needed_stems:
        print(f"\nExtraction de {len(needed_stems)} icônes depuis Rappelz_FR.zip...")
        zip_pngs = extract_zip_icons_batch(ZIP_PATH, needed_stems)
        print(f"   Extraites : {len(zip_pngs)}/{len(needed_stems)}")

    ok = 0
    for bare, src_type, ref, cnt in plan:
        try:
            if src_type == "local":
                png_bytes = ref.read_bytes()
            else:
                png_bytes = zip_pngs.get(ref.lower())
                if not png_bytes:
                    print(f"  [SKIP] {bare}: asset '{ref}' non trouvé dans data.000")
                    continue

            for attempt in range(4):
                res = client.post_multipart(
                    fields={
                        "action": "upload",
                        "filename": bare,
                        "comment": "Phase 1.2 : téléversement de l'icône de compétence manquante depuis le client FR",
                        "ignorewarnings": "1",
                        "token": client.csrf_token,
                    },
                    file_field="file",
                    filename=bare,
                    file_bytes=png_bytes,
                    content_type="image/png",
                )
                if res.get("error", {}).get("code") == "ratelimited":
                    wait = 25 * (attempt + 1)
                    print(f"  [WAIT] {bare}: ratelimited, pause {wait}s...")
                    time.sleep(wait)
                    continue
                status = res.get("upload", {}).get("result", res)
                print(f"  [UP]   {bare}: {status}")
                if status == "Success":
                    ok += 1
                break
            time.sleep(args.delay)
        except Exception as e:
            print(f"  [ERR]  {bare}: {e}")

    print(f"\nTerminé : {ok}/{len(plan)} icônes téléversées.")


if __name__ == "__main__":
    main()
