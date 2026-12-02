"""Today, first on the page: what waits on you, the most pressing first, each line a link to its box."""

from __future__ import annotations

import threading

from test_map_box import _kb as _map_kb
from test_serve import ask
from test_soon import CARDS, TODAY

from knowledgebreeder.picture import Picture, cards, serve


def _box(page: str) -> str:
    i = page.index('id="today"')
    return page[i:page.index("</section>", i)]


def _get(kb, path="/"):
    srv = serve.make(kb)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        return ask(kb, "GET", path)[2]
    finally:
        srv.shutdown()
        srv.server_close()


def test_today_comes_first_and_leads_with_what_slipped(tmp_path):
    w = tmp_path / "w"
    w.mkdir()
    pic = Picture()
    pic.add(cards.parse(CARDS), recorded="2026-11-24")
    pic.save(w / "picture.json")
    kb = serve.Kb(w / "runs.db", w / "lessons.md", 0, today=TODAY)
    page = _get(kb)
    assert page.index('id="today"') < page.index('id="soon"') < page.index('id="inbox"')
    assert page.index('data-box="today"') < page.index('data-box="soon"')            # first in the menu too
    box = _box(page)
    first = box.split('<li class="first">', 1)[1].split("</li>", 1)[0]
    assert "Start here" in first and 'href="#soon"' in first and "Dates that slipped and are still open: 1" in first
    assert "food-safety certificate" in first
    assert "Due in the next 3 days: 1. First: the class flyer." in box
    assert "Needs on your cards that wait on you: 2." in box and 'href="#waits"' in box
    ar = _box(_get(kb, "/?lang=ar"))
    assert "ابدأ هنا" in ar and "مواعيد فاتت وما زالت مفتوحة: \u20681\u2069" in ar


def test_today_counts_new_ideas_on_the_map_and_says_when_nothing_waits(tmp_path):
    kb, _, _ = _map_kb(tmp_path / "m", lambda argv: (0, "{}", ""))
    box = _box(_get(kb))
    assert "New ideas on your map wait for your yes or no: 1." in box and 'href="#map"' in box
    empty = serve.Kb(tmp_path / "e" / "runs.db", tmp_path / "e" / "lessons.md", 0, today=TODAY)
    (tmp_path / "e").mkdir()
    box = _box(_get(empty))
    assert "Nothing waits on you today." in box and 'href="#inbox"' in box and "<ol" not in box


def test_today_box_alone_keeps_the_order_and_the_cap():
    t = {"you": 2, "runs": 1, "grow": 3, "wed": 4, "ideas": 5, "close": 6, "close_what": "b", "slipped": 7,
         "slipped_what": "a"}
    box = serve.today_box("en", t, show=3)
    order = [box.index(f'href="#{x}"') for x in ("soon", "ideas")]
    assert order == sorted(order) and box.count("<li") == 3 and "#runs" not in box and "#waits" not in box
