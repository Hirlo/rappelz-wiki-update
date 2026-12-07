#!/usr/bin/env python3
"""
Phase 6: Safe, incremental publisher to Wiki Rappelz France (Fandom MediaWiki API).
Uses only Python stdlib (urllib + http.cookiejar). Dry-run by default; pass --apply to write.

Setup on Fandom:
  1. Go to https://rappelzfrance.fandom.com/fr/wiki/Spécial:BotPasswords
  2. Create a bot password (e.g. name: RappelzSync) with grants:
       - High-volume editing (optional)
       - Edit existing pages
       - Create, edit, and move pages
       - Upload new files / Upload, replace, and move files
  3. Export credentials in your shell:
       export WIKI_BOT_USER="TonPseudo@RappelzSync"
       export WIKI_BOT_PASS="ton_mot_de_passe_bot"

Examples:
  # Dry-run on Templier skill tree (no login required for dry-run):
  python3 09_publish_wiki.py --type arbres --only Templier

  # Apply Templier skill tree + 2 pilot skills:
  python3 09_publish_wiki.py --type arbres --only Templier --apply
  python3 09_publish_wiki.py --type modeles --only "Bénédiction,Garde Active" --apply

  # Publish first 20 missing/updated creature skills:
  python3 09_publish_wiki.py --type creatures --limit 20 --apply

  # Upload first 20 missing PNG icons:
  python3 09_publish_wiki.py --type icons --limit 20 --apply
"""

import argparse
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

API_URL = "https://rappelzfrance.fandom.com/fr/api.php"
USER_AGENT = "RappelzWikiFRSync/1.0 (https://rappelzfrance.fandom.com)"

BASE_DIR = Path(__file__).resolve().parent.parent
ARBRES_DIR = BASE_DIR / "output/personnages/arbres"
MODELES_DIR = BASE_DIR / "output/personnages/modeles"
PAGES_PERSO_DIR = BASE_DIR / "output/personnages/pages"
CREATURES_DIR = BASE_DIR / "output/creatures/competences"
CREATURE_TEMPLATES_DIR = BASE_DIR / "output/creatures/modeles"
SYNTHESES_DIR = BASE_DIR / "output/creatures/syntheses"
CLASSES_DIR = BASE_DIR / "output/classes"
CLASSES_STATS_DIR = BASE_DIR / "output/classes/par_classe"
TABLES_DIR = BASE_DIR / "output/tables"
EQUIPEMENTS_DIR = BASE_DIR / "output/equipements"
EQUIP_MOD_DIR = BASE_DIR / "output/equipements/modules"
EQUIP_SUBPAGES_DIR = BASE_DIR / "output/equipements/sous_pages"
AMELIORATIONS_DIR = BASE_DIR / "output/ameliorations"
AMEL_SUBPAGES_DIR = BASE_DIR / "output/ameliorations/sous_pages"
TITRES_SUBPAGES_DIR = BASE_DIR / "output/titres/sous_pages"
CONS_DIR = BASE_DIR / "output/consommables"
CONS_SUBPAGES_DIR = BASE_DIR / "output/consommables/sous_pages"
FAMILIERS_DIR = BASE_DIR / "output/familiers"
FAMILIERS_SUBPAGES_DIR = BASE_DIR / "output/familiers/sous_pages"
QUETES_DIR = BASE_DIR / "output/quetes"
QUETES_MOD_DIR = BASE_DIR / "output/quetes/modules"
QUETES_SER_DIR = BASE_DIR / "output/quetes/series"
QUETES_SUBPAGES_DIR = BASE_DIR / "output/quetes/sous_pages"
BESTIAIRE_DIR = BASE_DIR / "output/bestiaire"
BESTIAIRE_MOD_DIR = BASE_DIR / "output/bestiaire/modules"
BESTIAIRE_SUBPAGES_DIR = BASE_DIR / "output/bestiaire/sous_pages"
TREE_IMAGES_DIR = BASE_DIR / "extracted/tree_images"
BOSS_CARD_IMAGES_DIR = BASE_DIR / "extracted/boss_cards"
BOSS_CARD_SQ_DIR = BASE_DIR / "extracted/boss_cards_sq"
CONSUMABLE_ICONS_DIR = BASE_DIR / "extracted/consumable_icons"
PET_ICONS_DIR = BASE_DIR / "extracted/pet_icons"
ICONS_DIR = BASE_DIR / "extracted/icons"
LOG_PATH = BASE_DIR / "data/publish_log.jsonl"


class MediaWikiClient:
    def __init__(self, api_url: str):
        self.api_url = api_url
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))
        self.opener.addheaders = [("User-Agent", USER_AGENT)]
        self.csrf_token: str | None = None

    def get(self, params: dict) -> dict:
        params = {**params, "format": "json"}
        url = f"{self.api_url}?{urllib.parse.urlencode(params)}"
        with self.opener.open(url, timeout=25) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def post(self, data: dict) -> dict:
        data = {**data, "format": "json"}
        encoded = urllib.parse.urlencode(data).encode("utf-8")
        req = urllib.request.Request(self.api_url, data=encoded, method="POST")
        with self.opener.open(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def post_multipart(self, fields: dict, file_field: str, filename: str, file_bytes: bytes, content_type: str = "image/png") -> dict:
        boundary = f"----RappelzSync{uuid.uuid4().hex}"
        body = bytearray()
        for k, v in {**fields, "format": "json"}.items():
            body.extend(f"--{boundary}\r\n".encode("utf-8"))
            body.extend(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode("utf-8"))
            body.extend(f"{v}\r\n".encode("utf-8"))
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(
            f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
        )
        body.extend(file_bytes)
        body.extend(f"\r\n--{boundary}--\r\n".encode("utf-8"))
        req = urllib.request.Request(
            self.api_url,
            data=bytes(body),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with self.opener.open(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def login(self, username: str, password: str):
        tok_resp = self.get({"action": "query", "meta": "tokens", "type": "login"})
        login_token = tok_resp["query"]["tokens"]["logintoken"]
        res = self.post({
            "action": "login",
            "lgname": username,
            "lgpassword": password,
            "lgtoken": login_token,
        })
        if res.get("login", {}).get("result") != "Success":
            raise RuntimeError(f"Login failed: {res}")
        csrf_resp = self.get({"action": "query", "meta": "tokens", "type": "csrf"})
        self.csrf_token = csrf_resp["query"]["tokens"]["csrftoken"]
        print(f"Logged in as {res['login']['lgusername']} (CSRF token acquired).")

    def get_page(self, title: str) -> str | None:
        res = self.get({
            "action": "query",
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
            "titles": title,
        })
        pages = res.get("query", {}).get("pages", {})
        for pid, p in pages.items():
            if int(pid) < 0 or "missing" in p:
                return None
            revs = p.get("revisions", [])
            if not revs:
                return None
            return revs[0].get("slots", {}).get("main", {}).get("*", "") or revs[0].get("*", "")
        return None

    def edit_page(self, title: str, text: str, summary: str) -> dict:
        assert self.csrf_token, "Must login before editing"
        return self.post({
            "action": "edit",
            "title": title,
            "text": text,
            "summary": summary,
            "bot": "1",
            "token": self.csrf_token,
        })

    def file_exists(self, filename: str) -> bool:
        res = self.get({"action": "query", "titles": f"Fichier:{filename}"})
        pages = res.get("query", {}).get("pages", {})
        return all(int(pid) > 0 and "missing" not in p for pid, p in pages.items())

    def upload_file(self, filename: str, file_bytes: bytes, comment: str, ignore_warnings: bool = False) -> dict:
        assert self.csrf_token, "Must login before uploading"
        fields = {
            "action": "upload",
            "filename": filename,
            "comment": comment,
            "token": self.csrf_token,
        }
        if ignore_warnings:
            fields["ignorewarnings"] = "1"
        return self.post_multipart(fields, "file", filename, file_bytes)


def replace_skill_tree_block(page_text: str, new_tree_block: str) -> str:
    """Replace only the {{Arbre de compétence ...}} template block, preserving the rest of the page."""
    pattern = re.compile(r"\{\{\s*Arbre de compétence\b.*?\n\}\}", re.DOTALL)
    if pattern.search(page_text):
        return pattern.sub(new_tree_block.strip(), page_text, count=1)
    # If page exists but has no Arbre de compétence yet, append it
    return page_text.rstrip() + "\n\n" + new_tree_block.strip() + "\n"


def replace_class_stats_block(page_text: str, new_stats_block: str) -> str:
    """Insert or update the <!-- STATS_DE_BASE_DEBUT --> ... <!-- STATS_DE_BASE_FIN --> block right before {{Arbre de compétence}}."""
    marker_re = re.compile(r"<!-- STATS_DE_BASE_DEBUT -->.*?<!-- STATS_DE_BASE_FIN -->", re.DOTALL)
    if marker_re.search(page_text):
        return marker_re.sub(new_stats_block.strip(), page_text, count=1)
    tree_re = re.compile(r"(\{\{\s*Arbre de compétence\b)")
    if tree_re.search(page_text):
        return tree_re.sub(new_stats_block.strip() + "\n\n\\1", page_text, count=1)
    return page_text.rstrip() + "\n\n" + new_stats_block.strip() + "\n"


def replace_marked_block(page_text: str, new_block: str, start_marker: str, end_marker: str) -> str:
    """Replace an existing marked block or append it cleanly before trailing [[Catégorie:...]] tags."""
    marker_re = re.compile(re.escape(start_marker) + r".*?" + re.escape(end_marker), re.DOTALL)
    if marker_re.search(page_text):
        return marker_re.sub(new_block.strip(), page_text, count=1)
    cat_re = re.compile(r"(\n\[\[(?:Catégorie|Category):)", re.IGNORECASE)
    m = cat_re.search(page_text)
    if m:
        pos = m.start()
        return page_text[:pos].rstrip() + "\n\n" + new_block.strip() + "\n" + page_text[pos:]
    return page_text.rstrip() + "\n\n" + new_block.strip() + "\n"


def log_event(entry: dict):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **entry}, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Publish generated skills/trees/icons to Wiki Rappelz France")
    parser.add_argument("--type", required=True, choices=["arbres", "modeles", "pages_perso", "creatures", "creature_templates", "syntheses", "classes", "classes_stats", "tables", "equipements", "equipements_modules", "equipements_sous_pages", "ameliorations", "ameliorations_sous_pages", "titres_sous_pages", "consommables", "consommables_sous_pages", "familiers", "familiers_sous_pages", "quetes", "quetes_modules", "quetes_series", "quetes_sous_pages", "bestiaire", "bestiaire_modules", "bestiaire_sous_pages", "tree_images", "boss_card_images", "boss_card_sq_images", "consumable_icons", "pet_icons", "icons"])
    parser.add_argument("--only", default="", help="Comma-separated list of stems/names to process")
    parser.add_argument("--limit", type=int, default=0, help="Max number of items to process (0 = all)")
    parser.add_argument("--delay", type=float, default=2.0, help="Seconds between write API calls (default 2.0)")
    parser.add_argument("--apply", action="store_true", help="Actually publish to Fandom (default is dry-run)")
    parser.add_argument("--overwrite", action="store_true", help="For icons: overwrite existing files on wiki")
    args = parser.parse_args()

    only_set = {x.strip().lower() for x in args.only.split(",") if x.strip()} if args.only else None

    client = MediaWikiClient(API_URL)
    if args.apply:
        user = os.environ.get("WIKI_BOT_USER", "")
        pwd = os.environ.get("WIKI_BOT_PASS", "")
        if not user or not pwd:
            print("ERROR: Set WIKI_BOT_USER and WIKI_BOT_PASS environment variables before using --apply.", file=sys.stderr)
            sys.exit(1)
        client.login(user, pwd)
    else:
        print("=== DRY-RUN MODE (pass --apply to publish) ===")

    src_map = {
        "arbres": (ARBRES_DIR, "*.wiki"),
        "modeles": (MODELES_DIR, "*.wiki"),
        "pages_perso": (PAGES_PERSO_DIR, "*.wiki"),
        "creatures": (CREATURES_DIR, "*.wiki"),
        "creature_templates": (CREATURE_TEMPLATES_DIR, "*.wiki"),
        "syntheses": (SYNTHESES_DIR, "*.wiki"),
        "classes": (CLASSES_DIR, "*.wiki"),
        "classes_stats": (CLASSES_STATS_DIR, "*.wiki"),
        "tables": (TABLES_DIR, "*.wiki"),
        "equipements": (EQUIPEMENTS_DIR, "*.wiki"),
        "equipements_modules": (EQUIP_MOD_DIR, "*.lua"),
        "equipements_sous_pages": (EQUIP_SUBPAGES_DIR, "*.wiki"),
        "ameliorations": (AMELIORATIONS_DIR, "*.wiki"),
        "ameliorations_sous_pages": (AMEL_SUBPAGES_DIR, "*.wiki"),
        "titres_sous_pages": (TITRES_SUBPAGES_DIR, "*.wiki"),
        "consommables": (CONS_DIR, "*.wiki"),
        "consommables_sous_pages": (CONS_SUBPAGES_DIR, "*.wiki"),
        "familiers": (FAMILIERS_DIR, "*.wiki"),
        "familiers_sous_pages": (FAMILIERS_SUBPAGES_DIR, "*.wiki"),
        "quetes": (QUETES_DIR, "*.wiki"),
        "quetes_modules": (QUETES_MOD_DIR, "*.lua"),
        "quetes_series": (QUETES_SER_DIR, "*.wiki"),
        "quetes_sous_pages": (QUETES_SUBPAGES_DIR, "*.wiki"),
        "bestiaire": (BESTIAIRE_DIR, "*.wiki"),
        "bestiaire_modules": (BESTIAIRE_MOD_DIR, "*.lua"),
        "bestiaire_sous_pages": (BESTIAIRE_SUBPAGES_DIR, "*.wiki"),
        "tree_images": (TREE_IMAGES_DIR, "*.png"),
        "boss_card_images": (BOSS_CARD_IMAGES_DIR, "*.png"),
        "boss_card_sq_images": (BOSS_CARD_SQ_DIR, "*.png"),
        "consumable_icons": (CONSUMABLE_ICONS_DIR, "*.png"),
        "pet_icons": (PET_ICONS_DIR, "*.png"),
        "icons": (ICONS_DIR, "*.png"),
    }
    src_dir, glob_pat = src_map[args.type]
    files = sorted(src_dir.glob(glob_pat))
    if only_set:
        files = [f for f in files if f.stem.lower() in only_set]
    if args.limit > 0:
        files = files[:args.limit]

    print(f"Selected {len(files)} item(s) for --type={args.type}")
    done = skipped = errors = 0

    for f in files:
        stem = f.stem
        if args.type in ("icons", "tree_images", "boss_card_images", "boss_card_sq_images", "consumable_icons", "pet_icons"):
            filename = f.name
            exists = client.file_exists(filename)
            if exists and not args.overwrite:
                print(f"  [SKIP] Fichier:{filename} already exists")
                skipped += 1
                continue
            if not args.apply:
                print(f"  [DRY-RUN] Would upload Fichier:{filename} ({f.stat().st_size} B)")
                done += 1
                continue
            try:
                if args.type == "tree_images":
                    comment = "Mise à jour de l'image d'arbre de compétences"
                elif args.type in ("boss_card_images", "boss_card_sq_images"):
                    comment = "Import icône carrée de carte de boss"
                elif args.type == "consumable_icons":
                    comment = "Import icône de consommable"
                elif args.type == "pet_icons":
                    comment = "Import icône de familier ramasseur"
                else:
                    comment = "Import icône de compétence"
                res = client.upload_file(
                    filename,
                    f.read_bytes(),
                    comment,
                    ignore_warnings=True,
                )
                up = res.get("upload", {})
                status = up.get("result", str(res))
                if status == "Warning":
                    print(f"  [UPLOAD] Fichier:{filename} -> Warning ({up.get('warnings')})")
                else:
                    print(f"  [UPLOAD] Fichier:{filename} -> {status}")
                log_event({"type": "icon", "file": filename, "result": status})
                done += 1
                time.sleep(args.delay)
            except Exception as ex:
                print(f"  [ERR] Fichier:{filename} -> {ex}")
                errors += 1
            continue

        # Text page / template
        if args.type == "arbres":
            wiki_title = stem
            summary = "Mise à jour de l'arbre de compétences (Client FR 2021)"
        elif args.type == "modeles":
            wiki_title = f"Modèle:Compétence/{stem}"
            summary = "Mise à jour des données de compétence (Client FR 2021 + Wiki US)"
        elif args.type == "pages_perso":
            wiki_title = stem
            summary = "Création de la fiche de compétence personnage"
        elif args.type == "creature_templates":
            wiki_title = f"Modèle:{stem}"
            summary = "Support des icônes PNG et des titres avec ':' dans les fiches de compétences de familiers"
        elif args.type == "syntheses":
            wiki_title = stem
            summary = "Création/mise à jour de la page de synthèse des compétences de familiers"
        elif args.type == "classes":
            wiki_title = stem
            summary = "Création/mise à jour des statistiques de base des classes"
        elif args.type == "classes_stats":
            wiki_title = stem
            summary = "Ajout/mise à jour du tableau des statistiques de base de la classe"
        elif args.type == "tables":
            wiki_title = stem
            summary = "Création/mise à jour de la table d'expérience"
        elif args.type == "equipements":
            wiki_title = stem
            summary = "Création/mise à jour du catalogue d'équipements"
        elif args.type == "equipements_modules":
            wiki_title = "Module:" + stem.replace("__", "/")
            summary = "Création/mise à jour du module Lua des équipements"
        elif args.type == "equipements_sous_pages":
            wiki_title = stem
            summary = "Ajout/mise à jour du tableau d'équipements"
        elif args.type == "ameliorations":
            wiki_title = stem
            summary = "Création/mise à jour des recettes de combinaison et démontage"
        elif args.type == "ameliorations_sous_pages":
            wiki_title = stem
            summary = "Ajout/mise à jour des taux et gains d'enchantement"
        elif args.type == "titres_sous_pages":
            wiki_title = stem
            summary = "Ajout des titres complémentaires manquants"
        elif args.type == "consommables":
            wiki_title = stem
            summary = "Refonte complète en tableau triable avec icônes carrées"
        elif args.type == "consommables_sous_pages":
            wiki_title = stem
            summary = "Ajout/mise à jour des cartes de boss récentes et du catalogue des consommables"
        elif args.type == "familiers":
            wiki_title = stem
            summary = "Création/mise à jour des données sur les familiers et le stadage"
        elif args.type == "familiers_sous_pages":
            wiki_title = stem
            summary = "Ajout/mise à jour des bonus de stadage et liens familiers"
        elif args.type == "quetes":
            wiki_title = stem
            summary = "Mise à jour de la page Quêtes dynamique (via Module:Quêtes)"
        elif args.type == "quetes_modules":
            wiki_title = "Module:" + stem.replace("__", "/")
            summary = "Création/mise à jour du module Lua des quêtes"
        elif args.type == "quetes_series":
            wiki_title = stem.replace("__", "/")
            summary = "Création/mise à jour de la sous-page dynamique de série de quêtes"
        elif args.type == "quetes_sous_pages":
            wiki_title = stem
            summary = "Ajout des quêtes complémentaires"
        elif args.type == "bestiaire":
            wiki_title = stem
            summary = "Création/mise à jour de la page dynamique des Boss (via Module:Bestiaire)"
        elif args.type == "bestiaire_modules":
            wiki_title = "Module:" + stem.replace("__", "/")
            summary = "Création/mise à jour du module Lua du Bestiaire (Boss et Donjons)"
        elif args.type == "bestiaire_sous_pages":
            wiki_title = stem
            summary = "Ajout/mise à jour du récapitulatif dynamique des donjons et boss"
        else:
            wiki_title = stem
            summary = "Mise à jour de la compétence de familier (Client FR 2021)"

        new_content = f.read_text(encoding="utf-8")
        current = client.get_page(wiki_title)

        # For pages_perso, ONLY create missing pages — never overwrite existing articles!
        if args.type == "pages_perso" and current is not None:
            print(f"  [SKIP] {wiki_title} (already exists)")
            skipped += 1
            continue

        if args.type == "arbres":
            if current is None:
                final_text = new_content
            else:
                final_text = replace_skill_tree_block(current, new_content)
        elif args.type == "classes_stats":
            if current is None:
                final_text = new_content
            else:
                final_text = replace_class_stats_block(current, new_content)
        elif args.type in ("equipements_sous_pages", "ameliorations_sous_pages", "titres_sous_pages", "consommables_sous_pages", "familiers_sous_pages", "quetes_sous_pages", "bestiaire_sous_pages"):
            if current is None:
                final_text = new_content
            else:
                final_text = replace_marked_block(current, new_content, "<!-- CATALOGUE_DEBUT -->", "<!-- CATALOGUE_FIN -->")
        else:
            final_text = new_content

        if current is not None and current.strip() == final_text.strip():
            print(f"  [SKIP] {wiki_title} (unchanged)")
            skipped += 1
            continue

        action_label = "CREATE" if current is None else "UPDATE"
        if not args.apply:
            delta = len(final_text) - (len(current) if current else 0)
            print(f"  [DRY-RUN {action_label}] {wiki_title} (size={len(final_text)} B, delta={delta:+d} B)")
            done += 1
            continue

        try:
            res = client.edit_page(wiki_title, final_text, summary)
            status = res.get("edit", {}).get("result", str(res))
            print(f"  [{action_label}] {wiki_title} -> {status}")
            log_event({"type": args.type, "title": wiki_title, "action": action_label, "result": status})
            done += 1
            time.sleep(args.delay)
        except Exception as ex:
            print(f"  [ERR] {wiki_title} -> {ex}")
            errors += 1

    print(f"\nSummary: processed={done}, skipped={skipped}, errors={errors}")


if __name__ == "__main__":
    main()
