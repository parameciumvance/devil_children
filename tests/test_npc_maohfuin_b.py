"""npc-opponent:真王封印第二批的機制(升階、天然石、重排牌堆、捨或放回、ガネーシャ)。"""
import random

import pytest

from conftest import BLUE, COIN, RED

from devil.engine import awaited_player, legal_commands, new_game, submit
from devil.npc import choose_command
from test_maohfuin_b import (
    ASMODEUS, BANDITS, CERBERUS, COOL, EYE, GANESHA, HORN, MIZUCHI, RED_CRYSTAL, SEKIRYU, STONE, cast, deck_top, of,
)


def npc(board, seed=0):
    return choose_command(board.g, awaited_player(board.g), random.Random(seed))


def test_npc_ranks_up_an_injured_demon(board):
    d = board.demon(0, COOL)
    d.damage = board.g.hp_of(d) - 10
    board.demon(1, MIZUCHI)
    uid = board.hand(0, CERBERUS)
    assert npc(board) == {"type": "rank_up", "card": uid, "target": d.uid, "player": 0}


def test_npc_draws_stone_mana_twice_to_summon(board):
    """天然石收回、再放、再付:湊出白 4 + 紅 1。"""
    board.mana(0, STONE, RED)
    uid = board.hand(0, ASMODEUS)
    for _ in range(4):
        cmd = npc(board)
        board.do(**cmd)
        if cmd["type"] == "summon":
            break
    assert board.p(0).battle is not None and board.p(0).battle.uid == uid


def test_npc_does_not_draw_mana_for_nothing(board):
    board.mana(0, STONE)
    board.do(type="place_source", card=board.hand(0, RED))
    assert npc(board)["type"] == "end_turn"


@pytest.mark.parametrize("card_id,whose,first,last", ((HORN, 0, RED, ASMODEUS), (EYE, 1, ASMODEUS, RED)))
def test_npc_orders_useful_cards_for_itself(board, card_id, whose, first, last):
    """雙方都沒有魔源時,魔源最有用、費用 5 的仲魔最沒用。"""
    deck_top(board, whose, MIZUCHI, RED, ASMODEUS)
    board.mana(0, BLUE, BLUE)
    uid = board.hand(0, card_id)
    board.do(type="cast_spell", card=uid)
    for ps in board.st.players:
        ps.mana_up.clear(), ps.mana_down.clear()
    order = npc(board)["order"]
    names = [board.g.cards[u].card_id for u in order]
    assert (names[0], names[-1]) == (first, last)


@pytest.mark.parametrize("whose,top,option", ((0, RED, "keep"), (1, RED, "trash"), (0, ASMODEUS, "trash"), (1, ASMODEUS, "keep")))
def test_npc_bandits(board, whose, top, option):
    deck_top(board, whose, top)
    cast(board, BANDITS, target_player=whose)
    for ps in board.st.players:
        ps.mana_up.clear(), ps.mana_down.clear()
    assert npc(board)["option"] == option


def test_npc_salvages_ganesha_with_its_cheapest_card(board):
    g = board.demon(1, GANESHA, damage=20)
    board.demon(0, SEKIRYU)
    dear, cheap = board.hand(1, SEKIRYU), board.hand(1, COIN)
    board.do(type="attack")
    assert npc(board) == {"type": "choose", "player": 1, "cards": [cheap]}
    board.choose(cards=[cheap])
    assert g.uid in board.p(1).hand and dear in board.p(1).hand


@pytest.mark.slow
def test_npc_self_play_with_batch_b_finishes():
    """兩副含有這 19 張的牌組打完整局:沒有非法指令,也沒有停在同一回合。"""
    from devil.cards import load_cards
    new = ["SD-007", "SD-008", "SD-009", "SD-010", "SD-011", "SC-001", "SC-004", "SC-005", "SC-014", "SC-015",
           "SD-030", "SD-031", "SD-035", "SD-041", "SC-022", "SC-026"]
    base = ["FD-001", "FD-001", "FD-015", "FD-015", "FD-021", "FD-021", "SC-014", "SC-015"]
    deck = (new + base + [STONE] * 3 + [RED_CRYSTAL] * 2 + ["SD-061"] * 2 + [RED] * 6 + [BLUE] * 3)
    db = load_cards()
    assert all(c in db for c in deck) and len(deck) == 40
    used = set()
    for seed in range(4):
        g = new_game((deck, deck), seed=seed)
        rng = random.Random(seed)
        turn, steps = 0, 0
        for _ in range(1500):
            if g.state.phase == "game_over":
                break
            cmd = choose_command(g, awaited_player(g), rng)
            assert cmd in legal_commands(g) or cmd["type"] == "choose", cmd
            used.add(cmd["type"])
            submit(g, cmd)
            steps = steps + 1 if g.state.turn == turn else 0
            turn = g.state.turn
            assert steps < 60, (seed, turn)
        assert g.state.phase == "game_over", seed
    assert "rank_up" in used
