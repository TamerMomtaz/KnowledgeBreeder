"""Your map on the page: the numbers, a question (free, or to a model), new ideas to keep or drop, and the city."""

from __future__ import annotations

import json
import re
import threading
from datetime import date

from test_serve import ask

from knowledgebreeder.picture import serve
from knowledgebreeder.thoughts import store as tk

DAY = date(2026, 11, 30)


def _kb(tmp_path, runner, paid=("kimi",)):
    w = tmp_path / "w"
    w.mkdir(parents=True)
    kb = serve.Kb(w / "runs.db", w / "lessons.md", 0, today=DAY)
    real = kb.chosen
    kb.chosen = lambda: {**real(), "here": ["local"], "paid": list(paid), "problem": None}
    kb.jobs = serve.actions.Jobs(runner)
    m = tk.Map(kb.map_file)
    m.add_source("card:a", kind="card", title="Baking class")
    m.add_source("inbox:b", kind="inbox", title="a post", status="read", subject="Marketing")
    a, _ = m.add_thought("The baking class needs ten students a month.", "need", "My projects", "card:a", "Baking class",
                         DAY, "rules")
    b, _ = m.add_thought("Short videos bring students to small classes.", "resource", "Marketing", "inbox:b", "a post",
                         DAY, "model:local")
    m.add_link(b, a, "needs", "model:local", DAY, "both are about students")
    tk.propose(m, a, b, "Film one short video a week of the baking class.", "utility", "videos bring students",
               "model:kimi", DAY)
    m.save()
    return kb, a, b


def _serve(kb):
    srv = serve.make(kb)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_the_map_box_shows_the_numbers_and_finds_without_a_model(tmp_path):
    kb, a, b = _kb(tmp_path, lambda argv: (0, "{}", ""))
    srv = _serve(kb)
    try:
        page = ask(kb, "GET", "/")[2]
        box = page[page.index('id="map"'):page.index("</section>", page.index('id="map"'))]
        assert "2 thoughts in 2 subjects, 1 joins" in box and 'href="/city?lang=en"' in box
        assert "Film one short video a week" in box and "Ask a model" in box and "Ask sends it to kimi." in box and 'data-do="approve"' in box
        code, _, out = ask(kb, "POST", "/api/map", {"do": "find", "q": "students for the class", "lang": "en"})
        assert code == 200 and "Short videos bring students" in json.loads(out)["html"]
        assert ask(kb, "POST", "/api/map", {"do": "find", "q": " ", "lang": "en"})[0] == 400
        city = ask(kb, "GET", "/city?lang=en")
        assert city[0] == 200 and "baking class" in city[2].lower()
    finally:
        srv.shutdown()
        srv.server_close()


def test_you_keep_or_drop_a_new_idea_but_not_while_the_map_is_being_read(tmp_path):
    kb, a, b = _kb(tmp_path, lambda argv: (0, "{}", ""))
    mid = tk.pair_id(a, b)
    srv = _serve(kb)
    try:
        kb.map_state = {"running": True}
        code, _, out = ask(kb, "POST", "/api/map", {"do": "approve", "id": mid, "lang": "en"})
        assert code == 409 and "Try again in a minute" in json.loads(out)["say"]
        kb.map_state = {"running": False}
        code, _, out = ask(kb, "POST", "/api/map", {"do": "approve", "id": mid, "lang": "en"})
        assert code == 200 and json.loads(out)["say"].startswith("Kept")
        m = tk.Map(kb.map_file)
        assert m.marriages[mid]["state"] == "approved"
        assert any(t["text"].startswith("Film one short video") for t in m.live().values())
        assert ask(kb, "POST", "/api/map", {"do": "decline", "id": mid, "lang": "en"})[0] == 400   # kept already
        assert ask(kb, "POST", "/api/map", {"do": "approve", "id": "nope", "lang": "ar"})[0] == 400
    finally:
        srv.shutdown()
        srv.server_close()


def test_asking_a_model_runs_in_the_background_and_shows_the_answer_with_its_sources(tmp_path):
    seen = []
    answer = {"question": "q", "asked": True, "worker": "kimi", "thoughts_sent": 2, "missing_words": ["price"],
              "answer": [{"says": "Film the class for short videos.", "sources": ["a post"],
                          "figures_not_in_source": []}],
              "missing": ["what a student pays"], "dropped": [], "total": 1}

    def runner(argv):
        seen.append([str(x) for x in argv])
        if "marry" in argv:
            return 0, json.dumps({"proposed": [{"id": "m1"}], "passed": 0, "dropped": [], "asked": True}), ""
        return 0, json.dumps(answer), ""
    kb, a, b = _kb(tmp_path, runner)
    srv = _serve(kb)
    try:
        code, _, out = ask(kb, "POST", "/api/map", {"do": "ask", "q": "how do I find students?", "lang": "en"})
        assert code == 200 and "kimi is answering" in json.loads(out)["say"]
        kb.jobs.wait()
        argv = seen[-1]
        assert argv[argv.index("thoughts") + 1] == "ask" and "how do I find students?" in argv
        assert argv[argv.index("--model") + 1] == "kimi" and argv[argv.index("--allow") + 1] == "kimi"
        j = json.loads(ask(kb, "GET", "/api/job?lang=en")[2])
        assert j["say"] == "Answered. The answer is under the question."
        assert "Film the class for short videos." in j["html"] and "From: <bdi>a post</bdi>" in j["html"]
        assert "what a student pays" in j["html"] and "Words your map does not hold: price" in j["html"]
        code, _, out = ask(kb, "POST", "/api/map", {"do": "marry", "lang": "en"})
        assert code == 200 and kb.jobs.wait()["status"] == "done"
        assert "--pairs" in seen[-1] and json.loads(ask(kb, "GET", "/api/job?lang=en")[2])["say"] == \
            "1 new ideas wait for your yes."
    finally:
        srv.shutdown()
        srv.server_close()


def test_without_any_thought_the_box_says_how_the_map_fills(tmp_path):
    w = tmp_path / "w"
    w.mkdir()
    kb = serve.Kb(w / "runs.db", w / "lessons.md", 0, today=DAY)
    box = kb.map_html("ar")
    assert "خريطتك" in box and "لا تحمل أي فكرة" in box and not re.search(r"<button", box)
