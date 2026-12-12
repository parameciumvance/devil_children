"""game-engine:降魔的使用。"""
from conftest import BLUE, RED, types

from devil.engine import legal_commands, new_game

AGI, DIA = "FD-135", "FD-136"
MIZUCHI = "FD-053"


def test_cast_order_and_trash(board):
    board.mana(0, BLUE)
    d = board.demon(1, MIZUCHI)
    uid = board.hand(0, AGI)
    ev = board.do(type="cast_spell", card=uid, target=d.uid)
    assert types(ev) == ["mana_paid", "spell_cast", "damage_dealt"]
    assert ev[1] == {"type": "spell_cast", "player": 0, "card": uid, "target": d.uid}
    assert board.p(0).hand == [] and board.p(0).trash[-1] == uid
    assert board.st.turn_player == 0                         # 使用降魔不結束回合


def test_explicit_payment(board):
    blue, red = board.mana(0, BLUE, RED)
    d = board.demon(1, MIZUCHI)
    uid = board.hand(0, AGI)
    board.reject("payment.insufficient", type="cast_spell", card=uid, target=d.uid, payment=[red])
    board.do(type="cast_spell", card=uid, target=d.uid, payment=[blue])
    assert board.p(0).mana_down == [blue]


def test_cannot_pay(board):
    board.mana(0, RED, RED)
    d = board.demon(1, MIZUCHI)
    uid = board.hand(0, AGI)
    board.reject("payment.insufficient", type="cast_spell", card=uid, target=d.uid)


def test_bad_target(board):
    board.mana(0, BLUE)
    uid = board.hand(0, AGI)
    other = board.hand(0, MIZUCHI)
    board.reject("target.invalid", type="cast_spell", card=uid, target=other)
    board.reject("target.invalid", type="cast_spell", card=uid, target=9999)
    board.reject("target.invalid", type="cast_spell", card=uid)


def test_target_checked_before_payment(board):
    board.mana(0, RED)
    uid = board.hand(0, AGI)
    board.reject("target.invalid", type="cast_spell", card=uid, target=9999)


def test_wrong_card(board):
    board.mana(0, BLUE)
    d = board.demon(1, MIZUCHI)
    demon_card = board.hand(0, MIZUCHI)
    board.reject("card.wrong_type", type="cast_spell", card=demon_card, target=d.uid)
    board.reject("card.not_in_hand", type="cast_spell", card=9999, target=d.uid)


def test_not_your_turn(board):
    board.mana(1, BLUE)
    d = board.demon(0, MIZUCHI)
    uid = board.hand(1, AGI)
    board.reject("turn.not_yours", type="cast_spell", card=uid, target=d.uid, player=1)


def test_first_turn_source_first(decks):
    from conftest import Board
    g = new_game(decks, seed=1, first_player=0)
    b = Board(g)
    assert g.state.must_place_source
    b.mana(0, BLUE)
    d = b.demon(1, MIZUCHI)
    uid = b.hand(0, AGI)
    b.reject("first_turn.source_first", type="cast_spell", card=uid, target=d.uid)


def test_legal_one_per_target(board):
    board.mana(0, BLUE)
    demons = [board.demon(0, MIZUCHI), board.demon(1, MIZUCHI), board.demon(1, MIZUCHI, "bench")]
    uid = board.hand(0, AGI)
    casts = [c for c in legal_commands(board.g) if c["type"] == "cast_spell" and c["card"] == uid]
    assert sorted(c["target"] for c in casts) == sorted(d.uid for d in demons)
    assert all(c["player"] == 0 for c in casts)


def test_legal_excludes_unpayable_unsupported_and_no_effect(board, monkeypatch):
    from devil.engine.effects import SPELLS
    monkeypatch.delitem(SPELLS, "FD-100")                    # 模擬尚未登記效果的降魔
    board.mana(0, BLUE, BLUE)                                # タルカジャ(藍 1 白 1)也付得起
    hurt = board.demon(1, MIZUCHI, damage=10)
    board.demon(1, MIZUCHI, "bench")
    dia = board.hand(0, DIA)
    unsupported = board.hand(0, "FD-100")
    casts = [c for c in legal_commands(board.g) if c["type"] == "cast_spell"]
    assert casts == [{"type": "cast_spell", "card": dia, "target": hurt.uid, "player": 0}]
    board.p(0).mana_up.clear()
    assert not [c for c in legal_commands(board.g) if c["type"] == "cast_spell"]
    assert unsupported in board.p(0).hand
