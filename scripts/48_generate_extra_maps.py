#!/usr/bin/env python3
"""
Script 48 : Extrait, assemble et uploade les 26 cartes interactives manquantes
(zones spéciales + donjons avec textures V256/worldmap) et génère leurs JSON
Fandom Interactive Maps dans output/maps/.
"""

import importlib.util
import io
import json
import os
import pathlib
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = pathlib.Path("/data2/Rappelz/Rappelz_FR")
OUT_MAPS = ROOT / "extracted" / "maps" / "extra"
OUT_JSON = ROOT / "output" / "maps"
TILE_SIZE = 16128

# (key, titre Carte:, nom_fichier_image, tx, ty)
EXTRA_MAPS = [
    ("maitre",             "Domaine de Maître",             "Carte_Zone_Domaine_Maitre.jpg",         1,  2),
    ("sous_monde",         "Sous-Monde Crépusculaire",      "Carte_Zone_Sous_Monde.jpg",             4,  1),
    ("cubric",             "Cubric",                        "Carte_Zone_Cubric.jpg",                 6,  1),
    ("cale",               "Cale",                          "Carte_Zone_Cale.jpg",                  11,  2),
    ("grand_bazar",        "Grand Bazar",                   "Carte_Zone_Grand_Bazar.jpg",           12,  4),
    ("devildom",           "Devildom",                      "Carte_Zone_Devildom.jpg",               1,  3),
    ("forteresse",         "La Forteresse Céleste",         "Carte_Zone_Forteresse_Celeste.jpg",     1,  6),
    ("espoir",             "Donjon Espoir",                 "Carte_Zone_Donjon_Espoir.jpg",          1,  1),
    ("ours",               "Repaire des Ours",              "Carte_Zone_Repaire_Ours.jpg",           5,  0),
    ("grande_foret",       "Grande Forêt Sombre",           "Carte_Zone_Grande_Foret_Sombre.jpg",    2,  7),
    ("griffe_noire",       "Antre de la Griffe-Noire",      "Carte_Zone_Griffe_Noire.jpg",          12,  9),
    ("antre_dragons",      "Antre des Dragons",             "Carte_Zone_Antre_Dragons.jpg",         12, 10),
    ("cimetiere",          "Cimetière des Nécromanciens",   "Carte_Zone_Cimetiere_Necro.jpg",        7,  0),
    ("mines_2",            "Deuxième Mine Oubliée",         "Carte_Zone_Mines_Oubliees_2.jpg",      13,  6),
    ("cristal_2",          "Deuxième Vallée de Cristal",    "Carte_Zone_Vallee_Cristal_2.jpg",      13,  5),
    ("el_kassia",          "El Kassia",                     "Carte_Zone_El_Kassia.jpg",             12,  7),
    ("labyrinthe",         "Labyrinthe des Éclairés",       "Carte_Zone_Labyrinthe_Eclaires.jpg",    4,  0),
    ("halloween_1",        "Monde Magique d'Halloween (1)", "Carte_Zone_Halloween_1.jpg",           12,  0),
    ("halloween_2",        "Monde Magique d'Halloween (2)", "Carte_Zone_Halloween_2.jpg",           10,  0),
    ("mines_1",            "Première Mine Oubliée",         "Carte_Zone_Mines_Oubliees_1.jpg",      13,  0),
    ("cristal_1",          "Première Vallée de Cristal",    "Carte_Zone_Vallee_Cristal_1.jpg",      13,  3),
    ("brise_dune",         "Repaire de Brise-Dune",         "Carte_Zone_Brise_Dune.jpg",            12,  8),
    ("palmir_1",           "Sanctuaire de Palmir 1",        "Carte_Zone_Palmir_1.jpg",              13,  8),
    ("palmir_2",           "Sanctuaire de Palmir 2",        "Carte_Zone_Palmir_2.jpg",              13,  9),
    ("clair_lune_1",       "Temple du Clair de Lune 1",     "Carte_Zone_Clair_de_Lune_1.jpg",       13,  4),
    ("clair_lune_2",       "Temple du Clair de Lune 2",     "Carte_Zone_Clair_de_Lune_2.jpg",       13,  7),
]

CATEGORY_DEFS = [
    {"id": "teleporter",  "name": "Téléporteurs",                "color": "#38bdf8", "icon": "Icone_pnj_teleporteur.png"},
    {"id": "merchant",    "name": "Marchands & Équipements",     "color": "#f59e0b", "icon": "Icone_pnj_marchand.png"},
    {"id": "bank",        "name": "Banquiers & Hôtel des Ventes","color": "#eab308", "icon": "Icone_pnj_banquier.png"},
    {"id": "craft",       "name": "Forgerons & Artisans",        "color": "#f97316", "icon": "Icone_pnj_forgeron.png"},
    {"id": "pet",         "name": "Invocateurs & Familiers",     "color": "#a855f7", "icon": "Icone_pnj_invocateur.png"},
    {"id": "guild_class", "name": "Guildes & Classes",           "color": "#ec4899", "icon": "Icone_pnj_guilde.png"},
    {"id": "quest_guide", "name": "Guides & Quêtes",             "color": "#22c55e", "icon": "Icone_pnj_quete.png"},
    {"id": "other",       "name": "Autres PNJ",                  "color": "#94a3b8", "icon": "Icone_pnj_autre.png"},
]


def load_data_index():
    spec = importlib.util.spec_from_file_location("p1", ROOT / "scripts" / "01_extract_data_index.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    entries = mod.parse_data000((DATA_DIR / "data.000").read_bytes())
    by_name = {e["name"].lower(): e for e in entries}
    return mod, by_name


def read_entry(by_name, name: str) -> bytes | None:
    e = by_name.get(name.lower())
    if not e:
        return None
    with open(DATA_DIR / e["data_file"], "rb") as f:
        f.seek(e["offset"])
        return f.read(e["size"])


def open_image_auto(mod, raw: bytes) -> Image.Image:
    for buf in (raw, mod.xor_decode(raw)):
        try:
            im = Image.open(io.BytesIO(buf))
            im.load()
            return im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        except Exception:
            continue
    raise ValueError("Impossible de décoder l'image")


def build_tile_map(mod, by_name, key: str, title: str, img_name: str, tx: int, ty: int, npcs: list[dict]) -> tuple[dict, pathlib.Path]:
    full_sz = 2048
    raw_bg = read_entry(by_name, f"worldmap_{tx:03d}_{ty:03d}.dds")
    if raw_bg:
        canvas = open_image_auto(mod, raw_bg).convert("RGB").resize((full_sz, full_sz), Image.Resampling.BICUBIC)
    else:
        canvas = Image.new("RGB", (full_sz, full_sz), (16, 24, 34))

    placed = 0
    for sy in range(8):
        for sx in range(8):
            raw = read_entry(by_name, f"v256_m{tx:03d}_{ty:03d}_{sy}_{sx}.jpg")
            if not raw:
                continue
            sub = open_image_auto(mod, raw).convert("RGB")
            py = (7 - sy) * 256
            canvas.paste(sub, (sx * 256, py))
            placed += 1

    # Garder la tuile complète redimensionnée à 1024x1024 pour une correspondance (X, Y) -> (0..1024, 0..1024) exacte et légère
    canvas = canvas.resize((1024, 1024), Image.Resampling.LANCZOS)
    out_path = OUT_MAPS / img_name
    canvas.save(out_path, "JPEG", quality=80, optimize=True, progressive=True)

    wx0, wy0 = tx * TILE_SIZE, ty * TILE_SIZE
    tile_npcs = [n for n in npcs if n["tile_x"] == tx and n["tile_y"] == ty]

    markers = []
    used_cats = set()
    for n in tile_npcs:
        px = round((n["x"] - wx0) * 1024.0 / TILE_SIZE, 1)
        py = round((n["y"] - wy0) * 1024.0 / TILE_SIZE, 1)
        used_cats.add(n["category"])
        markers.append({
            "id": str(n["id"]),
            "categoryId": n["category"],
            "position": [px, py],
            "popup": {
                "title": n["name"],
                "description": f"{n['service']} — {n['zone']} (X : {n['x']}, Y : {n['y']})",
            },
        })

    cats = [c for c in CATEGORY_DEFS if c["id"] in used_cats]
    payload = {
        "mapImage": img_name,
        "mapBounds": [[0, 0], [1024, 1024]],
        "coordinateOrder": "xy",
        "origin": "bottom-left",
        "useMarkerClustering": False,
        "categories": cats,
        "markers": markers,
    }
    json_path = OUT_JSON / f"Carte__{title}.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {title:32s} ({tx:2d},{ty:2d}) : {placed:2d}/64 V256, {len(markers):2d} PNJ, {out_path.stat().st_size // 1024:3d} Ko")
    return {"key": key, "title": title, "wiki_map_page": f"Carte:{title}", "tile_x": tx, "tile_y": ty}, out_path


def main():
    OUT_MAPS.mkdir(parents=True, exist_ok=True)
    OUT_JSON.mkdir(parents=True, exist_ok=True)
    mod, by_name = load_data_index()
    npcs = json.loads((ROOT / "data" / "npcs_fr.json").read_text(encoding="utf-8"))

    built = []
    for key, title, img_name, tx, ty in EXTRA_MAPS:
        meta, path = build_tile_map(mod, by_name, key, title, img_name, tx, ty, npcs)
        built.append((meta, path))

    # Upload sur Fandom
    spec = importlib.util.spec_from_file_location("u", ROOT / "scripts" / "35_extract_and_upload_equip_icons.py")
    umod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(umod)
    umod.load_env(ROOT / ".env")
    wiki = umod.WikiUploader()
    wiki.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    tok = wiki.get({"action": "query", "meta": "tokens", "type": "csrf"})["query"]["tokens"]["csrftoken"]

    print(f"\nUpload de {len(built)} images sur Fandom...")
    for meta, path in built:
        res = wiki.upload_file(tok, path.name, path)
        print(f"  {path.name:36s} -> {res}")


if __name__ == "__main__":
    main()
