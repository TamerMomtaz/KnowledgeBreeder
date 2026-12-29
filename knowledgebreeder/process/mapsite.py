"""One page per process map, at the level a manager reads: departments, who hands what to whom, and what to measure.

`kb process show` lists every step. This page folds each person (or department) into one box, and every hand-off
between two of them into one arrow named by the things passed. People outside the notes (a supplier, the ERP, the
customer) sit at the sides in dashed boxes. The most connected department sits in the middle; when it is the one that
gives the approvals the others wait for, it is drawn as the gate and the waits on it are red.

Click a department to see what it does, what it waits for, what it checks, and KPI candidates. The candidates are
drawn only from what people said: each check they already run, each approval they wait for, each hand-off they owe.
None has a target; setting targets is a talk with each department.

The page has an English | عربي switch. kb's own words on it come in both languages. What people said stays in the
language they spoke, unless a local model translated it (`translate`), so nothing anyone said leaves the laptop.
The page is one file with no outside fonts or scripts, so it opens from a folder, a phone or an email attachment.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date
from typing import Callable

from .join import Process

Translate = Callable[[list[str], str], dict[str, str]]   # (texts, to language) -> {text: translated}

_APPROVAL = re.compile(r"approv|\bok\b|release|sign.?off|certif|موافق|اعتماد|معتمد|أمين|إذن|تصريح|شهاد|إفراج",
                       re.IGNORECASE)
_ARABIC = re.compile(r"[\u0600-\u06ff]")
MAX_OUT = 12                                             # outside parties drawn; the rest are counted

WORDS = {
    "en": {"h1": "{t}: <span>how the work flows</span>",
           "sub": "Drawn by kb from {n} notes in which people described their own work. Roles only. "
                  "A first draft: each department should correct its own part.",
           "s_dept": "departments", "s_pipes": "hand-offs", "s_dec": "decisions", "s_checks": "checks people "
           "already run", "s_q": "questions to ask", "l_pipe": "a hand-off", "l_gate": "waits for {g}'s approval",
           "l_out": "outside these departments", "pick": "Pick a department",
           "hint": "Click any box on the map to see what that department does, what it waits for, and its KPI "
                   "candidates.", "does": "What it does", "waits": "Waits for", "checks": "What it checks",
           "gives": "Hands to", "kpi": "KPI candidates", "none": "nothing said", "gate": "the gate", "hub": "the hub",
           "fh": "What the map shows",
           "f_gate": ["{g} is the gate", "{n} departments wait for its approval before they go on. How fast it "
                      "answers sets the pace for all of them."],
           "f_hub": ["{g} is the hub", "It has the most hand-offs: {n}. When it is late, the most people wait."],
           "f_join": ["{d} waits for {n} things at once", "{x}. Any one missing stops it."],
           "f_else": ["{n} decisions have no \u201cotherwise\u201d", "When the condition fails, nobody said what "
                      "happens next or who decides."],
           "f_one": ["{n} hand-offs were said by one side only", "Only the other side can confirm them. Ask "
                     "them first."],
           "k_check": "{x}: share that passes first time", "k_wait": "Time waiting for {x}",
           "k_owe": "{x} to {w} on time", "more_out": "and {n} more outside parties",
           "foot": "Source: kb process map. KPI candidates come from what people said: checks they already run, "
                   "approvals they wait for, hand-offs they owe. None has a target yet.",
           "ai_h": "Made with AI",
           "ai": "kb drew this map on {d} from voice notes. Speech recognition (Whisper) wrote down what people "
                 "said; a local AI model ({m}) shaped the notes and translated them. Nothing left the laptop. People "
                 "should check their own part before anyone relies on it.",
           "ai_plain": "kb drew this map on {d} from voice notes. Speech recognition (Whisper) wrote down what "
                       "people said; no AI model shaped or translated the notes. People should check their own part "
                       "before anyone relies on it."},
    "ar": {"h1": "{t}: <span>كيف يمشي العمل</span>",
           "sub": "رسمها kb من {n} ملاحظات وصف فيها الناس عملهم بأنفسهم. أدوار فقط. مسودة أولى: كل إدارة تصحح "
                  "جزءها.",
           "s_dept": "إدارات", "s_pipes": "تسليمات", "s_dec": "قرارات", "s_checks": "فحوص يقوم بها الناس فعلًا",
           "s_q": "أسئلة نسألها", "l_pipe": "تسليم", "l_gate": "ينتظر موافقة {g}", "l_out": "خارج هذه الإدارات",
           "pick": "اختر إدارة",
           "hint": "اضغط على أي مربع في الخريطة لترى ماذا تفعل الإدارة، وماذا تنتظر، والمؤشرات المقترحة لها.",
           "does": "ماذا تفعل", "waits": "تنتظر", "checks": "ماذا تفحص", "gives": "تسلّم إلى",
           "kpi": "مؤشرات مقترحة", "none": "لم يُذكر", "gate": "البوابة", "hub": "المحور",
           "fh": "ماذا تقول الخريطة",
           "f_gate": ["{g} هو البوابة", "{n} إدارات تنتظر موافقته قبل أن تكمل. سرعة رده تحدد إيقاعها كلها."],
           "f_hub": ["{g} هو المحور", "عنده أكثر التسليمات: {n}. إذا تأخر، انتظر أكبر عدد من الناس."],
           "f_join": ["{d} تنتظر {n} أشياء معًا", "{x}. غياب أي منها يوقفها."],
           "f_else": ["{n} قرارات بلا «وإلا»", "إذا لم يتحقق الشرط، لم يقل أحد ماذا يحدث بعدها أو من يقرر."],
           "f_one": ["{n} تسليمات ذكرها طرف واحد فقط", "الطرف الآخر وحده يؤكدها. اسألوه أولًا."],
           "k_check": "{x}: نسبة القبول من أول مرة", "k_wait": "زمن انتظار {x}", "k_owe": "{x} إلى {w} في موعده",
           "more_out": "و{n} جهات أخرى من الخارج",
           "foot": "المصدر: خريطة kb للعمليات. المؤشرات المقترحة مأخوذة مما قاله الناس: فحوص يقومون بها، "
                   "وموافقات ينتظرونها، وتسليمات عليهم. لم يُحدد لها مستهدف بعد.",
           "ai_h": "صُنعت بالذكاء الاصطناعي",
           "ai": "رسم kb هذه الخريطة في {d} من رسائل صوتية. كتب التعرف على الكلام (Whisper) ما قاله الناس، ونظّم "
                 "نموذج ذكاء اصطناعي محلي ({m}) الملاحظات وترجمها. لم يخرج شيء من الجهاز. على كل إدارة أن تراجع "
                 "جزءها قبل الاعتماد عليها.",
           "ai_plain": "رسم kb هذه الخريطة في {d} من رسائل صوتية. كتب التعرف على الكلام (Whisper) ما قاله الناس، "
                       "ولم ينظّم أي نموذج ذكاء اصطناعي الملاحظات ولم يترجمها. على كل إدارة أن تراجع جزءها قبل "
                       "الاعتماد عليها."},
}


def _owner(pr: Process, nid: str) -> str:
    n = pr.nodes[nid]
    return n.person or n.name


def summary(pr: Process) -> dict:
    """The department-level view: boxes, arrows, and what each department does, waits for, checks and owes."""
    people = [p.name for p in pr.people]
    jobs = {p.name: p.job for p in pr.people}
    edges: dict[tuple[str, str], list[str]] = {}
    for p in pr.pipes:
        a, b = _owner(pr, p.source), _owner(pr, p.target)
        if a != b:
            things = edges.setdefault((a, b), [])
            if p.thing not in things:
                things.append(p.thing)
    degree = {k: 0 for k in people}
    gives_ok = {k: set() for k in people}               # who waits for this department's approval
    for (a, b), things in edges.items():
        for k in (a, b):
            if k in degree:
                degree[k] += len(things)
        if a in gives_ok and b in degree and any(_APPROVAL.search(t) for t in things):
            gives_ok[a].add(b)
    hub = max(people, key=lambda k: (len(gives_ok[k]), degree[k]), default="")
    gate = bool(hub and gives_ok[hub])
    outside = sorted({k for ab in edges for k in ab if k not in degree},
                     key=lambda k: -sum(len(t) for ab, t in edges.items() if k in ab))
    dept = {}
    for name in people:
        steps = [pr.nodes[n] for n in pr.steps_of(name) if pr.nodes[n].type == "Equipment"]
        ends = {x for pp in pr.pipes for x in (pp.source, pp.target)}
        does = [n.name for n in steps if n.id not in ends and not n.attrs.get("join")][:8]
        waits = []
        for nid in pr.steps_of(name):
            for g in pr.needs.get(nid, []):
                ins = [pr.nodes[i] for i in g.inputs if i in pr.nodes and _owner(pr, i) != name]
                if ins:
                    waits.append({"join": g.join, "from": [_owner(pr, i.id) for i in ins],
                                  "things": [_thing(pr, i.id, nid) for i in ins]})
        checks = [pr.nodes[c].name for c, s in pr.checks if pr.nodes[s].person == name]
        gives = [{"to": b, "things": t} for (a, b), t in edges.items() if a == name]
        dept[name] = {"job": jobs.get(name, ""), "does": does, "waits": waits, "checks": checks, "gives": gives}
    biggest = max(((d, w) for d, v in dept.items() for w in v["waits"] if w["join"] == "all"),
                  key=lambda x: len(x[1]["things"]), default=None)
    return {"people": people, "edges": [{"a": a, "b": b, "things": t} for (a, b), t in edges.items()],
            "hub": hub, "gate": gate, "waits_on_hub": sorted(gives_ok.get(hub, ())), "degree": degree,
            "outside": outside, "dept": dept,
            "join": {"dept": biggest[0], "things": biggest[1]["things"]} if biggest and
            len(biggest[1]["things"]) > 1 else None,
            "no_else": sum(q["kind"] == "no_otherwise" for q in pr.questions),
            "one_side": sum(q["kind"] == "one_side" for q in pr.questions),
            "counts": {"dept": len(people), "pipes": len(pr.pipes), "dec": len(pr.decisions),
                       "checks": len(pr.checks), "q": len(pr.questions)}}


def _thing(pr: Process, src: str, dst: str) -> str:
    for p in pr.pipes:
        if p.source == src and p.target == dst:
            return p.thing
    return pr.nodes[src].name


def kpis(name: str, d: dict, hub: str, gate: bool) -> list[tuple[str, dict]]:
    """KPI candidates as (pattern key, values): only from what was said, at most six."""
    out = [("k_check", {"x": c}) for c in d["checks"][:3]]
    for w in d["waits"]:
        for who, thing in zip(w["from"], w["things"]):
            if gate and who == hub and ("k_wait", {"x": thing}) not in out:
                out.append(("k_wait", {"x": thing}))
    for g in d["gives"][:2]:
        out.append(("k_owe", {"x": g["things"][0], "w": g["to"]}))
    return out[:6]


def _layout(s: dict) -> dict[str, tuple[int, int, str]]:
    """Where each box sits on a 1260 x 660 map: the hub in the middle, departments round it, outsiders at the sides."""
    pos: dict[str, tuple[int, int, str]] = {}
    cx, cy = 630, 330
    others = [p for p in s["people"] if p != s["hub"]]
    if s["hub"]:
        pos[s["hub"]] = (cx, cy, "gate")
    for i, p in enumerate(others):
        a = -math.pi / 2 + 2 * math.pi * i / max(len(others), 1)
        pos[p] = (round(cx + 330 * math.cos(a)), round(cy + 240 * math.sin(a)), "dept")
    drawn = s["outside"][:MAX_OUT]
    sends = {k: sum(len(e["things"]) for e in s["edges"] if e["a"] == k) for k in drawn}
    gets = {k: sum(len(e["things"]) for e in s["edges"] if e["b"] == k) for k in drawn}
    left = [k for k in drawn if sends[k] >= gets[k]]
    right = [k for k in drawn if sends[k] < gets[k]]
    while len(left) > len(right) + 2:                    # keep the two sides near even
        right.append(left.pop())
    while len(right) > len(left) + 2:
        left.append(right.pop())
    for side, x in ((left, 95), (right, 1165)):
        for i, k in enumerate(side):
            pos[k] = (x, round(70 + (530 * (i + 0.5) / len(side))), "out")
    return pos


def _arrows(s: dict, pos: dict) -> list[dict]:
    out = []
    pairs = {(e["a"], e["b"]) for e in s["edges"]}
    for e in s["edges"]:
        a, b = e["a"], e["b"]
        if a not in pos or b not in pos:
            continue
        (x1, y1, k1), (x2, y2, k2) = pos[a], pos[b]
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy) or 1
        nx, ny = -dy / d, dx / d
        off = 14 if (b, a) in pairs else 0
        x1, y1, x2, y2 = x1 + nx * off, y1 + ny * off, x2 + nx * off, y2 + ny * off
        r1, r2 = (70 if k1 == "gate" else 52), (74 if k2 == "gate" else 56)
        sx, sy = x1 + dx * r1 / d, y1 + dy * r1 / d
        ex, ey = x2 - dx * r2 / d, y2 - dy * r2 / d
        qx, qy = (sx + ex) / 2 + nx * 30, (sy + ey) / 2 + ny * 30
        red = s["gate"] and a == s["hub"] and b in s["dept"] and any(_APPROVAL.search(t) for t in e["things"])
        out.append({"a": a, "b": b, "d": f"M{sx:.0f},{sy:.0f} Q{qx:.0f},{qy:.0f} {ex:.0f},{ey:.0f}",
                    "mx": round(0.25 * sx + 0.5 * qx + 0.25 * ex), "my": round(0.25 * sy + 0.5 * qy + 0.25 * ey),
                    "things": e["things"], "g": 1 if red else 0})
    return out


def _label(things: list[str]) -> str:
    short = [t if len(t) <= 28 else t[:27] + "\u2026" for t in things[:2]]
    return " \u00b7 ".join(short) + (f" +{len(things) - 2}" if len(things) > 2 else "")


def texts(s: dict) -> list[str]:
    """Every piece of what people said that the page shows, for a translator."""
    out = list(s["people"]) + list(s["outside"][:MAX_OUT])
    for e in s["edges"]:
        out += e["things"]
    for d in s["dept"].values():
        out += d["does"] + d["checks"] + [t for w in d["waits"] for t in w["things"]]
    seen, keep = set(), []
    for t in out:
        if t and t not in seen:
            seen.add(t)
            keep.append(t)
    return keep


def page(pr: Process, title: str = "Work process", title_ar: str = "", translate: Translate | None = None,
         names: dict[str, dict] | None = None, made: dict | None = None) -> str:
    """The whole page as one HTML file, English and Arabic in it. ``names`` shows a department under the name the
    organisation uses ({"production the filling department": {"en": "Filling", "ar": "التعبئة"}}): the notes, and the
    hand-offs matched by the names people said, stay as they are. ``made`` ({"date": "2026-12-29", "model": "local"})
    is what the "Made with AI" line says: the organisation's AI policy asks that work made with AI and shown to
    management says so; an empty model means no model shaped or translated the notes."""
    s = summary(pr)
    said = texts(s) + [title]
    both = {t: {"en": t, "ar": t} for t in said}
    if translate:
        for to in ("en", "ar"):
            todo = [t for t in said if bool(_ARABIC.search(t)) != (to == "ar")]
            if todo:
                try:
                    got = translate(todo, to)
                except Exception:                         # noqa: BLE001 - a page in the words as said is still a page
                    got = {}
                for t in todo:
                    if got.get(t):
                        both[t][to] = got[t]
    if title_ar:
        both[title]["ar"] = title_ar
    shown_as: dict[str, dict] = {}                      # department and outside names only, never other text
    for said_as, shown in (names or {}).items():
        k = next((t for t in list(s["people"]) + list(s["outside"])
                  if " ".join(t.lower().split()) == " ".join(said_as.lower().split())), None)
        if k:
            shown_as[k] = {"en": shown.get("en") or both[k]["en"], "ar": shown.get("ar") or both[k]["ar"]}
    pos = _layout(s)
    hub = s["hub"]

    def tr(t: str) -> dict:
        return both.get(t, {"en": t, "ar": t})

    def who(t: str) -> dict:                         # a department or outside party, under the name you gave it
        return shown_as.get(t) or tr(t)

    def fill(key: str, vals: dict) -> dict:
        return {lang: WORDS[lang][key].format(**{k: (who(v) if k in "gdw" else tr(v))[lang] if isinstance(v, str) else v
                                                for k, v in vals.items()}) for lang in ("en", "ar")}

    nodes = [{"id": k, "x": x, "y": y, "k": kind, **who(k)} for k, (x, y, kind) in pos.items()]
    dept = {}
    for name, d in s["dept"].items():
        waits = []
        for w in d["waits"]:
            for by, thing in zip(w["from"], w["things"]):
                waits.append({"en": f"{tr(thing)['en']} from {who(by)['en']}",
                              "ar": f"{tr(thing)['ar']} من {who(by)['ar']}"})
        dept[name] = {"does": [tr(x) for x in d["does"]], "checks": [tr(x) for x in d["checks"]], "waits": waits,
                      "gives": [{lang: f"{who(g['to'])[lang]}: " + " \u00b7 ".join(tr(t)[lang] for t in g["things"])
                                 for lang in ("en", "ar")} for g in d["gives"]],
                      "kpi": [fill(k, v) for k, v in kpis(name, d, hub, s["gate"])]}
    finds = []

    def find(key: str, **vals) -> None:
        finds.append({lang: [x.format(**{k: (who(v) if k in "gdw" else tr(v))[lang] if isinstance(v, str) else v
                                          for k, v in vals.items()})
                             for x in WORDS[lang][key]] for lang in ("en", "ar")})
    if hub and s["gate"]:
        find("f_gate", g=hub, n=len(s["waits_on_hub"]))
    elif hub:
        find("f_hub", g=hub, n=s["degree"][hub])
    if s["join"]:
        j = s["join"]
        finds.append({lang: [WORDS[lang]["f_join"][0].format(d=who(j["dept"])[lang], n=len(j["things"])),
                             WORDS[lang]["f_join"][1].format(x=("، " if lang == "ar" else ", ").join(
                                 tr(t)[lang] for t in j["things"]))] for lang in ("en", "ar")})
    for key, n in (("f_else", s["no_else"]), ("f_one", s["one_side"])):
        if n:
            find(key, n=n)
    arrows = _arrows(s, pos)
    for e in arrows:
        things = e.pop("things")
        e["t"] = {lang: _label([tr(t)[lang] for t in things]) for lang in ("en", "ar")}
    data = {"nodes": nodes, "edges": arrows, "dept": dept, "hub": hub, "gate": s["gate"],
            "counts": s["counts"], "finds": finds, "title": tr(title), "n": len(pr.people),
            "more": max(len(s["outside"]) - MAX_OUT, 0), "words": WORDS,
            "made": {"date": str((made or {}).get("date") or date.today().isoformat()),
                     "model": str((made or {}).get("model") or "")}}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return PAGE.replace("__TITLE__", _esc(title)).replace("__DATA__", blob)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


PAGE = """<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>__TITLE__</title>
<style>
:root{--paper:#f4f1ea;--ink:#16161d;--red:#c8202f;--gold:#c99a2e;--teal:#2c6e6a;--mute:#6b6b74;--panel:#fffdf8}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 "Inter","Segoe UI","Noto Sans Arabic","Noto Sans",system-ui,sans-serif}
[dir=rtl] body{font-family:"Noto Sans Arabic","Segoe UI",system-ui,sans-serif}
.wrap{max-width:1280px;margin:0 auto;padding:24px}
.card{position:relative;background:var(--panel);border:3px solid var(--ink);box-shadow:8px 8px 0 var(--ink);padding:26px 30px;overflow:hidden}
.title{background:repeating-conic-gradient(from 0deg at 85% 50%,#0000 0 3deg,#16161d0d 3deg 5deg),var(--panel)}
[dir=rtl] .title{background:repeating-conic-gradient(from 0deg at 15% 50%,#0000 0 3deg,#16161d0d 3deg 5deg),var(--panel)}
.title h1{margin:0;font-size:40px;line-height:1.15;letter-spacing:-.5px;padding-inline-end:190px}
.title h1 span{color:var(--red)}
.title p{margin:8px 0 0;color:var(--mute);max-width:820px}
.title:after{content:"";position:absolute;left:0;bottom:0;height:7px;width:34%;background:var(--red)}
[dir=rtl] .title:after{left:auto;right:0}
.lang{position:absolute;top:20px;inset-inline-end:22px;display:flex;border:2px solid var(--ink)}
.lang button{font:inherit;font-weight:700;border:0;background:var(--panel);padding:6px 14px;cursor:pointer;color:var(--ink)}
.lang button.on{background:var(--ink);color:#fff}
.stats{display:flex;gap:14px;flex-wrap:wrap;margin:22px 0}
.stat{flex:1;min-width:130px;background:var(--panel);border:2px solid var(--ink);box-shadow:4px 4px 0 var(--ink);padding:12px 16px}
.stat b{display:block;font-size:30px;line-height:1}
.stat small{color:var(--mute)}
.stat.gold b{color:var(--gold)}
.grid{display:grid;grid-template-columns:1fr 340px;gap:22px;align-items:start}
@media(max-width:1000px){.grid{grid-template-columns:1fr}.title h1{font-size:30px;padding-inline-end:0;margin-top:40px}}
svg{width:100%;height:auto;display:block}
.edge{fill:none;stroke:var(--teal);stroke-width:2;opacity:.38;transition:opacity .2s,stroke-width .2s}
.edge.gate{stroke:var(--red);stroke-width:3;opacity:.75}
.edge.hi{opacity:1;stroke-width:3.5}
.edge.dim{opacity:.07}
.elab{font-size:12px;fill:var(--ink);paint-order:stroke;stroke:var(--paper);stroke-width:4px;opacity:0;transition:opacity .2s;pointer-events:none}
.elab.show{opacity:1}
.node{cursor:pointer}
.node rect,.node circle{stroke:var(--ink);stroke-width:3}
.node.dept rect{fill:#fffdf8}
.node.out rect{fill:#e4ebea;stroke-dasharray:6 4;stroke-width:2}
.node.out{cursor:default}
.node.gate circle{fill:#fff6df;stroke:var(--gold);stroke-width:5}
.node.gate.plain circle{fill:#fffdf8;stroke:var(--ink)}
.node text{font-weight:700;font-size:15px;text-anchor:middle;dominant-baseline:middle}
.node.out text{font-weight:600;font-size:13px;fill:#33404a}
.node .shadow{fill:var(--ink);stroke:none}
.node.sel rect,.node.sel circle{stroke:var(--red)}
.node.gate circle.sealc{fill:var(--red);stroke:var(--ink);stroke-width:2}
.seal{font-size:12px;font-weight:800;fill:#fff}
.sub{font-size:12px;font-weight:600;fill:#8a6a1f}
@media (prefers-reduced-motion: reduce){.edge,.elab{transition:none}}
.legend{display:flex;gap:18px;flex-wrap:wrap;color:var(--mute);font-size:13px;margin-top:10px}
.legend i{display:inline-block;width:26px;height:0;border-top:3px solid var(--teal);vertical-align:middle;margin-inline-end:6px;opacity:.6}
.legend i.r{border-color:var(--red);opacity:1}
.legend i.d{border-top:2px dashed #33404a}
.side h2,.finds h2{margin:0 0 10px;font-size:20px}
.side .hint,.side .job{color:var(--mute)}
.side ul{margin:6px 0 0;padding-inline-start:20px}
.side .lbl{display:inline-block;background:var(--ink);color:#fff;font-size:12px;font-weight:700;padding:2px 8px;margin:12px 0 4px}
.finds{margin-top:26px}
.finds ol{margin:0;padding:0;list-style:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}
.finds li{background:var(--panel);border:2px solid var(--ink);box-shadow:4px 4px 0 var(--ink);padding:14px 16px}
.finds li b{display:block;color:var(--red);margin-bottom:4px}
.foot{color:var(--mute);font-size:13px;margin-top:26px}
.made{margin:26px 0 0;padding:10px 14px;border:2px solid var(--ink);border-inline-start:7px solid var(--gold);background:var(--panel);font-size:14px}
</style>
</head>
<body>
<div class="wrap">
 <div class="card title">
  <div class="lang"><button type="button" id="b-en" class="on" lang="en">English</button><button type="button" id="b-ar" lang="ar">عربي</button></div>
  <h1 id="h1"></h1>
  <p data-t="sub"></p>
 </div>
 <div class="stats">
  <div class="stat"><b data-n="dept"></b><small data-t="s_dept"></small></div>
  <div class="stat"><b data-n="pipes"></b><small data-t="s_pipes"></small></div>
  <div class="stat"><b data-n="dec"></b><small data-t="s_dec"></small></div>
  <div class="stat"><b data-n="checks"></b><small data-t="s_checks"></small></div>
  <div class="stat gold"><b data-n="q"></b><small data-t="s_q"></small></div>
 </div>
 <div class="grid">
  <div class="card" style="padding:14px">
   <svg id="map" viewBox="0 0 1260 660" role="img"></svg>
   <div class="legend"><span><i></i><span data-t="l_pipe"></span></span><span id="lg-gate"><i class="r"></i><span id="l-gate"></span></span><span><i class="d"></i><span data-t="l_out"></span></span><span id="more"></span></div>
  </div>
  <div class="card side" id="side" aria-live="polite"></div>
 </div>
 <div class="finds"><h2 data-t="fh"></h2><ol id="finds"></ol></div>
 <p class="made" id="made"><b data-t="ai_h"></b> <span id="made-t"></span></p>
 <p class="foot" data-t="foot"></p>
</div>
<script>
(function(){
"use strict";
var D=__DATA__, W=D.words, L="en", sel=null, S="http://www.w3.org/2000/svg", svg=document.getElementById("map");
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function el(n,a,p){var e=document.createElementNS(S,n);for(var k in a)e.setAttribute(k,a[k]);(p||svg).appendChild(e);return e;}
function fit(t,max){t=String(t);return t.length>max?t.slice(0,max-1)+"\\u2026":t;}
var defs=el("defs",{});[["a","#2c6e6a"],["g","#c8202f"]].forEach(function(x){var m=el("marker",{id:"m"+x[0],viewBox:"0 0 10 10",refX:9,refY:5,markerWidth:7,markerHeight:7,orient:"auto-start-reverse"},defs);el("path",{d:"M0,0L10,5L0,10z",fill:x[1]},m);});
var eg=el("g",{}),lg=el("g",{}),ng=el("g",{});
var ED=D.edges.map(function(e){return {e:e,p:el("path",{d:e.d,"class":"edge"+(e.g?" gate":""),"marker-end":"url(#m"+(e.g?"g":"a")+")"},eg),t:el("text",{x:e.mx,y:e.my,"class":"elab","text-anchor":"middle"},lg)};});
var ND=D.nodes.map(function(n){var g=el("g",{"class":"node "+n.k+(n.k==="gate"&&!D.gate?" plain":""),transform:"translate("+n.x+","+n.y+")"},ng),lab,sub=null;
 if(n.k==="gate"){el("circle",{r:74,cx:6,cy:6,"class":"shadow"},g);el("circle",{r:74},g);lab=el("text",{y:-6},g);
  if(D.gate){var s=el("g",{transform:"translate(46,-58)"},g);el("circle",{r:17,"class":"sealc"},s);el("text",{"class":"seal","text-anchor":"middle","dominant-baseline":"middle"},s).textContent="\\u2713";}
  sub=el("text",{y:20,"class":"sub"},g);}
 else{var w=n.k==="out"?140:180,h=n.k==="out"?50:64;if(n.k!=="out")el("rect",{x:-w/2+6,y:-h/2+6,width:w,height:h,"class":"shadow"},g);el("rect",{x:-w/2,y:-h/2,width:w,height:h,rx:n.k==="out"?10:0},g);lab=el("text",{},g);}
 if(n.k!=="out"){g.setAttribute("tabindex","0");g.setAttribute("role","button");g.addEventListener("click",function(){pick(n.id);});g.addEventListener("keydown",function(ev){if(ev.key==="Enter"||ev.key===" "){ev.preventDefault();pick(n.id);}});}
 return {n:n,g:g,lab:lab,sub:sub};});
function pick(id){sel=id;ND.forEach(function(o){o.g.classList.toggle("sel",o.n.id===id);});ED.forEach(function(o){var on=id&&(o.e.a===id||o.e.b===id);o.p.classList.toggle("hi",!!on);o.p.classList.toggle("dim",!!id&&!on);o.t.classList.toggle("show",!!on);});side();}
function list(xs){return xs.length?"<ul>"+xs.map(function(x){return "<li><bdi>"+esc(x[L])+"</bdi></li>";}).join("")+"</ul>":"<p class=\\"hint\\">"+esc(W[L].none)+"</p>";}
function side(){var t=W[L],s=document.getElementById("side"),d=sel&&D.dept[sel];
 if(!d){s.innerHTML="<h2>"+esc(t.pick)+"</h2><p class=\\"hint\\">"+esc(t.hint)+"</p>";return;}
 var n=D.nodes.filter(function(x){return x.id===sel;})[0];
 s.innerHTML="<h2>"+esc(n[L])+"</h2>"+"<span class=\\"lbl\\">"+esc(t.does)+"</span>"+list(d.does)+"<span class=\\"lbl\\">"+esc(t.waits)+"</span>"+list(d.waits.slice(0,8))+
  (d.checks.length?"<span class=\\"lbl\\">"+esc(t.checks)+"</span>"+list(d.checks):"")+"<span class=\\"lbl\\">"+esc(t.gives)+"</span>"+list(d.gives)+"<span class=\\"lbl\\">"+esc(t.kpi)+"</span>"+list(d.kpi);}
function lang(l){L=l;var t=W[l],hub=D.nodes.filter(function(x){return x.id===D.hub;})[0];document.documentElement.lang=l;document.documentElement.dir=l==="ar"?"rtl":"ltr";
 document.getElementById("b-en").classList.toggle("on",l==="en");document.getElementById("b-ar").classList.toggle("on",l==="ar");
 document.getElementById("b-en").setAttribute("aria-pressed",l==="en");document.getElementById("b-ar").setAttribute("aria-pressed",l==="ar");
 document.getElementById("h1").innerHTML=t.h1.replace("{t}",esc(D.title[l]));
 Array.prototype.forEach.call(document.querySelectorAll("[data-t]"),function(e){e.textContent=t[e.getAttribute("data-t")].replace("{n}",D.n);});
 Array.prototype.forEach.call(document.querySelectorAll("[data-n]"),function(e){e.textContent=D.counts[e.getAttribute("data-n")];});
 document.getElementById("lg-gate").hidden=!D.gate;document.getElementById("l-gate").textContent=hub?t.l_gate.replace("{g}",hub[l]):"";
 document.getElementById("made-t").textContent=(D.made.model?t.ai.replace("{m}",D.made.model):t.ai_plain).replace("{d}",D.made.date);
 document.getElementById("more").textContent=D.more?t.more_out.replace("{n}",D.more):"";
 ND.forEach(function(o){o.lab.textContent=fit(o.n[l],o.n.k==="out"?18:(o.n.k==="gate"?20:22));if(o.sub)o.sub.textContent=D.gate?t.gate:t.hub;var tt=o.g.querySelector("title")||el("title",{},o.g);tt.textContent=o.n[l];});
 ED.forEach(function(o){o.t.textContent=o.e.t[l]||o.e.t.en;});
 document.getElementById("finds").innerHTML=D.finds.map(function(f){return "<li><b>"+esc(f[l][0])+"</b>"+esc(f[l][1])+"</li>";}).join("");
 side();}
document.getElementById("b-en").onclick=function(){lang("en");};document.getElementById("b-ar").onclick=function(){lang("ar");};
var q=new URLSearchParams(location.search).get("lang");lang(q==="ar"?"ar":"en");pick(D.hub||null);
})();
</script>
</body>
</html>
"""


TRANSLATE = """Translate each line below into {to}. These are short phrases from a workplace: departments, things passed
between them, and pieces of work. Keep names of products, machines, standards and systems (ERP, ISO 17025) as they
are. Answer with exactly one line per line given, in the same order, with no numbering and nothing else."""


def translator(m, ask=None) -> Translate:
    """A translator that asks one local model, forty lines at a time. Lines it gets wrong stay as said."""
    from .. import models
    ask = ask or models.ask

    def run(texts: list[str], to: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for i in range(0, len(texts), 40):
            chunk = [" ".join(t.split()) for t in texts[i:i + 40]]
            a = ask(m, TRANSLATE.format(to="English" if to == "en" else "Arabic"), "\n".join(chunk),
                    sending="short phrases from your process notes, to translate")
            lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", x).strip() for x in a.text.splitlines()]
            lines = [x for x in lines if x and not x.startswith("```")]
            if len(lines) == len(chunk):
                out.update({texts[i + j]: lines[j] for j in range(len(chunk))})
        return out
    return run
