"""介面語言(battle-ui「介面語言」):字典完整、前端沒有寫死的中日文字、每個錯誤都有翻譯。"""
import ast
import json
import re
from pathlib import Path

from devil import tutorial
from devil.cards import _PROBLEM_TEXT, load_card_text, load_cards, load_decks

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
I18N = FRONTEND / "i18n"
SCRIPTS = ["i18n.js", "app.js", "anim.js", "decks.js", "tutorial.js"]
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
    for key in ("damage", "counter"):
        assert f"ui.forecast.{key}_barrier" in d
    for what in ("guard", "first_strike"):
        assert f"log.demon_granted.{what}" in d and f"anim.{what}" in d
    for reason in ("guard", "seal_proof"):
        assert f"log.damage_nullified.{reason}" in d
    for step in tutorial.STEPS:
        assert f"ui.tutorial.step.{step.id}" in d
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



# ---------------------------------------------------------------- 簡體中文(由繁中轉換)

def build_zh_cn():
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_zh_cn", ROOT / "tools" / "build_zh_cn.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_zh_cn_is_listed_after_zh_tw():
    langs = json.loads((I18N / "languages.json").read_text(encoding="utf-8"))
    assert langs[:2] == [{"code": "zh-TW", "name": "繁體中文"}, {"code": "zh-CN", "name": "简体中文"}]


def test_zh_cn_files_match_conversion():
    """簡中檔不手改:等於工具從繁中轉出的結果(改了繁中要重跑 tools/build_zh_cn.py)。"""
    for path, data in build_zh_cn().build().items():
        assert json.loads(path.read_text(encoding="utf-8")) == data, path.name


def test_zh_cn_has_no_traditional_characters():
    import opencc
    t2s = opencc.OpenCC("t2s")
    texts = list(dictionary("zh-CN").values())
    texts += [v for c in load_card_text("zh-CN").values() for v in c.values() if isinstance(v, str)]
    left = [s for s in texts if t2s.convert(s) != s or "牠" in s]       # OpenCC 不轉「牠」
    assert left == []


def test_zh_cn_keeps_game_terms():
    """遊戲術語只轉字形(代理版說明書的用語),介面詞可以換成大陸慣用詞。"""
    cn = dictionary("zh-CN")
    assert cn["term.type.equip"] == "魔装" and cn["ui.mat.battle"] == "仲魔交战区"
    assert cn["term.trigger.attack"] == "对手宣告攻击"            # 不轉「声明」
    assert cn["ui.waiting.copy"] == "复制链接"                     # 不轉「拷贝」
    assert cn["log.demon_fainted"] == "{player}的 {demon} 气绝"
    assert "伤害标示" in cn["ui.tokens_title"] and "得点" in cn["ui.score"]
    assert cn["error.attack.forbidden"] == "这只仲魔的魔装使它不能攻击"     # 不留「牠」
    assert cn["log.timed_out"] == "{player}超时,由系统代为操作"
    text = load_card_text("zh-CN")
    assert text["FD-053"]["name"] == "水蛟龙"
    assert text["FD-001"]["race"] == load_card_text("zh-TW")["FD-001"]["race"]     # 日文種族不變


# ---------------------------------------------------------------- 日本語(卡片文字取自卡面)

def build_ja_card_text():
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_ja_card_text", ROOT / "tools" / "build_ja_card_text.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ja_is_listed():
    langs = json.loads((I18N / "languages.json").read_text(encoding="utf-8"))
    assert {"code": "ja", "name": "日本語"} in langs


def test_ja_card_text_is_card_face():
    path, data = build_ja_card_text().build()
    assert json.loads(path.read_text(encoding="utf-8")) == data      # cards.json 改了要重跑工具
    text = load_card_text("ja")
    card = load_cards()["FD-001"]
    assert text["FD-001"] == {"name": "クール", "effect": card.effect_ja, "magic": "アギラオ", "race": card.race}
    assert text["FD-162"]["magic"] is None


def test_ja_has_no_chinese_terms():
    """日文字典不留中文用語(漏翻或照抄繁中)。"""
    chinese = ["的 ", "對手", "回合", "墓地", "牌堆", "手牌", "交戰區", "備戰區", "傷害標示", "氣絕", "魔裝", "得點",
               "玩家", "選擇", "使用降魔", "這", "請", "沒有", "張", "隻"]
    left = [(k, v) for k, v in dictionary("ja").items() for w in chinese if w in v]
    assert left == []


def test_ja_uses_card_face_terms():
    ja = dictionary("ja")
    assert ja["term.zone.battle"] == "バトルサークル" and ja["term.zone.bench"] == "ベンチ"
    assert ja["term.type.equip"] == "魔装" and ja["term.state.asleep"] == "眠り" and ja["term.state.tapped"] == "横向き"
    assert "トラッシュ" in ja["ui.mat.trash"] and "山札" in ja["ui.mat.deck"] and "手札" in ja["ui.mat.hand"]
    assert "ダメージカウンター" in ja["ui.tokens_title"] and "得点" in ja["ui.score"]
    assert "気絶" in ja["log.demon_fainted"] and "応戦" in ja["log.demon_summoned.temp"]
    assert "ハーモナイズ" in ja["log.demon_harmonized"] and "マスター" in ja["prompt.default.player"]
    assert ja["term.color.red"] == "赤" and ja["term.color.blue"] == "青"


# ---- 英文(change add-en) ----

NON_LATIN = re.compile(r"[　-〿぀-ヿ㐀-䶿一-鿿＀-￯]")     # 假名、漢字、全形標點
PLAYER_PARAMS = ("player", "to", "from", "controller", "owner", "winner")


def translate_effects_en():
    import importlib.util
    spec = importlib.util.spec_from_file_location("translate_effects_en", ROOT / "tools" / "translate_effects_en.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_en_is_listed_and_is_fallback():
    langs = json.loads((I18N / "languages.json").read_text(encoding="utf-8"))
    assert {"code": "en", "name": "English"} in langs
    assert 'const FALLBACK_LANG = "en";' in (FRONTEND / "i18n.js").read_text(encoding="utf-8")


def test_en_names_cover_every_card():
    names = json.loads((ROOT / "data" / "names_en.json").read_text(encoding="utf-8"))
    cards = load_cards()
    assert set(names) == set(cards)
    by_name: dict[str, set[str]] = {}
    for cid, card in cards.items():
        by_name.setdefault(card.name_ja, set()).add(names[cid])
    assert all(len(v) == 1 for v in by_name.values())      # 同名卡的英文名相同


def test_en_card_text_matches_tool():
    path, data = translate_effects_en().build()
    assert json.loads(path.read_text(encoding="utf-8")) == data      # cards.json 或規則改了要重跑工具
    names = json.loads((ROOT / "data" / "names_en.json").read_text(encoding="utf-8"))
    assert all(data[cid]["name"] == names[cid] for cid in data)


def test_en_card_text_fd_001():
    text = load_card_text("en")["FD-001"]
    assert text["name"] == "Cool" and text["magic"] == "Agilao" and text["race"] == "Akuma"
    assert text["effect"] == "[Magic] Agilao\nDeal 30 Fire damage to any 1 Demon."


def test_en_card_text_has_no_japanese():
    for cid, entry in load_card_text("en").items():
        for field, value in entry.items():
            assert not (value and NON_LATIN.search(value)), (cid, field, value)


def test_en_tool_rejects_untranslated_text():
    module = translate_effects_en()
    try:
        module.translate("好きな仲魔1体を踊らせる。", None)
    except ValueError as e:
        assert "踊らせる" in str(e)
    else:
        raise AssertionError("沒譯到的效果文應該報錯")


def test_en_dictionary_has_no_japanese_or_chinese():
    bad = {k: v for k, v in dictionary("en").items() if NON_LATIN.search(v)}
    assert not bad


def test_en_uses_glossary_terms():
    en = dictionary("en")
    assert en["term.zone.battle"] == "Battle Circle"
    assert en["term.zone.bench"] == "Bench"
    assert en["term.type.demon"] == "Demon"
    assert en["term.type.spell"] == "Spell"
    assert en["term.type.equip"] == "Equip"
    assert en["term.attr.heat"] == "Fire"
    assert en["term.state.tapped"] == "Tapped"
    assert en["term.state.asleep"] == "Asleep"
    assert "Trash" in en["ui.mat.trash"]
    assert "damage counter" in en["ui.tokens_title"]
    assert en["prompt.default.player"] == "Choose a Master"


def test_en_never_inflects_player_names():
    # 同一個 {player} 會代入 You / Opponent / NPC / Player N:不可接所有格,也不可寫「of {player}」
    pattern = re.compile(r"\{(%s)\}'s|\bof \{(%s)\}" % ("|".join(PLAYER_PARAMS), "|".join(PLAYER_PARAMS)))
    bad = {k: v for k, v in dictionary("en").items() if pattern.search(v)}
    assert not bad
    # 玩家名稱後面不接第三人稱現在式(You goes / You has)
    verb = re.compile(r"\{(%s)\} (is|has|does|goes|[a-z]+s)\b" % "|".join(PLAYER_PARAMS))
    bad = {k: v for k, v in dictionary("en").items() if verb.search(v)}
    assert not bad


def test_home_links_to_the_repository():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    link = re.search(r'<a [^>]*href="https://github\.com/parameciumvance/devil_children"[^>]*>', html)
    assert link and 'target="_blank"' in link[0] and 'rel="noopener"' in link[0]
