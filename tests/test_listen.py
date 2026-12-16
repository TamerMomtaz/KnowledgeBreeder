"""kb process listen: voice notes heard on the laptop, shaped into notes kb process reads."""
from datetime import date
from pathlib import Path

from knowledgebreeder import models
from knowledgebreeder.picture.inbox import Inbox
from knowledgebreeder.process import join, listen as ls, read_all

OGG = b"OggS" + b"\x00" * 200


def said(words):
    def run(path: Path, lang: str) -> str:
        assert path.exists() and lang == "ar"
        return words[path.name.split(".")[0]]
    return run


def two(tmp_path):
    ib = Inbox(tmp_path / "inbox")
    a = ib.add(OGG + b"a", "op.ogg", "operator, line 2", date(2026, 12, 15), via="share")
    b = ib.add(OGG + b"b", "st.ogg", "storekeeper", date(2026, 12, 15), via="share")
    return ib, a, b


def test_hears_waiting_notes_and_keeps_words_beside_the_item(tmp_path):
    ib, a, b = two(tmp_path)
    assert {x["id"] for x in ls.waiting(ib)} == {a["id"], b["id"]}
    words = {a["id"]: "أستلم الكرتون من المخزن. أتحقق من الوزن.", b["id"]: "أسلم الكرتون إلى المشغل."}
    r = ls.listen(ib, tmp_path / "notes", said(words), "ar", None)
    assert sorted(r["heard"]) == sorted([a["id"], b["id"]])
    assert ls.waiting(ib) == []
    item = ib.get(a["id"])
    assert item["status"] == "read" and item["heard_by"] == "whisper large-v3"
    assert "أتحقق من الوزن" in ib.text(item) and "operator, line 2" in ib.text(item)


def test_without_a_model_the_words_are_kept_as_said_and_the_note_still_reads(tmp_path):
    ib, a, b = two(tmp_path)
    words = {a["id"]: "أستلم الكرتون من المخزن.", b["id"]: "أسلم الكرتون إلى المشغل."}
    r = ls.listen(ib, tmp_path / "notes", said(words), "ar", None)
    notes = {Path(n["note_file"]).name: n for n in r["notes"]}
    assert set(notes) == {"operator-line-2.txt", "storekeeper.txt"}
    assert all("no local model" in n["why"] for n in notes.values())
    people = read_all([tmp_path / "notes"])
    assert {p.job for p in people} == {"operator, line 2", "storekeeper"}
    text = (tmp_path / "notes" / "operator-line-2.txt").read_text(encoding="utf-8")
    assert a["id"] in text and "# أستلم الكرتون من المخزن." in text


def test_a_local_model_shapes_the_words_and_an_outside_one_is_never_asked(tmp_path, monkeypatch):
    ib, a, b = two(tmp_path)
    words = {a["id"]: "يعني أنا باخد الكرتون من المخزن وبعدين بوزنه", b["id"]: "ببعت الكرتون للمشغل"}
    asked = []

    def fake_ask(m, system, user, **kw):
        asked.append(m.name)
        out = {words[a["id"]]: "1. أستلم الكرتون من storekeeper\n- أتحقق من الوزن",
               words[b["id"]]: "أسلم الكرتون إلى operator, line 2"}[user]
        return models.Answer(text=out, worker=m.name, model=m.model, host="localhost", where=models.HERE)
    monkeypatch.setattr(models, "ask", fake_ask)
    outside = models.Model("cloud", "openai", "https://api.example.com/v1", "x")
    r = ls.listen(ib, tmp_path / "notes", said(words), "ar", outside)
    assert asked == [] and all("stay here" in n["why"] for n in r["notes"])
    here = models.Model("kb-qwen", "openai", "http://127.0.0.1:11434/v1", "kb-qwen")
    r = ls.listen(ib, tmp_path / "notes", said(words), "ar", here, again=True)
    assert sorted(asked) == ["kb-qwen", "kb-qwen"]
    op = (tmp_path / "notes" / "operator-line-2.txt").read_text(encoding="utf-8")
    assert "أستلم الكرتون من storekeeper\nأتحقق من الوزن" in op and "shaped by kb-qwen" in op
    pr = join(read_all([tmp_path / "notes"]))
    assert len(pr.pipes) >= 1


def test_heard_notes_are_not_shaped_twice_unless_asked(tmp_path):
    ib, a, b = two(tmp_path)
    words = {a["id"]: "أستلم الكرتون من المخزن.", b["id"]: "أسلم الكرتون إلى المشغل."}
    ls.listen(ib, tmp_path / "notes", said(words), "ar", None)
    r = ls.listen(ib, tmp_path / "notes", said(words), "ar", None)
    assert r["heard"] == [] and r["notes"] == []


def test_no_whisper_installed_says_how_to_install(tmp_path, monkeypatch):
    import builtins
    real = builtins.__import__

    def no_fw(name, *x, **k):
        if name == "faster_whisper":
            raise ImportError
        return real(name, *x, **k)
    monkeypatch.setattr(builtins, "__import__", no_fw)
    ib, a, b = two(tmp_path)
    try:
        ls.listen(ib, tmp_path / "notes", None, "ar", None)
        assert False
    except KeyError as e:
        assert "pip install faster-whisper" in e.args[0]
