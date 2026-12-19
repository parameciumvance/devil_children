"""npc-opponent:NPC 的決策(合法、不改動對局、不偷看)與幾個明顯的戰術。"""
import copy
import random

import pytest

from conftest import BLUE, COIN, RED

from devil.cards import load_cards
from devil.engine import awaited_player, legal_commands, new_game, submit
from devil.engine.state import TAPPED
from devil.npc import choose_command
from devil.npc.evaluate import WIN, evaluate

MIZUCHI = "FD-053"      # 水 20/20 得點 2
GINGITSUNE = "FD-054"   # 風 40/40 得點 3
SEKIRYU = "FD-064"      # 熱 40/50 得點 4
VETALA = "FD-050"       # 熱 20/10 得點 2 費用 紅 1
QUICKSILVER = "FD-055"  # 風 30/20 得點 1
UNDINE = "FD-038"       # 水 10/20 得點 2 費用 紅 1 白 1
ANGEL, MERKABAH = "FD-044", "FD-023"
AGI, MAKAFUJI, GUARD, MARIN = "FD-135", "FD-155", "FD-159", "FD-115"


def npc(board, player=None, seed=0):
    return choose_command(board.g, board.st.turn_player if player is None else player, random.Random(seed))


def test_returns_legal_command_and_leaves_game_untouched(board):
    board.mana(0, RED, RED, BLUE)
    board.hand(0, MIZUCHI), board.hand(0, AGI)
    board.demon(0, GINGITSUNE), board.demon(1, SEKIRYU)
    before, rng = copy.deepcopy(board.g.state), board.g.rng.getstate()
    log = len(board.g.log)
    cmd = npc(board)
    assert cmd in legal_commands(board.g)
    assert board.g.state == before and board.g.rng.getstate() == rng and len(board.g.log) == log


def test_takes_direct_attack_when_opponent_has_no_demons(board):
    board.demon(0, GINGITSUNE)
    assert npc(board)["type"] == "attack"


def test_takes_winning_attack(board):
    board.p(0).score = 17
    board.demon(0, GINGITSUNE)
    board.demon(1, MIZUCHI, extra=1, damage=10)             # 40/40、傷害 10、得點 4:打得倒
    assert npc(board)["type"] == "attack"


def test_places_source_and_summons_blocker(board):
    board.demon(1, GINGITSUNE)
    src = board.hand(0, RED)
    demon = board.hand(0, VETALA)
    assert npc(board) == {"type": "place_source", "card": src, "player": 0}
    board.do(type="place_source", card=src)
    cmd = npc(board)                                        # 場上空著會被直接攻擊:叫出仲魔擋
    assert cmd["type"] == "summon" and cmd["card"] == demon


def test_does_not_summon_just_to_feed_opponent_score(board):
    """叫出來會被打倒、送對手的得點(2)比對手直接攻擊(1)多,反擊又打不倒:不叫(使用者 2026-12-13)。"""
    board.demon(1, QUICKSILVER)
    board.mana(0, RED, RED)
    board.p(0).source_placed = True
    board.hand(0, UNDINE)
    assert any(c["type"] == "summon" for c in legal_commands(board.g))
    assert npc(board)["type"] != "summon"


def test_keeps_placing_source_when_loss_is_certain(board):
    """對手下一次直接攻擊就達 20 分,怎麼做都輸:仍放置魔源,不直接結束回合。"""
    board.p(1).score = 19
    board.demon(1, GINGITSUNE)
    src = board.hand(0, RED)
    assert npc(board) == {"type": "place_source", "card": src, "player": 0}


def test_does_not_attack_into_certain_loss(board):
    board.demon(0, MIZUCHI)                                 # 20/20,打不倒セキリュウ,會被反擊打倒
    board.demon(1, SEKIRYU)
    board.demon(1, SEKIRYU, "bench")
    assert npc(board)["type"] != "attack"


BYAKKO = "FD-065"       # 風 40/30 【結界水】
HOUOU = "FD-070"        # 熱 20/10 【結界風】


def test_does_not_hand_over_the_win_when_loss_is_certain(board):
    """必輸時選較晚才輸的走法:攻擊會被結界擋下、反擊打倒ビャッコ讓對手當場獲勝;結束回合則要到對手下回合才輸。"""
    board.demon(0, BYAKKO, damage=20)
    board.demon(1, HOUOU)
    board.p(1).score = 20 - load_cards()[BYAKKO].score
    assert npc(board)["type"] == "end_turn"


PHANTOM = "FC-016"      # 費用 紅 2
GHOUL = "FC-014"        # 熱 10/20 【結界風】
JUNKIES = "FC-028"      # 降魔,費用 藍 1 白 1


def card_of(board, cmd):
    return board.g.cards[cmd["card"]].card_id


def test_places_the_gem_color_the_hand_needs(board):
    board.mana(0, BLUE, BLUE)
    board.hand(0, PHANTOM), board.hand(0, BLUE), board.hand(0, RED)
    cmd = npc(board)
    assert cmd["type"] == "place_source" and card_of(board, cmd) == RED


def test_places_coin_last(board):
    board.hand(0, COIN), board.hand(0, BLUE), board.hand(0, JUNKIES)
    cmd = npc(board)
    assert cmd["type"] == "place_source" and card_of(board, cmd) == BLUE


def test_ends_turn_when_attack_has_no_effect(board):
    """攻擊被【結界風】擋下、橫置的仲魔也不反擊:攻擊與結束回合推演同分,不出手。"""
    board.demon(0, BYAKKO)
    board.demon(1, GHOUL, status=TAPPED)
    assert npc(board)["type"] == "end_turn"


def test_flips_guard_capsule_to_save_demon(board):
    board.seal(1, GUARD)
    d = board.demon(1, MIZUCHI)
    board.mana(0, BLUE, BLUE, BLUE)
    board.do(type="cast_spell", card=board.hand(0, "FD-134"), target=d.uid)       # ブフーラ 30 ≥ HP 20
    assert board.pending["player"] == 1
    cmd = npc(board, player=1)
    assert cmd["use"] is True and cmd["target"] == d.uid


def test_answers_forced_discard(board):
    board.hand(1, MIZUCHI), board.hand(1, RED)
    board.mana(0, BLUE)
    board.do(type="cast_spell", card=board.hand(0, MARIN), target_player=1)
    cmd = npc(board, player=1)
    assert cmd in legal_commands(board.g)
    submit(board.g, cmd)
    assert len(board.p(1).hand) == 1 and board.pending is None


def test_evaluate_is_antisymmetric_and_sees_win(board):
    board.demon(0, GINGITSUNE), board.demon(1, MIZUCHI)
    board.p(0).score = 3
    assert evaluate(board.g, 0) == -evaluate(board.g, 1) > 0
    board.st.phase, board.st.winner = "game_over", 1
    assert evaluate(board.g, 0) == -WIN and evaluate(board.g, 1) == WIN


def test_evaluate_ignores_hidden_information(board):
    """對手手牌的內容、雙方牌堆的順序不影響評估與決策。"""
    board.demon(0, GINGITSUNE), board.demon(1, SEKIRYU)
    board.mana(0, RED, RED)
    board.hand(0, MIZUCHI)
    board.hand(1, MIZUCHI), board.hand(1, AGI)
    value, cmd = evaluate(board.g, 0), npc(board)
    hand = board.p(1).hand
    hand[0], hand[1] = board.new(1, SEKIRYU), board.new(1, "FD-091")
    board.p(0).deck.reverse(), board.p(1).deck.reverse()
    assert evaluate(board.g, 0) == value and npc(board) == cmd


@pytest.mark.slow
def test_npc_self_play_with_all_cards_finishes():
    pool = [c.id for c in load_cards().values() if c.type != "source"]
    for seed in range(25):
        r = random.Random(seed)
        decks = tuple(r.sample(pool, 26) + ["FD-162"] * 8 + ["FD-163"] * 8 + ["FD-161"] * 2 for _ in range(2))
        g = new_game(decks, seed=seed)
        for _ in range(1500):
            if g.state.phase == "game_over":
                break
            submit(g, choose_command(g, awaited_player(g), r))
        assert g.state.phase == "game_over", seed


@pytest.mark.slow
def test_npc_beats_random_player(decks):
    """同一副牌對隨機出牌的對手,NPC 的勝率要明顯高於一半。"""
    wins = 0
    for seed in range(20):
        g = new_game((decks[1], decks[1]), seed=seed)
        r = random.Random(seed)
        for _ in range(3000):
            if g.state.phase == "game_over":
                break
            p = awaited_player(g)
            if p == 0:
                cmd = choose_command(g, 0, r)
            else:
                cmds = legal_commands(g)
                non_end = [c for c in cmds if c["type"] != "end_turn"]
                cmd = r.choice(non_end if non_end and r.random() > 0.15 else cmds)
            submit(g, cmd)
        wins += g.state.winner == 0
    assert wins >= 14


def test_npc_can_weigh_smoke_bomb_after_damage(board):
    """反擊之前、戰鬥之後被問要不要翻開スモークボム:試跑的複本也要能把盤面還原(曾因複本沒有戰鬥前的盤面而出錯)。"""
    board.seal(1, "FD-160")
    board.demon(0, "FD-053")
    board.demon(1, "FD-053", extra=2)
    board.do(type="attack")
    asked = []
    while board.pending is not None and board.pending["player"] == 1 and len(asked) < 5:
        asked.append(board.pending["trigger"])
        before = copy.deepcopy(board.st)
        cmd = choose_command(board.g, 1, random.Random(0))
        assert board.st == before and cmd["type"] == "choose"
        board.choose(use=False)
    assert "counter" in asked


def test_evaluate_counts_low_decks(board):
    """牌堆越接近抽完,該方的評估越低;還多的時候不影響。"""
    full = evaluate(board.g, 0)
    del board.p(0).deck[12:]
    assert evaluate(board.g, 0) == full
    values = []
    for n in (9, 5, 1, 0):
        del board.p(0).deck[n:]
        values.append(evaluate(board.g, 0))
    assert full > values[0] > values[1] > values[2] > values[3] > -WIN / 2
    assert values[2] - values[3] > values[1] - values[2]                # 抽光:下次抽牌就輸,另外扣大分
    mine = evaluate(board.g, 0)
    del board.p(1).deck[3:]
    assert evaluate(board.g, 0) > mine                                  # 對手的牌堆少:對自己有利


def blizzard(board, deck, target, **kw):
    """NPC(玩家 0)的ルシファーフロスト已經宣告魔法,回傳 NPC 選的張數。"""
    board.demon(0, "SD-000")
    foe = board.demon(1, target, **kw)
    board.demon(1, MIZUCHI, "bench")
    del board.p(0).deck[deck:]
    board.mana(0, *([RED] * 3))
    board.do(type="use_magic", demon=board.p(0).battle.uid, target=foe.uid)
    return npc(board)["count"]


def test_npc_does_not_mill_itself_out(board):
    assert blizzard(board, 5, SEKIRYU) < 5                              # HP 50:打得倒,但下次抽牌就輸


def test_npc_mills_itself_out_to_win(board):
    board.p(0).score = 16
    assert blizzard(board, 5, SEKIRYU) == 5                             # 得點 4:當場獲勝


def test_npc_hell_blizzard_uses_just_enough(board):
    assert blizzard(board, 20, MIZUCHI) == 2                            # HP 20:捨 2 張就夠
