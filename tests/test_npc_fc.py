"""NPC 對降魔傳的轉卡機版新機制的判斷:魔法得到的魔力(魔力池)與オニ的必殺次數。"""
import random

from conftest import RED
from devil.engine import legal_commands, submit
from devil.engine.state import TAPPED
from devil.npc import _resolve, choose_command

BAHAN, TOKEI, ONI = "FC-007", "FC-006", "FC-003"   # バハン 魔力〔紅〕、とけいウサギ 魔力〔藍〕、オニ 熱 20/50
SYLPH = "FD-062"        # 風 20/30 費用 紅 1 白 2
MIZUCHI = "FD-053"      # 水 20/20
SEKIRYU = "FD-064"      # 熱 40/50
GINGITSUNE = "FD-054"   # 風 40/40


def npc(board, player=None, seed=0):
    return choose_command(board.g, board.st.turn_player if player is None else player, random.Random(seed))


def test_npc_uses_mana_magic_to_afford_summon(board):
    board.p(0).source_placed = True
    board.mana(0, RED, RED)                      # 2 點,シルフ要 3 點
    sylph = board.hand(0, SYLPH)
    board.demon(0, MIZUCHI)
    bahan = board.demon(0, BAHAN, "bench")       # 對手場上沒有仲魔:兩種做法最後都直接攻擊
    assert not any(c["type"] == "summon" for c in legal_commands(board.g))
    cmd = npc(board)
    assert (cmd["type"], cmd["demon"]) == ("use_magic", bahan.uid)
    submit(board.g, cmd)
    assert board.p(0).pool == {"red": 1, "blue": 0, "white": 0}
    cmd = npc(board)
    assert (cmd["type"], cmd["card"]) == ("summon", sylph)
    submit(board.g, cmd)
    assert sylph in [d.uid for d in board.p(0).demons()] and board.p(0).pool == {"red": 0, "blue": 0, "white": 0}


def test_npc_does_not_use_mana_magic_with_nothing_to_spend(board):
    board.p(0).source_placed = True
    board.mana(0, RED)
    board.demon(0, MIZUCHI)
    board.demon(0, TOKEI, "bench")
    board.demon(1, SEKIRYU)
    cmd = npc(board)
    assert cmd["type"] != "use_magic"


def test_projection_of_opponent_oni_does_not_faint_itself(board):
    """推演中對手(不比較選項的一方)的オニ:不會放到自己氣絕。"""
    oni = board.demon(0, ONI)
    board.demon(1, GINGITSUNE, status=TAPPED)    # 40/40,不反擊
    board.do(type="attack")
    p = board.pending
    assert (p["reason"], p["player"], p["max"]) == ("finisher_counters", 0, 5)
    _resolve(board.g, me=1, depth=0)
    a = board.g.find_demon(oni.uid)
    assert a is not None and a[1].damage < 50                # オニ還在場上
    assert board.p(1).battle is None and board.p(0).score > 0  # 放 2 個以上就打倒 40/40


def test_npc_oni_puts_enough_counters_to_win_the_fight(board):
    board.demon(0, ONI)                          # 20/50
    board.demon(1, GINGITSUNE)                   # 40/40,會反擊
    board.do(type="attack")
    cmd = npc(board, player=0)
    assert cmd["type"] == "choose" and 2 <= cmd["count"] <= 4
