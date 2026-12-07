#!/usr/bin/env python3
"""
Phase 4 — Migration vers `Module:Équipements` des 4 grandes pages d'équipements statiques :
  - `Armes` (159 Ko -> ~350 o)
  - `Armures` (350 Ko -> ~350 o)
  - `Accessoires` (36 Ko -> ~350 o)
  - `Sets d'équipements` (26 Ko -> ~300 o)
Dry-run par défaut ; passer --apply pour publier sur Fandom.
"""

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

pub = import_module("09_publish_wiki")

BASE_DIR = Path(__file__).resolve().parent.parent
EQUIP_DIR = BASE_DIR / "output/equipements"


def load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


PAGES = {
    "Armes": """Cette page recense l'ensemble des '''armes''' disponibles dans Rappelz, classées par rang, niveau requis et type d'arme (généré dynamiquement via [[Module:Équipements]]).

* Voir aussi : [[Équipements]] • [[Armures]] • [[Accessoires]] • [[Décorations]] • [[Sets d'équipements]] • [[Les armes légendaires]] • [[Améliorations]]
* Par catégorie : [[Haches]] • [[Arcs]] • [[Arbalètes]] • [[Dagues]] • [[Masses]] • [[Lances]] • [[Batons|Bâtons]] • [[Épées]]

{{#invoke:Équipements|armes}}

[[Catégorie:Équipements]]
""",
    "Armures": """Cette page recense l'ensemble des '''armures et pièces de défense''' de Rappelz (armures, boucliers, casques, gants, bottes, ceintures et capes), généré dynamiquement via [[Module:Équipements]].

* Voir aussi : [[Équipements]] • [[Armes]] • [[Accessoires]] • [[Décorations]] • [[Sets d'équipements]] • [[Améliorations]]
* Par catégorie : [[Casques]] • [[Boucliers]] • [[Gants]] • [[Bottes]] • [[Ceintures]] • [[Capes]]

{{#invoke:Équipements|armures}}

[[Catégorie:Équipements]]
""",
    "Accessoires": """Cette page recense l'ensemble des '''accessoires''' (bagues, boucles d'oreilles, colliers) de Rappelz, généré dynamiquement via [[Module:Équipements]].

* Voir aussi : [[Équipements]] • [[Armes]] • [[Armures]] • [[Décorations]] • [[Sets d'équipements]] • [[Les Cartes de Boss]]
* Par catégorie : [[Bagues]] • [[Boucles d'Oreilles]] • [[Colliers]]

{{#invoke:Équipements|accessoires}}

[[Catégorie:Équipements]]
""",
    "Sets d'équipements": """Cette page recense l'ensemble des '''sets d'équipements''' (armures, armes et bijoux) et leurs bonus de panoplie, généré dynamiquement via [[Module:Équipements]].

* Voir aussi : [[Équipements]] • [[Armes]] • [[Armures]] • [[Accessoires]] • [[Améliorations]]

{{#invoke:Équipements|sets}}

[[Catégorie:Équipements]]
""",
}


def main():
    parser = argparse.ArgumentParser(description="Phase 4: Migrate massive equipment pages to Module:Équipements")
    parser.add_argument("--apply", action="store_true", help="Apply changes on Fandom")
    parser.add_argument("--delay", type=float, default=2.2, help="Delay between edits")
    args = parser.parse_args()

    load_env(BASE_DIR / ".env")
    for title, content in PAGES.items():
        (EQUIP_DIR / f"{title}.wiki").write_text(content, encoding="utf-8")
        print(f"  [GEN] output/equipements/{title}.wiki ({len(content)} o)")

    if not args.apply:
        print("=== DRY-RUN MODE (pass --apply to publish) ===")
        return

    client = pub.MediaWikiClient(pub.API_URL)
    client.login(os.environ["WIKI_BOT_USER"], os.environ["WIKI_BOT_PASS"])
    for title, content in PAGES.items():
        for attempt in range(4):
            res = client.edit_page(title, content, "Phase 4 : migration vers Module:Équipements (suppression du wikitexte statique dupliqué)")
            if res.get("error", {}).get("code") == "ratelimited":
                time.sleep(25 * (attempt + 1))
                continue
            print(f"  [OK] {title}: {res.get('edit', {}).get('result', res)}")
            break
        time.sleep(args.delay)


if __name__ == "__main__":
    main()
