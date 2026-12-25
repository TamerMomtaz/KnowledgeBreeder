"""Hear voice notes on this laptop, and shape what each person said into a note that kb process reads.

Two steps, both on this laptop, so nothing anyone said leaves it:

1. hear: every voice note in the inbox that waits for a speech reader is turned into words by Whisper
   (faster-whisper, on the laptop's GPU when it has one). The words are kept beside the item, as for any other
   inbox item, and the item says it was heard.
2. shape: a local model rewrites each person's words into the sentences kb process knows (I get X from Y, I send X
   to Y, I check X, If..., Otherwise...), keeping their own words, under a header with their role. One file per
   person goes to work/process/notes. Read and correct them before the map is drawn: a model can misplace a
   hand-off, and the person's words are kept in full at the end of each file.

The role comes from the note sent with the voice note ("operator, line 2"). Without a note, the file is named by the
inbox item and the header says the role is not known.

Whisper on Egyptian Arabic is weaker than on standard Arabic: expect names of machines and materials to come out
wrong, and correct them in the note. A model fine-tuned on Egyptian Arabic can be named with --whisper.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .. import models

Transcribe = Callable[[Path, str], str]

WHISPER = "large-v3"
INSTALL = '.venv/bin/pip install faster-whisper "av<19"'

SHAPE = """You turn one worker's spoken description of their job into a short note for a process map.
Write in the language the person spoke. Keep their own words for things, people and places.
Write one sentence per line, using only these forms (English or Arabic):
  I get THING from WHO            أستلم THING من WHO
  I send THING to WHO             أسلم THING إلى WHO
  I wait for all of: A from X, B from Y      أنتظر كل من: A من X، B من Y
  I check WHAT                    أتحقق من WHAT
  If CONDITION, SENTENCE          إذا CONDITION، SENTENCE
  Otherwise SENTENCE              وإلا SENTENCE
  any other piece of work they do, as one short sentence
WHO is a role or department (the store, the planner, quality, maintenance, the customer), never a private name.
Keep the order the work happens in. Leave out greetings, opinions and anything not about the work.
Do not invent anything the person did not say. Answer with the sentences only, no header, no numbering."""


@dataclass
class Heard:
    item: str
    role: str
    words: str
    note_file: str = ""
    shaped_by: str = ""
    why: str = ""


def whisper(model: str = WHISPER) -> Transcribe:
    """A transcriber that runs Whisper here. Loaded once, on first use."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise KeyError(f"kb needs faster-whisper to hear voice notes. Install it once with: {INSTALL}") from None
    loaded: dict = {}

    def run(path: Path, lang: str) -> str:
        if "m" not in loaded:
            loaded["m"] = _start(WhisperModel, model)
        try:
            segments, _ = loaded["m"].transcribe(str(path), language=lang or None, vad_filter=True)
            return " ".join(s.text.strip() for s in segments).strip()
        except RuntimeError as e:                        # the GPU libraries load late: fall back to the processor
            if "cpu" in loaded:
                raise
            print(f"note: the GPU could not run Whisper ({str(e)[:120]}); kb goes on with the processor, slower.",
                  file=sys.stderr)
            loaded["m"], loaded["cpu"] = WhisperModel(model, device="cpu", compute_type="int8"), True
            segments, _ = loaded["m"].transcribe(str(path), language=lang or None, vad_filter=True)
            return " ".join(s.text.strip() for s in segments).strip()
    return run


def _start(WhisperModel, model: str):
    """On the GPU when it can, else on the processor."""
    try:
        return WhisperModel(model, device="auto", compute_type="auto")
    except Exception as first:                            # noqa: BLE001 - try the processor before giving up
        try:
            print(f"note: the GPU could not load Whisper ({str(first)[:120]}); kb uses the processor, slower.",
                  file=sys.stderr)
            return WhisperModel(model, device="cpu", compute_type="int8")
        except Exception as e:                            # noqa: BLE001 - say what failed in plain words
            raise KeyError(f"Whisper '{model}' could not start on this laptop: {e}") from None


def role_of(item: dict) -> str:
    notes = [n.get("text", "") for n in item.get("notes") or [] if n.get("text")]
    return " ".join(notes[0].split())[:80] if notes else ""


DEFAULT_MAP = "plant"


def map_and_role(note: str, default: str = DEFAULT_MAP) -> tuple[str, str]:
    """'Supply chain: buyer' -> ('supply chain', 'buyer'). Without a map name before a colon: the default map."""
    m = re.match(r"\s*([^:：]{1,40}?)\s*[:：]\s*(.+)$", note or "")
    if m and m[2].strip():
        return m[1].strip(), m[2].strip()
    return default, (note or "").strip()


def pick_local(book, name: str | None = None):
    """The model that shapes and translates: the one named, else the default when it runs here, else the first
    model in the book that runs on this laptop or your network. None when there is none."""
    if name:
        return book.get(name)
    try:
        first = book.get()
        if local(first):
            return first
    except KeyError:
        pass
    return next((m for m in book.models.values() if local(m)), None)


def slug(s: str) -> str:
    s = re.sub(r"[^\w؀-ۿ]+", "-", s.strip().lower()).strip("-")
    return s[:60] or "person"


def waiting(inbox) -> list[dict]:
    """Voice notes kb has not heard yet, oldest first."""
    return sorted((x for x in inbox.items() if x.get("kind") == "audio" and x.get("status") == "waits_speech"),
                  key=lambda x: (x.get("at") or "", x["id"]))


def heard(inbox) -> list[dict]:
    return sorted((x for x in inbox.items() if x.get("kind") == "audio" and x.get("heard_by")),
                  key=lambda x: (x.get("at") or "", x["id"]))


def hear(inbox, item: dict, transcribe: Transcribe, lang: str, by: str) -> str:
    """Turn one voice note into words, keep them beside the item, and mark the item heard."""
    import json
    words = transcribe(inbox.root / item["file"], lang)
    if not words.strip():
        item.update(status="empty", why="kb heard no words in it")
    else:
        inbox._keep_text(item, words, role_of(item) or None)
        item.update(status="read", why="", heard_by=by, chars=len(words), preview=" ".join(words.split())[:200])
    inbox._write(inbox._meta_path(item["id"]), json.dumps(item, ensure_ascii=False, indent=1).encode("utf-8"))
    return words


def words_of(inbox, item: dict) -> str:
    """What was heard, without the header kb keeps above it."""
    t = inbox.text(item)
    return t.split("\n\n", 1)[1].strip() if "\n\n" in t else t.strip()


def local(m: models.Model) -> bool:
    _, where = models.place(m.url)
    return where == models.HERE or (where == models.NETWORK and m.lan)


def shape(words: str, m: models.Model | None) -> tuple[str, str, str]:
    """(sentences, who shaped them, why not). Without a local model the words are kept as they were said."""
    if m is None:
        return words, "", "no local model: the words are kept as said, one step"
    if not local(m):
        return words, "", f"'{m.name}' is not on this laptop or your network, and people's words stay here"
    try:
        a = models.ask(m, SHAPE, words, sending="one worker's words about their job")
    except (models.ModelError, models.Refused, OSError) as e:
        return words, "", f"'{m.name}' did not answer ({type(e).__name__})"
    lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", x).strip() for x in a.text.splitlines()]
    lines = [x for x in lines if x and not x.startswith("```")]
    return ("\n".join(lines), m.name, "") if lines else (words, "", f"'{m.name}' gave back nothing usable")


def write_note(out: Path, item: dict, role: str, sentences: str, words: str, shaped_by: str) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    name = role or f"voice note {item['id']}"
    f = out / f"{slug(name)}.txt"
    if f.exists() and f.read_text(encoding="utf-8").find(item["id"]) < 0:
        f = out / f"{slug(name)}-{item['id'][3:9]}.txt"
    head = [f"person: {name}", f"job: {role or 'not known: say it in the note sent with the voice note'}", ""]
    tail = ["", f"# heard from inbox item {item['id']}" + (f", shaped by {shaped_by}" if shaped_by else ""),
            "# what was said, word for word (kb process reads lines starting with # as comments):"]
    tail += ["# " + x for x in re.split(r"(?<=[.!?؟])\s+", words) if x.strip()]
    f.write_text("\n".join(head) + sentences.strip() + "\n" + "\n".join(tail) + "\n", encoding="utf-8")
    return f


class NoShaper(Exception):
    """No local model answers, so the words were heard but not shaped. Shaping them by hand is the other way."""


def listen(inbox, out: str | Path, transcribe: Transcribe | None, lang: str, m: models.Model | None,
           whisper_name: str = WHISPER, again: bool = False, maps: bool = False, as_said: bool = False) -> dict:
    """Hear what waits, then shape every heard voice note into a note. Returns what was done.

    With ``maps``, ``out`` is the folder of maps: a voice note sent with "Supply chain: buyer" goes to
    out/supply-chain/notes as the buyer, and one without a map name to out/plant/notes. Without ``maps`` every note
    goes to ``out`` itself. Without a local model nothing is shaped and NoShaper is raised once the voices are heard,
    unless ``as_said`` keeps the words as they were said (a map drawn from those has almost no hand-offs)."""
    out = Path(out)
    todo = waiting(inbox)
    new = []
    if todo:
        transcribe = transcribe or whisper(whisper_name)
        for item in todo:
            hear(inbox, item, transcribe, lang, f"whisper {whisper_name}")
            new.append(item["id"])
    done: list[Heard] = []
    for item in heard(inbox):
        role, where = role_of(item), out
        if maps:
            name, role = map_and_role(role)
            where = out / slug(name) / "notes"
        if not again and item["id"] not in new and _written(where, item["id"]):
            continue
        if m is None and not as_said:
            raise NoShaper(f"heard {len(new)} new voice note(s), but no local model answers to shape the words, so "
                           f"no note was written. Start Ollama and run this again.")
        words = words_of(inbox, item)
        sentences, by, why = shape(words, m)
        if why and not as_said:
            raise NoShaper(f"{why}. No note was written for it; start Ollama and run this again.")
        f = write_note(where, item, role, sentences, words, by)
        done.append(Heard(item["id"], role, words, str(f), by, why))
    return {"heard": new, "notes": [h.__dict__ for h in done], "out": str(out)}


def _written(out: Path, iid: str) -> bool:
    return out.is_dir() and any(iid in f.read_text(encoding="utf-8") for f in out.glob("*.txt"))
