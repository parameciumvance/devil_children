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
    assert validate_deck(too_many, cards) == ["FD-053: 5 張,同名卡最多 4 張"]
    sources_unlimited = Deck("x", "x", (("FD-162", 40),))
    assert validate_deck(sources_unlimited, cards) == []
    small = Deck("x", "x", (("FD-162", 39),))
    assert validate_deck(small, cards) == ["共 39 張,至少要 40 張"]
    unknown = Deck("x", "x", (("XX-001", 1), ("FD-162", 40)))
    assert validate_deck(unknown, cards) == ["XX-001: 不存在的卡"]
