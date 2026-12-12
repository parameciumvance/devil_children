"""規則頁的內容檔(battle-ui「規則頁的內容」):段落齊全、各語言結構相同、數字與引擎一致。"""
import importlib.util
import json
import re
from pathlib import Path

import pytest

from devil.api.rooms import ABSENT_SECONDS, TIMEOUT_STREAK
from devil.cards import MAX_COPIES, MIN_DECK_SIZE, load_cards
from devil.engine.state import BENCH_LIMIT, FIELD_LIMIT, HAND_SIZE, STACK_LIMIT, WIN_SCORE

ROOT = Path(__file__).resolve().parents[1]
I18N = ROOT / "frontend" / "i18n"
LANGS = [lang["code"] for lang in json.loads((I18N / "languages.json").read_text(encoding="utf-8"))]
SECTIONS = ["goal", "cards", "field", "mana", "setup", "turn", "actions", "battle", "seal",
            "ability", "status", "special", "deck", "site"]
KANA = re.compile(r"[぀-ヿ]")
CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿]")


def rules(lang: str) -> dict:
    return json.loads((I18N / f"rules.{lang}.json").read_text(encoding="utf-8"))


def shape(block: dict):
    """區塊的結構:種類,加上清單的條數或表格的欄數與列數。"""
    if "figure" in block:
        assert set(block) == {"figure", "items"}
        return "figure", block["figure"], len(block["items"])
    (kind, value), = block.items()
    if kind == "list":
        return kind, len(value)
    if kind == "table":
        assert all(len(row) == len(value["head"]) for row in value["rows"])
        return kind, len(value["head"]), len(value["rows"])
    assert kind in ("p", "note") and isinstance(value, str)
    return (kind,)


def strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in ("id", "figure") for s in strings(v)]
    return [s for v in value for s in strings(v)]


def section_text(lang: str, section: str) -> str:
    return "\n".join(strings(next(s for s in rules(lang)["sections"] if s["id"] == section)))


@pytest.mark.parametrize("lang", LANGS)
def test_sections_and_texts(lang):
    d = rules(lang)
    assert [s["id"] for s in d["sections"]] == SECTIONS
    assert all(d[k].strip() for k in ("title", "toc", "close", "note_label"))
    assert all(s.strip() for s in strings(d))


@pytest.mark.parametrize("lang", LANGS)
def test_structure_is_the_same_in_every_language(lang):
    def structure(d):
        return [(s["id"], [shape(b) for b in s["blocks"]]) for s in d["sections"]]
    assert structure(rules(lang)) == structure(rules("zh-TW"))


def test_texts_are_translated():
    assert not [s for s in strings(rules("en")) if CJK.search(s)]
    assert not [s for s in strings(rules("zh-TW")) if KANA.search(s)]
    ja, zh = strings(rules("ja")), strings(rules("zh-TW"))
    assert not [a for a, b in zip(ja, zh) if a == b and len(a) > 4 and CJK.search(a)]


def test_simplified_chinese_is_generated():
    spec = importlib.util.spec_from_file_location("build_zh_cn", ROOT / "tools" / "build_zh_cn.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    assert tool.build()[I18N / "rules.zh-CN.json"] == rules("zh-CN")


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("section, values", [
    ("goal", [WIN_SCORE]),
    ("field", [BENCH_LIMIT, FIELD_LIMIT]),
    ("setup", [HAND_SIZE]),
    ("special", [STACK_LIMIT]),
    ("deck", [MIN_DECK_SIZE, MAX_COPIES]),
    ("site", [TIMEOUT_STREAK, ABSENT_SECONDS]),
])
def test_numbers_match_the_engine(lang, section, values):
    numbers = {int(n) for n in re.findall(r"\d+", section_text(lang, section))}
    assert set(values) <= numbers


FIGURES = {"types": 5, "anatomy": 8, "field": 8, "sources": 3, "states": 3, "harmonize": 3}


def figures(lang: str) -> dict[str, list[str]]:
    return {b["figure"]: b["items"] for s in rules(lang)["sections"] for b in s["blocks"] if "figure" in b}


def figure_source() -> str:
    app = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
    return re.search(r"const RULE_FIGURES = \{(.*?)\n\};", app, re.S).group(1)


@pytest.mark.parametrize("lang", LANGS)
def test_every_figure_has_its_captions(lang):
    assert {name: len(items) for name, items in figures(lang).items()} == FIGURES


def test_figures_are_defined_in_the_frontend():
    src = figure_source()
    assert set(re.findall(r"^  (\w+):", src, re.M)) == set(FIGURES)
    assert len(re.findall(r"^    \[[\d., ]+\],", src, re.M)) == FIGURES["anatomy"]      # 卡面的標示框
    cards = load_cards()
    ids = re.findall(r'"(F[CD]-\d{3})"', src)
    assert ids and set(ids) <= set(cards)
    types = re.search(r"types: \[(.*?)\]", src).group(1)
    assert [cards[i].type for i in re.findall(r"F[CD]-\d{3}", types)] == ["demon", "spell", "equip", "seal", "source"]


@pytest.mark.parametrize("lang", LANGS)
def test_harmonize_figure_matches_the_card(lang):
    card = load_cards()["FD-053"]
    one = [card.attack, card.hp, card.score]
    numbers = [[int(n) for n in re.findall(r"\d+", s)] for s in figures(lang)["harmonize"]]
    assert numbers == [one, one, [2 * n for n in one]]
