"""操作提示:不能做的動作的原因、攻擊的預測。"""
import copy

import pytest

from conftest import BLUE, COIN, RED, Board

from devil.api.views import snapshot
from devil.cards import load_cards
from devil.engine import blocked_actions, forecast_attacks, legal_commands, new_game
from devil.engine.effects import is_implemented
from devil.engine.state import ASLEEP, TAPPED

DB = load_cards()


def why(game, uid, action):
    """該卡這個動作不能做的原因;可以做時是 None。"""
    found = [b for b in blocked_actions(game) if b.get("card", b.get("demon")) == uid and b["action"] == action]
    assert len(found) <= 1
    return (found[0]["code"], found[0]["reason"]) if found else None


def plain(attribute, hp_over=0):
    """該屬性、沒有能力的仲魔卡號(攻擊力大於 0)。"""
    return next(i for i, c in DB.items() if c.type == "demon" and c.ability is None and not c.effect_ja
                and c.attribute == attribute and c.attack > 0 and c.hp > hp_over)


def one(board):
    fs = forecast_attacks(board.g)
    assert len(fs) == 1
    return fs[0]


# ---------------------------------------------------------------- 不能做的原因

def test_summon_without_mana(board):
    uid = board.hand(0, "FD-006")
    board.mana(0, RED)
    assert why(board.g, uid, "summon") == ("payment.insufficient", None)


def test_summon_wrong_colour_is_also_insufficient(board):
    uid = board.hand(0, "FD-042")          # 紅 2
    board.mana(0, BLUE, BLUE, BLUE)
    assert why(board.g, uid, "summon") == ("payment.insufficient", None)


def test_summon_affordable_has_no_reason(board):
    uid = board.hand(0, "FD-042")
    board.mana(0, RED, RED)
    assert why(board.g, uid, "summon") is None


def test_summon_field_full(board):
    uid = board.hand(0, "FD-042")
    board.mana(0, RED, RED)
    for zone in ("battle", "bench", "bench"):
        board.demon(0, "FD-053", zone)
    assert why(board.g, uid, "summon") == ("summon.field_full", None)
    assert why(board.g, uid, "harmonize") is None       # 場上沒有同名仲魔:不提調和


def test_harmonize_reasons(board):
    uid = board.hand(0, "FD-042")
    d = board.demon(0, "FD-042")
    board.mana(0, RED, RED)
    assert why(board.g, uid, "harmonize") == ("payment.insufficient", None)     # 多 1 點
    board.mana(0, RED)
    assert why(board.g, uid, "harmonize") is None
    d.stack += [board.new(0, "FD-042"), board.new(0, "FD-042")]
    assert why(board.g, uid, "harmonize") == ("harmonize.full", None)


def test_source_already_placed(board):
    first, second = board.hand(0, RED), board.hand(0, BLUE)
    assert why(board.g, second, "place_source") is None
    board.do(type="place_source", card=first)
    assert why(board.g, second, "place_source") == ("source.already_placed", None)


def test_first_turn_source_first(decks):
    g = next(g for g in (new_game(decks, seed=s, first_player=0) for s in range(50)) if g.state.must_place_source)
    others = [u for u in g.state.players[0].hand if g.card(u).type != "source"]
    blocked = blocked_actions(g)
    assert {b["card"] for b in blocked} == set(others)
    assert {b["code"] for b in blocked} == {"first_turn.source_first"}


def test_equip_and_necroma_without_target(board):
    uid = board.hand(0, "FD-147")
    board.mana(0, RED, RED, BLUE, BLUE, COIN, COIN, COIN)
    assert why(board.g, uid, "equip") == ("spell.no_effect", "no_demon")
    necroma = next(i for i, c in DB.items() if c.name_ja == "ネクロマ")
    uid = board.hand(0, necroma)
    board.mana(0, *[RED, BLUE] * 5)
    assert why(board.g, uid, "equip") == ("spell.no_effect", "no_demon_in_trash")
    board.trash(0, "FD-042")
    assert why(board.g, uid, "equip") is None


def test_spell_without_target(board):
    uid = board.hand(0, next(i for i, c in DB.items() if c.name_ja == "アギ"))
    assert why(board.g, uid, "cast_spell") == ("payment.insufficient", None)
    board.mana(0, RED, RED, RED, BLUE, BLUE, BLUE, COIN, COIN)
    assert why(board.g, uid, "cast_spell") == ("spell.no_effect", "no_target")
    board.demon(1, "FD-053")
    assert why(board.g, uid, "cast_spell") is None


def test_seal_needs_a_source_to_sacrifice(board):
    uid = board.hand(0, "FD-158")
    assert why(board.g, uid, "set_seal") == ("spell.no_effect", "no_source")
    board.mana(0, RED, down=True)
    assert why(board.g, uid, "set_seal") is None


def test_magic_reasons(board):
    cool = next(i for i, c in DB.items() if c.name_ja == "クール" and c.ability and c.ability.kind == "magic")
    d = board.demon(0, cool)
    board.demon(1, "FD-053")
    assert why(board.g, d.uid, "use_magic") == ("payment.insufficient", None)
    board.mana(0, RED, RED, RED, BLUE, BLUE, BLUE, COIN, COIN)
    assert why(board.g, d.uid, "use_magic") is None
    d.status = TAPPED
    assert why(board.g, d.uid, "use_magic") == ("magic.not_ready", None)


def test_attack_reasons(board):
    d = board.demon(0, "FD-053")
    bench = board.demon(0, "FD-053", "bench")
    assert why(board.g, d.uid, "attack") is None
    d.status = ASLEEP
    assert why(board.g, d.uid, "attack") == ("attack.not_ready", None)
    assert why(board.g, bench.uid, "attack") is None       # 備戰區的仲魔不列攻擊


def test_blocked_is_disjoint_from_legal_and_pure_for_every_card(board):
    """每張卡拿在手上:有合法指令就不列原因,沒有就一定有原因;對局不變。"""
    board.demon(0, "FD-053")
    for mana in ((), (RED, RED, RED, RED, BLUE, BLUE, BLUE, BLUE, COIN, COIN, COIN)):
        board.mana(0, *mana)
        uids = [board.hand(0, i) for i, c in DB.items() if is_implemented(c)]
        before, rng = copy.deepcopy(board.g.state), board.g.rng.getstate()
        blocked = {b["card"] for b in blocked_actions(board.g) if "card" in b and b["action"] not in ("harmonize", "rank_up")}
        legal = {c["card"] for c in legal_commands(board.g) if "card" in c and c["type"] not in ("harmonize", "rank_up")}
        assert blocked | legal == set(uids) and not blocked & legal
        assert board.g.state == before and board.g.rng.getstate() == rng
        board.p(0).hand.clear()


def test_hints_only_for_the_awaited_viewer(board):
    board.hand(0, "FD-006")
    board.demon(0, "FD-053")
    mine, other = snapshot(board.g, 0), snapshot(board.g, 1)
    assert mine["blocked"] and len(mine["forecasts"]) == 1
    assert other["blocked"] == [] and other["forecasts"] == []


def test_no_hints_while_choosing(board):
    board.hand(0, "FD-006")
    oni = board.demon(0, "FC-003")
    board.demon(1, "FD-053")
    board.do(type="attack")
    assert board.pending["demon"] == oni.uid
    snap = snapshot(board.g, 0)
    assert snap["legal"] and snap["blocked"] == [] and snap["forecasts"] == []


# ---------------------------------------------------------------- 攻擊的預測

def test_nullified_attack_that_loses_the_game(board):
    """玩家回報的情況:攻擊被熱結界擋下,反擊讓自己的仲魔氣絕,對手達到 20 點。"""
    me = board.demon(0, plain("heat"))
    board.demon(1, "FD-042")
    me.damage = board.g.hp_of(me) - 10
    score = board.g.score_of(me)
    board.p(1).score = 20 - score
    f = one(board)
    assert f["damage"] == [0, 0] and f["barrier"] == "heat" and f["faints"] == "no" and f["gain"] == [0, 0]
    assert f["counter"] == "yes" and f["counter_damage"] == [20, 20]
    assert f["own_faints"] == "yes" and f["loss"] == [score, score]
    assert f["lose"] == "yes" and f["win"] == "no"
    board.do(type="attack")
    assert board.st.winner == 1


def test_faint_means_no_counter_and_win(board):
    board.demon(0, "FD-006")
    foe = board.demon(1, "FD-053")
    board.p(0).score = 20 - board.g.score_of(foe)
    f = one(board)
    assert f["faints"] == "yes" and f["gain"] == [board.g.score_of(foe)] * 2
    assert f["counter"] == "no" and f["counter_damage"] == [0, 0]
    assert f["win"] == "yes" and f["lose"] == "no"


def test_direct_attack(board):
    d = board.demon(0, "FD-053")
    f = one(board)
    assert f["defender"] is None and f["gain"] == [board.g.score_of(d)] * 2
    assert f["counter"] == "no" and f["damage"] == [0, 0]


def test_bench_targets_get_one_forecast_each(board):
    board.demon(0, "FD-053")
    uids = [board.demon(1, "FD-053", "bench").uid, board.demon(1, "FD-042", "bench").uid]
    assert [f["target"] for f in forecast_attacks(board.g)] == uids


def test_sleeping_defender_does_not_counter(board):
    board.demon(0, "FD-053")
    board.demon(1, "FD-006", status=ASLEEP)
    assert one(board)["counter"] == "no"


def test_dice_bonus_covers_all_rolls(board):
    board.demon(0, "FD-040")                # 30,擲出 1、3、5 時 +20
    board.demon(1, "FD-006")                # HP 100
    f = one(board)
    assert f["damage"] == [30, 50] and f["dice"] and f["faints"] == "no"


def test_dice_bonus_may_faint(board):
    board.demon(0, "FD-040")
    foe = board.demon(1, "FD-006", damage=60)      # 剩 40:+20 才會氣絕
    f = one(board)
    assert f["faints"] == "maybe" and f["gain"] == [0, board.g.score_of(foe)]
    assert f["counter"] == "maybe"


def test_queued_dice_are_not_revealed(board):
    board.demon(0, "FD-040")
    board.demon(1, "FD-006")
    board.dice(2)
    assert one(board)["damage"] == [30, 50] and board.st.dice_queue == [2]


def test_finisher_with_a_choice_is_not_counted(board):
    oni = board.demon(0, "FC-003")
    board.demon(1, "FD-006")
    f = one(board)
    assert f["choice"] and f["damage"] == [board.g.attack_of(oni)] * 2 and f["own_faints"] in ("no", "yes")


@pytest.mark.parametrize("seal", ["FD-158", "FD-159", RED])
def test_seal_is_flagged_but_never_revealed(board, seal):
    board.demon(0, "FD-053")
    board.demon(1, "FD-053")
    base = one(board)
    assert base["seal"] is False
    board.seal(1, seal)
    assert one(board) == dict(base, seal=True)


def test_forecast_matches_the_real_battle_and_is_pure(board):
    """每張仲魔攻擊、防守各一次:預測的範圍包含實際結果,而且不改動對局。"""
    demons = [i for i, c in DB.items() if c.type == "demon" and i != "FC-003"]
    start = board.g
    for a, b in zip(demons, demons[7:] + demons[:7]):
        board = Board(copy.deepcopy(start))
        st = board.st
        me, foe = board.demon(0, a), board.demon(1, b)
        before, rng = copy.deepcopy(st), board.g.rng.getstate()
        f = one(board)
        assert board.g.state == before and board.g.rng.getstate() == rng
        events = board.do(type="attack")
        events = events[:next(i for i, e in enumerate(events) if e["type"] == "battle_ended")]
        dealt = {u: sum(e["amount"] for e in events if e["type"] == "damage_dealt" and e["demon"] == u)
                 for u in (me.uid, foe.uid)}
        fainted = {e["demon"] for e in events if e["type"] == "demon_fainted"}
        assert f["damage"][0] <= dealt[foe.uid] <= f["damage"][1], (a, b)
        assert f["counter_damage"][0] <= dealt[me.uid] <= f["counter_damage"][1], (a, b)
        assert f["faints"] in ("maybe", "yes" if foe.uid in fainted else "no"), (a, b)
        assert f["own_faints"] in ("maybe", "yes" if me.uid in fainted else "no"), (a, b)
