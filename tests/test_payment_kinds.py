"""game-engine:每張魔源各有產出與去處的付費。只有舊的三種魔源時,結果要與改寫前完全相同(下面留著改寫前的算法當基準)。"""
import itertools

import pytest

from conftest import BLUE, COIN, RED

from devil.cards import Mana, load_cards
from devil.engine.payment import auto_payment, check_payment, payment_options, source_kind, where_paid

STONE, RED_CRYSTAL, BLUE_CRYSTAL = "SD-059", "SD-060", "SD-061"


# ---------------------------------------------------------------- 改寫前的算法(基準)

def old_auto(reds, blues, coins, cost):
    reds, blues, coins = list(reds), list(blues), list(coins)
    r, b = len(reds) - cost.red, len(blues) - cost.blue
    if r < 0 or b < 0 or r + b + 3 * len(coins) < cost.white:
        return None
    picked = reds[:cost.red] + blues[:cost.blue]
    reds, blues = reds[cost.red:], blues[cost.blue:]
    coin_count = max(0, -(-(cost.white - len(reds) - len(blues)) // 3))
    white = max(0, cost.white - 3 * coin_count)
    while white:
        pool = reds if len(reds) >= len(blues) else blues
        picked.append(pool.pop(0))
        white -= 1
    return picked + coins[:coin_count]


def old_options(reds, blues, coins, cost):
    auto = old_auto(reds, blues, coins, cost)
    if auto is None:
        return []
    spare_r, spare_b, w = len(reds) - cost.red, len(blues) - cost.blue, cost.white
    combos = []
    for k in range(max(0, -(-(w - spare_r - spare_b) // 3)), min(len(coins), -(-w // 3)) + 1):
        g = max(0, w - 3 * k)
        for r in range(min(spare_r, g), max(0, g - spare_b) - 1, -1):
            combos.append((cost.red + r, cost.blue + g - r, k))
    first = tuple(sum(u in group for u in auto) for group in (reds, blues, coins))
    return [auto] + [reds[:r] + blues[:b] + coins[:k] for r, b, k in combos if (r, b, k) != first]


@pytest.mark.parametrize("r,b", list(itertools.product(range(5), range(5))))
def test_old_sources_are_paid_exactly_as_before(board, r, b):
    for k in range(4):
        board.p(0).mana_up.clear()
        # 交錯放進魔力場:取用的順序也要一樣
        order = [c for trio in itertools.zip_longest([RED] * r, [COIN] * k, [BLUE] * b) for c in trio if c]
        uids = board.mana(0, *order)
        groups = [[u for u, c in zip(uids, order) if c == kind] for kind in (RED, BLUE, COIN)]
        for cost in (Mana(*c) for c in itertools.product(range(4), range(4), range(8))):
            assert auto_payment(board.g, 0, cost) == old_auto(*groups, cost), (r, b, k, cost)
            assert payment_options(board.g, 0, cost) == old_options(*groups, cost), (r, b, k, cost)


# ---------------------------------------------------------------- 新的魔源

def kinds(board, uids):
    names = {RED: "r", BLUE: "b", COIN: "c", STONE: "s", RED_CRYSTAL: "R", BLUE_CRYSTAL: "B"}
    return "".join(sorted(names[board.g.cards[u].card_id] for u in uids))


def test_where_paid_matches_card_text():
    for card in load_cards().values():
        if card.type == "source":
            text = card.effect_ja
            expect = "hand" if "手札に戻して" in text else "trash" if "トラッシュに送って" in text else "down"
            assert where_paid(card) == expect, card.id
    assert source_kind(load_cards()[STONE]) == "stone"


@pytest.mark.parametrize("sources,cost,expect", [
    ((RED_CRYSTAL,), Mana(1, 0, 1), ["R"]),
    ((RED_CRYSTAL,), Mana(0, 0, 2), ["R"]),                     # 紅也可以付白
    ((RED_CRYSTAL,), Mana(0, 1, 0), []),
    ((BLUE_CRYSTAL,), Mana(0, 1, 1), ["B"]),
    ((STONE,), Mana(0, 0, 2), ["s"]),
    ((STONE,), Mana(1, 0, 0), []),
    ((STONE, COIN), Mana(0, 0, 2), ["s", "c"]),
    ((RED, RED, STONE), Mana(0, 0, 2), ["rr", "s"]),
    ((RED, STONE), Mana(0, 0, 2), ["s"]),                       # 紅寶石在這裡是多的
    ((RED, STONE), Mana(0, 0, 3), ["rs"]),
    ((RED, RED_CRYSTAL), Mana(1, 0, 1), ["R"]),                 # 紅寶石 + 紅水晶:寶石是多的
    ((RED, BLUE, RED_CRYSTAL), Mana(1, 0, 1), ["br", "R"]),
    ((RED_CRYSTAL, COIN), Mana(0, 0, 2), ["R", "c"]),           # 都要送一張進墓地:用掉剛好的
    ((RED, STONE, STONE), Mana(1, 0, 4), ["rss"]),
    ((RED_CRYSTAL, BLUE_CRYSTAL), Mana(1, 1, 2), ["BR"]),
])
def test_new_source_options(board, sources, cost, expect):
    board.mana(0, *sources)
    assert [kinds(board, o) for o in payment_options(board.g, 0, cost)] == expect
    auto = auto_payment(board.g, 0, cost)
    assert (kinds(board, auto) if auto is not None else None) == (expect[0] if expect else None)


def test_every_option_is_exactly_the_accepted_combinations(board):
    """列出的支付方式 = 逐一試過所有子集合、以 payment 指定會被接受的種類組合。"""
    from devil.engine import IllegalCommand
    for sources in itertools.product(range(3), range(2), range(2), range(3), range(2), range(2)):
        board.p(0).mana_up.clear()
        ids = [c for c, n in zip((RED, BLUE, COIN, STONE, RED_CRYSTAL, BLUE_CRYSTAL), sources) for _ in range(n)]
        uids = board.mana(0, *ids)
        for cost in (Mana(*c) for c in ((0, 0, 1), (0, 0, 4), (1, 0, 2), (0, 1, 1), (2, 0, 3), (1, 1, 5), (0, 0, 0))):
            accepted = set()
            for n in range(len(uids) + 1):
                for combo in itertools.combinations(uids, n):
                    try:
                        check_payment(board.g, 0, cost, list(combo))
                        accepted.add(kinds(board, combo))
                    except IllegalCommand:
                        pass
            options = payment_options(board.g, 0, cost)
            got = [kinds(board, o) for o in options]
            assert len(set(got)) == len(got) and set(got) == accepted, (ids, cost)
            assert auto_payment(board.g, 0, cost) == (options[0] if options else None)

            def rank(o):
                places = [where_paid(board.g.card(u)) for u in o]
                return places.count("trash"), places.count("hand")
            assert [rank(o) for o in options[1:]] == sorted(rank(o) for o in options[1:])
            assert not options or rank(options[0]) == min(map(rank, options))


DEVA = "SC-012"         # 紅 1 白 1


def test_crystal_goes_to_the_trash(board):
    crystal, = board.mana(0, RED_CRYSTAL)
    uid = board.hand(0, DEVA)
    board.do(type="summon", card=uid, zone="battle")
    assert board.p(0).battle.uid == uid and board.p(0).trash == [crystal]
    assert board.p(0).mana_up == board.p(0).mana_down == []


def test_natural_stone_returns_to_the_hand(board):
    red, coin, stone = board.mana(0, RED, COIN, STONE)
    uid = board.hand(0, "FD-041")                    # ネコショウグン 白 2 + 紅 1
    ev = board.do(type="summon", card=uid, zone="battle")
    assert board.p(0).hand == [stone] and board.p(0).mana_up == [coin] and board.p(0).mana_down == [red]
    assert next(e for e in ev if e["type"] == "mana_paid")["sources"] == [red, stone]


def test_wrong_color_crystal(board):
    board.mana(0, RED_CRYSTAL)
    board.reject("payment.insufficient", type="cast_spell", card=board.hand(0, "SD-041"))
