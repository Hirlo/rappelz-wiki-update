#!/usr/bin/env python3
"""
Script 42 : Extrait et assemble les cartes officielles des donjons depuis
/data2/Rappelz/Rappelz_FR/data.000..008 (tuiles V256 + worldmap fallback),
recadre les bordures vides, sauvegarde en JPEG progressif Q=80 dans
extracted/maps/dungeons/, les uploade sur Fandom et met à jour la page [[Donjons]].
"""

import importlib.util
import io
import os
import pathlib
import re
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = pathlib.Path("/data2/Rappelz/Rappelz_FR")
OUT_DIR = ROOT / "extracted" / "maps" / "dungeons"

# Liste ordonnée des donjons (nom affiché, fichier wiki, tuile (tx, ty))
DUNGEONS = [
    ("Temple du Clair de Lune 1",       "Carte_Donjon_Clair_de_Lune_1.jpg",     13, 4),
    ("Temple du Clair de Lune 2",       "Carte_Donjon_Clair_de_Lune_2.jpg",     13, 7),
    ("Première Mine Oubliée",           "Carte_Donjon_Mines_Oubliees_1.jpg",    13, 0),
    ("Deuxième Mine Oubliée",           "Carte_Donjon_Mines_Oubliees_2.jpg",    13, 6),
    ("Première Vallée de Cristal",      "Carte_Donjon_Vallee_Cristal_1.jpg",    13, 3),
    ("Deuxième Vallée de Cristal",      "Carte_Donjon_Vallee_Cristal_2.jpg",    13, 5),
    ("Sanctuaire de Palmir 1",          "Carte_Donjon_Palmir_1.jpg",            13, 8),
    ("Sanctuaire de Palmir 2",          "Carte_Donjon_Palmir_2.jpg",            13, 9),
    ("El Kassia",                       "Carte_Donjon_El_Kassia.jpg",           12, 7),
    ("Antre des Dragons",               "Carte_Donjon_Antre_Dragons.jpg",       12, 10),
    ("Antre de la Griffe-Noire",        "Carte_Donjon_Griffe_Noire.jpg",        12, 9),
    ("Repaire de Brise-Dune",           "Carte_Donjon_Brise_Dune.jpg",          12, 8),
    ("Donjon Cubric",                   "Carte_Donjon_Cubric.jpg",               6, 1),
    ("Cavernes Ardentes (Vulcanos)",    "Carte_Donjon_Cavernes_Ardentes.jpg",   12, 1),
    ("Sous-sol Clair de Lune",          "Carte_Donjon_SousSol_Clair_de_Lune.jpg", 2, 1),
    ("Sous-sol Mines Oubliées",         "Carte_Donjon_SousSol_Mines.jpg",        2, 0),
    ("Sous-sol Vallée de Cristal",      "Carte_Donjon_SousSol_Cristal.jpg",      3, 1),
    ("Sous-sol Plateau de Palmir",      "Carte_Donjon_SousSol_Palmir.jpg",       3, 0),
    ("Cirque de l'Arachnide Ardente",   "Carte_Donjon_Cirque.jpg",               2, 8),
    ("Monde Parallèle",                 "Carte_Donjon_Monde_Parallele.jpg",      9, 0),
    ("Anciennes Ruines",                "Carte_Donjon_Anciennes_Ruines.jpg",    12, 11),
    ("Devildom",                        "Carte_Donjon_Devildom.jpg",             1, 3),
    ("La Forteresse Céleste",           "Carte_Donjon_Forteresse_Celeste.jpg",   1, 6),
    ("Sous-Monde Crépusculaire",        "Carte_Donjon_Sous_Monde.jpg",           4, 1),
    ("Alcatraz",                        "Carte_Donjon_Alcatraz.jpg",             2, 6),
    ("Labyrinthe des Éclairés",         "Carte_Donjon_Labyrinthe_Eclaires.jpg",  4, 0),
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


def build_dungeon_map(mod, by_name, label: str, fname: str, tx: int, ty: int) -> pathlib.Path | None:
    full_sz = 8 * 256  # 2048
    canvas = Image.new("RGB", (full_sz, full_sz), (0, 0, 0))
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

    if placed == 0:
        raw_wm = read_entry(by_name, f"worldmap_{tx:03d}_{ty:03d}.dds")
        if not raw_wm:
            print(f"  SKIP {label} ({tx},{ty}) : aucune tuile")
            return None
        canvas = open_image_auto(mod, raw_wm).convert("RGB").resize((1024, 1024), Image.Resampling.BICUBIC)

    # Recadrage automatique autour des pixels non-noirs (seuil > 12)
    mask = canvas.convert("L").point(lambda p: 255 if p > 12 else 0)
    bbox = mask.getbbox()
    if bbox:
        pad = 32
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(canvas.width, bbox[2] + pad)
        y1 = min(canvas.height, bbox[3] + pad)
        canvas = canvas.crop((x0, y0, x1, y1))

    # Plafonner à 1024 px max pour des chargements instantanés dans la galerie
    if max(canvas.size) > 1024:
        canvas.thumbnail((1024, 1024), Image.Resampling.LANCZOS)

    out_path = OUT_DIR / fname
    canvas.save(out_path, "JPEG", quality=80, optimize=True, progressive=True)
    print(f"  {label:32s} ({tx:2d},{ty:2d}) : {placed:2d}/64 V256 -> {canvas.width}x{canvas.height} px ({out_path.stat().st_size // 1024:3d} Ko)")
    return out_path


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mod, by_name = load_data_index()

    built = []
    for label, fname, tx, ty in DUNGEONS:
        p = build_dungeon_map(mod, by_name, label, fname, tx, ty)
        if p:
            built.append((label, fname, p))

    # Upload sur Fandom
    spec = importlib.util.spec_from_file_location("u", ROOT / "scripts" / "35_extract_and_upload_equip_icons.py")
    umod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(umod)
    umod.load_env(ROOT / ".env")
    wiki = umod.WikiUploader()
    wiki.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    tok = wiki.get({"action": "query", "meta": "tokens", "type": "csrf"})["query"]["tokens"]["csrftoken"]

    print(f"\nUpload de {len(built)} cartes de donjons sur Fandom...")
    for label, fname, p in built:
        res = wiki.upload_file(tok, fname, p)
        print(f"  {fname:40s} -> {res}")

    # Mettre à jour [[Donjons]]
    r = wiki.get({"action": "query", "titles": "Donjons", "prop": "revisions", "rvprop": "content", "rvslots": "main"})
    txt = next(iter(r["query"]["pages"].values()))["revisions"][0]["slots"]["main"]["*"]

    gallery_lines = [
        "<!-- CARTES_DONJONS_DEBUT -->",
        "== Cartes des Donjons ==",
        "''Cliquez sur une carte pour l'afficher en grand format.''",
        "<div class=\"mw-collapsible\" data-expandtext=\"Afficher les cartes\" data-collapsetext=\"Masquer les cartes\">",
        '<gallery mode="packed" heights="170">',
    ]
    for label, fname, _ in built:
        gallery_lines.append(f"Fichier:{fname}|{label}")
    gallery_lines.extend([
        "</gallery>",
        "</div>",
        "<!-- CARTES_DONJONS_FIN -->",
    ])
    gallery_block = "\n".join(gallery_lines)

    if "<!-- CARTES_DONJONS_DEBUT -->" in txt:
        new_txt = re.sub(
            r"<!-- CARTES_DONJONS_DEBUT -->.*?<!-- CARTES_DONJONS_FIN -->",
            gallery_block,
            txt,
            flags=re.S,
        )
    elif "<!-- CATALOGUE_DEBUT -->" in txt:
        new_txt = txt.replace("<!-- CATALOGUE_DEBUT -->", gallery_block + "\n\n<!-- CATALOGUE_DEBUT -->", 1)
    else:
        new_txt = txt.replace("[[Catégorie:", gallery_block + "\n\n[[Catégorie:", 1)

    res = wiki.post_form({
        "action": "edit",
        "title": "Donjons",
        "text": new_txt,
        "summary": f"Ajout de la galerie des {len(built)} cartes officielles des donjons",
        "token": tok,
        "bot": "1",
    })
    print("\nMise à jour [[Donjons]] ->", res.get("edit", {}).get("result") or res)


if __name__ == "__main__":
    main()
