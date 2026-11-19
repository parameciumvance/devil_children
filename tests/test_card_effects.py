"""card-effects:屬性傷害降魔與ディア。"""
from conftest import BLUE, RED, types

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


# ---------------------------------------------------------------- 魔法仲魔與第二批降魔

import pytest  # noqa: E402

from devil.engine import legal_commands  # noqa: E402

DAMAGE_MAGIC = [            # 卡號, 屬性, 點數, 魔法費用(白)
    ("FD-001", "heat", 30, 4), ("FD-008", "heat", 40, 4), ("FD-010", "water", 10, 2), ("FD-013", "water", 50, 4),
    ("FD-017", "water", 20, 3), ("FD-036", "water", 10, 2),
]
GOLEM_HP = "FD-004"         # オーディン 80/80,當不會氣絕的目標


def use(board, demon_card, target=None, *, mana=6, zone="battle", **demon_kw):
    board.mana(0, *([RED] * mana))
    d = board.demon(0, demon_card, zone, **demon_kw)
    cmd = dict(type="use_magic", demon=d.uid)
    if target is not None:
        cmd["target"] = target.uid
    return d, board.do(**cmd)



@pytest.mark.parametrize("card,attr,amount,white", DAMAGE_MAGIC)
def test_damage_magic(board, card, attr, amount, white):
    t = board.demon(1, GOLEM_HP)
    d, ev = use(board, card, t, mana=white)
    hit = next(e for e in ev if e["type"] == "damage_dealt")
    assert (hit["amount"], hit["attribute"], hit["by"]) == (amount, attr, d.uid)
    assert t.damage == amount and d.status == "tapped" and board.p(0).mana_up == []


def test_fairy_removes_one(board):
    t = board.demon(1, GOLEM_HP, damage=30)
    use(board, "FD-057", t)
    assert t.damage == 20


def test_bele_removes_all(board):
    t = board.demon(0, GOLEM_HP, "bench", damage=50)
    use(board, "FD-015", t)
    assert t.damage == 0


def test_diarahan_spell_removes_all(board):
    t = board.demon(1, GOLEM_HP, damage=30)
    board.mana(0, BLUE, RED, RED)
    uid = board.hand(0, "FD-110")
    board.do(type="cast_spell", card=uid, target=t.uid)
    assert t.damage == 0 and uid in board.p(0).trash


def test_remove_all_requires_damage(board):
    t = board.demon(1, GOLEM_HP)
    board.mana(0, BLUE, RED, RED)
    uid = board.hand(0, "FD-110")
    board.reject("spell.no_effect", type="cast_spell", card=uid, target=t.uid)


def test_windine_self_only(board):
    board.mana(0, RED, RED)
    w = board.demon(0, "FD-038", damage=10)
    t = board.demon(1, GOLEM_HP, damage=10)
    board.reject("target.invalid", type="use_magic", demon=w.uid, target=t.uid)
    w = board.g.find_demon(w.uid)[1]
    board.do(type="use_magic", demon=w.uid, target=w.uid)
    assert w.damage == 0


def test_sphinx_draws_one(board):
    deck = list(board.p(0).deck)
    d, ev = use(board, "FD-021", mana=3)
    assert board.p(0).hand == deck[:1] and board.p(0).deck == deck[1:]
    assert {"type": "card_drawn", "player": 0, "card": deck[0]} in ev


def test_takajo_draws_two(board):
    deck = list(board.p(0).deck)
    board.mana(0, BLUE, BLUE, RED)
    uid = board.hand(0, "FD-094")
    board.do(type="cast_spell", card=uid)
    assert board.p(0).hand == deck[:2] and board.p(0).deck == deck[2:] and uid in board.p(0).trash


@pytest.mark.parametrize("left", [1, 0])
def test_takajo_short_deck(board, left):
    ps = board.p(0)
    rest = ps.deck[:left]
    ps.deck[:] = rest
    board.mana(0, BLUE, BLUE, RED)
    uid = board.hand(0, "FD-094")
    board.do(type="cast_spell", card=uid)
    assert ps.deck == [] and ps.hand == rest and board.st.phase != "game_over"


def test_takajo_no_target(board):
    t = board.demon(1, GOLEM_HP)
    board.mana(0, BLUE, BLUE, RED)
    uid = board.hand(0, "FD-094")
    board.reject("target.invalid", type="cast_spell", card=uid, target=t.uid)
    casts = [c for c in legal_commands(board.g) if c["type"] == "cast_spell"]
    assert casts == [{"type": "cast_spell", "card": uid, "player": 0}]


@pytest.mark.parametrize("card,status", [("FD-033", "asleep"), ("FD-052", "tapped")])
def test_status_magic(board, card, status):
    t = board.demon(1, GOLEM_HP)
    _, ev = use(board, card, t)
    assert t.status == status
    assert {"type": "demon_status", "player": 1, "demon": t.uid, "status": status,
            "by": board.p(0).battle.uid} in ev


@pytest.mark.parametrize("card,status,white", [("FD-097", "asleep", 1), ("FD-113", "tapped", 1)])
def test_status_spell(board, card, status, white):
    t = board.demon(1, GOLEM_HP)
    board.mana(0, BLUE, BLUE, *([RED] * white))
    uid = board.hand(0, card)
    board.do(type="cast_spell", card=uid, target=t.uid)
    assert t.status == status


def test_asleep_cannot_counter(board):
    t = board.demon(1, GOLEM_HP)
    board.mana(0, BLUE, BLUE, RED)
    uid = board.hand(0, "FD-097")
    board.do(type="cast_spell", card=uid, target=t.uid)
    board.demon(0, "FD-053")
    ev = board.do(type="attack")
    assert "counterattack" not in [e["type"] for e in ev]


def test_status_already_same_rejected(board):
    t = board.demon(1, GOLEM_HP, status="tapped")
    board.mana(0, BLUE, RED)
    uid = board.hand(0, "FD-113")
    board.reject("spell.no_effect", type="cast_spell", card=uid, target=t.uid)


def test_nike_on_ready_rejected(board):
    board.mana(0, RED, RED)
    nike = board.demon(0, "FD-045")
    t = board.demon(1, GOLEM_HP)
    board.reject("spell.no_effect", type="use_magic", demon=nike.uid, target=t.uid)


def test_nike_wakes_asleep(board):
    t = board.demon(0, GOLEM_HP, "bench", status="asleep")
    use(board, "FD-045", t)
    assert t.status == "ready"


def test_tap_on_asleep_then_recovers(board):
    t = board.demon(1, GOLEM_HP, status="asleep")
    board.mana(0, BLUE, RED)
    uid = board.hand(0, "FD-113")
    board.do(type="cast_spell", card=uid, target=t.uid)
    assert t.status == "tapped"
    board.do(type="end_turn")                              # 玩家 1 的回合開始:橫置恢復直立
    assert t.status == "ready"


def test_sleep_on_tapped(board):
    t = board.demon(1, GOLEM_HP, status="tapped")
    use(board, "FD-033", t)
    assert t.status == "asleep"
