"""card-effects 第 A 批:全體傷害、魔源 / 魔裝送墓地與回手牌、仲魔回手牌、捨手牌、使氣絕、交換位置、以降魔發動攻擊。"""
import dataclasses

import pytest

from conftest import BLUE, RED, types

LUCIFER, ZEBUL = "FD-002", "FD-003"
WAKKA, NAMAZU, SABAKI, GAIA, URAMI, MUDOLA = "FD-084", "FD-087", "FD-088", "FD-089", "FD-090", "FD-091"
MARAGION, MAKAIGATE, PATRA, DEKAJA, CIRCLE = "FD-101", "FD-107", "FD-112", "FD-117", "FD-118"
LOWATTACK, CHAOS, MAZIO, MEPATRA, MABUFU, DEVIPHONE, MARAGI = (
    "FD-119", "FD-120", "FD-126", "FD-130", "FD-131", "FD-132", "FD-133")

MIZUCHI = "FD-053"      # 水 20/20 得點 2
KUDA = "FD-043"         # 熱 30/30 得點 2
GINGITSUNE = "FD-054"   # 風 40/40 得點 3
SEKIRYU = "FD-064"      # 熱 40/50 得點 4
TROLL = "FD-039"        # 熱 50/30 得點 4
MAKARA = "FD-042"       # 水 20/20【結界熱】
GENBU_SHELL = "FD-149"  # 魔裝 HP +20
SHURA = "FD-146"        # 魔裝 攻 +20


def cast(board, card_id, **fields):
    board.mana(0, *([BLUE] * 6))
    uid = board.hand(0, card_id)
    return uid, board.do(type="cast_spell", card=uid, **fields)


def reject_cast(board, card_id, code, **fields):
    board.mana(0, *([BLUE] * 6))
    uid = board.hand(0, card_id)
    board.reject(code, type="cast_spell", card=uid, **fields)


def equip(board, demon, card_id, owner=0):
    uid = board.new(owner, card_id)
    demon.equips.append(uid)
    return uid


# ---------------------------------------------------------------- 全體屬性傷害

@pytest.mark.parametrize("card_id, attribute, amount",
                         [(MAZIO, "wind", 20), (MABUFU, "water", 20), (MARAGI, "heat", 20), (MARAGION, "heat", 40)])
def test_damage_all_hits_everyone(board, card_id, attribute, amount):
    a, b = board.demon(0, SEKIRYU), board.demon(0, GINGITSUNE, "bench")
    c, d = board.demon(1, SEKIRYU), board.demon(1, GINGITSUNE, "bench")
    uid, ev = cast(board, card_id)
    hits = [e for e in ev if e["type"] == "damage_dealt"]
    assert [e["demon"] for e in hits] == [a.uid, b.uid, c.uid, d.uid]
    assert all(e["attribute"] == attribute and e["amount"] == amount for e in hits)
    assert uid in board.p(0).trash


def test_maragi_faints_without_score(board):
    small0, big0 = board.demon(0, MIZUCHI), board.demon(0, SEKIRYU, "bench")
    small1, big1 = board.demon(1, MIZUCHI), board.demon(1, SEKIRYU, "bench")
    _, ev = cast(board, MARAGI)
    assert board.p(0).battle is None and board.p(1).battle is None
    assert small0.uid in board.p(0).trash and small1.uid in board.p(1).trash
    assert board.p(0).bench == [big0] and big0.damage == 20 and big1.damage == 20
    assert board.p(0).score == 0 and board.p(1).score == 0
    assert "score_gained" not in types(ev)
    # 先全部造成傷害,再判定氣絕
    assert types(ev).index("demon_fainted") > max(i for i, t in enumerate(types(ev)) if t == "damage_dealt")


def test_damage_all_barrier(board):
    m = board.demon(1, MAKARA)
    k = board.demon(1, KUDA, "bench")
    uid, ev = cast(board, MARAGI)
    assert m.damage == 0 and k.damage == 20
    assert {"type": "damage_nullified", "demon": m.uid, "by": uid, "barrier": "heat"} in ev


def test_damage_all_empty_field(board):
    reject_cast(board, MAZIO, "spell.no_effect")


# ---------------------------------------------------------------- 魔源送墓地

def test_wakka_trashes_all_sources(board):
    up0 = board.mana(0, RED, RED)
    down1 = board.mana(1, RED, BLUE, down=True)
    up1 = board.mana(1, BLUE)
    uid, ev = cast(board, WAKKA)            # 藍 6 付白 4 藍 2,全部移到下魔力場
    p0, p1 = board.p(0), board.p(1)
    assert p0.mana_up == p0.mana_down == p1.mana_up == p1.mana_down == []
    assert set(up0) <= set(p0.trash) and set(down1 + up1) <= set(p1.trash)
    trashed = [e for e in ev if e["type"] == "card_trashed"]
    assert len(trashed) == 2 + 6 + 3
    assert [e["player"] for e in trashed] == [0] * 8 + [1] * 3                 # 使用者的先
    assert trashed[-1] == {"type": "card_trashed", "card": down1[1], "owner": 1, "player": 1, "zone": "mana_down"}


def test_namazu_only_magnetite(board):
    r1, b1 = board.mana(1, RED, BLUE)
    cast(board, NAMAZU)
    assert board.p(1).mana_up == [b1] and r1 in board.p(1).trash
    assert all(board.g.card(u).name_ja == "魔石" for u in board.p(0).mana_down)


def test_namazu_no_magnetite(board):
    board.mana(1, BLUE)
    reject_cast(board, NAMAZU, "spell.no_effect")


def test_sabaki_trashes_chosen_source_either_zone(board):
    down = board.mana(1, RED, down=True)[0]
    _, ev = cast(board, SABAKI, target=down)
    assert board.p(1).mana_down == [] and down in board.p(1).trash
    assert {"type": "card_trashed", "card": down, "owner": 1, "player": 1, "zone": "mana_down"} in ev


def test_urami_only_magic_stone(board):
    red, blue = board.mana(1, RED, BLUE, down=True)
    reject_cast(board, URAMI, "target.invalid", target=red)
    board.p(0).hand.clear()
    board.p(0).mana_up.clear()
    cast(board, URAMI, target=blue)
    assert blue in board.p(1).trash and board.p(1).mana_down == [red]


def test_gaia_rejects_demon_target(board):
    d = board.demon(1, MIZUCHI)
    board.mana(1, RED)
    reject_cast(board, GAIA, "target.invalid", target=d.uid)


def test_zebul_magic_includes_its_own_payment(board):
    z = board.demon(0, ZEBUL)
    paid = board.mana(0, *([BLUE] * 8))
    other = board.mana(1, RED, down=True)
    ev = board.do(type="use_magic", demon=z.uid)
    assert board.p(0).mana_down == [] and set(paid) <= set(board.p(0).trash)
    assert other[0] in board.p(1).trash
    assert z.status == "tapped"
    assert types(ev)[:3] == ["mana_paid", "magic_used", "demon_status"]


# ---------------------------------------------------------------- 魔裝

def test_patra_trashes_equip(board):
    d = board.demon(1, MIZUCHI)
    e = equip(board, d, SHURA, owner=0)
    _, ev = cast(board, PATRA, target=e)
    assert d.equips == [] and e in board.p(0).trash
    assert {"type": "card_trashed", "card": e, "owner": 0, "player": 1, "zone": "equip", "demon": d.uid} in ev


def test_patra_losing_hp_faints_and_scores(board):
    d = board.demon(1, KUDA, damage=40)      # HP 30 + 20
    e = equip(board, d, GENBU_SHELL, owner=1)
    _, ev = cast(board, PATRA, target=e)
    assert board.p(1).battle is None and d.uid in board.p(1).trash and e in board.p(1).trash
    assert board.p(0).score == 2
    assert types(ev)[-2:] == ["demon_fainted", "score_gained"]


def test_patra_no_equips(board):
    board.demon(1, MIZUCHI)
    reject_cast(board, PATRA, "spell.no_effect", target=None)


def test_dekaja_returns_equip_to_owner(board):
    d = board.demon(0, MIZUCHI)
    e = equip(board, d, SHURA, owner=1)
    assert board.g.attack_of(d) == 40
    _, ev = cast(board, DEKAJA, target=e)
    assert e in board.p(1).hand and d.equips == []
    assert board.g.attack_of(d) == 20
    assert {"type": "equip_returned", "card": e, "demon": d.uid, "owner": 1} in ev


def test_mepatra_trashes_all_equips(board):
    a, b = board.demon(0, MIZUCHI), board.demon(1, SEKIRYU)
    e1, e2, e3 = equip(board, a, SHURA), equip(board, b, SHURA, owner=1), equip(board, b, GENBU_SHELL)
    _, ev = cast(board, MEPATRA)
    assert a.equips == b.equips == []
    assert {e1, e3} <= set(board.p(0).trash) and e2 in board.p(1).trash
    assert types(ev).count("card_trashed") == 3


def test_mepatra_no_equips(board):
    board.demon(0, MIZUCHI)
    reject_cast(board, MEPATRA, "spell.no_effect")


# ---------------------------------------------------------------- 仲魔回手牌

def test_makaigate_returns_harmonized_demon(board):
    d = board.demon(1, MIZUCHI, extra=1, damage=10)
    e = equip(board, d, SHURA, owner=0)
    _, ev = cast(board, MAKAIGATE, target=d.uid)
    assert board.p(1).battle is None
    assert set(d.stack) <= set(board.p(1).hand) and e in board.p(0).trash
    assert board.p(0).score == board.p(1).score == 0
    assert {"type": "demon_returned", "player": 1, "demon": d.uid, "cards": d.stack, "trashed": [e]} in ev


def test_deviphone_own_demon_only(board):
    mine = board.demon(0, MIZUCHI, "bench")
    theirs = board.demon(1, MIZUCHI)
    reject_cast(board, DEVIPHONE, "target.invalid", target=theirs.uid)
    board.p(0).hand.clear()
    board.p(0).mana_up.clear()
    cast(board, DEVIPHONE, target=mine.uid)
    assert board.p(0).bench == [] and mine.uid in board.p(0).hand


# ---------------------------------------------------------------- 捨手牌(ルシファー)

def test_lucifer_discards_opponent_hand(board):
    lu = board.demon(0, LUCIFER)
    cards = [board.hand(1, MIZUCHI) for _ in range(5)]
    board.mana(0, *([BLUE] * 5))
    ev = board.do(type="use_magic", demon=lu.uid, target_player=1)
    assert board.p(1).hand == [] and set(cards) <= set(board.p(1).trash)
    assert {"type": "hand_discarded", "player": 1, "cards": cards} in ev
    magic = next(e for e in ev if e["type"] == "magic_used")
    assert magic["target_player"] == 1 and magic["target"] is None


def test_lucifer_empty_hand_and_wrong_field(board):
    lu = board.demon(0, LUCIFER)
    board.mana(0, *([BLUE] * 5))
    board.reject("spell.no_effect", type="use_magic", demon=lu.uid, target_player=1)
    board.hand(1, MIZUCHI)
    board.reject("target.invalid", type="use_magic", demon=lu.uid, target=lu.uid)
    board.reject("target.invalid", type="use_magic", demon=lu.uid)
    board.reject("target.invalid", type="use_magic", demon=lu.uid, target_player=2)


# ---------------------------------------------------------------- ムドラ

def test_mudola_faints_and_scores(board):
    d = board.demon(1, SEKIRYU)
    uid, ev = cast(board, MUDOLA, target=d.uid)
    assert board.p(1).battle is None and board.p(0).score == 4
    assert {"type": "effect_faint", "demon": d.uid, "by": uid, "attribute": "dark"} in ev


def test_mudola_dark_barrier(board):
    board.g.db = dict(board.g.db)                           # 不要改到 load_cards() 的快取
    makara = board.g.db[MAKARA]
    board.g.db["TEST-DARK"] = dataclasses.replace(
        makara, id="TEST-DARK", ability=dataclasses.replace(makara.ability, barrier_attribute="dark"))
    d = board.demon(1, "TEST-DARK")
    uid, ev = cast(board, MUDOLA, target=d.uid)
    assert board.p(1).battle is d and board.p(0).score == 0
    assert {"type": "damage_nullified", "demon": d.uid, "by": uid, "barrier": "dark"} in ev


# ---------------------------------------------------------------- サークルストーン

def test_circle_stone_swaps_opponent(board):
    a, b = board.demon(1, MIZUCHI), board.demon(1, KUDA, "bench", status="tapped", damage=10)
    _, ev = cast(board, CIRCLE, target=b.uid)
    assert board.p(1).battle is b and board.p(1).bench == [a]
    assert b.status == "tapped" and b.damage == 10
    assert {"type": "demon_moved", "player": 1, "demon": b.uid, "zone": "battle", "swapped": a.uid} in ev


def test_circle_stone_needs_battle_demon(board):
    b = board.demon(1, KUDA, "bench")
    a = board.demon(0, MIZUCHI)
    reject_cast(board, CIRCLE, "target.invalid", target=b.uid)
    board.p(0).hand.clear()
    board.p(0).mana_up.clear()
    reject_cast(board, CIRCLE, "target.invalid", target=a.uid)       # 交戰區的仲魔不是對象


# ---------------------------------------------------------------- 以降魔發動攻擊

def test_low_attack_hits_bench_and_ends_turn(board):
    board.demon(0, GINGITSUNE)                 # 攻 40
    board.demon(1, SEKIRYU)                    # 對手交戰區也有仲魔
    target = board.demon(1, KUDA, "bench")     # HP 30
    uid, ev = cast(board, LOWATTACK, target=target.uid)
    t = types(ev)
    assert t[t.index("spell_cast"):t.index("spell_cast") + 2] == ["spell_cast", "attack_declared"]
    assert target.uid in board.p(1).trash and board.p(0).score == 2
    assert uid in board.p(0).trash
    assert "battle_ended" in t and board.st.turn_player == 1


def test_low_attack_counterattack(board):
    me = board.demon(0, MIZUCHI)               # 20/20
    target = board.demon(1, SEKIRYU, "bench")  # 40/50
    _, ev = cast(board, LOWATTACK, target=target.uid)
    assert target.damage == 20
    assert "counterattack" in types(ev)
    assert me.uid in board.p(0).trash and board.p(1).score == 2


def test_low_attack_needs_ready_attacker(board):
    board.demon(0, GINGITSUNE, status="tapped")
    target = board.demon(1, KUDA, "bench")
    reject_cast(board, LOWATTACK, "spell.no_effect", target=target.uid)


def test_low_attack_only_bench(board):
    board.demon(0, GINGITSUNE)
    d = board.demon(1, KUDA)
    reject_cast(board, LOWATTACK, "target.invalid", target=d.uid)


def test_chaos_break_bench_attacks_battle(board):
    attacker = board.demon(0, GINGITSUNE, "bench")
    defender = board.demon(1, SEKIRYU)
    _, ev = cast(board, CHAOS, target=attacker.uid)
    declared = next(e for e in ev if e["type"] == "attack_declared")
    assert declared["attacker"] == attacker.uid and declared["target"] == defender.uid
    assert defender.damage == 40 and attacker.damage == 40
    assert attacker.uid in board.p(0).trash               # 反擊 40 打倒 HP 40
    assert board.st.turn_player == 1


def test_chaos_break_needs_attack_target(board):
    attacker = board.demon(0, GINGITSUNE, "bench")
    b1, b2 = board.demon(1, MIZUCHI, "bench"), board.demon(1, KUDA, "bench")
    reject_cast(board, CHAOS, "attack.target", target=attacker.uid)
    board.p(0).hand.clear()
    board.p(0).mana_up.clear()
    cast(board, CHAOS, target=attacker.uid, attack_target=b2.uid)
    assert b2.uid in board.p(1).trash and board.p(1).bench == [b1]


def test_chaos_break_direct_attack(board):
    attacker = board.demon(0, SEKIRYU, "bench")
    cast(board, CHAOS, target=attacker.uid)
    assert board.p(0).score == 4


def test_chaos_break_rejects(board):
    tapped = board.demon(0, GINGITSUNE, "bench", status="tapped")
    battle = board.demon(0, MIZUCHI)
    reject_cast(board, CHAOS, "target.invalid", target=tapped.uid)
    board.p(0).hand.clear()
    board.p(0).mana_up.clear()
    reject_cast(board, CHAOS, "target.invalid", target=battle.uid)


def test_attack_spell_win_stops(board):
    board.p(0).score = 18
    attacker = board.demon(0, SEKIRYU, "bench")
    _, ev = cast(board, CHAOS, target=attacker.uid)
    assert board.st.winner == 0
    assert types(ev)[-2:] == ["battle_ended", "game_over"] and "turn_ended" not in types(ev)


def test_attack_spell_in_trash_before_battle(board, monkeypatch):
    from devil.engine import engine
    attacker = board.demon(0, GINGITSUNE, "bench")
    board.demon(1, SEKIRYU)
    seen = []
    real = engine.FRAMES["battle"]
    monkeypatch.setitem(engine.FRAMES, "battle",
                        lambda g, *a: (seen.append(list(g.state.players[0].trash)), real(g, *a)))
    uid, _ = cast(board, CHAOS, target=attacker.uid)
    assert uid in seen[0]                                   # 戰鬥開始時已在墓地
    assert board.p(0).trash.count(uid) == 1


def test_attack_target_rejected_for_other_spells(board):
    d = board.demon(1, MIZUCHI)
    reject_cast(board, MAKAIGATE, "target.invalid", target=d.uid, attack_target=d.uid)


# ---------------------------------------------------------------- legal_commands

def test_legal_commands_new_target_kinds(board):
    from devil.engine import legal_commands
    board.demon(0, GINGITSUNE, "bench")
    board.demon(1, MIZUCHI, "bench")
    board.demon(1, KUDA, "bench")
    red, blue = board.mana(1, RED, BLUE)
    board.mana(0, *([BLUE] * 6))
    hand = {cid: board.hand(0, cid) for cid in (SABAKI, GAIA, PATRA, CHAOS, MARAGI, CIRCLE)}
    board.hand(1, MIZUCHI)
    cmds = [c for c in legal_commands(board.g) if c["type"] == "cast_spell"]

    def of(cid):
        return [{k: v for k, v in c.items() if k not in ("type", "card", "player")}
                for c in cmds if c["card"] == hand[cid]]

    mine = board.p(0).mana_up
    assert sorted(x["target"] for x in of(SABAKI)) == sorted(mine + [red, blue])
    assert of(GAIA) == [{"target": red}]
    assert of(PATRA) == []
    assert of(MARAGI) == [{}]
    assert of(CIRCLE) == []                                  # 沒有一方的交戰區有仲魔
    assert len(of(CHAOS)) == 2 and all("attack_target" in x for x in of(CHAOS))
