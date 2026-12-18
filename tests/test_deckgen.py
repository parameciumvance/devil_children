"""隨機生成牌組(deck-builder「隨機生成牌組」)。"""
import random
from collections import Counter

import pytest

from devil.cards import Deck, load_cards, validate_deck
from devil.deckgen import generate_deck

CARDS = load_cards()
SEEDS = range(200)


def kind(cid):
    card = CARDS[cid]
    if card.type != "source":
        return card.type
    gain = card.source_gain
    return "red" if gain.red else "blue" if gain.blue else "coin"


def band(cid):
    total = CARDS[cid].cost.total
    return "low" if total <= 2 else "mid" if total <= 4 else "high"


@pytest.fixture(scope="module")
def decks():
    return {seed: generate_deck(random.Random(seed), CARDS) for seed in SEEDS}


def test_generated_decks_are_legal(decks):
    for seed, cards in decks.items():
        assert validate_deck(Deck("g", "g", tuple(cards)), CARDS) == [], seed
        assert sum(n for _, n in cards) == 40, seed


def test_type_counts(decks):
    for seed, cards in decks.items():
        types = Counter()
        for cid, n in cards:
            types[CARDS[cid].type] += n
        assert types == {"demon": 16, "spell": 6, "equip": 3, "seal": 1, "source": 14}, seed


def test_demon_cost_bands(decks):
    for seed, cards in decks.items():
        bands = Counter()
        for cid, n in cards:
            if CARDS[cid].type == "demon":
                bands[band(cid)] += n
        assert bands == {"low": 7, "mid": 6, "high": 3}, seed


def test_one_or_two_copies_and_one_id_per_name(decks):
    for seed, cards in decks.items():
        names = Counter()
        for cid, n in cards:
            if CARDS[cid].type == "source":
                continue
            assert n in (1, 2), (seed, cid)
            names[CARDS[cid].name_ja] += 1
        assert max(names.values()) == 1, seed


def test_sources_follow_cost_ratio(decks):
    for seed, cards in decks.items():
        kinds = Counter()
        red = blue = 0
        for cid, n in cards:
            kinds[kind(cid)] += n
            red += CARDS[cid].cost.red * n
            blue += CARDS[cid].cost.blue * n
        assert kinds["coin"] == 1, seed
        assert kinds["red"] + kinds["blue"] == 13, seed
        expected = min(10, max(3, round(13 * red / (red + blue)))) if red + blue else 7
        assert kinds["red"] == expected, seed


def test_sorted_by_card_id(decks):
    for cards in decks.values():
        assert [cid for cid, _ in cards] == sorted(cid for cid, _ in cards)


def test_same_seed_same_deck():
    assert generate_deck(random.Random(7), CARDS) == generate_deck(random.Random(7), CARDS)
    assert generate_deck(random.Random(7), CARDS) != generate_deck(random.Random(8), CARDS)
