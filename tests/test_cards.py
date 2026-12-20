import copy
import json

import pytest

from devil.cards import (DATA_DIR, CardDataError, Deck, Mana, load_card_text, load_cards, load_decks, parse_cards,
                         validate_deck)

RAW = json.loads((DATA_DIR / "cards.json").read_text(encoding="utf-8"))


def raw_card(cid: str) -> dict:
    return copy.deepcopy(next(c for c in RAW if c["id"] == cid))


def test_demon_fields():
    c = load_cards()["FD-053"]
    assert (c.type, c.attribute, c.race) == ("demon", "water", "リュウ")
    assert c.cost == Mana(red=1, blue=0, white=1)
    assert (c.attack, c.hp, c.score) == (20, 20, 2)


def test_source_fields():
    c = load_cards()["FD-161"]
    assert c.type == "source"
    assert c.cost.total == 0
    assert c.source_gain == Mana(white=3)


def test_barrier_attribute_is_separate_from_demon_attribute():
    c = load_cards()["FD-066"]
    assert c.attribute == "heat"
    assert c.ability.kind == "barrier" and c.ability.barrier_attribute == "wind"


def test_cards_sorted_and_unique():
    ids = [c["id"] for c in RAW]
    assert ids == sorted(ids) and len(ids) == len(set(ids))


def test_type_field_mismatch_rejected():
    bad = raw_card("FD-129")
    bad["hp"] = 10
    with pytest.raises(CardDataError, match="FD-129"):
        parse_cards([bad])


def test_duplicate_id_rejected():
    with pytest.raises(CardDataError, match="卡號重複"):
        parse_cards([raw_card("FD-053"), raw_card("FD-053")])


def test_missing_field_rejected():
    bad = raw_card("FD-053")
    del bad["effect_ja"]
    with pytest.raises(CardDataError, match="FD-053"):
        parse_cards([bad])


def test_seal_with_cost_rejected():
    bad = raw_card("FD-158")
    bad["cost"]["blue"] = 1
    with pytest.raises(CardDataError, match="FD-158"):
        parse_cards([bad])


@pytest.mark.parametrize("deck_id", sorted(load_decks()))
def test_preset_decks_are_legal(deck_id):
    deck = load_decks()[deck_id]
    cards = load_cards()
    assert validate_deck(deck, cards) == []
    assert len(deck.card_ids()) >= 40


def test_validate_deck_rules():
    """問題是結構化的 {key, params};說明由前端依 key 組成。"""
    cards = load_cards()
    too_many = Deck("x", "x", (("FD-053", 5), ("FD-162", 35)))
    assert validate_deck(too_many, cards) == [
        {"key": "deck.too_many_copies", "params": {"name_ja": "ミズチ", "count": 5, "max": 4}}]
    sources_unlimited = Deck("x", "x", (("FD-162", 40),))
    assert validate_deck(sources_unlimited, cards) == []
    small = Deck("x", "x", (("FD-162", 39),))
    assert validate_deck(small, cards) == [{"key": "deck.too_few", "params": {"total": 39, "min": 40}}]
    unknown = Deck("x", "x", (("XX-001", 1), ("FD-162", 40)))
    assert validate_deck(unknown, cards) == [{"key": "deck.unknown_card", "params": {"card": "XX-001"}}]
    zero = Deck("x", "x", (("FD-053", 0), ("FD-162", 40)))
    assert validate_deck(zero, cards) == [{"key": "deck.bad_count", "params": {"card": "FD-053"}}]


def test_cards_json_has_no_display_text():
    """cards.json 只放日文權威資料;各語言的顯示文字在 cards.<lang>.json。"""
    raw = json.loads((DATA_DIR / "cards.json").read_text(encoding="utf-8"))
    assert not any("name_zh" in c or "effect_zh" in c for c in raw)


def test_card_text_covers_every_card():
    text = load_card_text("zh-TW")
    cards = load_cards()
    assert list(text) == sorted(cards)
    for cid, card in cards.items():
        t = text[cid]
        assert set(t) == {"name", "effect", "magic", "race"}, cid
        assert bool(t["effect"]) == bool(card.effect_ja), cid
        assert (t["magic"] is not None) == bool(card.ability and card.ability.kind == "magic"), cid
        assert t["race"] == card.race, cid                               # 繁中的種族維持日文
    with pytest.raises(CardDataError):
        load_card_text("xx")


def test_every_effect_has_chinese_translation():
    """有效果文的卡都有中譯;中譯裡除了保留的名稱(代理版名稱不明的魔法名、種族)以外沒有日文假名。"""
    import re
    keep = ["テンシ"]
    text = load_card_text("zh-TW")
    for card in load_cards().values():
        rest = text[card.id]["effect"]
        for name in keep + ([card.ability.name] if card.ability and card.ability.name else []):
            rest = rest.replace(name, "")
        assert not re.search(r"[ぁ-ゖァ-ヺ]", rest), (card.id, text[card.id]["effect"])
    assert text["FD-135"]["effect"] == "對任意 1 隻仲魔造成 10 點熱屬性傷害。"


def test_names_use_taiwan_release_names():
    """name 是台灣代理版卡表上的卡名;效果文中譯提到的卡名、與降魔同名的魔法名也用代理版卡名。"""
    import re
    names = json.loads((DATA_DIR / "names_zh.json").read_text(encoding="utf-8"))
    text = load_card_text("zh-TW")
    for cid, t in text.items():
        assert t["name"] == names[cid], cid
        assert not re.search(r"[ぁ-ゖァ-ヺ]", t["name"]), cid
    assert (text["FD-053"]["name"], text["FD-162"]["name"], text["FD-163"]["name"]) == ("水蛟龍", "紅寶石", "藍寶石")
    assert text["FD-001"]["effect"].startswith("【魔法】灼熱之炎\n")              # アギラオ = FD-116 的卡名
    assert text["FD-001"]["magic"] == "灼熱之炎"
    assert text["FD-002"]["effect"].startswith("【魔法】ジゴクノゴウカ\n")        # 沒有同名的卡:維持日文
    assert text["FD-002"]["magic"] == "ジゴクノゴウカ"
    assert text["FD-089"]["effect"] == "把任意 1 張紅寶石送進墓地。"
    assert text["FD-038"]["effect"].endswith("只能對這隻水精靈使用。")


THEMES = {"theme-magic": "魔法連發", "theme-sleep": "夢魘沉睡", "theme-oni": "羅剎狂怒", "theme-blade": "神兵突襲",
          "theme-fusion": "降伏合體", "theme-giant": "巨神降臨"}


def test_preset_order_and_names():
    assert {k: d.name for k, d in load_decks().items()} == {"starter": "初始之試煉", **THEMES}
    assert list(load_decks()) == ["starter", *THEMES]


@pytest.mark.parametrize("deck_id", THEMES)
def test_theme_preset_is_not_one_attribute(deck_id):
    """主題組依戰術搭配,不是單一屬性:任何屬性的仲魔都不超過一半。"""
    cards = load_cards()
    ids = load_decks()[deck_id].card_ids()
    demons = [cards[i] for i in ids if cards[i].type == "demon"]
    assert len(ids) == 40 and len(demons) == 16
    assert all(sum(d.attribute == a for d in demons) * 2 <= len(demons) for a in ("heat", "water", "wind", "holy", "dark"))


def test_starter_can_break_through_every_barrier():
    """入門組不是單一屬性:熱、水、風的仲魔都有,沒有哪一種結界能擋下大部分的仲魔。"""
    cards = load_cards()
    used = [cards[i] for i in load_decks()["starter"].card_ids()]
    demons = [c for c in used if c.type == "demon"]
    assert len(used) == 40 and {d.attribute for d in demons} == {"heat", "water", "wind"}
    for attribute in ("heat", "water", "wind"):
        assert sum(d.attribute == attribute for d in demons) * 5 <= len(demons) * 2
        assert any(d.ability and d.ability.barrier_attribute == attribute for d in demons)
        assert any(c.type == "spell" and c.attribute == attribute for c in used)
    assert {c.type for c in used} == {"demon", "spell", "equip", "seal", "source"}


def test_card_sets():
    cards = load_cards().values()
    assert len(cards) == 309
    for prefixes, sets, count in ((("FD-", "FC-"), ("goumaden",), 205), (("SD-", "SC-"), ("maohfuin",), 104)):
        mine = [c for c in cards if c.id.startswith(prefixes)]        # 起始包與轉卡機版都併入各自的系列
        assert len(mine) == count and {c.sets for c in mine} == {sets}


@pytest.mark.parametrize("sets", [None, [], "goumaden", ["nope"], ["goumaden", "goumaden"]])
def test_bad_sets_rejected(sets):
    bad = raw_card("FD-053")
    bad["sets"] = sets
    with pytest.raises(CardDataError, match="FD-053.*sets"):
        parse_cards([bad])


def test_missing_sets_rejected():
    bad = raw_card("FD-053")
    bad.pop("sets", None)
    with pytest.raises(CardDataError, match="FD-053.*sets"):
        parse_cards([bad])
