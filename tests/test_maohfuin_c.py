"""card-effects / game-engine:真王封印第三批 23 張(先制反擊、擲骰後的回應、不受傷害、數值互換、對付封魔的降魔、14 張封魔)。"""
import re

import pytest

from conftest import BLUE, COIN, RED, types

from devil.api.autoplay import default_command
from devil.api.views import filter_events, snapshot
from devil.cards import load_cards
from devil.engine import legal_commands
from devil.engine.effects import FINISHERS, MAGIC, SPELLS
from devil.engine.effects.registry import SEAL_PROOF, SWAP_EQUIPS, TURN_START
from devil.engine.hints import forecast_attacks
from devil.engine.state import ASLEEP, READY, TAPPED

DEMOGORGON, POWER, PAIMON, SCYLLA, GARM, ARCHE = "SD-003", "SD-004", "SD-013", "SD-014", "SD-018", "SC-011"
DETECTOR, GENOME, SCALES = "SD-038", "SD-039", "SC-033"
KING, HOLY_BARRIER, SHADOW, MARBLE, ELIUSNIR, ERUPTION, QUICK, DEKUNDA = (f"SD-0{n}" for n in range(51, 59))
WATER_WALL, ACID, RUINED, PALACE, GATE, MAMMON = (f"SC-0{n}" for n in range(37, 43))

MIZUCHI, SEKIRYU, RUKH = "FD-053", "FD-064", "SD-025"           # 水 20/20、熱 40/50、聖 10/40
ONIBI, OTOHIME, FENRIR, FRANKEN, ABADDON, ONI = "SD-021", "SD-022", "FD-009", "FD-040", "FD-020", "FC-003"
GANESHA, FROST, ANKOU = "SD-011", "SD-000", "FD-006"
OFUDA, ICE, SMOKE, GUARD_CAP, TENCHU, SLEEP, ATTACK_CAP, MAKAFUJI = (
    "FD-154", "FD-158", "FD-160", "FD-159", "FD-157", "FC-041", "FC-042", "FD-155")
SHURA_SWORD, NECROMA, JIBAKU, RAGNAROK = "FD-146", "FD-140", "FC-027", "SD-026"
DB = load_cards()


def of(events, type_):
    return [e for e in events if e["type"] == type_]


def by_attr(attribute, *, hp=20, plain=True):
    """指定屬性、沒有特殊能力、HP 至少 hp 的仲魔。"""
    return next(c.id for c in DB.values() if c.type == "demon" and c.attribute == attribute and c.hp >= hp
                and c.attack >= 10 and (c.ability is None and not c.effect_ja or not plain))


def cast(board, card_id, player=0, **fields):
    board.mana(player, *([BLUE] * 6), *([RED] * 3))
    uid = board.hand(player, card_id)
    return uid, board.do(type="cast_spell", card=uid, **fields)


def seal_at(board, trigger, **sel):
    """等待玩家 1 的封魔,時機是 trigger,翻開。"""
    assert board.pending["kind"] == "seal" and board.pending["player"] == 1 and board.pending["trigger"] == trigger
    return board.choose(use=True, **sel)


# ---------------------------------------------------------------- 登記與效果文一致

def test_registries_match_card_text():
    first = {c.id for c in DB.values() if c.type == "demon" and "攻撃より先に反撃出来る" in (c.effect_ja or "")}
    assert first == {i for i, f in FINISHERS.items() if getattr(f, "first_strike", False)} == {POWER, PAIMON, GARM}
    assert SEAL_PROOF == {c.id for c in DB.values() if c.effect_ja == "封魔によるダメージを無効にする。"} == {DEMOGORGON, SCYLLA, ARCHE}
    assert SWAP_EQUIPS == {c.id for c in DB.values() if "数値が入れ替わる" in (c.effect_ja or "")} == {SCALES}
    assert {i for i, e in SPELLS.items() if e.no_response} == {
        c.id for c in DB.values() if "割り込む事が出来ない" in (c.effect_ja or "")} == {GENOME}


# ---------------------------------------------------------------- 先制反擊

@pytest.mark.parametrize("card_id", (POWER, PAIMON, GARM))
def test_first_strike_kills_attacker(board, card_id):
    a = board.demon(0, MIZUCHI, damage=10)
    d = board.demon(1, card_id)
    ev = board.do(type="attack")
    t = types(ev)
    assert t.index("counterattack") < t.index("damage_dealt") < t.index("demon_fainted")
    assert of(ev, "counterattack")[0]["first"] is True and of(ev, "finisher_used")[0]["demon"] == d.uid
    assert len(of(ev, "damage_dealt")) == 1 and d.damage == 0 and board.g.find_demon(a.uid) is None
    assert board.p(1).score == 2 and board.p(0).score == 0 and board.st.turn_player == 1


def test_first_strike_attacker_survives(board):
    a, d = board.demon(0, SEKIRYU), board.demon(1, GARM)
    ev = board.do(type="attack")
    assert [(e["demon"], e["amount"]) for e in of(ev, "damage_dealt")] == [(a.uid, 10), (d.uid, 40)]
    assert len(of(ev, "counterattack")) == 1 and board.g.find_demon(d.uid) is None
    assert a.damage == 10 and board.p(0).score == 1


def test_first_strike_only_once_when_both_survive(board):
    a, d = board.demon(0, RUKH), board.demon(1, POWER)
    ev = board.do(type="attack")
    assert len(of(ev, "counterattack")) == 1 and (a.damage, d.damage) == (30, 10)


def test_garm_attacking_garm(board):
    a, d = board.demon(0, GARM), board.demon(1, GARM)
    ev = board.do(type="attack")
    assert board.g.find_demon(a.uid) is None and d.damage == 0
    assert [e["demon"] for e in of(ev, "finisher_used")] == [d.uid]


def test_first_strike_not_against_no_counter(board):
    board.demon(0, ABADDON)
    d = board.demon(1, GARM)
    ev = board.do(type="attack")
    assert "counterattack" not in types(ev) and board.g.find_demon(d.uid) is None


@pytest.mark.parametrize("status", (TAPPED, ASLEEP))
def test_first_strike_needs_ready(board, status):
    board.demon(0, MIZUCHI)
    board.demon(1, GARM, status=status)
    assert "counterattack" not in types(board.do(type="attack"))


def test_first_strike_stops_attackers_finisher_prompt(board):
    """オニ:先制反擊打倒牠時,不問次數。"""
    board.demon(0, ONI, damage=DB[ONI].hp - 10)
    board.demon(1, GARM)
    ev = board.do(type="attack")
    assert board.st.turn_player == 1 and board.pending is None and "finisher_used" in types(ev)
    assert len(of(ev, "finisher_used")) == 1


def test_window_between_first_strike_and_attack(board):
    a, d = board.demon(0, SEKIRYU), board.demon(1, GARM)
    board.seal(1, SLEEP)
    board.do(type="attack")
    board.choose(use=False)
    assert board.pending["trigger"] == "counter" and a.damage == 10 and d.damage == 0
    ev = board.choose(use=True, target=a.uid)
    assert of(ev, "attack_stopped")[0]["demon"] == a.uid and "counterattack" not in types(ev)
    assert d.damage == 0 and board.st.turn_player == 1


def test_smoke_after_first_strike(board):
    a, d = board.demon(0, SEKIRYU), board.demon(1, GARM)
    board.seal(1, SMOKE)
    board.do(type="attack")
    board.choose(use=False)
    assert board.d(a.uid).damage == 10
    board.choose(use=True)
    assert board.d(a.uid).damage == 0 and board.d(d.uid).damage == 0 and board.st.turn_player == 1


def test_attacker_asleep_counter_once(board):
    a, d = board.demon(0, SEKIRYU), board.demon(1, GARM)
    board.seal(1, SLEEP)
    board.do(type="attack")
    ev = board.choose(use=True, target=a.uid)
    assert len(of(ev, "counterattack")) == 1 and a.damage == 10 and d.damage == 0
    assert "finisher_used" not in types(ev)


def test_forecast_first_strike(board):
    board.demon(0, MIZUCHI, damage=10)
    board.demon(1, GARM)
    f, = forecast_attacks(board.g)
    assert f["damage"] == [0, 0] and f["own_faints"] == "yes" and f["counter"] == "yes" and f["faints"] == "no"


def test_quick_buster(board):
    a, d = board.demon(0, GARM), board.demon(1, MIZUCHI)
    board.seal(1, QUICK)
    board.do(type="attack")
    ev = seal_at(board, "attack", target=d.uid)
    assert of(ev, "demon_granted")[0] == {"type": "demon_granted", "player": 1, "demon": d.uid, "what": "first_strike",
                                          "by": of(ev, "demon_granted")[0]["by"]}
    assert of(ev, "counterattack")[0]["first"] is True and board.g.find_demon(a.uid) is None and d.damage == 0
    assert d.mods == []                                         # 回合結束就沒有了


def test_quick_buster_before_the_attack_and_no_counter(board):
    """先在別的行動的回應翻開也有效;攻擊方不會被反擊時沒有作用。"""
    board.demon(0, ABADDON)
    d = board.demon(1, RUKH)
    board.seal(1, QUICK)
    board.do(type="place_source", card=board.hand(0, RED))
    seal_at(board, "source", target=d.uid)
    assert "counterattack" not in types(board.do(type="attack")) and d.damage == DB[ABADDON].attack


def test_quick_buster_not_after_the_attack(board):
    board.demon(0, RUKH)
    board.demon(1, RUKH)
    board.seal(1, QUICK)
    board.do(type="attack")
    board.choose(use=False)
    assert board.pending is None and board.st.turn_player == 1


# ---------------------------------------------------------------- 不受封魔的傷害

@pytest.mark.parametrize("card_id", (DEMOGORGON, SCYLLA, ARCHE))
def test_seal_proof(board, card_id):
    a = board.demon(0, card_id)
    uid = board.seal(1, ICE)
    board.do(type="place_source", card=board.hand(0, RED))
    ev = seal_at(board, "source", target=a.uid)
    assert of(ev, "damage_nullified")[0]["reason"] == "seal_proof" and a.damage == 0 and uid in board.p(1).trash


def test_seal_proof_against_faint_by_damage(board):
    a = board.demon(0, SCYLLA)
    board.seal(1, TENCHU)
    board.dice(1)
    board.do(type="place_source", card=board.hand(0, RED))
    ev = seal_at(board, "source")
    assert of(ev, "damage_nullified")[0]["reason"] == "seal_proof" and board.g.find_demon(a.uid)


def test_seal_proof_not_against_others(board):
    """沒寫「ダメージ」的封魔、戰鬥、降魔都照常。"""
    a = board.demon(0, SCYLLA)
    board.seal(1, SLEEP)
    board.do(type="place_source", card=board.hand(0, RED))
    seal_at(board, "source", target=a.uid)
    assert a.status == ASLEEP
    b = board.demon(1, SCYLLA)
    a.status = READY
    board.do(type="attack")
    assert b.damage == 20


def test_arche_faints_by_light_palace(board):
    a = board.demon(0, ARCHE)
    board.demon(1, MIZUCHI)
    board.seal(1, PALACE)
    board.do(type="attack")
    ev = seal_at(board, "attack")
    assert "battle_cancelled" in types(ev) and board.g.find_demon(a.uid) is None and board.p(1).score == 1


def test_seal_proof_looks_at_top_card(board):
    a = board.demon(0, SCYLLA, extra=1)
    board.seal(1, ICE)
    board.do(type="place_source", card=board.hand(0, RED))
    seal_at(board, "source", target=a.uid)
    assert a.damage == 0


# ---------------------------------------------------------------- 送走蓋著的封魔

def test_detector(board):
    s = board.seal(1, ICE)
    uid, ev = cast(board, DETECTOR, target_player=1)
    e = of(ev, "card_trashed")[0]
    assert (e["card"], e["zone"], e["player"]) == (s, "seal", 1)
    assert board.p(1).seal is None and s in board.p(1).trash and uid in board.p(0).trash


def test_detector_own_and_bluff(board):
    """自己的、不是封魔的卡也可以。"""
    s = board.seal(0, MIZUCHI)
    cast(board, DETECTOR, target_player=0)
    assert board.p(0).seal is None and s in board.p(0).trash


@pytest.mark.parametrize("card_id", (DETECTOR, GENOME))
def test_detector_needs_a_seal(board, card_id):
    board.mana(0, BLUE, BLUE)
    uid = board.hand(0, card_id)
    board.reject("spell.no_effect", type="cast_spell", card=uid, target_player=1)
    board.seal(1, ICE)
    board.reject("target.invalid", type="cast_spell", card=uid, target_player=0)
    assert [c["target_player"] for c in legal_commands(board.g) if c["type"] == "cast_spell"] == [1]


def test_detector_answered_by_the_seal(board):
    """被指定的封魔在回應中翻開:照常結算;自己也蓋著時可以改選或放棄。"""
    a = board.demon(0, RUKH)
    board.seal(1, ICE)
    uid, _ = cast(board, DETECTOR, target_player=1)
    ev = seal_at(board, "spell", target=a.uid)
    assert a.damage == 30 and "effect_fizzled" in types(ev) and uid in board.p(0).trash
    board.seal(1, ICE)
    mine = board.seal(0, MIZUCHI)
    b = board.demon(1, RUKH)
    cast(board, DETECTOR, target_player=1)
    seal_at(board, "spell", target=b.uid)
    assert board.pending["kind"] == "retarget" and board.pending["player"] == 0
    board.choose(use=False)
    assert board.p(0).seal == mine


def test_genome_cannot_be_answered(board):
    s = board.seal(1, MAKAFUJI)
    board.st.seal_ask_always = True
    _, ev = cast(board, GENOME, target_player=1)
    assert board.pending is None and of(ev, "card_trashed")[0]["card"] == s and "spell_nullified" not in types(ev)
    s = board.seal(1, MAKAFUJI)
    uid, _ = cast(board, DETECTOR, target_player=1)            # 對照:魔力探知機可以被マカフージ擋下
    ev = seal_at(board, "spell")
    assert "spell_nullified" in types(ev) and uid in board.p(0).trash


# ---------------------------------------------------------------- 死者の天秤

def equip(board, card_id, target, player=0):
    board.mana(player, *([BLUE] * 4), *([RED] * 3))
    uid = board.hand(player, card_id)
    return uid, board.do(type="equip", card=uid, target=target.uid)


def test_scales_faint_opponent(board):
    d = board.demon(1, OTOHIME, damage=10)
    _, ev = equip(board, SCALES, d)
    assert "demon_fainted" in types(ev) and board.p(0).score == 1


def test_scales_with_other_equips_and_finisher(board):
    d = board.demon(0, FENRIR)
    equip(board, SHURA_SWORD, d)
    equip(board, SCALES, d)
    assert (board.g.attack_of(d), board.g.hp_of(d)) == (40, 20)
    foe = board.demon(1, SEKIRYU)
    foe.damage = 0
    board.dice(6)
    ev = board.do(type="attack")
    assert of(ev, "damage_dealt")[0]["amount"] == 100


def test_scales_order_does_not_matter_and_two_cancel(board):
    d = board.demon(0, SEKIRYU)
    equip(board, SCALES, d)
    assert (board.g.attack_of(d), board.g.hp_of(d)) == (50, 40)
    equip(board, SHURA_SWORD, d)
    assert (board.g.attack_of(d), board.g.hp_of(d)) == (50, 60)
    equip(board, SCALES, d)
    assert (board.g.attack_of(d), board.g.hp_of(d)) == (60, 50)


def test_scales_do_not_swap_turn_mods(board):
    d = board.demon(0, SEKIRYU)
    equip(board, SCALES, d)
    board.seal(1, ATTACK_CAP)
    board.do(type="place_source", card=board.hand(0, RED))
    seal_at(board, "source", target=d.uid)
    assert (board.g.attack_of(d), board.g.hp_of(d)) == (110, 40)
    board.st.lands.append("heat")
    assert (board.g.attack_of(d), board.g.hp_of(d)) == (130, 40)


def test_scales_on_zero_attack_faints(board):
    d = board.demon(1, FENRIR)
    _, ev = equip(board, SCALES, d)
    assert "demon_fainted" in types(ev) and board.p(0).score == DB[FENRIR].score


def test_scales_removed_rechecks(board):
    """取下後 HP 變回來,傷害太多就氣絕。"""
    d = board.demon(1, SEKIRYU)
    equip(board, SCALES, d)
    d.equips.append(board.new(1, SHURA_SWORD))                 # HP 60
    d.damage = 55
    assert board.g.hp_of(d) == 60
    worn = next(u for u in d.equips if board.g.cards[u].card_id == SCALES)
    spell = next(i for i, e in SPELLS.items() if e.target.name == "ANY_EQUIP")
    _, ev = cast(board, spell, target=worn)
    assert board.g.find_demon(d.uid) is None or worn not in d.equips
    assert "demon_fainted" in types(ev)


# ---------------------------------------------------------------- ホーリーバリア

def test_holy_barrier_in_battle(board):
    a, d = board.demon(0, SEKIRYU), board.demon(1, RUKH)
    board.seal(1, HOLY_BARRIER)
    board.do(type="attack")
    ev = seal_at(board, "attack", target=d.uid)
    assert of(ev, "damage_nullified")[0] == {"type": "damage_nullified", "demon": d.uid, "by": a.uid, "reason": "guard"}
    assert d.damage == 0 and a.damage == 10                    # 照常反擊
    assert not board.g.guarded(d)                              # 回合結束就沒有了


def test_holy_barrier_targets_holy_only(board):
    board.demon(0, SEKIRYU)
    board.demon(1, MIZUCHI)
    board.seal(1, HOLY_BARRIER)
    board.do(type="place_source", card=board.hand(0, RED))
    assert board.pending is None
    h = board.demon(0, RUKH, "bench")
    board.p(0).source_placed = False
    board.do(type="place_source", card=board.hand(0, RED))
    assert board.pending["selections"] == [{"target": h.uid}]      # 對手的聖仲魔也可以


def test_holy_barrier_against_spell_damage_and_jibaku(board):
    own, d = board.demon(0, MIZUCHI), board.demon(1, RUKH)
    d.mods.append({"guard": True, "until": "turn"})
    _, ev = cast(board, "FD-093")                              # 甲斐 刹那:沒有屬性的傷害
    while board.pending:
        ev += board.choose(target=d.uid)
    assert of(ev, "damage_nullified")[0]["reason"] == "guard" and d.damage == 0
    _, ev = cast(board, JIBAKU, target=d.uid)
    assert board.g.find_demon(d.uid) is None and board.g.find_demon(own.uid) is None


def test_holy_barrier_still_lets_frost_mill(board):
    a = board.demon(0, FROST)
    d = board.demon(1, RUKH)
    board.mana(0, *([BLUE] * 3))
    board.seal(1, HOLY_BARRIER)
    board.do(type="use_magic", demon=a.uid, target=d.uid)
    seal_at(board, "magic", target=d.uid)
    n = len(board.p(0).deck)
    board.choose(count=3)
    ev = board.choose(count=0)
    assert len(board.p(0).deck) == n - 3 and d.damage == 0 and "damage_nullified" in types(ev)


def test_snapshot_guard(board):
    d = board.demon(1, RUKH)
    d.mods.append({"guard": True, "until": "turn"})
    for viewer in (0, 1, "all"):
        assert snapshot(board.g, viewer)["players"][1]["battle"]["guard"] is True
    board.do(type="end_turn")
    assert snapshot(board.g, 0)["players"][1]["battle"]["guard"] is False


# ---------------------------------------------------------------- 攻擊時的封魔

def attacked(board, seal, attribute, defender=MIZUCHI, **kw):
    a = board.demon(0, by_attr(attribute), **kw)
    d = board.demon(1, defender) if defender else None
    uid = board.seal(1, seal)
    board.do(type="attack")
    return a, d, uid


def test_shadow_break(board):
    a, d, _ = attacked(board, SHADOW, "heat", ARCHE)
    ev = seal_at(board, "attack")
    assert "battle_cancelled" in types(ev) and board.g.find_demon(a.uid) is None and d.damage == 0
    assert board.p(1).score == 0 and board.st.turn_player == 1


def test_shadow_break_barrier_and_seal_proof(board):
    barrier = next(c.id for c in DB.values() if c.ability and c.ability.barrier_attribute == "dark")
    a = board.demon(0, barrier)
    board.demon(1, DEMOGORGON)
    board.seal(1, SHADOW)
    board.do(type="attack")
    ev = seal_at(board, "attack")
    assert of(ev, "damage_nullified")[0]["barrier"] == "dark" and "damage_dealt" in types(ev)
    assert board.g.find_demon(a.uid) or board.p(1).score


@pytest.mark.parametrize("seal,attacker,defender", [
    (SHADOW, "heat", MIZUCHI), (ELIUSNIR, "heat", ARCHE), (WATER_WALL, "wind", MIZUCHI), (ACID, "heat", MIZUCHI),
    (RUINED, "heat", MIZUCHI), (PALACE, "heat", MIZUCHI), (GATE, "heat", MIZUCHI),
    (SHADOW, "heat", None), (ELIUSNIR, "heat", None)])
def test_attack_seal_wrong_attribute(board, seal, attacker, defender):
    board.mana(0, RED)
    attacked(board, seal, attacker, defender)
    assert board.pending is None


@pytest.mark.parametrize("seal", (SHADOW, ELIUSNIR, WATER_WALL, ACID, RUINED, PALACE, GATE, KING))
def test_attack_seals_not_for_spells(board, seal):
    board.mana(0, RED)
    board.demon(0, SEKIRYU)
    board.demon(1, ARCHE)
    board.hand(1, MIZUCHI)
    board.seal(1, seal)
    board.do(type="place_source", card=board.hand(0, RED))
    assert board.pending is None
    board.do(type="end_turn")
    assert board.pending is None


def test_attack_seals_only_at_the_declaration(board):
    board.demon(0, RUKH)
    board.demon(1, RUKH)
    board.seal(1, GATE)
    board.do(type="attack")
    board.choose(use=False)
    assert board.pending is None and board.st.turn_player == 1


def test_eliusnir(board):
    """疊放的卡全部放回牌堆,最上面的在最上面;魔裝進墓地;【結界水】擋不住;沒有人得點。"""
    barrier = next(c.id for c in DB.values() if c.ability and c.ability.barrier_attribute == "water")
    a = board.demon(0, barrier, extra=1)
    worn = board.new(0, SHURA_SWORD)
    a.equips.append(worn)
    board.demon(1, MIZUCHI)
    board.seal(1, ELIUSNIR)
    board.do(type="attack")
    ev = seal_at(board, "attack")
    assert board.p(0).deck[:2] == [a.stack[1], a.stack[0]] and worn in board.p(0).trash
    e = of(ev, "demon_to_deck")[0]
    assert (e["cards"], e["trashed"], e["player"]) == (a.stack, [worn], 0)
    assert len([x for x in of(ev, "card_drawn") if x["player"] == 1][:1]) == 1 and board.p(1).score == 0
    assert "battle_cancelled" in types(ev)
    for viewer in (0, 1):
        assert of(filter_events(ev, viewer), "demon_to_deck") == [e]


def test_dark_gate_returns_to_owner(board):
    """交涉來的仲魔放回所有者(翻開的玩家)的牌堆;接著抽 2 張就抽到牠。"""
    a = board.demon(0, RUKH)
    board.p(0).battle = None
    mine = board.new(1, RUKH)
    from devil.engine import Demon
    board.p(0).battle = Demon(uid=mine, stack=[mine])
    board.demon(1, MIZUCHI)
    board.seal(1, GATE)
    board.do(type="attack")
    seal_at(board, "attack")
    assert mine in board.p(1).hand and a.uid not in board.p(0).deck


def test_gate_is_not_the_trash_for_ganesha(board):
    """放回牌堆不是進墓地,ガネーシャ不問;被送墓時要問。"""
    board.hand(0, MIZUCHI)
    a = board.demon(0, GANESHA)
    board.demon(1, MIZUCHI)
    board.seal(1, ELIUSNIR)
    board.do(type="attack")
    seal_at(board, "attack")
    assert board.pending is None and board.p(0).deck[0] == a.uid


def test_water_wall_asks_ganesha(board):
    board.hand(0, MIZUCHI)
    a = board.demon(0, GANESHA)
    board.demon(1, MIZUCHI)
    board.seal(1, WATER_WALL)
    board.do(type="attack")
    ev = seal_at(board, "attack")
    assert of(ev, "demon_trashed")[0]["reason"] == "seal" and board.pending["reason"] == "salvage"
    board.choose(cards=[])
    assert board.p(1).score == 0 and a.uid in board.p(0).trash and board.st.turn_player == 1


def test_water_wall_direct_attack(board):
    a, _, _ = attacked(board, WATER_WALL, "heat", None)
    seal_at(board, "attack")
    assert a.uid in board.p(0).trash and board.p(0).score == 0 and board.st.turn_player == 1


def test_ruined_struggle(board):
    a, d, _ = attacked(board, RUINED, "wind", extra=1)
    hand = len(board.p(1).hand)
    ev = seal_at(board, "attack")
    assert set(a.stack) <= set(board.p(0).hand) and d.damage == 0 and "demon_returned" in types(ev)
    assert len(board.p(1).hand) == hand + 2 + 1                # 效果 2 張,接著自己的回合抽 1 張


@pytest.mark.parametrize("count", (1, 2))
def test_acid_rain(board, count):
    up = board.mana(0, RED, BLUE)
    down = board.mana(0, COIN, down=True)
    a, d, _ = attacked(board, ACID, "water", RUKH)
    seal_at(board, "attack")
    p = board.pending
    assert p["player"] == 1 and p["reason"] == "drain_sources" and (p["min"], p["max"]) == (1, 2)
    assert sorted(p["candidates"]) == sorted(up + down)
    assert len(default_command(board.g)["cards"]) == 1         # 逾時代打:最少張數
    picks = ([down[0], up[1]])[:count]
    ev = board.choose(cards=picks)
    assert [e["card"] for e in of(ev, "card_trashed")] == picks and set(picks) <= set(board.p(0).trash)
    assert d.damage == board.g.attack_of(a)                    # 戰鬥照常


def test_acid_rain_one_or_no_source(board):
    u, = board.mana(0, RED)
    attacked(board, ACID, "water", RUKH)
    seal_at(board, "attack")
    assert u in board.p(0).trash and board.st.turn_player == 1


def test_acid_rain_needs_sources(board):
    attacked(board, ACID, "water", RUKH)
    assert board.pending is None


def test_king_riser(board):
    board.demon(0, SEKIRYU)
    m = board.hand(1, MIZUCHI)
    for _ in range(2):
        board.demon(1, RUKH, "bench")
    board.demon(1, RUKH)
    board.seal(1, KING)
    board.do(type="attack")
    seal_at(board, "attack")
    ev = board.choose(cards=[m])
    # ミズチ(20/20)被熱 40 打倒,攻擊方照常得點
    assert of(ev, "demon_summoned")[0]["temp"] is True and "demon_fainted" in types(ev) and board.p(0).score == 2


def test_king_riser_bonus_and_leaves(board):
    a = board.demon(0, MIZUCHI)
    m = board.hand(1, RUKH)
    board.seal(1, KING)
    board.do(type="attack")                                    # 場上沒有仲魔也可以用(官方 Q&A)
    seal_at(board, "attack")
    ev = board.choose(cards=[m])
    assert board.g.find_demon(a.uid) is None and [e["amount"] for e in of(ev, "damage_dealt")] == [20, 70]
    assert m in board.p(1).trash and board.p(0).score == 0 and board.p(1).score == 2


# ---------------------------------------------------------------- 抽牌的封魔、デクンダ

def test_marble_land(board):
    d = board.demon(1, by_attr("wind"))
    hp = DB[board.g.cards[d.uid].card_id].hp
    board.demon(0, SEKIRYU)
    d.damage = hp - 10
    board.seal(1, MARBLE)
    board.do(type="place_source", card=board.hand(0, RED))
    assert board.pending["selections"] == [{"target": d.uid}]
    ev = seal_at(board, "source", target=d.uid)
    assert board.g.hp_of(d) == hp + 30 and len(of(ev, "card_drawn")) == 1
    d.damage = hp + 10
    board.do(type="end_turn")
    assert board.g.find_demon(d.uid) is None and board.p(0).score == 0


def test_eruption_draws_even_if_it_faints(board):
    board.demon(0, SEKIRYU)
    d = board.demon(1, ONIBI)
    board.seal(1, ERUPTION)
    board.do(type="attack")
    n = len(board.p(1).hand)
    ev = seal_at(board, "attack", target=d.uid)
    assert of(ev, "stat_modified")[0]["attack"] == 60 and board.g.find_demon(d.uid) is None
    assert len(board.p(1).hand) == n + 2                       # 效果 1 張,接著自己的回合 1 張


def test_dekunda(board):
    d = board.demon(0, MIZUCHI)
    board.demon(0, RUKH, "bench")
    s = board.seal(1, DEKUNDA)
    uid, _ = equip(board, SHURA_SWORD, d)
    ev = seal_at(board, "equip")
    assert uid in board.p(0).trash and d.equips == [] and s in board.p(1).trash and board.pending is None
    assert len(of(ev, "card_drawn")) == 1 and "demon_equipped" not in types(ev)
    board.seal(1, DEKUNDA)                                     # 不是魔裝就不能用
    cast(board, "FD-093")
    assert board.pending["kind"] == "demon"                    # 甲斐 刹那選對象,不是封魔的詢問


def test_dekunda_against_necroma(board):
    board.mana(0, *([BLUE] * 6), *([RED] * 3))
    corpse = board.trash(0, MIZUCHI)
    board.seal(1, DEKUNDA)
    uid = board.hand(0, NECROMA)
    cmd = next(c for c in legal_commands(board.g) if c["type"] == "equip" and c["card"] == uid)
    board.do(**cmd)
    seal_at(board, "equip")
    assert corpse in board.p(0).trash and uid in board.p(0).trash and board.p(0).demons() == []


# ---------------------------------------------------------------- マモンの要求

def values(events):
    return [e["value"] for e in of(events, "dice_rolled")]


def test_mammon_rerolls_a_success(board):
    s = board.seal(1, MAMMON)
    board.dice(1, 4)
    uid, ev = cast(board, RAGNAROK)
    assert values(ev) == [1] and board.pending["trigger"] == "dice" and board.pending["info"]["value"] == 1
    ev = seal_at(board, "dice")
    assert values(ev) == [4] and of(ev, "dice_rolled")[0]["reroll"] is True and of(ev, "dice_rolled")[0]["player"] == 0
    assert board.p(0).score == 0 and {uid} <= set(board.p(0).trash) and s in board.p(1).trash
    assert board.st.dice is None


def test_mammon_decline(board):
    board.seal(1, MAMMON)
    board.dice(1)
    cast(board, RAGNAROK)
    ev = board.choose(use=False)
    assert values(ev) == [] and board.p(0).score == 20 and board.p(1).seal is not None


def test_mammon_on_finisher(board):
    board.demon(0, FENRIR)
    d = board.demon(1, SEKIRYU)
    board.seal(1, MAMMON)
    board.dice(6, 1)
    board.do(type="attack")
    assert board.pending["trigger"] == "dice"
    seal_at(board, "dice")
    assert d.damage == 10


def test_mammon_on_own_counter(board):
    a = board.demon(0, SEKIRYU)
    d = board.demon(1, FRANKEN)
    d.mods.append({"hp": 50, "until": "turn"})
    board.seal(1, MAMMON)
    board.dice(2, 3)
    board.do(type="attack")
    ev = seal_at(board, "dice")
    assert of(ev, "stat_modified")[0]["attack"] == 20 and board.g.find_demon(a.uid) is None


def test_mammon_not_at_turn_start(board):
    """對手回合開始的骰子不能回應。"""
    board.demon(1, ANKOU)
    board.seal(0, MAMMON)
    board.st.seal_ask_always = False
    board.dice(1)
    ev = board.do(type="end_turn")
    assert values(ev) == [1] and board.pending is None and board.st.turn_player == 1


def test_seal_dice_open_no_window(board):
    """封魔不能回應封魔:天誅殺的骰子後面沒有時機。"""
    a = board.demon(0, MIZUCHI)
    board.seal(1, TENCHU)
    board.st.seal_ask_always = True
    board.dice(1)
    board.do(type="place_source", card=board.hand(0, RED))
    seal_at(board, "source")
    assert board.pending is None and board.g.find_demon(a.uid) is None


def test_ask_always_after_the_roll(board):
    board.demon(0, MIZUCHI)
    board.seal(1, ICE)
    board.st.seal_ask_always = True
    board.dice(5)
    cast(board, RAGNAROK)
    assert board.pending["trigger"] == "spell"
    board.choose(use=False)
    assert board.pending["trigger"] == "dice" and board.pending["selections"] == []
    assert legal_commands(board.g) == [{"use": False, "type": "choose", "player": 1}]
    board.choose(use=False)
    assert board.pending is None


ROLLERS = sorted(c.id for c in DB.values() if re.search("ダイスを振", c.effect_ja or "") and c.type != "seal"
                 and c.id not in TURN_START)


@pytest.mark.parametrize("card_id", ROLLERS)
def test_every_roll_can_be_rerolled(board, card_id):
    """除了回合開始與封魔,每張會擲骰的卡都能在擲骰後重擲,而且用的是新的點數。"""
    card = DB[card_id]
    board.mana(0, *([BLUE] * 9), *([RED] * 9))
    board.seal(1, MAMMON)
    board.dice(1, 6, 6, 6)
    for p in (0, 1):
        board.demon(p, MIZUCHI, "bench", damage=10)
    board.demon(1, SEKIRYU, damage=10)
    if card.type == "demon":
        board.demon(0, card_id)
        cmd = {"type": "attack"} if card_id in FINISHERS else {"type": "use_magic", "demon": board.p(0).battle.uid}
        assert card_id in FINISHERS or card_id in MAGIC
    else:
        board.demon(0, SEKIRYU, damage=10)
        board.hand(0, MIZUCHI)
        cmd = {"type": "cast_spell", "card": board.hand(0, card_id)}
        if card.ability is None and "合体" in card.effect_ja:
            cmd = next(c for c in legal_commands(board.g) if c.get("card") == cmd["card"])
    ev = board.do(**cmd)
    assert values(ev) == [1] and board.pending["trigger"] == "dice", card_id
    ev = seal_at(board, "dice")
    assert values(ev) == [6] and board.st.dice is None, card_id
    for e in of(ev, "stat_modified"):
        assert e["attack"] == (60 if card_id == FENRIR else 0)


def test_roller_list_is_complete():
    assert len(ROLLERS) >= 25 and not {"FD-006", "FC-004"} & set(ROLLERS)
