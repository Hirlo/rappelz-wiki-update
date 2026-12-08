#!/usr/bin/env python3
"""
Script 38 : Extraction et qualification des PNJ actifs FR 2026 depuis db_npcresource.rdb,
db_worldlocation.rdb et db_string_fr.rdb.

Produit data/npcs_fr.json avec :
- id, name, title, service_type, category, contact_script
- x, y, z, tile_x, tile_y
- zone, territory, map_key (world + city zoom map si applicable)
"""

import importlib.util
import json
import pathlib
import re
import struct
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
RDB_DIR = ROOT / "extracted" / "rdb"
DATA_DIR = ROOT / "data"

TILE_SIZE = 16128
LOCAL_FLAG_FR = 1 << 7
EXCLUDE_SERVICE_SERV = 1 << 30

# Mapping officiel des types NPC (NpcResourceBase::type)
TYPE_LABELS = {
    0: "PNJ",
    1: "Marchand",
    2: "Téléporteur",
    3: "Guide d'Aventure",
    4: "Marchand de Laks",
    5: "Banquier",
    6: "Commissaire-priseur",
    7: "Espionne (Siège)",
    8: "Marchand du Colisée",
    9: "Stèle de Téléportation",
    10: "Forgeron",
    11: "Invocateur",
    12: "Marchand d'Armes",
    13: "Armurier",
    14: "Maître de Quête",
}

# Catégories principales pour les filtres de carte interactive et le tableau
CATEGORIES = {
    "teleporter": "Téléporteurs",
    "merchant": "Marchands & Équipements",
    "bank": "Banquiers & Hôtel des Ventes",
    "craft": "Forgerons & Artisans",
    "pet": "Invocateurs & Familiers",
    "guild_class": "Guildes & Classes",
    "quest_guide": "Guides & Quêtes",
    "other": "Autres PNJ",
}

# Bounding boxes précises des 6 villes principales pour l'attribution des cartes zoomées
# (en coordonnées monde X, Y ; vérifiées d'après les tuiles m000_000_X_Y et positions PNJ)
CITY_ZONES = {
    "laksy": {
        "label": "Laksy",
        "x_min": 0, "x_max": 16128,
        "y_min": 0, "y_max": 16128,
        "tiles": [(0, 0)],
    },
    "horizon": {
        "label": "Horizon",
        "x_min": 145152, "x_max": 161280,   # tile (9, 4)
        "y_min": 64512, "y_max": 80640,
        "tiles": [(9, 4)],
    },
    "katan": {
        "label": "Katan",
        "x_min": 112896, "x_max": 129024,   # tile (7, 3)
        "y_min": 48384, "y_max": 64512,
        "tiles": [(7, 3)],
    },
    "rondo": {
        "label": "Rondo",
        "x_min": 129024, "x_max": 145152,   # tile (8, 6) & (8, 7) -> vérifié dynamiquement
        "y_min": 96768, "y_max": 129024,
        "tiles": [(8, 6), (8, 7)],
    },
    "apprentis": {
        "label": "Île des Apprentis",
        "x_min": 161280, "x_max": 177408,   # tile (10, 3)
        "y_min": 48384, "y_max": 64512,
        "tiles": [(10, 3)],
    },
    "village_cache": {
        "label": "Village Caché",
        "x_min": 145152, "x_max": 161280,   # vérifié dynamiquement
        "y_min": 112896, "y_max": 129024,
        "tiles": [(9, 7)],
    },
}


def load_fr_strings() -> dict[int, str]:
    spec = importlib.util.spec_from_file_location("p2", ROOT / "scripts" / "02_parse_rdb.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    raw = mod.parse_string_rdb(RDB_DIR / "db_string_fr.rdb")
    return {k: (v["value"] if isinstance(v, dict) else str(v)) for k, v in raw.items()}


def clean_text(s: str) -> str:
    if not s:
        return ""
    # Supprime les balises internes éventuelles comme <ep7> ou <Renewal> en fin/début
    s = re.sub(r"<[^>]+>", "", s).strip()
    s = re.sub(r"\s+", " ", s)
    return s


def load_world_locations(strings: dict[int, str]) -> dict[tuple[int, int], list[tuple[str, int]]]:
    wb = (RDB_DIR / "db_worldlocation.rdb").read_bytes()
    wcnt = struct.unpack_from("<I", wb, 128)[0]
    wrsz = (len(wb) - 132) // wcnt
    grid: dict[tuple[int, int], list[tuple[str, int]]] = {}
    for i in range(wcnt):
        rec = wb[132 + i * wrsz : 132 + (i + 1) * wrsz]
        wid, wtid, wx, wy, preload, apply_name, apply_light, apply_bgm, loctype = struct.unpack_from("<9i", rec, 0)
        if not apply_name:
            continue
        nm = clean_text(strings.get(wtid, ""))
        if not nm or nm.startswith("?"):
            continue
        lst = grid.setdefault((wx, wy), [])
        if (nm, loctype) not in lst:
            lst.append((nm, loctype))
    return grid


def pick_zone_name(tile: tuple[int, int], grid: dict[tuple[int, int], list[tuple[str, int]]]) -> str:
    entries = grid.get(tile, [])
    if not entries:
        return f"Zone ({tile[0]}, {tile[1]})"
    # Préférer les villes (loctype == 1) puis zones non-PVP/champs (3, 2), puis donjons (4), puis arènes (5)
    priority = {1: 0, 10: 1, 3: 2, 2: 3, 6: 4, 4: 5, 12: 6, 13: 7, 14: 8, 5: 9}
    best = sorted(entries, key=lambda e: (priority.get(e[1], 50), len(e[0])))
    return best[0][0]


def classify_npc(npc_type: int, title: str, name: str, script: str) -> tuple[str, str]:
    """Retourne (category_key, service_label)."""
    t_low = title.lower()
    s_low = script.lower()

    if npc_type == 2 or npc_type == 9 or "téléport" in t_low or "teleport" in s_low:
        return "teleporter", title or TYPE_LABELS.get(npc_type, "Téléporteur")
    if npc_type in (1, 4, 8, 12, 13) or any(w in t_low for w in ("marchand", "armurier", "épicier", "epicier", "boutique", "vendeur", "fournisseur")):
        return "merchant", title or TYPE_LABELS.get(npc_type, "Marchand")
    if npc_type in (5, 6) or any(w in t_low for w in ("banquier", "entrepôt", "commissaire-priseur", "enchère")):
        return "bank", title or TYPE_LABELS.get(npc_type, "Banquier")
    if npc_type == 10 or any(w in t_low for w in ("forgeron", "artisan", "alchimiste", "joaillier", "enchanteur", "forger")):
        return "craft", title or "Forgeron"
    if npc_type == 11 or any(w in t_low for w in ("invocateur", "dresseur", "familier", "ferme", "éleveur", "apprivois")):
        return "pet", title or "Invocateur"
    if any(w in t_low for w in ("guilde", "promoteur", "classe", "maître de", "instructeur", "siège", "espionne")) or npc_type == 7:
        return "guild_class", title or "Guildes & Classes"
    if npc_type in (3, 14) or any(w in t_low for w in ("guide", "quête", "quete", "garde", "capitaine", "prêtre", "sage", "chef", "commandant", "explorateur", "chasseur", "chevalier", "guérisseur", "soigneur")):
        return "quest_guide", title or TYPE_LABELS.get(npc_type, "Guide / Quête")
    if "quest" in s_low or "guide" in s_low:
        return "quest_guide", title or "Quête"
    return "other", title or "PNJ"


def main():
    strings = load_fr_strings()
    grid = load_world_locations(strings)

    nb = (RDB_DIR / "db_npcresource.rdb").read_bytes()
    ncnt = struct.unpack_from("<I", nb, 128)[0]
    rsz = (len(nb) - 132) // ncnt

    npcs = []
    skipped_flag = 0
    skipped_name = 0
    skipped_pos = 0

    for i in range(ncnt):
        rec = nb[132 + i * wrsz if False else 132 + i * rsz : 132 + (i + 1) * rsz]
        nid, tid, ntid, race, sex, x, y, z, face, lflag = struct.unpack_from("<10i", rec, 0)
        tval = rec[-1]

        # Exact client filter from SUIWorldMapWnd::IsRenderNPC
        if (lflag & EXCLUDE_SERVICE_SERV) or (lflag & LOCAL_FLAG_FR):
            skipped_flag += 1
            continue

        raw_name = strings.get(ntid, "")
        raw_title = strings.get(tid, "")
        name = clean_text(raw_name)
        title = clean_text(raw_title)

        if not name or name.startswith("?") or name.isdigit():
            skipped_name += 1
            continue
        if x <= 0 and y <= 0:
            skipped_pos += 1
            continue

        # Extract contact_script (dernier champ string de 256 octets avant texture_group+type)
        # On cherche le premier identifiant *_contact ou npc_* dans la zone scripts (derniers 520 octets)
        tail = rec[-520:-5]
        m = re.search(rb"([A-Za-z0-9_]+contact[A-Za-z0-9_]*)", tail, re.I)
        script = m.group(1).decode("ascii", "replace") if m else ""

        tx, ty = x // TILE_SIZE, y // TILE_SIZE
        zone = pick_zone_name((tx, ty), grid)
        cat, service = classify_npc(tval, title, name, script)

        npcs.append({
            "id": nid,
            "name": name,
            "title": title,
            "service": service,
            "category": cat,
            "category_label": CATEGORIES[cat],
            "type": tval,
            "x": x,
            "y": y,
            "z": z,
            "tile_x": tx,
            "tile_y": ty,
            "zone": zone,
            "script": script,
        })

    npcs.sort(key=lambda n: (n["zone"], n["name"], n["id"]))

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DATA_DIR / "npcs_fr.json"
    out_path.write_text(json.dumps(npcs, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Total RDB NPCs: {ncnt}")
    print(f"  Skipped (local_flag FR/service): {skipped_flag}")
    print(f"  Skipped (empty/invalid name):    {skipped_name}")
    print(f"  Skipped (pos 0,0):               {skipped_pos}")
    print(f"  Active FR NPCs kept:             {len(npcs)}")

    print("\n--- Par catégorie ---")
    for k, v in Counter(n["category_label"] for n in npcs).most_common():
        print(f"  {k}: {v}")

    print("\n--- Top 25 tuiles (tile_x, tile_y) -> zone ---")
    for (tx, ty, z), v in Counter((n["tile_x"], n["tile_y"], n["zone"]) for n in npcs).most_common(25):
        print(f"  ({tx:2d}, {ty:2d}) {z}: {v} PNJ")


if __name__ == "__main__":
    main()
