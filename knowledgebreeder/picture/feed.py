"""Your feed: cards Claude writes for you from your own work, pulled into your picture without you carrying them.

You asked (13 Dec 2026) that you never have to find things and bring them to kb. So Claude reads your work where it
lives (your repositories, Drive, mail, Slack, ClickUp) and writes PROJECT CARD files into a private repository of yours,
``kb-feed``, in its folder ``cards/``. Every night, after kb updates itself, kb pulls the files it has not seen and
adds each one to your picture through the same merge as Add cards: nothing is overwritten, an older card is kept in
its history, and a copy of each file is kept in work/cards, so kb can always say where a card came from.

What it needs and what it never does:
- the GitHub key kb keeps for Send to Claude (kb keys add github), allowed to read the kb-feed repository. kb only
  reads from it; it writes nothing to GitHub.
- the feed is private and stays private: kb never copies its cards into kb's public repository.
- which repository: kb-feed in the key owner's account, or the one KB_FEED names (owner/name).
- what kb has pulled is kept in work/feed.json (each file's GitHub id), so a file is added once, and again only if
  Claude changes it.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import date
from pathlib import Path

from . import handoff

API = handoff.API
NAME = "kb-feed"
FOLDER = "cards"
MAX_FILES = 200                       # a night's pull; the rest come the next night
Fetch = Callable[[str, str, str], tuple[int, bytes]]


class FeedError(Exception):
    """Why the feed could not be read, as one plain sentence."""


def _fetch(url: str, token: str, accept: str) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": accept,
                                               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "kb-feed"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read(400)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise FeedError(f"kb could not reach GitHub to read your feed: {getattr(e, 'reason', e)}") from None


def _json(fetch: Fetch, url: str, token: str):
    code, body = fetch(url, token, "application/vnd.github+json")
    try:
        return code, json.loads(body.decode("utf-8")) if body else None
    except ValueError:
        return code, None


def where(token: str, fetch: Fetch | None = None) -> str:
    """owner/name of the feed: KB_FEED, else kb-feed in the account the key belongs to."""
    fetch = fetch or _fetch
    if os.environ.get("KB_FEED"):
        return os.environ["KB_FEED"].strip()
    code, me = _json(fetch, f"{API}/user", token)
    if code != 200 or not isinstance(me, dict) or not me.get("login"):
        raise FeedError("kb's GitHub key did not say whose it is, so kb cannot find your feed. Check the key with: "
                        "kb keys")
    return f"{me['login']}/{NAME}"


class Seen:
    """Which feed files kb has added, by their GitHub id (it changes when the file changes)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def all(self) -> dict[str, dict]:
        try:
            got = json.loads(self.path.read_text(encoding="utf-8")).get("files") or {}
        except (OSError, ValueError, AttributeError):
            return {}
        return got if isinstance(got, dict) else {}

    def add(self, name: str, sha: str, result: dict, day: date) -> None:
        files = self.all()
        files[name] = {"sha": sha, "on": day.isoformat(), **result}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".part")
        tmp.write_text(json.dumps({"files": files}, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)


def pull(picture: str | Path, cards_dir: str | Path, seen_file: str | Path, token: str | None, today: date,
         fetch: Fetch | None = None) -> dict:
    """Add the feed's new card files to the picture. {repo, added: [{file, added, updated}], same, skipped, off}."""
    from .actions import add_cards
    fetch = fetch or _fetch
    if not token:
        return {"off": "no GitHub key is kept, so kb cannot read your feed. Keep one with: kb keys add github"}
    repo = where(token, fetch)
    code, listing = _json(fetch, f"{API}/repos/{repo}/contents/{FOLDER}", token)
    if code == 404:
        return {"repo": repo, "off": f"there is no {FOLDER} folder in {repo} yet, or kb's GitHub key may not read "
                                     f"that repository. Nothing to add."}
    if code in (401, 403):
        raise FeedError(f"kb's GitHub key may not read {repo}. On GitHub, open the key's settings and add {repo} "
                        f"with Contents: read only.")
    if code != 200 or not isinstance(listing, list):
        raise FeedError(f"GitHub answered {code} when kb asked for your feed in {repo}.")
    seen = Seen(seen_file)
    known = seen.all()
    files = sorted((x for x in listing if isinstance(x, dict) and x.get("type") == "file"
                    and str(x.get("name", "")).lower().endswith((".md", ".txt"))), key=lambda x: x["name"])
    added, same, skipped = [], 0, []
    for x in files[:MAX_FILES]:
        name, sha = x["name"], x.get("sha", "")
        if known.get(name, {}).get("sha") == sha:
            same += 1
            continue
        code, raw = fetch(f"{API}/repos/{repo}/contents/{FOLDER}/{name}", token, "application/vnd.github.raw+json")
        if code != 200:
            skipped.append({"file": name, "why": f"GitHub answered {code}"})
            continue
        try:
            r = add_cards(picture, cards_dir, f"feed-{name}", raw.decode("utf-8"), today)
        except (KeyError, UnicodeDecodeError) as e:
            skipped.append({"file": name, "why": str(e.args[0] if isinstance(e, KeyError) else e)[:200]})
            continue
        one = {"file": name, "found": r["found"], "added": r["added"], "updated": r["updated"]}
        added.append(one)
        seen.add(name, sha, {"found": r["found"], "added": len(r["added"]), "updated": len(r["updated"])}, today)
    return {"repo": repo, "added": added, "same": same, "skipped": skipped, "left": max(len(files) - MAX_FILES, 0)}


def say(r: dict) -> list[str]:
    """The pull as plain lines."""
    if r.get("off"):
        return [f"Your feed: {r['off']}"]
    new = sum(len(x["added"]) for x in r["added"])
    upd = sum(len(x["updated"]) for x in r["added"])
    lines = [f"Your feed ({r['repo']}): {len(r['added'])} new file(s), {new} card(s) added, {upd} updated."
             if r["added"] else f"Your feed ({r['repo']}): nothing new."]
    for x in r["skipped"]:
        lines.append(f"- {x['file']} was not added: {x['why']}")
    if r.get("left"):
        lines.append(f"{r['left']} more file(s) come tomorrow night.")
    return lines
