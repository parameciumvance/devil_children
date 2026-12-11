"""介面語言(battle-ui「介面語言」):字典完整、前端沒有寫死的中日文字、每個錯誤都有翻譯。"""
import ast
import json
import re
from pathlib import Path

from devil.cards import _PROBLEM_TEXT, load_card_text, load_cards, load_decks

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
I18N = FRONTEND / "i18n"
SCRIPTS = ["i18n.js", "app.js", "anim.js", "decks.js"]
KEY_PREFIXES = ("ui", "log", "anim", "prompt", "term", "deck", "error")
CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿]")


def languages() -> list[str]:
    return [lang["code"] for lang in json.loads((I18N / "languages.json").read_text(encoding="utf-8"))]


def dictionary(lang: str = "zh-TW") -> dict[str, str]:
    return json.loads((I18N / f"{lang}.json").read_text(encoding="utf-8"))


def code_without_comments(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        return re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(^|\s)//.*$", r"\1", text, flags=re.M)    # 行尾註解(網址裡的 :// 不算)


def literal_keys() -> set[str]:
    """前端原始碼裡寫成字面值的字典 key(t("ui.x")、L("log.x")、data-i18n="ui.x" 等)。"""
    # 比較用的錯誤碼(err.code === "deck.invalid")與檔名(anim.js)不是 key
    pattern = re.compile(r"""(?<!=== )["'`]((?:%s)\.[\w.-]+)["'`]""" % "|".join(KEY_PREFIXES))
    keys = set()
    for name in SCRIPTS + ["index.html"]:
        keys |= set(pattern.findall(code_without_comments(FRONTEND / name)))
    return {k for k in keys if not k.endswith((".", ".js"))}


def error_keys() -> set[str]:
    """伺服器原始碼中每個 IllegalCommand / RoomError 的 error.<code>[.<reason>]。"""
    keys = set()
    for path in (ROOT / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and getattr(node.func, "id", None) in ("IllegalCommand", "RoomError")):
                continue
            args = node.args[1:] if node.func.id == "RoomError" else node.args
            assert args and isinstance(args[0], ast.Constant), f"{path}:{node.lineno} 錯誤碼要是字面值"
            reason = next((k.value.value for k in node.keywords if k.arg == "reason"), None)
            keys.add(f"error.{args[0].value}" + (f".{reason}" if reason else ""))
    return keys


def test_languages_have_dictionary_and_card_text():
    assert languages()[0] == "zh-TW"
    cards = load_cards()
    for lang in languages():
        assert dictionary(lang)
        assert set(load_card_text(lang)) == set(cards)


def test_every_key_used_by_frontend_is_in_dictionary():
    used = literal_keys()
    assert len(used) > 300           # 抽出的 key 確實被找到
    missing = sorted(used - set(dictionary()))
    assert missing == []


def test_dynamic_keys_are_in_dictionary():
    d = dictionary()
    app = (FRONTEND / "app.js").read_text(encoding="utf-8")
    block = re.search(r"const TERM_KEYS = \{(.*?)\n\};", app, re.S).group(1)
    for group, keys in re.findall(r"(\w+): \[([^\]]*)\]", block):
        for key in re.findall(r'"(\w+)"', keys):
            assert f"term.{group}.{key}" in d
    for mode in ("normal", "fast", "off"):
        assert f"ui.motion.{mode}" in d
    for deck_id in load_decks():
        assert f"deck.{deck_id}" in d
    for key in _PROBLEM_TEXT:
        assert key in d


def test_every_error_code_is_translated():
    keys = error_keys()
    assert "error.spell.no_effect.no_hand" in keys and "error.turn.not_yours.turn" in keys
    assert sorted(keys - set(dictionary())) == []


def test_error_codes_with_several_messages_have_reasons():
    """同一個錯誤碼底下有不同說明時,每個都要帶 reason,前端才查得到對的說明。"""
    by_code: dict[str, set[str]] = {}
    for key in error_keys():
        parts = key.split(".")
        code = ".".join(parts[1:3])
        by_code.setdefault(code, set()).add(key)
    for code, keys in by_code.items():
        if len(keys) > 1:
            assert f"error.{code}" not in keys, f"{code} 有幾種說明,但有一處沒有 reason"


def test_frontend_has_no_hardcoded_cjk_text():
    leftovers = []
    for name in SCRIPTS + ["index.html"]:
        for no, line in enumerate(code_without_comments(FRONTEND / name).splitlines(), 1):
            if CJK.search(line):
                leftovers.append(f"{name}:{no}: {line.strip()}")
    assert leftovers == []


def test_placeholders_match_across_languages():
    base = dictionary()
    placeholders = lambda s: sorted(set(re.findall(r"\{(\w+)\}", s)))
    for lang in languages()[1:]:
        d = dictionary(lang)
        assert set(d) == set(base), lang
        for key, text in base.items():
            assert placeholders(d[key]) == placeholders(text), (lang, key)

