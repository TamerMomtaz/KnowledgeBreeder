"""kb process map: one page per map, departments and hand-offs, English and Arabic."""
import json
import re

from knowledgebreeder.process import join, mapsite, read_all, read_text
from knowledgebreeder.process.speech import merge

LAB = """person: lab
أستلم عينة الباتشة من الخلط
أرسل موافقة الباتشة إلى الخلط
أرسل موافقة العينة إلى التعبئة
أفحص عينة الباتشة
"""
BLEND = """person: blending
أستلم الخامات من المخازن
أرسل عينة الباتشة إلى lab
أستلم موافقة الباتشة من lab
أرسل الباتشة المعتمدة إلى filling
"""
FILL = """person: filling
أحتاج كل من: موافقة العينة من lab، الباتشة المعتمدة من blending، خامات التعبئة من المخازن
أرسل الإنتاج التام إلى المخازن
"""


def plant(tmp_path):
    for n, t in (("lab", LAB), ("blending", BLEND), ("filling", FILL)):
        (tmp_path / f"{n}.txt").write_text(t, encoding="utf-8")
    return join(read_all([tmp_path]))


def test_the_department_that_gives_approvals_is_the_gate_and_outsiders_sit_aside(tmp_path):
    s = mapsite.summary(plant(tmp_path))
    assert s["hub"] == "lab" and s["gate"] and set(s["waits_on_hub"]) == {"blending", "filling"}
    assert "المخازن" in s["outside"]
    assert s["join"]["dept"] == "filling" and len(s["join"]["things"]) == 3


def test_kpi_candidates_come_only_from_what_was_said(tmp_path):
    s = mapsite.summary(plant(tmp_path))
    ks = mapsite.kpis("lab", s["dept"]["lab"], s["hub"], s["gate"])
    assert ("k_check", {"x": "عينة الباتشة"}) in ks
    ks = mapsite.kpis("filling", s["dept"]["filling"], s["hub"], s["gate"])
    assert ("k_wait", {"x": "موافقة العينة"}) in ks


def test_the_page_holds_both_languages_and_escapes_what_people_said(tmp_path):
    (tmp_path / "x.txt").write_text("person: <b>ops</b>\nأرسل التقرير إلى </script>المدير\n", encoding="utf-8")
    html = mapsite.page(join(read_all([tmp_path])), "Plant <1>", "المصنع")
    assert "</script>المدير" not in html and "<b>ops" not in html
    data = json.loads(re.search(r"var D=(\{.*?\}), W=", html, re.S).group(1))
    assert data["title"] == {"en": "Plant <1>", "ar": "المصنع"} and set(data["words"]) == {"en", "ar"}
    assert html.count("<script") == 1 and 'id="b-ar"' in html


def test_a_local_translator_fills_the_other_language_and_a_bad_answer_keeps_the_words(tmp_path):
    pr = plant(tmp_path)
    calls = []

    def tr(texts, to):
        calls.append(to)
        return {t: f"[{to}] {t}" for t in texts}
    data = json.loads(re.search(r"var D=(\{.*?\}), W=", mapsite.page(pr, "Plant", "", tr), re.S).group(1))
    lab = next(n for n in data["nodes"] if n["id"] == "lab")
    assert lab["ar"] == "[ar] lab" and lab["en"] == "lab"
    stores = next(n for n in data["nodes"] if n["id"] == "المخازن")
    assert stores["en"] == "[en] المخازن" and data["title"]["ar"] == "[ar] Plant"

    def broken(texts, to):
        raise OSError("no answer")
    data = json.loads(re.search(r"var D=(\{.*?\}), W=", mapsite.page(pr, "Plant", "", broken), re.S).group(1))
    assert next(n for n in data["nodes"] if n["id"] == "lab")["ar"] == "lab"


def test_two_notes_from_one_department_are_one_department():
    a, b = read_text("person: maintenance\nأفحص الغلاية\n"), read_text("person: Maintenance\nأفحص الخط\n")
    ps = merge([a, b])
    assert len(ps) == 1 and len(ps[0].sentences) == 2


def test_a_department_can_be_shown_under_the_organisation_s_name(tmp_path):
    pr = plant(tmp_path)
    html = mapsite.page(pr, "Plant", "", None, {"Blending ": {"en": "Manufacturing 2", "ar": "التصنيع ٢"}})
    data = json.loads(re.search(r"var D=(\{.*?\}), W=", html, re.S).group(1))
    b = next(n for n in data["nodes"] if n["id"] == "blending")
    assert b["en"] == "Manufacturing 2" and b["ar"] == "التصنيع ٢"
    assert mapsite.summary(pr)["waits_on_hub"] == ["blending", "filling"]     # hand-offs untouched


def test_a_rename_touches_department_names_only_not_the_title(tmp_path):
    pr = plant(tmp_path)
    html = mapsite.page(pr, "lab", "المعمل", None, {"lab": {"en": "Laboratory", "ar": "المختبر"}})
    data = json.loads(re.search(r"var D=(\{.*?\}), W=", html, re.S).group(1))
    assert data["title"] == {"en": "lab", "ar": "المعمل"}
    assert next(n for n in data["nodes"] if n["id"] == "lab")["en"] == "Laboratory"
    assert "Laboratory is the gate" in data["finds"][0]["en"][0]


def test_the_page_says_it_was_made_with_ai_in_both_languages(tmp_path):
    (tmp_path / "a.txt").write_text(LAB, encoding="utf-8")
    pr = join(read_all([tmp_path]))
    data = json.loads(re.search(r"var D=(\{.*?\}), W=", mapsite.page(pr, "Plant", "", made={"date": "2026-12-29",
                                                                    "model": "local"}), re.S).group(1))
    assert data["made"] == {"date": "2026-12-29", "model": "local"}
    for lang in ("en", "ar"):
        assert "{d}" in mapsite.WORDS[lang]["ai"] and "{m}" in mapsite.WORDS[lang]["ai"]
        assert "{d}" in mapsite.WORDS[lang]["ai_plain"] and mapsite.WORDS[lang]["ai_h"]
    plain = json.loads(re.search(r"var D=(\{.*?\}), W=", mapsite.page(pr, "Plant"), re.S).group(1))
    assert plain["made"]["model"] == "" and plain["made"]["date"]
