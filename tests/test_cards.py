import copy
import json

import pytest

from devil.cards import DATA_DIR, CardDataError, Deck, Mana, load_cards, load_decks, parse_cards, validate_deck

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
    cards = load_cards()
    too_many = Deck("x", "x", (("FD-053", 5), ("FD-162", 35)))
    assert validate_deck(too_many, cards) == ["水蛟龍(ミズチ): 5 張,同名卡最多 4 張"]
    sources_unlimited = Deck("x", "x", (("FD-162", 40),))
    assert validate_deck(sources_unlimited, cards) == []
    small = Deck("x", "x", (("FD-162", 39),))
    assert validate_deck(small, cards) == ["共 39 張,至少要 40 張"]
    unknown = Deck("x", "x", (("XX-001", 1), ("FD-162", 40)))
    assert validate_deck(unknown, cards) == ["XX-001: 不存在的卡"]


def test_every_effect_has_chinese_translation():
    """有效果文的卡都有中譯;中譯裡除了保留的名稱(代理版名稱不明的魔法名、種族)以外沒有日文假名。"""
    import re
    keep = ["テンシ"]
    for card in load_cards().values():
        assert bool(card.effect_zh) == bool(card.effect_ja), card.id
        rest = card.effect_zh
        for name in keep + ([card.ability.name] if card.ability and card.ability.name else []):
            rest = rest.replace(name, "")
        assert not re.search(r"[ぁ-ゖァ-ヺ]", rest), (card.id, card.effect_zh)
    assert load_cards()["FD-135"].effect_zh == "對任意 1 隻仲魔造成 10 點熱屬性傷害。"


def test_names_use_taiwan_release_names():
    """name_zh 是台灣代理版卡表上的卡名;效果文中譯提到的卡名、與降魔同名的魔法名也用代理版卡名。"""
    import json
    import re
    from pathlib import Path
    names = json.loads((Path(__file__).resolve().parents[1] / "data" / "names_zh.json").read_text(encoding="utf-8"))
    cards = load_cards()
    for card in cards.values():
        assert card.name_zh == names[card.id], card.id
        assert not re.search(r"[ぁ-ゖァ-ヺ]", card.name_zh), card.id
    assert (cards["FD-053"].name_zh, cards["FD-162"].name_zh, cards["FD-163"].name_zh) == ("水蛟龍", "紅寶石", "藍寶石")
    assert cards["FD-001"].effect_zh.startswith("【魔法】灼熱之炎\n")              # アギラオ = FD-116 的卡名
    assert cards["FD-002"].effect_zh.startswith("【魔法】ジゴクノゴウカ\n")        # 沒有同名的卡:維持日文
    assert cards["FD-089"].effect_zh == "把任意 1 張紅寶石送進墓地。"
    assert cards["FD-038"].effect_zh.endswith("只能對這隻水精靈使用。")


PRESET_ORDER = ["trial-heat", "trial-water-wind", "attr-heat", "attr-water", "attr-wind", "attr-holy", "attr-dark"]


def test_preset_order_and_names():
    decks = load_decks()
    assert list(decks) == PRESET_ORDER
    assert decks["trial-heat"].name == "入門・熱之試煉"
    assert decks["trial-water-wind"].name == "入門・水風之試煉"
    assert [decks[f"attr-{a}"].name for a in ("heat", "water", "wind", "holy", "dark")] == [
        "熱之魔道", "水之魔道", "風之魔道", "聖之魔道", "闇之魔道"]


@pytest.mark.parametrize("attribute", ["heat", "water", "wind", "holy", "dark"])
def test_attribute_preset_is_mostly_its_attribute(attribute):
    cards = load_cards()
    ids = load_decks()[f"attr-{attribute}"].card_ids()
    demons = [cards[i] for i in ids if cards[i].type == "demon"]
    assert len(demons) >= 12
    assert sum(d.attribute == attribute for d in demons) * 4 >= len(demons) * 3
