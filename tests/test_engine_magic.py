"""game-engine:仲魔的魔法(use_magic)與結界擋下魔法。"""
import pytest
from conftest import BLUE, RED, types

from devil.engine import legal_commands, new_game
from devil.engine.effects import MAGIC

COOL = "FD-001"         # 熱 10/10【魔法】アギラオ 白 4:熱 30
FAIRY = "FD-057"        # 風【魔法】ディア 白 2
NIKE = "FD-045"         # 聖【魔法】ウィナーズソング 白 2:縦にする
SPHINX = "FD-021"       # 聖【魔法】デザートリドー 白 3:抽 1
WINDINE = "FD-038"      # 水【魔法】ウォーターダンス 白 2:只能對自己
MIZUCHI = "FD-053"      # 水 HP 20
HOWOU = "FD-070"        # 熱【結界風】
KUDA = "FD-043"         # 熱 HP 30 得點 2


def magic(board, demon, target=None, **kw):
    cmd = dict(type="use_magic", demon=demon.uid, **kw)
    if target is not None:
        cmd["target"] = target.uid
    return board.do(**cmd)


def test_event_order_and_tap(board):
    board.mana(0, RED, RED, RED, RED)
    cool = board.demon(0, COOL, "bench")
    t = board.demon(1, MIZUCHI)
    ev = magic(board, cool, t)
    assert types(ev)[:4] == ["mana_paid", "magic_used", "demon_status", "damage_dealt"]
    assert ev[1] == {"type": "magic_used", "player": 0, "demon": cool.uid, "magic": "アギラオ", "target": t.uid}
    assert cool.status == "tapped" and board.p(0).mana_up == []
    assert ev[1:3] and ev[2] == {"type": "demon_status", "player": 0, "demon": cool.uid, "status": "tapped", "by": cool.uid}


def test_faint_scores_for_user(board):
    board.mana(0, RED, RED, RED, RED)
    cool = board.demon(0, COOL)
    kuda = board.demon(1, KUDA, "bench")
    magic(board, cool, kuda)
    assert board.p(1).bench == [] and board.p(0).score == 2


def test_not_ready(board):
    board.mana(0, RED, RED, RED, RED)
    t = board.demon(1, MIZUCHI)
    for status in ("tapped", "asleep"):
        cool = board.demon(0, COOL, "bench", status=status)
        board.reject("magic.not_ready", type="use_magic", demon=cool.uid, target=t.uid)


def test_errors(board):
    board.mana(0, RED, RED, RED, RED)
    vanilla = board.demon(0, MIZUCHI)
    enemy_cool = board.demon(1, COOL)
    cool = board.demon(0, COOL, "bench")
    board.reject("magic.none", type="use_magic", demon=vanilla.uid, target=vanilla.uid)
    board.reject("target.invalid", type="use_magic", demon=enemy_cool.uid, target=vanilla.uid)
    board.reject("target.invalid", type="use_magic", demon=9999)
    board.reject("target.invalid", type="use_magic", demon=cool.uid, target=9999)
    board.reject("target.invalid", type="use_magic", demon=cool.uid)


def test_cannot_pay(board):
    board.mana(0, RED, RED, RED)                       # 白 4 付不起
    cool = board.demon(0, COOL)
    t = board.demon(1, MIZUCHI)
    board.reject("payment.insufficient", type="use_magic", demon=cool.uid, target=t.uid)


def test_unsupported(board, monkeypatch):
    monkeypatch.delitem(MAGIC, COOL)
    board.mana(0, RED, RED, RED, RED)
    cool = board.demon(0, COOL)
    board.reject("effect.unsupported", type="use_magic", demon=cool.uid, target=cool.uid)


def test_first_turn_source_first(decks):
    from conftest import Board
    b = Board(new_game(decks, seed=1, first_player=0))
    b.mana(0, RED, RED, RED, RED)
    cool = b.demon(0, COOL)
    b.reject("first_turn.source_first", type="use_magic", demon=cool.uid, target=cool.uid)


def test_effect_check_rejects(board):
    board.mana(0, RED, RED)
    fairy = board.demon(0, FAIRY)
    t = board.demon(1, MIZUCHI)                        # 沒有傷害
    board.reject("spell.no_effect", type="use_magic", demon=fairy.uid, target=t.uid)


def test_barrier_blocks_magic_of_same_attribute(board):
    """風屬性フェアリー的ディア對【結界風】的ホウオウ:整個魔法無效,不看效果本身(ホウオウ沒有傷害也合法)。"""
    board.mana(0, RED, RED)
    fairy = board.demon(0, FAIRY)
    howou = board.demon(1, HOWOU)
    ev = magic(board, fairy, howou)
    assert {"type": "magic_nullified", "demon": howou.uid, "by": fairy.uid, "barrier": "wind"} in ev
    assert "damage_removed" not in types(ev)
    assert fairy.status == "tapped" and board.p(0).mana_up == []


def test_barrier_blocks_healing_magic(board):
    board.mana(0, RED, RED)
    fairy = board.demon(0, FAIRY)
    howou = board.demon(1, HOWOU, damage=10)
    magic(board, fairy, howou)
    assert howou.damage == 10


def test_barrier_other_attribute_does_not_block_magic(board):
    """熱屬性クール的魔法對【結界風】的ホウオウ:不擋。"""
    board.mana(0, RED, RED, RED, RED)
    cool = board.demon(0, COOL)
    howou = board.demon(1, HOWOU, "bench")
    ev = magic(board, cool, howou)
    assert "magic_nullified" not in types(ev) and board.p(1).bench == []


def test_self_target(board):
    board.mana(0, RED, RED)
    w = board.demon(0, WINDINE, damage=10)
    other = board.demon(0, MIZUCHI, "bench", damage=10)
    board.reject("target.invalid", type="use_magic", demon=w.uid, target=other.uid)
    w, other = (board.g.find_demon(u)[1] for u in (w.uid, other.uid))   # reject 會換回狀態副本
    magic(board, w)                                    # 省略 target = 自己
    assert w.damage == 0 and other.damage == 10


def test_legal_commands(board):
    board.mana(0, RED, RED, RED, RED)
    cool = board.demon(0, COOL)
    w = board.demon(0, WINDINE, "bench")               # 沒有傷害:不列
    sphinx = board.demon(0, SPHINX, "bench")
    enemy = board.demon(1, MIZUCHI)
    cmds = [c for c in legal_commands(board.g) if c["type"] == "use_magic"]
    by = {}
    for c in cmds:
        by.setdefault(c["demon"], []).append(c.get("target"))
    assert sorted(by[cool.uid]) == sorted([cool.uid, w.uid, sphinx.uid, enemy.uid])
    assert by[sphinx.uid] == [None] and w.uid not in by
    cool.status = "tapped"
    assert cool.uid not in {c["demon"] for c in legal_commands(board.g) if c["type"] == "use_magic"}


def test_legal_lists_barrier_target(board):
    board.mana(0, RED, RED)
    fairy = board.demon(0, FAIRY)
    howou = board.demon(1, HOWOU)
    cmds = [c for c in legal_commands(board.g) if c["type"] == "use_magic" and c["demon"] == fairy.uid]
    assert [c["target"] for c in cmds] == [howou.uid]  # 同屬性結界:使用合法(會被擋下)


def test_nike_untaps_after_magic(board):
    board.mana(0, RED, RED, RED, RED, RED, RED)
    cool = board.demon(0, COOL)
    nike = board.demon(0, NIKE, "bench")
    magic(board, cool, board.demon(1, KUDA, "bench"))
    assert cool.status == "tapped"
    magic(board, nike, cool)
    assert cool.status == "ready"
    assert any(c["type"] == "attack" for c in legal_commands(board.g))
