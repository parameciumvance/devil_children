"""card-effects:屬性傷害降魔與ディア。"""
from conftest import BLUE, types

AGI, AGILAO, BUFU, BUFULA, DIA = "FD-135", "FD-116", "FD-129", "FD-134", "FD-136"
MIZUCHI = "FD-053"      # 水 HP 20
YUKINKO = "FD-061"      # 水 HP 20
KUDA = "FD-043"         # クダキツネ:熱 HP 30 得點 2
MAKARA = "FD-042"       # 水 HP 20【結界熱】


def cast(board, card_id, target, *mana):
    board.mana(0, *(mana or (BLUE, BLUE, BLUE)))
    uid = board.hand(0, card_id)
    return uid, board.do(type="cast_spell", card=uid, target=target.uid)


def test_agi_damages_opponent(board):
    d = board.demon(1, MIZUCHI)
    uid, ev = cast(board, AGI, d)
    assert d.damage == 10 and board.p(1).battle is d
    hit = next(e for e in ev if e["type"] == "damage_dealt")
    assert hit == {"type": "damage_dealt", "player": 1, "demon": d.uid, "amount": 10, "total": 10,
                   "by": uid, "attribute": "heat"}


def test_bench_and_own_demon(board):
    d = board.demon(0, MIZUCHI, "bench")
    cast(board, BUFU, d)
    assert d.damage == 10


def test_faint_scores_for_caster(board):
    d = board.demon(1, KUDA, "bench")
    uid, ev = cast(board, AGILAO, d)
    assert board.p(1).bench == [] and d.uid in board.p(1).trash
    assert board.p(0).score == 2 and board.p(1).score == 0
    assert types(ev)[-2:] == ["demon_fainted", "score_gained"]
    assert uid in board.p(0).trash


def test_own_demon_faint_no_score(board):
    d = board.demon(0, YUKINKO)
    _, ev = cast(board, BUFULA, d)
    assert board.p(0).battle is None and d.uid in board.p(0).trash
    assert board.p(0).score == 0 and board.p(1).score == 0
    assert "score_gained" not in types(ev)


def test_barrier_nullifies_same_attribute(board):
    d = board.demon(1, MAKARA)
    uid, ev = cast(board, AGILAO, d)
    assert d.damage == 0
    assert {"type": "damage_nullified", "demon": d.uid, "by": uid, "barrier": "heat"} in ev
    assert "damage_dealt" not in types(ev)
    assert uid in board.p(0).trash and "mana_paid" in types(ev)
    assert board.p(0).mana_up == []                          # 藍 2 + 白 1 照付


def test_barrier_other_attribute(board):
    d = board.demon(1, MAKARA)
    cast(board, BUFU, d)
    assert d.damage == 10


def test_dia_from_thirty(board):
    big = board.demon(0, KUDA, "bench", extra=1, damage=30)  # HP 60
    cast(board, DIA, big)
    assert big.damage == 20


def test_dia_on_opponent(board):
    d = board.demon(1, MIZUCHI, damage=10)
    cast(board, DIA, d)
    assert d.damage == 0


def test_dia_no_damage_rejected(board):
    d = board.demon(1, MIZUCHI)
    board.mana(0, BLUE)
    uid = board.hand(0, DIA)
    board.reject("spell.no_effect", type="cast_spell", card=uid, target=d.uid)
