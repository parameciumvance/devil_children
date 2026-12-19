"""npc-opponent:真王封印第三批的機制(先制反擊、マモンの要求、對付封魔的降魔)。"""
import random
from dataclasses import replace

import pytest

from conftest import BLUE, RED

from devil.engine import awaited_player, legal_commands, new_game, submit
from devil.npc import choose_command
from test_maohfuin_c import (
    DETECTOR, FENRIR, GARM, GENOME, ICE, MAMMON, MIZUCHI, RAGNAROK, SEKIRYU, SMOKE, cast,
)


def npc(board, seed=0):
    return choose_command(board.g, awaited_player(board.g), random.Random(seed))


def test_npc_does_not_run_into_garm(board):
    """剩 10 點 HP 的仲魔攻擊ガルム會先被打倒。"""
    board.demon(0, MIZUCHI, damage=10)
    board.demon(1, GARM)
    assert npc(board)["type"] == "end_turn"


def test_npc_attacks_garm_when_it_survives(board):
    board.demon(0, SEKIRYU)
    board.demon(1, GARM)
    assert npc(board)["type"] == "attack"


@pytest.mark.parametrize("value,use", ((1, True), (4, False)))
def test_npc_rerolls_only_a_successful_ragnarok(board, value, use):
    board.p(0).score, board.p(1).score = 0, 0
    board.seal(1, MAMMON)
    board.dice(value)
    cast(board, RAGNAROK)
    assert board.pending["trigger"] == "dice" and awaited_player(board.g) == 1
    assert npc(board)["use"] is use


@pytest.mark.parametrize("value,use", ((6, True), (1, False)))
def test_npc_rerolls_a_high_finisher(board, value, use):
    """フェンリル擲 6 時攻擊力 60,會打倒自己的仲魔;擲 1 時打不倒。"""
    board.demon(0, FENRIR)
    board.demon(1, SEKIRYU)
    board.seal(1, MAMMON)
    board.dice(value)
    board.do(type="attack")
    assert npc(board)["use"] is use


@pytest.mark.parametrize("card_id", (DETECTOR, GENOME))
def test_npc_decides_on_seal_removal_without_seeing_the_seal(board, card_id):
    """對手蓋的是哪一張都做同樣的決定。"""
    board.demon(0, SEKIRYU)
    board.demon(1, MIZUCHI)
    board.mana(0, *([RED] * 3), *([BLUE] * 3))
    board.hand(0, card_id)
    uid = board.seal(1, ICE)
    choices = []
    for other in (ICE, SMOKE, MIZUCHI):
        board.g.cards[uid] = replace(board.g.cards[uid], card_id=other)
        choices.append(npc(board))
    assert choices[0] == choices[1] == choices[2]


@pytest.mark.slow
def test_npc_self_play_with_batch_c_finishes():
    """含有這 23 張的牌組打完整局:沒有非法指令,也沒有停在同一回合。"""
    from test_maohfuin_c import (
        ACID, ARCHE, DEKUNDA, DEMOGORGON, ELIUSNIR, ERUPTION, GATE, HOLY_BARRIER, KING, MARBLE, ONIBI, OTOHIME,
        PAIMON, PALACE, POWER, QUICK, RUINED, SCALES, SCYLLA, SHADOW, WATER_WALL,
    )
    demons = [DEMOGORGON, POWER, PAIMON, SCYLLA, GARM, ARCHE, ONIBI, OTOHIME, FENRIR] * 2
    seals = [KING, HOLY_BARRIER, SHADOW, MARBLE, ELIUSNIR, ERUPTION, QUICK, DEKUNDA, WATER_WALL, ACID, RUINED, PALACE, GATE, MAMMON]
    source = [RED] * 8 + [BLUE] * 7
    decks = [(demons + part + [DETECTOR, GENOME, SCALES] + source)[:40] for part in (seals[:7], seals[7:])]
    for seed in range(4):
        g = new_game(decks, seed=seed)
        rng = random.Random(seed)
        # 蓋好封魔(NPC 自己很少蓋),讓各種時機都會問到
        for p, ps in enumerate(g.state.players):
            ps.seal = next((u for u in ps.deck if g.card(u).type == "seal"), None)
            if ps.seal is not None:
                ps.deck.remove(ps.seal)
        turn, steps = 0, 0
        for _ in range(1500):
            if g.state.phase == "game_over":
                break
            cmd = choose_command(g, awaited_player(g), rng)
            assert cmd in legal_commands(g) or cmd["type"] == "choose", cmd
            submit(g, cmd)
            steps = steps + 1 if g.state.turn == turn else 0
            turn = g.state.turn
            assert steps < 60, (seed, turn)
        assert g.state.phase == "game_over", seed
