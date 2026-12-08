#!/usr/bin/env python3
"""
Script 41 : Génère 8 icônes de marqueurs PNJ compactes et ultra-nettes (supersampling 4x)
dans extracted/maps/icons/Icone_pnj_*.png puis les ré-uploade sur Fandom.

Fandom Interactive Maps affiche les icônes dans une boîte ~32x32 px : en dessinant un
marqueur propre de ~30x30 px centré dans un canvas transparent 64x64 px (rendu effectif
~15 px sur la carte), les marqueurs ne se chevauchent plus et restent parfaitement nets.
"""

import importlib.util
import math
import os
import pathlib
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_ICONS = ROOT / "extracted" / "maps" / "icons"

# Couleurs harmonisées avec CATEGORY_DEFS de 40_generate_npcs_and_maps.py
ICONS_SPEC = [
    ("Icone_pnj_teleporteur.png", "#0ea5e9", "#e0f2fe", "diamond"),  # Cyan : losange / portail
    ("Icone_pnj_marchand.png",    "#f59e0b", "#fef3c7", "coin"),     # Ambre : pièce / sac
    ("Icone_pnj_banquier.png",    "#eab308", "#fef9c3", "square"),   # Or : coffre
    ("Icone_pnj_forgeron.png",    "#f97316", "#ffedd5", "hammer"),   # Orange : enclume / marteau
    ("Icone_pnj_invocateur.png",  "#a855f7", "#f3e8ff", "star"),     # Violet : étoile
    ("Icone_pnj_guilde.png",      "#ec4899", "#fce7f3", "shield"),   # Rose : blason
    ("Icone_pnj_quete.png",       "#22c55e", "#dcfce7", "excl"),     # Vert : point d'exclamation
    ("Icone_pnj_autre.png",       "#64748b", "#f1f5f9", "dot"),      # Gris-bleu : point simple
]


def hex_rgba(h: str, a: int = 255) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def make_icon(fill_hex: str, light_hex: str, glyph: str) -> Image.Image:
    # Supersampling 4x : 256x256 -> downscale LANCZOS en 64x64
    S = 256
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    cx, cy = S // 2, S // 2
    # Rayon compact (~56/256 -> badge de 112px dans 256px = ~14px visuel sur 32px Fandom)
    r = 46 if glyph == "dot" else 56

    # Ombre portée subtile
    d.ellipse((cx - r, cy - r + 8, cx + r, cy + r + 8), fill=(0, 0, 0, 110))
    # Bordure sombre fine + anneau blanc net
    d.ellipse((cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6), fill=(15, 23, 42, 230))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 255))
    # Fond coloré
    ir = r - 10
    d.ellipse((cx - ir, cy - ir, cx + ir, cy + ir), fill=hex_rgba(fill_hex))

    fg = (255, 255, 255, 255)
    if glyph == "diamond":
        p = 24
        d.polygon([(cx, cy - p), (cx + p, cy), (cx, cy + p), (cx - p, cy)], fill=fg)
        p2 = 10
        d.polygon([(cx, cy - p2), (cx + p2, cy), (cx, cy + p2), (cx - p2, cy)], fill=hex_rgba(fill_hex))
    elif glyph == "coin":
        d.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), outline=fg, width=7)
        d.rectangle((cx - 4, cy - 11, cx + 4, cy + 11), fill=fg)
    elif glyph == "square":
        d.rounded_rectangle((cx - 21, cy - 15, cx + 21, cy + 17), radius=5, fill=fg)
        d.rectangle((cx - 21, cy - 5, cx + 21, cy + 1), fill=hex_rgba(fill_hex))
        d.rectangle((cx - 5, cy - 6, cx + 5, cy + 6), fill=fg)
    elif glyph == "hammer":
        # Enclume stylisée
        d.polygon([(cx - 24, cy - 12), (cx + 24, cy - 12), (cx + 16, cy + 4), (cx - 16, cy + 4)], fill=fg)
        d.rectangle((cx - 12, cy + 4, cx + 12, cy + 16), fill=fg)
        d.rectangle((cx - 20, cy + 14, cx + 20, cy + 21), fill=fg)
    elif glyph == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = 26 if i % 2 == 0 else 11
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        d.polygon(pts, fill=fg)
    elif glyph == "shield":
        d.polygon([
            (cx - 20, cy - 20),
            (cx + 20, cy - 20),
            (cx + 20, cy + 2),
            (cx, cy + 24),
            (cx - 20, cy + 2),
        ], fill=fg)
    elif glyph == "excl":
        d.rounded_rectangle((cx - 6, cy - 24, cx + 6, cy + 4), radius=5, fill=fg)
        d.ellipse((cx - 6, cy + 11, cx + 6, cy + 23), fill=fg)
    elif glyph == "dot":
        d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=hex_rgba(light_hex))

    return im.resize((64, 64), Image.Resampling.LANCZOS)


def main():
    OUT_ICONS.mkdir(parents=True, exist_ok=True)
    # Générer les 8 icônes + une planche contact de vérification
    sheet = Image.new("RGBA", (8 * 64, 64), (34, 48, 62, 255))
    paths = []
    for idx, (fname, fill_hex, light_hex, glyph) in enumerate(ICONS_SPEC):
        im = make_icon(fill_hex, light_hex, glyph)
        p = OUT_ICONS / fname
        im.save(p, "PNG", optimize=True)
        sheet.alpha_composite(im, (idx * 64, 0))
        paths.append(p)
        print(f"Généré : {fname} ({p.stat().st_size} octets)")

    sheet.save(OUT_ICONS / "_preview_sheet.png", "PNG")

    # Upload sur Fandom
    spec = importlib.util.spec_from_file_location("u", ROOT / "scripts" / "35_extract_and_upload_equip_icons.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.load_env(ROOT / ".env")
    wiki = mod.WikiUploader()
    wiki.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    csrf = wiki.get({"action": "query", "meta": "tokens", "type": "csrf"})["query"]["tokens"]["csrftoken"]

    for p in paths:
        res = wiki.upload_file(csrf, p.name, p)
        print(f"Upload {p.name:30s} -> {res}")


if __name__ == "__main__":
    main()
