"""The daily cap holds during a job, not only at its start (audit 2026-12-10, batch 2: R2-01, R7-02, R2-02, R2-03).

Before every paid call inside a page job, kb adds what was spent today to that call's worst case and stops the job
cleanly when it could pass the cap. A paid answer that fails still counts. A run log kb cannot read leaves nothing
to spend. An answer from a model off this laptop always has a ceiling (max_tokens), so its worst case is known."""

from __future__ import annotations

import dataclasses
import json
from datetime import date

import pytest
from test_books import REPLY
from test_grow import _pic

from knowledgebreeder import models
from knowledgebreeder.models import client, config
from knowledgebreeder.picture import actions, books
from knowledgebreeder.picture.private import Private
from knowledgebreeder.runlog import RunLog

TODAY = date.today()


def _paid(name="far", max_tokens=2_000, url="https://far.example/v1"):
    # $2 in and $10 out a million tokens: one call's worst case is about $0.02 plus its prompt
    return config.Model(name, "openai", url, "far-1", max_tokens=max_tokens, price_in=2.0, price_out=10.0)


def _answers(monkeypatch, replies, usage=(1_000, 1_800)):
    """Stand in for the model off this laptop. Each call takes the next reply; every call is counted."""
    calls = []

    def fake(m, where, system, user):
        calls.append(m.name)
        text = replies[min(len(calls) - 1, len(replies) - 1)]
        return text, m.model, usage[0], usage[1], []
    monkeypatch.setattr(client, "_openai", fake)
    return calls


def _spent_today(tmp_path, dollars: float):
    db = tmp_path / "runs.db"
    log = RunLog(str(db))
    run = log.start("advise", label="far", subject="whole picture")
    run.record("advise", worker="far", version="x", cost=dollars, where="outside")
    log.close()
    return db


def _models_file(tmp_path, cap: float):
    mfile = tmp_path / "models.json"
    mfile.write_text(json.dumps({"default": "local", "daily_cap": cap, "models": {
        "local": {"protocol": "openai", "url": "http://127.0.0.1:11434/v1", "model": "small"}}}), encoding="utf-8")
    return mfile


def test_a_call_that_could_pass_the_cap_is_not_made(monkeypatch):
    calls = _answers(monkeypatch, ['{"ok": 1}'])
    m = _paid()
    with models.within(models.Purse(room=0.05)) as purse:
        models.ask(m, "s", "u", allow=["far"])                 # 1,000 in and 1,800 out: $0.02
        models.ask(m, "s", "u", allow=["far"])
        assert purse.spent == pytest.approx(0.04)
        with pytest.raises(models.CapReached) as e:
            models.ask(m, "s", "u", allow=["far"])             # worst case $0.02 > $0.01 left
    assert len(calls) == 2 and "Nothing more was sent" in str(e.value)
    assert isinstance(e.value, models.ModelError)


def test_a_model_on_this_laptop_is_never_held_by_the_cap(monkeypatch):
    calls = _answers(monkeypatch, ['{"ok": 1}'])
    here = config.Model("local", "openai", "http://127.0.0.1:11434/v1", "small", price_in=2.0, price_out=10.0)
    with models.within(models.Purse(room=0.0)):
        models.ask(here, "s", "u")
    assert calls == ["local"]


def test_without_a_purse_the_terminal_run_you_allowed_goes_on(monkeypatch):
    calls = _answers(monkeypatch, ['{"ok": 1}'])
    for _ in range(3):
        models.ask(_paid(), "s", "u", allow=["far"])
    assert len(calls) == 3


def test_the_round_9_scenario_a_frame_press_stops_before_passing_the_cap(tmp_path, monkeypatch):
    """$0.89 of $1 spent, then a press of Frame: five books, two readers and a judge. Before this fix the press went
    on to $1.69. Now it stops before the call that could pass $1; the books it did not reach keep waiting."""
    db = _spent_today(tmp_path, 0.89)
    mfile = _models_file(tmp_path, 1.0)
    calls = _answers(monkeypatch, [json.dumps(REPLY)])
    shelf = books.Shelf(tmp_path / "books")
    titles = ["Book One", "Book Two", "Book Three", "Book Four", "Book Five"]
    shelf.add(titles, TODAY)
    a, b, judge = _paid("a"), _paid("b"), _paid("judge")
    purse = actions.purse(mfile, db, TODAY)
    assert purse.room == pytest.approx(0.11) and purse.cap == 1.0
    log = RunLog(str(db))
    with models.within(purse):
        r = books.frame_waiting(shelf, tmp_path / "ideas", _pic().cards, a, Private(), TODAY,
                                allow=["a", "b", "judge"], log=log, also=[b], judge=judge)
    log.close()
    assert r["stopped"]["cap"] == 1.0 and "cap" in r["stopped"]["why"]
    assert 0 < len(calls) < 15                                   # 5 books x (2 readers + judge) before the fix
    assert actions.spent(db, TODAY) <= 1.0                       # what the run log says was spent today
    assert purse.spent <= purse.room
    framed = [x for x in r["books"] if x["status"] == "framed"]
    assert framed and r["left"] == len(titles) - len(framed)    # the rest wait for another day


def test_a_page_job_is_told_to_stay_under_the_cap(tmp_path):
    class Kb:
        today = None
        picture = models_ = lessons = private = runlog = tmp_path
        models = tmp_path
    argv = actions.advise_argv(Kb(), ["local"], allow=["far"])
    assert "--within-cap" in argv


def test_the_command_line_holds_the_cap_with_within_cap(tmp_path, monkeypatch):
    from knowledgebreeder.cli import _purse

    class A:
        within_cap, models_file, runlog, today = True, _models_file(tmp_path, 1.0), _spent_today(tmp_path, 0.75), None
    p = _purse(A())
    assert p.room == pytest.approx(0.25) and p.cap == 1.0
    A.within_cap = False
    assert _purse(A()) is None


def test_two_answers_that_are_not_json_both_count(monkeypatch):
    _answers(monkeypatch, ["not json", "still not json"])
    with models.within(models.Purse(room=1.0)) as purse:
        with pytest.raises(models.ModelError) as e:
            models.ask_json(_paid(), "s", "u", allow=["far"])
    assert e.value.cost == pytest.approx(0.04) and models.cost_of(e.value) == pytest.approx(0.04)
    assert purse.spent == pytest.approx(0.04)


def test_a_failed_frame_is_written_to_the_run_log_with_its_cost(tmp_path, monkeypatch):
    _answers(monkeypatch, ["not json"])
    db = tmp_path / "runs.db"
    shelf = books.Shelf(tmp_path / "books")
    shelf.add(["Book One"], TODAY)
    log = RunLog(str(db))
    r = books.frame_waiting(shelf, tmp_path / "ideas", _pic().cards, _paid(), Private(), TODAY, allow=["far"], log=log)
    log.close()
    assert r["books"][0]["status"] == "failed"
    assert actions.spent(db, TODAY) == pytest.approx(0.04)       # two paid answers, both on the bill


def test_an_answer_that_does_not_say_its_size_counts_at_its_worst_case(monkeypatch):
    _answers(monkeypatch, ['{"ok": 1}'], usage=(None, None))
    m = _paid()
    with models.within(models.Purse(room=1.0)) as purse:
        a = models.ask(m, "s", "u", allow=["far"])
    assert a.cost == models.worst(m, 2) and a.cost > 0
    assert purse.spent == a.cost and any("worst case" in w for w in a.warnings)


def test_a_run_log_kb_cannot_read_lets_no_paid_model_in(tmp_path, monkeypatch):
    db = _spent_today(tmp_path, 0.10)
    raw = bytearray(db.read_bytes())
    raw[:16] = b"\x00" * 16                                       # the damage round 2 used
    db.write_bytes(bytes(raw))
    for extra in ("-wal", "-shm"):
        (tmp_path / f"runs.db{extra}").unlink(missing_ok=True)
    with pytest.raises(actions.Unreadable):
        actions.spent(db, TODAY)
    mfile = _models_file(tmp_path, 1.0)
    book = json.loads(mfile.read_text())
    book["models"]["far"] = {"protocol": "openai", "url": "https://far.example/v1", "model": "far-1",
                             "key_env": "FAR_KEY", "price_in": 2.0, "price_out": 10.0}
    mfile.write_text(json.dumps(book), encoding="utf-8")
    monkeypatch.setenv("FAR_KEY", "k")
    c = actions.choose(mfile, db, TODAY)
    assert c["paid"] == [] and dict(c["out"])["far"] == "log_unreadable" and c["unreadable"]
    assert c["spent"] is None and c["here"] == ["local"]          # the laptop's models still work
    assert actions.purse(mfile, db, TODAY).room == 0.0
    no_log = tmp_path / "none.db"
    assert actions.spent(no_log, TODAY) == 0.0                    # no run log yet is truly $0


def test_an_answer_off_this_laptop_has_a_ceiling(monkeypatch):
    sent = []

    def http(m, where, path, body):
        sent.append(body)
        return {"choices": [{"message": {"content": "hi"}}], "usage": {}}
    monkeypatch.setattr(client, "_http", http)
    client._openai(_paid(url="https://api.deepseek.com"), client.OUTSIDE, "s", "u")
    client._openai(_paid(url="https://api.openai.com/v1"), client.OUTSIDE, "s", "u")
    here = config.Model("local", "openai", "http://127.0.0.1:11434/v1", "small")
    client._openai(here, client.HERE, "s", "u")
    own = dataclasses.replace(_paid(url="https://api.deepseek.com"), extra={"max_tokens": 500})
    client._openai(own, client.OUTSIDE, "s", "u")
    assert sent[0]["max_tokens"] == 2_000 and "max_completion_tokens" not in sent[0]
    assert sent[1]["max_completion_tokens"] == 2_000 and "max_tokens" not in sent[1]   # OpenAI's own name for it
    assert "max_tokens" not in sent[2] and "max_completion_tokens" not in sent[2]      # the laptop's models as before
    assert sent[3]["max_tokens"] == 500                                               # your own setting wins


def test_the_page_says_when_it_cannot_read_what_was_spent():
    from knowledgebreeder.picture import serve
    chosen = {"here": ["local"], "paid": [], "out": [("far", "log_unreadable")], "spent": None, "cap": 1.0,
              "unreadable": "x"}
    for lang in ("en", "ar"):
        html = serve.ask_html(lang, 3, chosen, {"status": "idle"}, 0)
        assert serve.LABELS[lang]["ask_unreadable"][:20] in html.replace("&#x27;", "'")
        assert serve.reason(lang, "log_unreadable", "far")
