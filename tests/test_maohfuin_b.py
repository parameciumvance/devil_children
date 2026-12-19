"""card-effects / game-engine:真王封印第二批 19 張(升階、登場與回合開始的抽牌、離場的詢問、看牌堆、新的魔源)。"""
import pytest

from conftest import BLUE, COIN, RED, types

from devil.api.autoplay import default_command
from devil.api.views import filter_events, snapshot
from devil.cards import load_cards
from devil.engine import blocked_actions, legal_commands
from devil.engine.effects.registry import ENTER_DRAW, RANK_UP, SALVAGE, TURN_DRAW
from devil.engine.state import ASLEEP, READY, TAPPED

COOL, COOL_FC, VEIL, VEIL_FC, SPHINX = "FD-001", "FC-001", "FD-015", "FC-005", "FD-021"
CERBERUS, GRYPHON, D_SPHINX = "SD-007", "SD-008", "SC-001"
ASMODEUS, DIANA, GANESHA = "SD-009", "SD-010", "SD-011"
VANOO, VIBHI, RASETSU, RASETSUO = "SC-004", "SC-005", "SC-014", "SC-015"
HORN, EYE, YGG, PIE, BANDITS, PYRAMID = "SD-030", "SD-031", "SD-035", "SD-041", "SC-022", "SC-026"
STONE, RED_CRYSTAL, BLUE_CRYSTAL = "SD-059", "SD-060", "SD-061"
MIZUCHI, SEKIRYU, RUKH = "FD-053", "FD-064", "SD-025"       # 水 20/20 得點 2、熱 40/50 得點 4、聖 10/40 得點 1
OFUDA, ICE, SMOKE, GUARD = "FD-154", "FD-158", "FD-160", "FD-159"
CASH_BANK, MANSION, NECROMA, ASSAULT, MUDORA = "FD-103", "FD-121", "FD-140", "SC-021", "FD-091"
HELMET = "FD-147"       # 魔裝


def of(events, type_):
    return [e for e in events if e["type"] == type_]


def cast(board, card_id, player=0, **fields):
    board.mana(player, *([BLUE] * 6))
    uid = board.hand(player, card_id)
    return uid, board.do(type="cast_spell", card=uid, **fields)


def deck_top(board, player, *card_ids):
    """把指定的卡放到牌堆最上面,第一個在最上面。"""
    uids = [board.new(player, c) for c in card_ids]
    board.p(player).deck[:0] = uids
    return uids


def ids(board, player):
    return [board.g.cards[d.uid].card_id for d in board.p(player).demons()]


# ---------------------------------------------------------------- 登記與效果文一致

def test_registries_match_card_text():
    import re
    cards = load_cards()
    by_text = {}
    for c in cards.values():
        m = re.search(r"【ランクアップ　([^】]+)】", c.effect_ja or "")
        if m:
            assert f"自分の場に出ている{m.group(1)}をトラッシュして" in c.effect_ja
            by_text[c.id] = m.group(1)
    assert RANK_UP == by_text == {CERBERUS: "クール", GRYPHON: "ベール", D_SPHINX: "スフィンクス"}
    wide = str.maketrans("１２", "12")
    for table, pattern in ((ENTER_DRAW, r"場に出たときに自分の山札の上から(\d)枚引く"),
                           (TURN_DRAW, r"全部のマスターはターンの初めに山札の上から(\d)枚多く引く")):
        found = {c.id: re.search(pattern, (c.effect_ja or "").translate(wide)) for c in cards.values()}
        assert table == {i: int(m.group(1)) for i, m in found.items() if m}
    assert SALVAGE == {c.id for c in cards.values() if "所有者の手札に戻せる" in (c.effect_ja or "")} == {GANESHA}


# ---------------------------------------------------------------- 升階

@pytest.mark.parametrize("new,old", [(CERBERUS, COOL), (CERBERUS, COOL_FC), (GRYPHON, VEIL), (GRYPHON, VEIL_FC), (D_SPHINX, SPHINX)])
@pytest.mark.parametrize("status", (READY, TAPPED, ASLEEP))
def test_rank_up(board, new, old, status):
    d = board.demon(0, old, damage=10, status=status)
    worn = board.new(0, HELMET)
    d.equips.append(worn)
    red, = board.mana(0, RED)
    uid = board.hand(0, new)
    top = board.p(0).deck[0]
    board.demon(0, MIZUCHI, "bench")
    board.demon(0, MIZUCHI, "bench")                        # 備戰區滿了:只能放交戰區,不問
    ev = board.do(type="rank_up", card=uid, target=d.uid)
    assert of(ev, "card_played")[0] == {"type": "card_played", "player": 0, "card": uid, "action": "rank_up", "target": d.uid}
    gone = of(ev, "demon_trashed")[0]
    assert (gone["demon"], gone["cards"], gone["reason"]) == (d.uid, [d.uid, worn], "rank_up")
    now = board.p(0).battle
    assert (now.uid, now.stack, now.damage, now.status, now.equips) == (uid, [uid], 0, READY, [])
    assert set(board.p(0).trash) == {d.uid, worn} and board.p(0).hand == [top] and board.p(0).mana_up == [red]
    assert [p.score for p in board.st.players] == [0, 0] and board.pending is None
    assert types(ev)[-3:] == ["demon_trashed", "demon_summoned", "card_drawn"]


@pytest.mark.parametrize("zone", ("battle", "bench"))
def test_rank_up_asks_zone(board, zone):
    d = board.demon(0, COOL)
    uid = board.hand(0, CERBERUS)
    board.do(type="rank_up", card=uid, target=d.uid)
    p = board.pending
    assert (p["kind"], p["player"], p["options"], p["reason"]) == ("zone", 0, ["battle", "bench"], "rank_up")
    assert board.p(0).battle.uid == d.uid                   # 還沒選之前原本的仲魔還在場上
    board.reject("choice.invalid", type="choose", zone="trash")
    board.choose(zone=zone)
    assert (board.p(0).battle.uid if zone == "battle" else board.p(0).bench[0].uid) == uid
    assert len(board.p(0).demons()) == 1 and len(board.p(0).hand) == 1


def test_rank_up_bench_only(board):
    board.demon(0, MIZUCHI)
    d = board.demon(0, COOL, "bench")
    board.demon(0, MIZUCHI, "bench")
    uid = board.hand(0, CERBERUS)
    board.do(type="rank_up", card=uid, target=d.uid)
    assert board.pending is None and uid in [x.uid for x in board.p(0).bench]


def test_rank_up_harmonized(board):
    d = board.demon(0, VEIL, extra=1)
    uid = board.hand(0, GRYPHON)
    board.do(type="rank_up", card=uid, target=d.uid)
    board.choose(zone="battle")
    assert board.p(0).battle.stack == [uid] and sorted(board.p(0).trash) == sorted(d.stack)
    assert len(board.p(0).hand) == 1                        # 只抽 1 張


def test_rank_up_negotiated_and_just_summoned(board):
    d = board.demon(0, COOL)
    from devil.engine.state import CardInst
    board.g.cards[d.uid] = CardInst(d.uid, COOL, 1)         # 以交涉得到的仲魔:送回所有者的墓地
    uid = board.hand(0, CERBERUS)
    board.do(type="rank_up", card=uid, target=d.uid)
    board.choose(zone="battle")
    assert board.p(1).trash == [d.uid] and board.p(0).trash == []
    # 同一回合再升階一次
    veil = board.hand(0, VEIL)
    board.mana(0, *[RED] * 8)
    board.do(type="summon", card=veil, zone="bench")
    other = board.hand(0, GRYPHON)
    board.do(type="rank_up", card=other, target=veil)
    assert ids(board, 0) == [CERBERUS, GRYPHON] and board.st.turn_player == 0


def test_rank_up_necroma_demon(board):
    d = board.demon(0, COOL)
    necro = board.new(0, NECROMA)
    d.equips.append(necro)
    uid = board.hand(0, CERBERUS)
    board.do(type="rank_up", card=uid, target=d.uid)
    board.choose(zone="battle")
    assert set(board.p(0).trash) == {d.uid, necro} and board.p(0).battle.equips == []


def test_rank_up_empty_deck(board):
    d = board.demon(0, COOL)
    uid = board.hand(0, CERBERUS)
    board.p(0).deck.clear()
    board.do(type="rank_up", card=uid, target=d.uid)
    board.choose(zone="battle")
    assert board.p(0).hand == [] and board.st.phase == "main"


def test_rank_up_errors(board):
    cool, veil = board.demon(0, COOL), board.demon(0, VEIL, "bench")
    foe = board.demon(1, COOL)
    uid, plain, source = board.hand(0, CERBERUS), board.hand(0, MIZUCHI), board.hand(0, RED)
    board.reject("rank_up.name", type="rank_up", card=uid, target=veil.uid)
    board.reject("target.invalid", type="rank_up", card=uid, target=foe.uid)
    board.reject("target.invalid", type="rank_up", card=uid)
    board.reject("rank_up.none", type="rank_up", card=plain, target=cool.uid)
    board.reject("card.wrong_type", type="rank_up", card=source, target=cool.uid)
    board.reject("card.not_in_hand", type="rank_up", card=9999, target=cool.uid)


def test_rank_up_target_faints_in_response(board):
    d = board.demon(0, COOL, damage=0)
    d.damage = board.g.hp_of(d) - 10
    board.seal(1, ICE)                                      # 氷の勾玉:30 點水屬性傷害
    uid = board.hand(0, CERBERUS)
    board.do(type="rank_up", card=uid, target=d.uid)
    assert (board.pending["kind"], board.pending["trigger"]) == ("seal", "summon")
    board.choose(use=True, target=d.uid)
    assert board.pending is None and board.p(0).demons() == []
    assert uid in board.p(0).trash and board.p(0).hand == []


def test_rank_up_blocked_by_ofuda(board):
    d = board.demon(0, COOL)
    board.seal(1, OFUDA)
    uid = board.hand(0, CERBERUS)
    board.do(type="rank_up", card=uid, target=d.uid)
    board.choose(use=True)
    assert board.p(0).battle.uid == d.uid and board.p(0).trash == [uid] and board.p(0).hand == []
    assert board.pending is None


def test_rank_up_cards_can_be_summoned_normally(board):
    board.mana(0, *[RED] * 4)
    uid = board.hand(0, CERBERUS)
    ev = board.do(type="summon", card=uid, zone="battle")
    assert board.p(0).battle.uid == uid and "card_drawn" not in types(ev) and board.p(0).mana_up == []


def test_rank_up_is_listed(board):
    uid = board.hand(0, CERBERUS)

    def blocked():
        return [b for b in blocked_actions(board.g) if b["action"] == "rank_up"]
    assert not any(c["type"] == "rank_up" for c in legal_commands(board.g))
    assert blocked() == [{"action": "rank_up", "card": uid, "code": "rank_up.name", "reason": None,
                          "params": {"name": "クール"}}]
    d = board.demon(0, COOL)
    board.demon(0, VEIL, "bench")
    assert [c for c in legal_commands(board.g) if c["type"] == "rank_up"] == [
        {"type": "rank_up", "card": uid, "target": d.uid, "player": 0}]
    assert blocked() == []
    snap = snapshot(board.g, 0)
    i = next(i for i, c in enumerate(snap["legal"]) if c["type"] == "rank_up")
    assert snap["payments"][i] is None


@pytest.mark.parametrize("card_id,check", [
    (CERBERUS, lambda b, foe: b.d(foe).damage == 40), (GRYPHON, lambda b, foe: b.d(foe).damage == 0)])
def test_rank_up_demon_magic(board, card_id, check):
    foe = board.demon(1, SEKIRYU, damage=10)
    d = board.demon(0, card_id)
    board.mana(0, *[RED] * 3)
    board.do(type="use_magic", demon=d.uid, target=foe.uid)
    assert check(board, foe.uid) and board.d(d.uid).status == TAPPED


@pytest.mark.parametrize("left,drawn", ((5, 2), (1, 1), (0, 0)))
def test_desert_ridra(board, left, drawn):
    d = board.demon(0, D_SPHINX)
    board.mana(0, *[RED] * 3)
    del board.p(0).deck[left:]
    board.do(type="use_magic", demon=d.uid)
    assert len(board.p(0).hand) == drawn and board.st.phase == "main"


# ---------------------------------------------------------------- 登場時抽牌

@pytest.mark.parametrize("card_id,n", ((RASETSU, 1), (RASETSUO, 1), (VIBHI, 2)))
def test_enter_draw_on_summon_and_harmonize(board, card_id, n):
    board.mana(0, *[RED] * 14)
    deck = list(board.p(0).deck)
    uid = board.hand(0, card_id)
    ev = board.do(type="summon", card=uid, zone="battle")
    assert board.p(0).hand == deck[:n] and types(ev)[-n - 1:] == ["demon_summoned"] + ["card_drawn"] * n
    again = board.hand(0, card_id)
    ev = board.do(type="harmonize", card=again, target=uid)
    assert board.p(0).hand == deck[:2 * n] and len(of(ev, "card_drawn")) == n


def test_enter_draw_short_deck(board):
    board.mana(0, *[RED] * 5)
    del board.p(0).deck[1:]
    board.do(type="summon", card=board.hand(0, VIBHI), zone="battle")
    assert len(board.p(0).hand) == 1 and board.p(0).deck == [] and board.st.phase == "main"


def test_enter_draw_blocked_by_ofuda(board):
    board.mana(0, *[RED] * 5)
    board.seal(1, OFUDA)
    board.do(type="summon", card=board.hand(0, VIBHI), zone="battle")
    board.choose(use=True)
    assert board.p(0).hand == [] and board.p(0).demons() == []


def test_enter_draw_when_harmonize_becomes_summon(board):
    board.mana(0, *[RED] * 5)
    d = board.demon(0, RASETSU)                             # HP 10
    board.seal(1, ICE)
    uid = board.hand(0, RASETSU)
    board.do(type="harmonize", card=uid, target=d.uid)
    board.choose(use=True, target=d.uid)
    board.choose(zone="battle")
    assert board.p(0).battle.uid == uid and len(board.p(0).hand) == 1


def test_no_enter_draw_by_fusion(board):
    a, b = board.demon(0, MIZUCHI), board.demon(0, MIZUCHI, "bench")
    uid, _ = board.hand(0, RASETSUO), board.do(type="cast_spell", card=board.hand(0, MANSION))
    board.choose(cards=[a.uid, b.uid])
    board.choose(cards=[uid])
    board.choose(zone="battle")
    assert ids(board, 0) == [RASETSUO] and board.p(0).hand == []


def test_no_enter_draw_by_necroma(board):
    t = board.trash(0, VIBHI)
    board.mana(0, *[BLUE] * 6)
    board.do(type="equip", card=board.hand(0, NECROMA), target=t, zone="battle")
    assert board.p(0).battle.uid == t and board.p(0).hand == []


# ---------------------------------------------------------------- 回合開始多抽

def end_turn(board):
    return board.do(type="end_turn")


def test_turn_draw_for_both_players(board):
    board.demon(0, DIANA, status=ASLEEP)
    end_turn(board)
    assert len(board.p(1).hand) == 2
    end_turn(board)
    assert len(board.p(0).hand) == 2


def test_turn_draw_stacks_but_harmonized_counts_once(board):
    board.demon(0, ASMODEUS, extra=1)
    board.demon(1, DIANA, "bench")
    end_turn(board)
    assert len(board.p(1).hand) == 3


@pytest.mark.parametrize("left,hand,phase", ((1, 1, "main"), (2, 2, "main"), (0, 0, "game_over")))
def test_turn_draw_short_deck(board, left, hand, phase):
    board.demon(0, DIANA)
    del board.p(1).deck[left:]
    end_turn(board)
    assert (len(board.p(1).hand), board.st.phase) == (hand, phase)


def test_turn_draw_stops_after_leaving(board):
    foe = board.demon(1, DIANA)
    board.demon(0, SEKIRYU)
    board.do(type="attack")
    assert board.g.find_demon(foe.uid) is None and len(board.p(1).hand) == 1


# ---------------------------------------------------------------- ガネーシャ

def test_ganesha_faints_in_battle(board):
    g = board.demon(1, GANESHA, damage=20)
    board.demon(0, SEKIRYU)
    keep, throw = board.hand(1, MIZUCHI), board.hand(1, RED)
    board.do(type="attack")
    p = board.pending
    assert (p["kind"], p["player"], p["min"], p["max"], p["candidates"], p["reason"], p["card"]) == (
        "cards", 1, 0, 1, [keep, throw], "salvage", g.uid)
    assert board.st.turn_player == 0 and board.p(0).score == 2          # 得點照給,對手的回合還沒開始
    assert snapshot(board.g, 0)["pending"] == {"kind": "wait", "player": 1}
    board.reject("choice.invalid", type="choose", player=1, cards=[keep, throw])
    ev = board.choose(cards=[throw])
    assert of(ev, "demon_salvaged") == [{"type": "demon_salvaged", "player": 1, "card": g.uid, "owner": 1}]
    assert board.p(1).hand[:2] == [keep, g.uid] and board.p(1).trash == [throw] and board.p(0).score == 2
    assert board.st.turn_player == 1


def test_ganesha_decline(board):
    g = board.demon(1, GANESHA, damage=20)
    board.demon(0, SEKIRYU)
    card = board.hand(1, MIZUCHI)
    board.do(type="attack")
    assert default_command(board.g) == {"type": "choose", "player": 1, "cards": []}
    ev = board.choose(cards=[])
    assert "demon_salvaged" not in types(ev) and g.uid in board.p(1).trash and board.p(1).hand[0] == card


def test_ganesha_no_hand(board):
    g = board.demon(1, GANESHA, damage=20)
    board.demon(0, SEKIRYU)
    board.do(type="attack")
    assert board.pending is None and g.uid in board.p(1).trash and board.st.turn_player == 1


def test_ganesha_harmonized_returns_top_only(board):
    g = board.demon(1, GANESHA, extra=1, damage=70)
    board.demon(0, SEKIRYU)
    throw = board.hand(1, RED)
    board.do(type="attack")
    board.choose(cards=[throw])
    assert board.p(0).score == 4 and g.stack[-1] in board.p(1).hand and g.stack[0] in board.p(1).trash


def test_ganesha_negotiated_returns_to_owner(board):
    from devil.engine.state import CardInst
    g = board.demon(0, GANESHA)
    board.g.cards[g.uid] = CardInst(g.uid, GANESHA, 1)
    throw = board.hand(0, RED)
    cast(board, MUDORA, target=g.uid)
    assert board.pending["player"] == 0                                 # 由控制者決定,捨控制者的手牌
    board.choose(cards=[throw])
    assert g.uid in board.p(1).hand and throw in board.p(0).trash and board.p(1).score == 0


def test_ganesha_spell_finishes_first(board):
    """全體效果先整個做完,再問;兩隻都問。"""
    a, b = board.demon(1, GANESHA), board.demon(1, GANESHA, "bench")
    x, y = board.hand(1, RED), board.hand(1, BLUE)
    uid, _ = cast(board, "FC-026", target_player=1)                     # マハンマ:全部氣絕,不得點
    assert uid not in board.p(0).hand and board.p(1).demons() == []
    assert board.pending["card"] == a.uid
    board.choose(cards=[x])
    assert board.pending["card"] == b.uid and set(board.pending["candidates"]) == {y, a.uid}     # 剛收回的也可以捨
    board.choose(cards=[a.uid])
    assert board.pending is None and board.p(1).hand == [y, b.uid] and board.st.turn_player == 0
    assert uid in board.p(0).trash and board.p(0).score == 0


def test_ganesha_fusion_material(board):
    g, b = board.demon(0, GANESHA), board.demon(0, MIZUCHI, "bench")
    uid, throw = board.hand(0, SEKIRYU), board.hand(0, RED)
    board.do(type="cast_spell", card=board.hand(0, MANSION))
    board.choose(cards=[g.uid, b.uid])
    board.choose(cards=[uid])
    board.choose(zone="battle")
    assert board.pending["reason"] == "salvage" and board.p(0).battle.uid == uid
    board.choose(cards=[throw])
    assert board.p(0).hand == [g.uid] and board.pending is None


def test_ganesha_end_of_turn(board):
    g = board.demon(0, GANESHA, damage=50, mods=[{"attack": 0, "hp": 40, "until": "turn"}])
    throw = board.hand(0, RED)
    ev = end_turn(board)
    assert board.pending["reason"] == "salvage" and "turn_started" not in types(ev)
    assert board.p(1).hand == []
    ev = board.choose(cards=[throw])
    assert types(ev).index("demon_salvaged") < types(ev).index("turn_started") and len(board.p(1).hand) == 1
    assert board.p(0).hand == [g.uid]


@pytest.mark.parametrize("by", ("battle", "spell"))
def test_ganesha_not_asked_when_game_is_decided(board, by):
    board.p(0).score = 18
    g = board.demon(1, GANESHA, damage=20)
    board.hand(1, RED)
    if by == "battle":
        board.demon(0, SEKIRYU)
        board.do(type="attack")
    else:
        cast(board, MUDORA, target=g.uid)
    assert board.pending is None and (board.st.phase, board.st.winner) == ("game_over", 0)
    assert board.st.departed == []


def test_ganesha_smoke_bomb_undoes_salvage(board):
    g = board.demon(1, GANESHA, damage=20)
    board.demon(0, SEKIRYU)
    throw = board.hand(1, RED)
    board.seal(1, SMOKE)
    board.do(type="attack")
    while board.pending["kind"] == "seal" and board.pending["trigger"] != "end_turn":
        board.choose(use=False)
    assert board.pending["reason"] == "salvage"
    board.choose(cards=[throw])
    assert board.pending["kind"] == "seal"
    board.choose(use=True)
    back = board.p(1).battle
    assert (back.uid, back.damage) == (g.uid, 20) and throw in board.p(1).hand and g.uid not in board.p(1).hand
    assert board.p(0).score == 0


def test_ganesha_not_on_field_does_not_trigger(board):
    board.mana(0, *[RED] * 5)
    board.seal(1, OFUDA)
    uid = board.hand(0, GANESHA)
    board.hand(0, RED)
    board.do(type="summon", card=uid, zone="battle")
    board.choose(use=True)
    assert board.pending is None and board.p(0).trash[-1] == uid


# ---------------------------------------------------------------- 看牌堆

@pytest.mark.parametrize("card_id,whose", ((HORN, 0), (EYE, 1)))
def test_reorder(board, card_id, whose):
    a, b, c = deck_top(board, whose, MIZUCHI, RED, SEKIRYU)
    rest = list(board.p(whose).deck[3:])
    uid, ev = cast(board, card_id)
    peek = {"type": "deck_peeked", "player": whose, "to": 0, "cards": [a, b, c],
            "card_ids": [MIZUCHI, RED, SEKIRYU]}
    assert of(ev, "deck_peeked") == [peek]
    for viewer in (0, 1, "all"):
        seen = of(filter_events(ev, viewer), "deck_peeked")[0]
        assert seen == (peek if viewer != 1 else {k: v for k, v in peek.items() if k not in ("cards", "card_ids")})
    p = board.pending
    assert (p["kind"], p["player"], p["cards"], p["deck"]) == ("order", 0, [a, b, c], whose)
    assert snapshot(board.g, 1)["pending"] == {"kind": "wait", "player": 0}
    orders = [x["order"] for x in legal_commands(board.g)]
    assert len(orders) == 6 and orders[0] == [a, b, c]
    assert default_command(board.g)["order"] == [a, b, c]
    for bad in ([a, b], [a, a, b], [a, b, rest[0]], None, "abc", [a, b, c, rest[0]], [a, b, [c]]):
        board.reject("choice.invalid", type="choose", order=bad)
    ev = board.choose(order=[c, a, b])
    assert board.p(whose).deck == [c, a, b] + rest and board.pending is None
    assert of(ev, "deck_reordered") == [{"type": "deck_reordered", "player": whose, "by": uid, "count": 3}]


def test_reorder_short_deck(board):
    del board.p(0).deck[2:]
    a, b = board.p(0).deck
    cast(board, HORN)
    board.choose(order=[b, a])
    assert board.p(0).deck == [b, a]


def test_reorder_single_card_is_not_asked(board):
    del board.p(0).deck[1:]
    ev = cast(board, HORN)[1]
    assert board.pending is None and len(of(ev, "deck_peeked")) == 1 and "deck_reordered" not in types(ev)


@pytest.mark.parametrize("whose", (0, 1))
def test_pyramid(board, whose):
    deck = list(board.p(whose).deck)
    ev = cast(board, PYRAMID, target_player=whose)[1]
    assert of(ev, "deck_peeked")[0]["cards"] == deck[:3] and board.p(whose).deck == deck and board.pending is None


@pytest.mark.parametrize("whose", (0, 1))
@pytest.mark.parametrize("option", ("trash", "keep"))
def test_bandits(board, whose, option):
    deck = list(board.p(whose).deck)
    uid, _ = cast(board, BANDITS, target_player=whose)
    p = board.pending
    assert (p["kind"], p["player"], p["options"], p["reason"], p["cards"], p["deck"]) == (
        "option", 0, ["trash", "keep"], "peek_trash", deck[:1], whose)
    assert default_command(board.g)["option"] == "keep"
    ev = board.choose(option=option)
    if option == "trash":
        assert of(ev, "deck_discarded") == [{"type": "deck_discarded", "player": whose, "cards": deck[:1], "by": uid}]
        assert board.p(whose).deck == deck[1:] and deck[0] in board.p(whose).trash
    else:
        assert board.p(whose).deck == deck and "deck_discarded" not in types(ev)


@pytest.mark.parametrize("card_id,fields,whose", (
    (HORN, {}, 0), (EYE, {}, 1), (PYRAMID, {"target_player": 1}, 1), (BANDITS, {"target_player": 1}, 1), (YGG, {}, 0)))
def test_empty_deck_cannot_be_looked_at(board, card_id, fields, whose):
    board.p(whose).deck.clear()
    board.mana(0, *[BLUE] * 4)
    board.reject("spell.no_effect", type="cast_spell", card=board.hand(0, card_id), **fields)


def reveal(board, how):
    if how == "spell":
        return cast(board, YGG)
    board.mana(0, *[RED] * 2)
    d = board.demon(0, VANOO)
    return d.uid, board.do(type="use_magic", demon=d.uid)


@pytest.mark.parametrize("how", ("spell", "magic"))
@pytest.mark.parametrize("top,taken", ((BLUE, True), (STONE, True), (MIZUCHI, False)))
def test_reveal_top(board, how, top, taken):
    uid, = deck_top(board, 0, top)
    deck = list(board.p(0).deck)
    by, ev = reveal(board, how)
    shown = {"type": "deck_revealed", "player": 0, "cards": [uid], "card_ids": [top], "by": by, "taken": taken}
    assert of(ev, "deck_revealed") == of(filter_events(ev, 1), "deck_revealed") == [shown]
    assert (board.p(0).hand, board.p(0).deck) == (([uid], deck[1:]) if taken else ([], deck))


# ---------------------------------------------------------------- 金のリンゴパイ

def test_pie_allows_one_more_gem(board):
    coin, stone, gem, more = (board.hand(0, c) for c in (COIN, STONE, BLUE, RED))
    board.do(type="place_source", card=coin)
    _, ev = cast(board, PIE)
    assert of(ev, "extra_source_allowed")[0]["count"] == 1
    assert snapshot(board.g, 1)["players"][0]["extra_sources"] == 1
    board.reject("source.already_placed", type="place_source", card=stone)
    assert [c["card"] for c in legal_commands(board.g) if c["type"] == "place_source"] == [gem, more]
    board.do(type="place_source", card=gem)
    assert board.p(0).extra_sources == 0
    board.reject("source.already_placed", type="place_source", card=more)


def test_pie_gem_first_then_coin(board):
    cast(board, PIE)                                        # 手牌沒有寶石也可以用
    gem, coin = board.hand(0, BLUE), board.hand(0, COIN)
    board.do(type="place_source", card=gem)
    board.do(type="place_source", card=coin)
    assert {gem, coin} <= set(board.p(0).mana_up)


def test_pie_coin_first_then_gem(board):
    cast(board, PIE)
    gem, coin = board.hand(0, BLUE), board.hand(0, COIN)
    board.do(type="place_source", card=coin)
    board.do(type="place_source", card=gem)
    assert {gem, coin} <= set(board.p(0).mana_up)


def test_pie_stacks_and_expires(board):
    cast(board, PIE)
    cast(board, PIE)
    gems = [board.hand(0, RED) for _ in range(4)]
    for g in gems[:3]:
        board.do(type="place_source", card=g)
    board.reject("source.already_placed", type="place_source", card=gems[3])
    cast(board, PIE)
    end_turn(board)
    assert board.p(0).extra_sources == 0


# ---------------------------------------------------------------- 天然石、水晶

def draw_mana(board, uid):
    return board.do(type="draw_mana", source=uid)


def test_draw_mana_twice(board):
    stone, = board.mana(0, STONE)
    ev = draw_mana(board, stone)
    assert of(ev, "mana_gained") == [{"type": "mana_gained", "player": 0, "color": "white", "amount": 2, "by": stone,
                                      "red": 0, "blue": 0, "white": 2}]
    assert board.p(0).hand == [stone] and board.p(0).mana_up == []
    board.do(type="place_source", card=stone)
    draw_mana(board, stone)
    assert board.p(0).pool == {"red": 0, "blue": 0, "white": 4}
    board.reject("source.already_placed", type="place_source", card=stone)
    red, = board.mana(0, RED)
    uid = board.hand(0, ASMODEUS)                           # 白 4 紅 1
    ev = board.do(type="summon", card=uid, zone="battle")
    assert board.p(0).battle.uid == uid and board.p(0).mana_down == [red]
    assert of(ev, "mana_pool_cleared")[0]["white"] == 4 and board.p(0).pool["white"] == 0


def test_draw_mana_after_placing(board):
    stone, = board.mana(0, STONE)
    board.do(type="place_source", card=board.hand(0, RED))
    draw_mana(board, stone)
    board.reject("source.already_placed", type="place_source", card=stone)


def test_draw_mana_errors(board):
    red, crystal = board.mana(0, RED, RED_CRYSTAL)
    mine, foes = board.hand(0, STONE), board.mana(1, STONE)[0]
    for uid in (red, crystal):
        board.reject("source.no_draw", type="draw_mana", source=uid)
    for uid in (mine, foes, None):
        board.reject("payment.invalid", type="draw_mana", source=uid)


def test_white_pool_pays_white_only(board):
    stone, = board.mana(0, STONE)
    draw_mana(board, stone)
    board.reject("payment.insufficient", type="cast_spell", card=board.hand(0, YGG))
    assert board.p(0).pool["white"] == 2


def test_white_pool_expires(board):
    stone, = board.mana(0, STONE)
    draw_mana(board, stone)
    ev = end_turn(board)
    assert of(ev, "mana_pool_cleared")[0]["white"] == 2 and board.p(0).pool["white"] == 0


def test_draw_mana_is_listed(board):
    stone, red, crystal = board.mana(0, STONE, RED, RED_CRYSTAL)
    assert [c for c in legal_commands(board.g) if c["type"] == "draw_mana"] == [
        {"type": "draw_mana", "source": stone, "player": 0}]


def test_crystal_paid_for_cash_bank_can_be_retrieved(board):
    crystal, = board.mana(0, BLUE_CRYSTAL)
    uid = board.hand(0, CASH_BANK)
    cmd = next(c for c in legal_commands(board.g) if c["type"] == "cast_spell")
    assert snapshot(board.g, 0)["payments"][snapshot(board.g, 0)["legal"].index(cmd)] == [[crystal]]
    board.do(**cmd)
    assert board.pending["candidates"] == [crystal]
    board.choose(cards=[crystal])
    assert board.p(0).hand == [crystal] and uid in board.p(0).trash


def test_returned_stone_can_be_discarded(board):
    """付費收回的天然石就是緊急突撃可以捨的手牌(藍 2 白 1)。"""
    blues, stone = board.mana(0, BLUE, BLUE), board.mana(0, STONE)[0]
    board.hand(0, ASSAULT)
    cmd = next(c for c in legal_commands(board.g) if c["type"] == "cast_spell")
    board.do(**cmd)
    assert board.pending["candidates"] == [stone] and board.p(0).mana_down == blues
    board.choose(cards=[stone])
    assert board.p(0).trash[0] == stone and len(board.p(0).hand) == 1


# ---------------------------------------------------------------- ルシファーフロスト:看了再追加

def test_hell_blizzard_adds_more_after_seeing(board):
    foe = board.demon(1, RUKH)                              # HP 40
    d = board.demon(0, "SD-000")
    board.mana(0, *[RED] * 3)
    deck = list(board.p(0).deck)
    board.do(type="use_magic", demon=d.uid, target=foe.uid)
    ev = board.choose(count=2)
    assert of(ev, "deck_discarded")[0]["cards"] == deck[:2] and "damage_dealt" not in types(ev)
    p = board.pending
    assert (p["kind"], p["min"], p["max"], p["reason"], p["total"]) == ("count", 0, len(deck) - 2, "mill_more", 2)
    assert default_command(board.g)["count"] == 0
    board.reject("choice.invalid", type="choose", count=len(deck) - 1)
    board.choose(count=1)
    assert board.pending["total"] == 3
    ev = board.choose(count=0)
    assert [e["amount"] for e in of(ev, "damage_dealt")] == [30] and board.d(foe.uid).damage == 30
    assert board.p(0).deck == deck[3:] and board.pending is None and "deck_discarded" not in types(ev)


def test_hell_blizzard_stops_when_deck_runs_out(board):
    foe = board.demon(1, SEKIRYU)
    d = board.demon(0, "SD-000")
    board.mana(0, *[RED] * 3)
    del board.p(0).deck[3:]
    board.do(type="use_magic", demon=d.uid, target=foe.uid)
    board.choose(count=1)
    board.choose(count=2)
    assert board.pending is None and board.d(foe.uid).damage == 30 and board.st.phase == "main"
