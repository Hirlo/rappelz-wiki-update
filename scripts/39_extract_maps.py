#!/usr/bin/env python3
"""
Script 39 : Extraction et assemblage des 7 cartes officielles 2026 de Rappelz
(1 carte du monde + 6 cartes zoomées haute définition des villes principales)
et des icônes de marqueurs PNJ depuis /data2/Rappelz/Rappelz_FR/data.000..008.

Produit :
- extracted/maps/Carte_Monde_Rappelz.jpg
- extracted/maps/Carte_Horizon.jpg
- extracted/maps/Carte_Katan.jpg
- extracted/maps/Carte_Laksy.jpg
- extracted/maps/Carte_Rondo.jpg
- extracted/maps/Carte_Ile_des_Apprentis.jpg
- extracted/maps/Carte_Village_Cache.jpg
- extracted/maps/icons/Icone_pnj_*.png
- data/maps_meta.json (métadonnées exactes de projection monde -> pixels)
"""

import importlib.util
import io
import json
import pathlib
import re
from PIL import Image, ImageChops, ImageStat

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = pathlib.Path("/data2/Rappelz/Rappelz_FR")
OUT_MAPS = ROOT / "extracted" / "maps"
OUT_ICONS = OUT_MAPS / "icons"
TILE_SIZE = 16128  # Confirmé par SUIMinimapWnd.cpp


def load_data_index():
    spec = importlib.util.spec_from_file_location("p1", ROOT / "scripts" / "01_extract_data_index.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    entries = mod.parse_data000((DATA_DIR / "data.000").read_bytes())
    by_name = {e["name"].lower(): e for e in entries}
    return mod, by_name


def read_entry(mod, by_name, name: str) -> bytes | None:
    e = by_name.get(name.lower())
    if not e:
        return None
    with open(DATA_DIR / e["data_file"], "rb") as f:
        f.seek(e["offset"])
        raw = f.read(e["size"])
    return raw


def open_image_auto(mod, raw: bytes, flip_v: bool = False) -> Image.Image:
    """Ouvre une image brute ou XOR-encodée, avec inversion verticale optionnelle (textures DirectX Rappelz)."""
    for buf in (raw, mod.xor_decode(raw)):
        try:
            im = Image.open(io.BytesIO(buf))
            im.load()
            if flip_v:
                im = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            return im
        except Exception:
            continue
    raise ValueError("Impossible de décoder l'image")


def detect_v256_y_order(mod, by_name) -> bool:
    """
    Vérifie sur Horizon (9,4) que V256_mXXX_YYY_subY_subX.jpg (chacun inversé verticalement
    comme worldmap_XXX_YYY.dds) correspond parfaitement à worldmap_009_004.dds en bottom-up.
    """
    ref = open_image_auto(mod, read_entry(mod, by_name, "worldmap_009_004.dds"), flip_v=True).convert("RGB")
    scores = {}
    for bottom_up in (True, False):
        canvas = Image.new("RGB", (8 * 256, 8 * 256), (18, 28, 42))
        for sy in range(8):
            for sx in range(8):
                raw = read_entry(mod, by_name, f"v256_m009_004_{sy}_{sx}.jpg")
                if not raw:
                    continue
                sub = open_image_auto(mod, raw, flip_v=True).convert("RGB")
                py = (7 - sy) * 256 if bottom_up else sy * 256
                canvas.paste(sub, (sx * 256, py))
        small = canvas.resize(ref.size, Image.Resampling.BILINEAR)
        diff = ImageChops.difference(ref, small)
        stat = ImageStat.Stat(diff)
        scores[bottom_up] = sum(stat.mean) / 3.0
    print(f"Vérification orientation V256 (flip_v=True, plus bas = meilleur) : bottom_up={scores[True]:.2f}, top_down={scores[False]:.2f}")
    return scores[True] < scores[False]


def build_world_map(mod, by_name) -> dict:
    """Assemble la carte globale du continent de Gaïa (X=5..10, Y=3..9 -> 6x7 tuiles = 1536x1792 px)."""
    x_min, x_max = 5, 10
    y_min, y_max = 3, 9
    tile_px = 256
    w = (x_max - x_min + 1) * tile_px
    h = (y_max - y_min + 1) * tile_px

    # Fond marin harmonieux pour les tuiles d'océan
    canvas = Image.new("RGB", (w, h), (112, 138, 162))
    placed = 0
    for tx in range(x_min, x_max + 1):
        for ty in range(y_min, y_max + 1):
            raw = read_entry(mod, by_name, f"worldmap_{tx:03d}_{ty:03d}.dds")
            if not raw:
                continue
            im = open_image_auto(mod, raw, flip_v=True).convert("RGB")
            px = (tx - x_min) * tile_px
            py = (y_max - ty) * tile_px
            canvas.paste(im, (px, py))
            placed += 1

    out_file = OUT_MAPS / "Carte_Monde_Rappelz.jpg"
    canvas.save(out_file, "JPEG", quality=80, optimize=True, progressive=True)
    print(f"Carte du monde : {out_file.name} ({w}x{h} px, {placed} tuiles, {out_file.stat().st_size // 1024} Ko)")

    return {
        "key": "world",
        "title": "Monde de Rappelz",
        "wiki_map_page": "Carte:Monde de Rappelz",
        "wiki_image": "Carte_Monde_Rappelz.jpg",
        "width": w,
        "height": h,
        "world_x_min": x_min * TILE_SIZE,
        "world_x_max": (x_max + 1) * TILE_SIZE,
        "world_y_min": y_min * TILE_SIZE,
        "world_y_max": (y_max + 1) * TILE_SIZE,
    }


def build_city_map(mod, by_name, key: str, title: str, wiki_image: str, tx: int, ty: int, bottom_up: bool, npcs: list[dict]) -> dict:
    """Assemble une carte de ville ultra-HD depuis les sous-tuiles V256 (8x8 = 2048x2048), recadrée autour des PNJ."""
    full_sz = 8 * 256  # 2048
    # Fond : worldmap_XXX_YYY.dds upscalé pour combler les éventuelles sous-tuiles manquantes
    raw_bg = read_entry(mod, by_name, f"worldmap_{tx:03d}_{ty:03d}.dds")
    if raw_bg:
        canvas = open_image_auto(mod, raw_bg, flip_v=True).convert("RGB").resize((full_sz, full_sz), Image.Resampling.BICUBIC)
    else:
        canvas = Image.new("RGB", (full_sz, full_sz), (16, 30, 46))

    placed = 0
    for sy in range(8):
        for sx in range(8):
            raw = read_entry(mod, by_name, f"v256_m{tx:03d}_{ty:03d}_{sy}_{sx}.jpg")
            if not raw:
                continue
            sub = open_image_auto(mod, raw, flip_v=True).convert("RGB")
            py = (7 - sy) * 256 if bottom_up else sy * 256
            canvas.paste(sub, (sx * 256, py))
            placed += 1

    # Recadrage intelligent autour des PNJ de la tuile (avec marge confortable)
    wx0, wy0 = tx * TILE_SIZE, ty * TILE_SIZE
    city_npcs = [n for n in npcs if n["tile_x"] == tx and n["tile_y"] == ty]

    if city_npcs:
        pxs = [int((n["x"] - wx0) * full_sz / TILE_SIZE) for n in city_npcs]
        pys = [int(full_sz - (n["y"] - wy0) * full_sz / TILE_SIZE) for n in city_npcs]
        pad = 220
        cx0 = max(0, min(pxs) - pad)
        cx1 = min(full_sz, max(pxs) + pad)
        cy0 = max(0, min(pys) - pad)
        cy1 = min(full_sz, max(pys) + pad)
        # Taille minimale 1024x1024 pour que le zoom reste confortable
        if cx1 - cx0 < 1024:
            mid = (cx0 + cx1) // 2
            cx0 = max(0, mid - 512)
            cx1 = min(full_sz, cx0 + 1024)
            cx0 = max(0, cx1 - 1024)
        if cy1 - cy0 < 1024:
            mid = (cy0 + cy1) // 2
            cy0 = max(0, mid - 512)
            cy1 = min(full_sz, cy0 + 1024)
            cy0 = max(0, cy1 - 1024)
    else:
        cx0, cy0, cx1, cy1 = 0, 0, full_sz, full_sz

    cropped = canvas.crop((cx0, cy0, cx1, cy1))
    cw, ch = cropped.size
    out_file = OUT_MAPS / wiki_image
    cropped.save(out_file, "JPEG", quality=80, optimize=True, progressive=True)

    # Calcul exact des bornes monde correspondant au rectangle recadré
    world_x_min = wx0 + (cx0 * TILE_SIZE) / full_sz
    world_x_max = wx0 + (cx1 * TILE_SIZE) / full_sz
    world_y_max = wy0 + ((full_sz - cy0) * TILE_SIZE) / full_sz
    world_y_min = wy0 + ((full_sz - cy1) * TILE_SIZE) / full_sz

    print(f"Carte {title:18s} ({tx:2d},{ty:2d}) : {wiki_image} ({cw}x{ch} px, {placed}/64 V256, {len(city_npcs)} PNJ, {out_file.stat().st_size // 1024} Ko)")

    return {
        "key": key,
        "title": title,
        "wiki_map_page": f"Carte:{title}",
        "wiki_image": wiki_image,
        "tile_x": tx,
        "tile_y": ty,
        "width": cw,
        "height": ch,
        "world_x_min": world_x_min,
        "world_x_max": world_x_max,
        "world_y_min": world_y_min,
        "world_y_max": world_y_max,
    }


def extract_marker_icons(mod, by_name) -> dict[str, str]:
    """Extrait les icônes officielles de marqueurs PNJ de la minimap en PNG propres."""
    OUT_ICONS.mkdir(parents=True, exist_ok=True)
    mapping = {
        "teleporter": ("common_mark_minimap_npc_telepoter.jpg", "Icone_pnj_teleporteur.png"),
        "merchant": ("common_mark_minimap_npc_merchant.jpg", "Icone_pnj_marchand.png"),
        "bank": ("common_mark_minimap_npc_warehouse.jpg", "Icone_pnj_banquier.png"),
        "craft": ("common_mark_minimap_npc_laktrader.jpg", "Icone_pnj_forgeron.png"),
        "pet": ("common_mark_minimap_npc_party.jpg", "Icone_pnj_invocateur.png"),
        "guild_class": ("common_mark_minimap_npc_auction.jpg", "Icone_pnj_guilde.png"),
        "quest_guide": ("common_mark_minimap_npc_quest01.jpg", "Icone_pnj_quete.png"),
        "other": ("common_mark_minimap_npc.jpg", "Icone_pnj_autre.png"),
    }
    extracted = {}
    for cat, (src_name, dst_name) in mapping.items():
        raw = read_entry(mod, by_name, src_name)
        if not raw:
            print(f"  WARN: icône introuvable : {src_name}")
            continue
        im = open_image_auto(mod, raw).convert("RGBA")
        # Rendre transparent le fond noir pur (typique des .jpg de minimap Rappelz)
        px = im.load()
        w, h = im.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if r < 18 and g < 18 and b < 18:
                    px[x, y] = (0, 0, 0, 0)
        # Redimensionner à 28x28 pour des marqueurs nets sur Fandom Interactive Maps
        im = im.resize((28, 28), Image.Resampling.LANCZOS)
        out_path = OUT_ICONS / dst_name
        im.save(out_path, "PNG")
        extracted[cat] = dst_name
    print(f"Icônes marqueurs extraites : {len(extracted)}/{len(mapping)}")
    return extracted


def main():
    OUT_MAPS.mkdir(parents=True, exist_ok=True)
    mod, by_name = load_data_index()
    npcs = json.loads((ROOT / "data" / "npcs_fr.json").read_text(encoding="utf-8"))

    bottom_up = detect_v256_y_order(mod, by_name)

    maps_meta = {}
    maps_meta["world"] = build_world_map(mod, by_name)

    cities = [
        ("horizon", "Horizon", "Carte_Horizon.jpg", 9, 4),
        ("katan", "Katan", "Carte_Katan.jpg", 7, 3),
        ("laksy", "Laksy", "Carte_Laksy.jpg", 0, 0),
        ("rondo", "Rondo", "Carte_Rondo.jpg", 8, 6),
        ("apprentis", "Île des Apprentis", "Carte_Ile_des_Apprentis.jpg", 10, 3),
        ("village_cache", "Village Caché", "Carte_Village_Cache.jpg", 13, 1),
    ]
    for key, title, img_name, tx, ty in cities:
        maps_meta[key] = build_city_map(mod, by_name, key, title, img_name, tx, ty, bottom_up, npcs)

    icons_meta = extract_marker_icons(mod, by_name)

    meta_out = ROOT / "data" / "maps_meta.json"
    meta_out.write_text(json.dumps({"maps": maps_meta, "icons": icons_meta}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nMétadonnées écrites : {meta_out}")


if __name__ == "__main__":
    main()
