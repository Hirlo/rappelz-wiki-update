#!/usr/bin/env python3
"""
34_cleanup_unused_skill_templates.py
Lists all Modèle:Compétence/* pages on Wiki Rappelz France, checks live
transclusions (transcludedin), and deletes those with 0 transclusions when --apply is passed.
"""
import argparse
import http.cookiejar
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API_URL = "https://rappelzfrance.fandom.com/fr/api.php"
USER_AGENT = "RappelzWikiFRBot/1.0 (Hirlorwin cleanup)"

PROTECTED = {
    "Modèle:Compétence",
    "Modèle:Compétence/doc",
}


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class WikiClient:
    def __init__(self):
        cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        self.opener.addheaders = [("User-Agent", USER_AGENT)]

    def get(self, params: dict) -> dict:
        qs = urllib.parse.urlencode({"format": "json", **params})
        with self.opener.open(f"{API_URL}?{qs}", timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def post(self, data: dict) -> dict:
        body = urllib.parse.urlencode({"format": "json", **data}).encode("utf-8")
        req = urllib.request.Request(API_URL, data=body, method="POST")
        with self.opener.open(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def login(self, user: str, pwd: str) -> str:
        tok = self.get({"action": "query", "meta": "tokens", "type": "login"})["query"]["tokens"]["logintoken"]
        res = self.post({"action": "login", "lgname": user, "lgpassword": pwd, "lgtoken": tok})
        if res.get("login", {}).get("result") != "Success":
            raise RuntimeError(f"Login failed: {res}")
        return self.get({"action": "query", "meta": "tokens", "type": "csrf"})["query"]["tokens"]["csrftoken"]


def list_all_skill_templates(wiki: WikiClient) -> list[str]:
    titles = []
    apcontinue = None
    while True:
        params = {
            "action": "query",
            "list": "allpages",
            "apnamespace": 10,
            "apprefix": "Compétence/",
            "aplimit": 500,
        }
        if apcontinue:
            params["apcontinue"] = apcontinue
        data = wiki.get(params)
        for p in data.get("query", {}).get("allpages", []):
            titles.append(p["title"])
        if "continue" in data and "apcontinue" in data["continue"]:
            apcontinue = data["continue"]["apcontinue"]
        else:
            break
    return titles


def batch_check_transclusions(wiki: WikiClient, titles: list[str]) -> dict[str, list[str]]:
    used: dict[str, list[str]] = {t: [] for t in titles}
    for i in range(0, len(titles), 50):
        batch = titles[i : i + 50]
        ticontinue = None
        while True:
            params = {
                "action": "query",
                "titles": "|".join(batch),
                "prop": "transcludedin",
                "tilimit": 500,
            }
            if ticontinue:
                params["ticontinue"] = ticontinue
            data = wiki.get(params)
            for page in data.get("query", {}).get("pages", {}).values():
                t = page.get("title")
                if t in used:
                    for ti in page.get("transcludedin", []):
                        used[t].append(ti["title"])
            if "continue" in data and "ticontinue" in data["continue"]:
                ticontinue = data["continue"]["ticontinue"]
            else:
                break
    return used


def delete_page(wiki: WikiClient, csrf: str, title: str, reason: str) -> str:
    for attempt in range(6):
        res = wiki.post({
            "action": "delete",
            "title": title,
            "reason": reason,
            "token": csrf,
        })
        if "delete" in res:
            return "OK"
        err = res.get("error", {})
        code = err.get("code", "")
        if code == "ratelimited":
            wait = 25 * (attempt + 1)
            print(f"    [RATE-LIMIT] {title}: waiting {wait}s...", flush=True)
            time.sleep(wait)
            continue
        if code == "missingtitle":
            return "ALREADY_GONE"
        return f"ERR({code}: {err.get('info', '')})"
    return "ERR(max_retries)"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Actually delete unused templates")
    parser.add_argument("--delay", type=float, default=1.2, help="Delay between deletions (s)")
    parser.add_argument("--limit", type=int, default=0, help="Max deletions (0 = unlimited)")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    load_env(repo_root / ".env")

    wiki = WikiClient()

    print("1. Listing all Modèle:Compétence/* pages...", flush=True)
    titles = list_all_skill_templates(wiki)
    print(f"   Found {len(titles)} templates.", flush=True)

    print("2. Checking live transclusions (transcludedin)...", flush=True)
    used = batch_check_transclusions(wiki, titles)

    unused = [t for t in titles if not used[t] and t not in PROTECTED]
    still_used = [(t, used[t]) for t in titles if used[t]]

    print(f"   Unused (0 transclusions): {len(unused)}", flush=True)
    print(f"   Still used (>0 transclusions): {len(still_used)}", flush=True)
    for t, pages in still_used[:30]:
        print(f"     [USED x{len(pages)}] {t} <- {pages[:4]}", flush=True)
    if len(still_used) > 30:
        print(f"     ... and {len(still_used) - 30} more still-used templates", flush=True)

    if not args.apply:
        print("\n=== DRY-RUN MODE (pass --apply to delete) ===")
        print(f"Would delete {len(unused)} unused Modèle:Compétence/* templates.")
        for t in unused[:15]:
            print(f"  [DEL] {t}")
        if len(unused) > 15:
            print(f"  ... and {len(unused) - 15} more")
        return

    user = os.getenv("WIKI_BOT_USER")
    pwd = os.getenv("WIKI_BOT_PASS")
    if not user or not pwd:
        sys.exit("Missing WIKI_BOT_USER / WIKI_BOT_PASS in .env")

    csrf = wiki.login(user, pwd)
    print(f"Logged in as {user}. Deleting {len(unused)} unused templates...", flush=True)

    targets = unused[: args.limit] if args.limit > 0 else unused
    reason = "Nettoyage : ancien modèle de compétence inutilisé (remplacé par Module:Compétences)"
    ok = err = gone = 0
    for idx, title in enumerate(targets, 1):
        status = delete_page(wiki, csrf, title, reason)
        if status == "OK":
            ok += 1
        elif status == "ALREADY_GONE":
            gone += 1
        else:
            err += 1
            print(f"  [{idx}/{len(targets)}] {title}: {status}", flush=True)
        if idx % 25 == 0 or idx == len(targets):
            print(f"  Progress: {idx}/{len(targets)} (ok={ok}, gone={gone}, err={err})", flush=True)
        time.sleep(args.delay)

    print(f"Done! Deleted={ok}, AlreadyGone={gone}, Errors={err}", flush=True)


if __name__ == "__main__":
    main()
