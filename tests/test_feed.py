"""Your feed: cards Claude writes in your private kb-feed repository come into your picture every night, so you never
carry them yourself (13 Dec 2026)."""

from __future__ import annotations

import json
from datetime import date

import pytest
from test_changes import MAY, NOVEMBER

from knowledgebreeder import keys
from knowledgebreeder.cli import main
from knowledgebreeder.picture import Picture, feed

TODAY = date(2026, 12, 13)
TOK = "github_pat_0123456789abcdefABCDEF"


class GitHub:
    """A stand-in for GitHub's API: one account, one feed repository, and how often each address was asked."""

    def __init__(self, files: dict[str, str], login: str = "tee", code: int = 200):
        self.files, self.login, self.code, self.asked = dict(files), login, code, []

    def __call__(self, url, token, accept):
        self.asked.append(url)
        assert token == TOK
        if url.endswith("/user"):
            return 200, json.dumps({"login": self.login}).encode()
        if self.code != 200:
            return self.code, b"{}"
        base = f"{feed.API}/repos/{self.login}/kb-feed/contents/cards"
        if url == base:
            return 200, json.dumps([{"type": "file", "name": n, "sha": str(hash(t))} for n, t in self.files.items()]
                                   + [{"type": "dir", "name": "old", "sha": "d"}]).encode()
        name = url.removeprefix(base + "/")
        assert accept == "application/vnd.github.raw+json"
        return (200, self.files[name].encode()) if name in self.files else (404, b"")


def test_new_feed_files_are_added_once_and_again_when_changed(tmp_path):
    gh = GitHub({"2026-12-13-hunt.md": MAY, "notes.png": "x"})
    pic, cards, seen = tmp_path / "picture.json", tmp_path / "cards", tmp_path / "feed.json"
    r = feed.pull(pic, cards, seen, TOK, TODAY, fetch=gh)
    assert r["repo"] == "tee/kb-feed" and len(r["added"]) == 1 and r["added"][0]["added"]
    assert len(Picture.load(pic).cards) == 1 and any(cards.iterdir())               # a copy says where it came from
    again = feed.pull(pic, cards, seen, TOK, TODAY, fetch=gh)
    assert again["added"] == [] and again["same"] == 1
    assert "nothing new" in feed.say(again)[0]
    gh.files["2026-12-13-hunt.md"] = NOVEMBER                                         # Claude changed the file
    third = feed.pull(pic, cards, seen, TOK, TODAY, fetch=gh)
    assert len(third["added"]) == 1 and third["added"][0]["updated"]
    assert len(Picture.load(pic).cards) == 1                                          # one card, its history kept


def test_no_key_no_feed_yet_and_a_key_that_may_not_read_it(tmp_path, monkeypatch):
    monkeypatch.delenv("KB_FEED", raising=False)
    args = (tmp_path / "p.json", tmp_path / "c", tmp_path / "f.json")
    assert "kb keys add github" in feed.pull(*args, None, TODAY)["off"]
    assert "no cards folder" in feed.pull(*args, TOK, TODAY, fetch=GitHub({}, code=404))["off"]
    with pytest.raises(feed.FeedError) as e:
        feed.pull(*args, TOK, TODAY, fetch=GitHub({}, code=403))
    assert "Contents: read" in str(e.value)
    monkeypatch.setenv("KB_FEED", "someone/their-feed")
    assert feed.where(TOK, fetch=GitHub({})) == "someone/their-feed"


def test_kb_update_pulls_the_feed_even_with_no_new_code(tmp_path, monkeypatch, capsys):
    from knowledgebreeder import update
    monkeypatch.setattr(update, "by_hand", lambda: ["kb is up to date. Nothing to do."])
    monkeypatch.setattr(feed, "_fetch", GitHub({"a.md": MAY}))
    monkeypatch.delenv("KB_FEED", raising=False)
    keys.put("KB_GITHUB_TOKEN", TOK)
    pic = tmp_path / "work" / "picture.json"
    assert main(["update", "--file", str(pic), "--cards", str(tmp_path / "work" / "cards"),
                 "--today", "2026-12-13"]) == 0
    out = capsys.readouterr().out
    assert "up to date" in out and "1 card(s) added" in out
    assert (tmp_path / "work" / "feed.json").exists()
