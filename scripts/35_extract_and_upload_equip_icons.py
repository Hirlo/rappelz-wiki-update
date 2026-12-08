#!/usr/bin/env python3
"""
35_extract_and_upload_equip_icons.py
Extracts all unique equipment icons from /data2/Rappelz/Rappelz_FR (data.000..008)
as PNGs into extracted/equip_icons/Icone_equip_<stem>.png, and optionally uploads
missing ones to Wiki Rappelz France (--upload).
"""
import argparse
import http.cookiejar
import io
import json
import mimetypes
import os
import re
import struct
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

p01 = import_module("01_extract_data_index")
p02 = import_module("02_parse_rdb")
p15 = import_module("15_generate_equipment")
p18 = import_module("18_generate_boss_cards_consumables")
p18c = import_module("18c_generate_consumables_table")

BASE_DIR = Path(__file__).resolve().parent.parent
RDB_DIR = BASE_DIR / "extracted/rdb"
GAME_DIR = Path("/data2/Rappelz/Rappelz_FR")
OUT_DIR = BASE_DIR / "extracted/equip_icons"

API_URL = "https://rappelzfrance.fandom.com/fr/api.php"
USER_AGENT = "RappelzWikiFRBot/1.0 (Hirlorwin equip icons)"


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def sanitize_wiki_stem(stem: str) -> str:
    # MediaWiki forbids :, #, <, >, [, ], |, {, }
    return re.sub(r"[:#<>\[\]|{}\s]+", "_", stem.strip()).strip("_")


def equip_wiki_filename(icon_stem: str) -> str:
    return f"Icone_equip_{sanitize_wiki_stem(icon_stem)}.png"


def build_code_to_icon() -> dict[int, str]:
    refs = p18c.load_item_refs()
    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    out = {}
    for i in range(cnt):
        rec = body[i * 352 : (i + 1) * 352]
        code = struct.unpack_from("<i", rec, 0)[0]
        icon_idx = struct.unpack_from("<H", rec, 258)[0]
        if 0 <= icon_idx < len(refs) and refs[icon_idx]:
            out[code] = refs[icon_idx]
    return out


def build_name_to_icon() -> dict[str, str]:
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    refs = p18c.load_item_refs()
    b = (RDB_DIR / "db_item.rdb").read_bytes()
    cnt = struct.unpack_from("<I", b, 128)[0]
    body = b[132:]
    out = {}
    for i in range(cnt):
        rec = body[i * 352 : (i + 1) * 352]
        code, name_id = struct.unpack_from("<2i", rec, 0)
        icon_idx = struct.unpack_from("<H", rec, 258)[0]
        if 0 <= icon_idx < len(refs) and refs[icon_idx]:
            nm = p18.clean_name(str_fr.get(name_id, {}).get("value", ""))
            if nm and nm.lower() not in out:
                out[nm.lower()] = refs[icon_idx]
    return out


def collect_equipment_icon_stems() -> list[str]:
    str_fr = p02.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    items = p15.parse_items(str_fr)
    code_to_icon = build_code_to_icon()

    weapons = p15.dedup_items([it for it in items if it["group"] == 1 and it["class"] in p15.WEAPON_CLASS_FR])
    armors = p15.dedup_items([it for it in items if it["group"] in p15.ARMOR_GROUP_FR])
    accs = p15.dedup_items([it for it in items if it["group"] in (9, 10) and it["class"] in p15.ACC_CLASS_FR])
    all_eq = weapons + armors + accs
    stems = {code_to_icon[it["code"]] for it in all_eq if it["code"] in code_to_icon}

    # Also include all bags (grp 17, 19) and emblems (grp 25)
    for it in items:
        if it["group"] in (17, 19, 25) and it["code"] in code_to_icon:
            stems.add(code_to_icon[it["code"]])

    # Also include all Décorations (costumes, spallières, sacs, ailes, coiffes, etc.)
    deco_lua = BASE_DIR / "output/lua_catalogs/Module__Décorations__data.lua"
    if deco_lua.exists():
        name_to_icon = build_name_to_icon()
        names = [n.replace('\\"', '"') for n in re.findall(r'n="((?:[^"\\]|\\.)*)"', deco_lua.read_text(encoding="utf-8"))]
        for nm in names:
            ic = name_to_icon.get(nm.lower())
            if ic:
                stems.add(ic)

    # Also include all Combinaisons result items
    comb_lua = BASE_DIR / "output/lua_catalogs/Module__Combinaisons__data.lua"
    if comb_lua.exists():
        name_to_icon = build_name_to_icon()
        r_names = [n.replace('\\"', '"') for n in re.findall(r'r="((?:[^"\\]|\\.)*)"', comb_lua.read_text(encoding="utf-8"))]
        for nm in r_names:
            ic = name_to_icon.get(nm.lower())
            if ic:
                stems.add(ic)

    return sorted(stems)


def extract_icon_png(entries: dict, icon_stem: str, dst: Path) -> bool:
    if dst.exists() and dst.stat().st_size > 0:
        return True
    for ext in (".jpg", ".png", ".tga", ".dds"):
        e = entries.get((icon_stem + ext).lower())
        if e:
            with open(GAME_DIR / e["data_file"], "rb") as f:
                f.seek(e["offset"])
                raw = f.read(e["size"])
            if not (raw.startswith(b"\xff\xd8") or raw.startswith(b"\x89PNG")):
                raw = p01.xor_decode(raw)
            try:
                img = Image.open(io.BytesIO(raw)).convert("RGBA")
                img.save(dst, format="PNG")
                return True
            except Exception:
                continue
    return False


class WikiUploader:
    def __init__(self):
        cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        self.opener.addheaders = [("User-Agent", USER_AGENT)]

    def get(self, params: dict) -> dict:
        qs = urllib.parse.urlencode({"format": "json", **params})
        with self.opener.open(f"{API_URL}?{qs}", timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def post_form(self, data: dict) -> dict:
        body = urllib.parse.urlencode({"format": "json", **data}).encode("utf-8")
        req = urllib.request.Request(API_URL, data=body, method="POST")
        with self.opener.open(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def post_multipart(self, fields: dict, file_field: str, filename: str, file_bytes: bytes) -> dict:
        boundary = f"----WebKitFormBoundary{uuid.uuid4().hex}"
        parts = []
        for k, v in fields.items():
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))
        ctype = mimetypes.guess_type(filename)[0] or "image/png"
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{filename}\"\r\n"
            f"Content-Type: {ctype}\r\n\r\n".encode("utf-8")
            + file_bytes
            + b"\r\n"
        )
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        body = b"".join(parts)
        req = urllib.request.Request(
            API_URL,
            data=body,
            method="POST",
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        with self.opener.open(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))

    def login(self, user: str, pwd: str) -> str:
        tok = self.get({"action": "query", "meta": "tokens", "type": "login"})["query"]["tokens"]["logintoken"]
        res = self.post_form({"action": "login", "lgname": user, "lgpassword": pwd, "lgtoken": tok})
        if res.get("login", {}).get("result") != "Success":
            raise RuntimeError(f"Login failed: {res}")
        return self.get({"action": "query", "meta": "tokens", "type": "csrf"})["query"]["tokens"]["csrftoken"]

    def list_existing_equip_icons(self) -> set[str]:
        existing = set()
        aicontinue = None
        while True:
            params = {
                "action": "query",
                "list": "allimages",
                "aiprefix": "Icone_equip_",
                "ailimit": 500,
            }
            if aicontinue:
                params["aicontinue"] = aicontinue
            d = self.get(params)
            for im in d.get("query", {}).get("allimages", []):
                existing.add(im["name"].lower())
            if "continue" in d and "aicontinue" in d["continue"]:
                aicontinue = d["continue"]["aicontinue"]
            else:
                break
        return existing

    def upload_file(self, csrf: str, wiki_name: str, path: Path) -> str:
        raw = path.read_bytes()
        for attempt in range(6):
            try:
                res = self.post_multipart(
                    {
                        "action": "upload",
                        "format": "json",
                        "filename": wiki_name,
                        "comment": "Import icône d'équipement officielle du jeu",
                        "ignorewarnings": "1",
                        "token": csrf,
                    },
                    "file",
                    wiki_name,
                    raw,
                )
            except Exception as e:
                wait = 15 * (attempt + 1)
                print(f"    [NET-ERR] {wiki_name}: {e} -> waiting {wait}s...", flush=True)
                time.sleep(wait)
                continue
            if res.get("upload", {}).get("result") == "Success":
                return "OK"
            err = res.get("error", {})
            code = err.get("code", "")
            if code == "ratelimited":
                wait = 25 * (attempt + 1)
                print(f"    [RATE-LIMIT] {wiki_name}: waiting {wait}s...", flush=True)
                time.sleep(wait)
                continue
            if code == "fileexists-no-change":
                return "EXISTS"
            return f"ERR({code}: {err.get('info', res)})"
        return "ERR(max_retries)"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload", action="store_true", help="Upload missing icons to Fandom")
    parser.add_argument("--delay", type=float, default=1.3, help="Delay between uploads (s)")
    parser.add_argument("--limit", type=int, default=0, help="Max uploads (0 = all)")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("1. Collecting unique equipment icon stems from db_item.rdb...", flush=True)
    stems = collect_equipment_icon_stems()
    print(f"   {len(stems)} unique icon stems.", flush=True)

    print("2. Extracting PNGs from Rappelz_FR data.000..008...", flush=True)
    entries = {e["name"].lower(): e for e in p01.parse_data000((GAME_DIR / "data.000").read_bytes())}
    ok_ext = 0
    missing_ext = []
    extracted_files: list[tuple[str, Path]] = []
    for stem in stems:
        wname = equip_wiki_filename(stem)
        dst = OUT_DIR / wname
        if extract_icon_png(entries, stem, dst):
            ok_ext += 1
            extracted_files.append((wname, dst))
        else:
            missing_ext.append(stem)

    print(f"   Extracted/cached: {ok_ext}/{len(stems)} PNGs in {OUT_DIR}", flush=True)
    if missing_ext:
        print(f"   Missing in game data ({len(missing_ext)}): {missing_ext}", flush=True)

    if not args.upload:
        print("\n=== EXTRACT-ONLY MODE (pass --upload to upload to Fandom) ===")
        return

    load_env(BASE_DIR / ".env")
    user = os.getenv("WIKI_BOT_USER")
    pwd = os.getenv("WIKI_BOT_PASS")
    if not user or not pwd:
        sys.exit("Missing WIKI_BOT_USER / WIKI_BOT_PASS in .env")

    wiki = WikiUploader()
    print("3. Checking already-uploaded Icone_equip_* on Wiki FR...", flush=True)
    existing = wiki.list_existing_equip_icons()
    todo = [(w, p) for w, p in extracted_files if w.lower() not in existing]
    print(f"   Already on wiki: {len(extracted_files) - len(todo)} | To upload: {len(todo)}", flush=True)
    if not todo:
        print("All equipment icons are already uploaded!")
        return

    csrf = wiki.login(user, pwd)
    print(f"Logged in as {user}. Uploading {len(todo)} icons...", flush=True)
    targets = todo[: args.limit] if args.limit > 0 else todo
    ok = exists = err = 0
    for i, (wname, path) in enumerate(targets, 1):
        st = wiki.upload_file(csrf, wname, path)
        if st == "OK":
            ok += 1
        elif st == "EXISTS":
            exists += 1
        else:
            err += 1
            print(f"  [{i}/{len(targets)}] {wname}: {st}", flush=True)
        if i % 25 == 0 or i == len(targets):
            print(f"  Progress: {i}/{len(targets)} (ok={ok}, exists={exists}, err={err})", flush=True)
        time.sleep(args.delay)

    print(f"Done! Uploaded={ok}, Exists={exists}, Errors={err}", flush=True)


if __name__ == "__main__":
    main()
