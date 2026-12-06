#!/usr/bin/env python3
"""
Phase 3: Fetch skill templates and class/creature skill pages from
Wiki Rappelz France (FR) and Rappelz Wiki (US) via MediaWiki API.
Uses only Python stdlib (urllib) and polite pacing.
"""

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
FR_API = "https://rappelzfrance.fandom.com/fr/api.php"
US_API = "https://rappelz.fandom.com/api.php"
USER_AGENT = "RappelzWikiFRSync/1.0 (audit script)"


def api_get(api_url: str, params: dict) -> dict:
    params = {**params, "format": "json"}
    url = f"{api_url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def list_all_prefix(api_url: str, namespace: int, prefix: str) -> list[str]:
    titles = []
    apcontinue = None
    while True:
        params = {
            "action": "query",
            "list": "allpages",
            "apnamespace": namespace,
            "apprefix": prefix,
            "aplimit": 500,
        }
        if apcontinue:
            params["apcontinue"] = apcontinue
        data = api_get(api_url, params)
        for p in data.get("query", {}).get("allpages", []):
            titles.append(p["title"])
        apcontinue = data.get("continue", {}).get("apcontinue")
        if not apcontinue:
            break
        time.sleep(0.2)
    return titles


def list_embedded_in(api_url: str, template_title: str) -> list[str]:
    titles = []
    eicontinue = None
    while True:
        params = {
            "action": "query",
            "list": "embeddedin",
            "eititle": template_title,
            "eilimit": 500,
        }
        if eicontinue:
            params["eicontinue"] = eicontinue
        data = api_get(api_url, params)
        for p in data.get("query", {}).get("embeddedin", []):
            titles.append(p["title"])
        eicontinue = data.get("continue", {}).get("eicontinue")
        if not eicontinue:
            break
        time.sleep(0.2)
    return titles


def fetch_pages_content(api_url: str, titles: list[str], batch_size: int = 40) -> dict[str, dict]:
    result = {}
    for i in range(0, len(titles), batch_size):
        batch = titles[i:i + batch_size]
        data = api_get(api_url, {
            "action": "query",
            "prop": "revisions",
            "rvprop": "content|timestamp",
            "rvslots": "main",
            "titles": "|".join(batch),
        })
        pages = data.get("query", {}).get("pages", {})
        for p in pages.values():
            title = p.get("title")
            revs = p.get("revisions")
            if not title or not revs:
                continue
            rev = revs[0]
            content = rev.get("slots", {}).get("main", {}).get("*", "") or rev.get("*", "")
            result[title] = {
                "timestamp": rev.get("timestamp", ""),
                "wikitext": content,
            }
        time.sleep(0.25)
    return result


def main():
    print("=== Fetching Wiki FR ===")
    fr_skill_templates = list_all_prefix(FR_API, 10, "Compétence/")
    print(f"  FR Modèle:Compétence/* count: {len(fr_skill_templates)}")

    fr_pet_templates = list_all_prefix(FR_API, 10, "Compétence Familier")
    print(f"  FR Modèle:Compétence Familier* count: {len(fr_pet_templates)} -> {fr_pet_templates}")

    fr_tree_pages = list_embedded_in(FR_API, "Modèle:Arbre de compétence")
    print(f"  FR pages using Arbre de compétence: {len(fr_tree_pages)}")

    fr_pet_skill_pages = set()
    for pt in fr_pet_templates:
        fr_pet_skill_pages.update(list_embedded_in(FR_API, pt))
    fr_pet_skill_pages = sorted(fr_pet_skill_pages)
    print(f"  FR pet skill pages: {len(fr_pet_skill_pages)}")

    print("  Downloading FR skill templates content...")
    fr_skill_data = fetch_pages_content(FR_API, fr_skill_templates)
    print("  Downloading FR class tree pages content...")
    fr_tree_data = fetch_pages_content(FR_API, fr_tree_pages)
    print("  Downloading FR pet skill pages content...")
    fr_pet_data = fetch_pages_content(FR_API, fr_pet_skill_pages)

    fr_snapshot = {
        "skill_templates": fr_skill_data,
        "class_tree_pages": fr_tree_data,
        "pet_skill_templates": fr_pet_templates,
        "pet_skill_pages": fr_pet_data,
    }
    (DATA_DIR / "wiki_fr_snapshot.json").write_text(
        json.dumps(fr_snapshot, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"  Saved wiki_fr_snapshot.json ({len(fr_skill_data)} skills, {len(fr_tree_data)} classes, {len(fr_pet_data)} pet skills)")

    print("\n=== Fetching Wiki US ===")
    us_skill_templates = list_all_prefix(US_API, 10, "Skill/")
    print(f"  US Template:Skill/* count: {len(us_skill_templates)}")
    print("  Downloading US skill templates content...")
    us_skill_data = fetch_pages_content(US_API, us_skill_templates)

    us_snapshot = {
        "skill_templates": us_skill_data,
    }
    (DATA_DIR / "wiki_us_snapshot.json").write_text(
        json.dumps(us_snapshot, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"  Saved wiki_us_snapshot.json ({len(us_skill_data)} skills)")


if __name__ == "__main__":
    main()
