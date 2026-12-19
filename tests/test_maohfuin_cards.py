"""card-effects / game-engine:真王封印第一批 62 張(SD、SC)的效果,與它們帶進來的規則(捨牌堆、多種結界、限定屬性的魔裝)。"""
import re

import pytest

from conftest import BLUE, COIN, RED, types

from devil.api.views import snapshot
from devil.cards import load_cards
from devil.engine import legal_commands
from devil.engine.effects import is_implemented
from devil.engine.effects.registry import EQUIP_ATTRIBUTE, EQUIP_BARRIERS
from devil.engine.state import READY, TAPPED

MIZUCHI = "FD-053"      # 水 20/20 得點 2
SEKIRYU = "FD-064"      # 熱 40/50 得點 4
UNICORN = "FD-056"      # 聖 40/10 得點 3
MERKABAH = "FD-023"     # 闇 50/50 得點 4
KETTSHI = "FD-058"      # 風 10/10
SERAPH = "SD-006"       # 聖 20/70 得點 4【結界闇】
RUKH = "SD-025"         # 聖 10/40 得點 1
AZEL = "SD-001"         # 闇,費用 8
ICE_LAND, TENCHU, MAKAFUJI = "FD-098", "FD-157", "FD-155"
ELEGY, TRAP, RAGNAROK, ARMAGEDDON, NAGAHISA = "SD-028", "SD-040", "SD-026", "SD-027", "SD-029"
COME, NEED, CAPSULE, ACCIDENT, HAMAON = "SD-033", "SD-034", "SD-036", "SD-037", "SD-042"
MAHAMUDO, ASSAULT, SPEED = "SC-020", "SC-021", "SC-025"
KANZASHI, HAMMER, AURA, DOLL, WINGS = "SD-043", "SD-046", "SC-029", "SC-030", "SC-032"


def of(events, type_):
    return [e for e in events if e["type"] == type_]


def cast(board, card_id, **fields):
    board.mana(0, *([BLUE] * 8))
    uid = board.hand(0, card_id)
    return uid, board.do(type="cast_spell", card=uid, **fields)


def reject_cast(board, card_id, code, **fields):
    board.mana(0, *([BLUE] * 8))
    board.reject(code, type="cast_spell", card=board.hand(0, card_id), **fields)


def magic(board, card_id, **fields):
    board.mana(0, *([RED] * 8))
    d = board.demon(0, card_id)
    return d, board.do(type="use_magic", demon=d.uid, **fields)


def equip(board, card_id, target):
    board.mana(0, *([BLUE] * 8))
    uid = board.hand(0, card_id)
    return uid, board.do(type="equip", card=uid, target=target.uid)


def worn(board, player, demon_id, card_id, zone="battle", **kw):
    d = board.demon(player, demon_id, zone, **kw)
    uid = board.new(player, card_id)
    d.equips.append(uid)
    return d, uid


def test_all_maohfuin_cards_are_implemented():
    mine = [c for c in load_cards().values() if "maohfuin" in c.sets]
    assert len(mine) == 104 and [c.id for c in mine if not is_implemented(c)] == []


# ---------------------------------------------------------------- 捨牌堆

MILL_SPELLS = {"SD-028": 3, "SD-032": 2, "SC-027": 1}
MILL_MAGIC = {"SD-002": 4, "SD-005": 3, "SD-019": 1, "SD-020": 1, "SC-008": 2}


@pytest.mark.parametrize("target", (0, 1))
@pytest.mark.parametrize("card_id", [*MILL_SPELLS, *MILL_MAGIC])
def test_mill(board, card_id, target):
    n = {**MILL_SPELLS, **MILL_MAGIC}[card_id]
    deck, other = list(board.p(target).deck), list(board.p(1 - target).deck)
    use = cast if card_id in MILL_SPELLS else magic
    ev = use(board, card_id, target_player=target)[1]
    source = ev[[e["type"] for e in ev].index("deck_discarded")]["by"]
    assert of(ev, "deck_discarded") == [{"type": "deck_discarded", "player": target, "cards": deck[:n], "by": source}]
    assert board.g.cards[source].card_id == card_id
    assert board.p(target).deck == deck[n:] and board.p(1 - target).deck == other
    assert board.p(target).trash[:n] == deck[:n]


def test_mill_cards_go_to_owner_trash_until_empty_and_lose_on_draw(board):
    del board.p(1).deck[1:]
    last = board.p(1).deck[0]
    cast(board, ELEGY, target_player=1)
    assert board.p(1).deck == [] and board.p(1).trash == [last] and board.st.phase == "main"
    board.do(type="end_turn")
    assert (board.st.phase, board.st.winner, board.st.win_reason) == ("game_over", 0, "deck_out")


def test_mill_empty_deck_has_no_effect(board):
    board.p(1).deck.clear()
    reject_cast(board, ELEGY, "spell.no_effect", target_player=1)
    uid = board.p(0).hand[0]
    offered = [c["target_player"] for c in legal_commands(board.g) if c.get("card") == uid]
    assert offered == [0]


def test_mill_magic_empty_deck_has_no_effect(board):
    board.p(1).deck.clear()
    board.mana(0, *([RED] * 4))
    d = board.demon(0, "SD-002")
    board.reject("spell.no_effect", type="use_magic", demon=d.uid, target_player=1)


def test_belial_trap(board):
    board.dice(3)
    deck = list(board.p(1).deck)
    uid, ev = cast(board, TRAP)
    assert of(ev, "dice_rolled") and board.pending["reason"] == "effect_target" and board.pending["player"] == 0
    board.choose(target_player=1)
    assert board.p(1).deck == deck[4:] and uid in board.p(0).trash


def test_belial_trap_fails(board):
    board.dice(4)
    decks = [list(board.p(p).deck) for p in (0, 1)]
    uid, ev = cast(board, TRAP)
    assert board.pending is None and [board.p(p).deck for p in (0, 1)] == decks and board.p(0).trash == [uid]


def test_belial_trap_both_decks_empty(board):
    board.p(0).deck.clear(), board.p(1).deck.clear()
    reject_cast(board, TRAP, "spell.no_effect")


def test_hell_blizzard(board):
    foe = board.demon(1, RUKH)                                          # HP 40 得點 1
    del board.p(0).deck[6:]
    deck = list(board.p(0).deck)
    magic(board, "SD-000", target=foe.uid)
    p = board.pending
    assert (p["kind"], p["player"], p["min"], p["max"], p["reason"]) == ("count", 0, 1, 6, "mill_damage")
    for bad in (0, 7):
        board.reject("choice.invalid", type="choose", player=0, count=bad)
    ev = board.choose(count=4)
    assert of(ev, "deck_discarded")[0]["cards"] == deck[:4] and board.p(0).deck == deck[4:]
    ev = board.choose(count=0)                                          # 不追加(官方 Q&A:可以看了再追加)
    dealt = of(ev, "damage_dealt")[0]
    assert (dealt["amount"], dealt["attribute"]) == (40, "water")
    assert board.p(1).battle is None and board.p(0).score == 1


def test_hell_blizzard_last_card_is_not_asked(board):
    foe = board.demon(1, RUKH)
    del board.p(0).deck[1:]
    magic(board, "SD-000", target=foe.uid)
    assert board.pending is None and board.p(0).deck == [] and board.d(foe.uid).damage == 10
    assert board.st.phase == "main"


def test_hell_blizzard_needs_deck(board):
    foe = board.demon(1, RUKH)
    board.p(0).deck.clear()
    board.mana(0, *([RED] * 3))
    d = board.demon(0, "SD-000")
    board.reject("spell.no_effect", type="use_magic", demon=d.uid, target=foe.uid)


def test_hell_blizzard_water_barrier(board):
    foe = board.demon(1, "SD-024")                                      # 【結界水】
    deck = list(board.p(0).deck)
    ev = magic(board, "SD-000", target=foe.uid)[1]
    # ルシファーフロスト是闇屬性:魔法不會被【結界水】擋下,但水的傷害無效
    assert "magic_nullified" not in types(ev)
    board.choose(count=2)
    ev = board.choose(count=0)
    assert of(ev, "damage_nullified")[0]["barrier"] == "water"
    assert board.d(foe.uid).damage == 0 and board.p(0).deck == deck[2:]


# ---------------------------------------------------------------- 得點

def test_ragnarok_wins(board):
    board.dice(1)
    ev = cast(board, RAGNAROK)[1]
    gained = of(ev, "score_gained")[0]
    assert (gained["player"], gained["amount"], gained["total"]) == (0, 20, 20)
    assert (board.st.phase, board.st.winner, board.st.win_reason) == ("game_over", 0, "score")


@pytest.mark.parametrize("roll", (2, 6))
def test_ragnarok_fails(board, roll):
    board.dice(roll)
    uid, _ = cast(board, RAGNAROK)
    assert board.p(0).score == 0 and board.st.phase == "main" and board.p(0).trash == [uid]


@pytest.mark.parametrize("roll,scores", ((1, [0, 0]), (2, [0, 0]), (3, [15, 8])))
def test_armageddon(board, roll, scores):
    board.p(0).score, board.p(1).score = 15, 8
    board.dice(roll)
    uid, ev = cast(board, ARMAGEDDON)
    assert [p.score for p in board.st.players] == scores
    assert of(ev, "scores_reset") == ([{"type": "scores_reset", "by": uid}] if roll < 3 else [])


# ---------------------------------------------------------------- 抽牌、捨牌、墓地

@pytest.mark.parametrize("card_id,n", ((CAPSULE, 1), (SPEED, 2)))
def test_both_players_draw(board, card_id, n):
    decks = [list(board.p(p).deck) for p in (0, 1)]
    ev = cast(board, card_id)[1]
    for p in (0, 1):
        assert board.p(p).hand == decks[p][:n] and board.p(p).deck == decks[p][n:]
    assert [e["player"] for e in of(ev, "card_drawn")] == [0] * n + [1] * n


def test_both_draw_short_deck(board):
    del board.p(1).deck[1:]
    cast(board, SPEED)
    assert len(board.p(0).hand) == 2 and len(board.p(1).hand) == 1 and board.st.phase == "main"


def test_nagahisa(board):
    holy = [board.trash(0, UNICORN), board.trash(0, RUKH)]
    board.trash(0, SEKIRYU), board.trash(0, WINGS)                      # 熱的仲魔、聖的魔裝都不能選
    cast(board, NAGAHISA)
    p = board.pending
    assert (p["candidates"], p["min"], p["max"]) == (holy, 1, 2)
    board.choose(cards=[holy[1]])
    assert board.p(0).hand == [holy[1]] and holy[0] in board.p(0).trash


def test_nagahisa_at_most_three(board):
    holy = [board.trash(0, RUKH) for _ in range(4)]
    cast(board, NAGAHISA)
    board.reject("choice.invalid", type="choose", player=0, cards=holy)
    board.choose(cards=holy[:3])
    assert sorted(board.p(0).hand) == sorted(holy[:3])


def test_nagahisa_without_holy_demon(board):
    board.trash(0, SEKIRYU)
    reject_cast(board, NAGAHISA, "spell.no_effect")


def test_emergency_assault(board):
    keep, drop = board.hand(0, MIZUCHI), [board.hand(0, RED), board.hand(0, BLUE)]
    deck = list(board.p(0).deck)
    cast(board, ASSAULT)
    assert (board.pending["min"], board.pending["max"]) == (1, 3)
    board.reject("choice.invalid", type="choose", player=0, cards=[])
    ev = board.choose(cards=drop)
    assert of(ev, "hand_discarded")[0]["cards"] == drop
    assert board.p(0).hand == [keep] + deck[:2]


def test_emergency_assault_needs_other_cards(board):
    reject_cast(board, ASSAULT, "spell.no_effect")


# ---------------------------------------------------------------- 交涉、合體

def test_come_with_me_takes_low_score_demon(board):
    low = board.demon(1, MIZUCHI)
    board.demon(1, SEKIRYU, "bench")
    board.dice(3)
    cast(board, COME)
    assert board.pending["reason"] == "negotiate_zone"                  # 只有一隻可以選,不問對象
    board.choose(zone="battle")
    assert board.p(0).battle.uid == low.uid and board.p(1).battle is None


def test_come_with_me_fails(board):
    board.demon(1, MIZUCHI)
    board.dice(4)
    cast(board, COME)
    assert board.pending is None and board.p(1).battle is not None and board.p(0).battle is None


def test_come_with_me_counts_harmonized_score(board):
    board.demon(1, UNICORN)                                             # 得點 3
    board.demon(1, MIZUCHI, "bench", extra=1)                           # 調和:得點 4
    reject_cast(board, COME, "spell.no_effect")


def test_need_your_power(board):
    foe = board.demon(1, SEKIRYU)
    board.dice(3)
    cast(board, NEED)
    board.choose(zone="bench")
    assert [d.uid for d in board.p(0).bench] == [foe.uid]


def test_need_your_power_fails_on_four(board):
    board.demon(1, SEKIRYU)
    board.dice(4)
    cast(board, NEED)
    assert board.p(1).battle is not None and not board.p(0).demons()


def accident(board, roll):
    a, b, c = board.demon(0, KETTSHI), board.demon(0, KETTSHI, "bench"), board.demon(0, MIZUCHI, "bench")
    big = board.hand(0, AZEL)
    board.dice(roll)
    uid, ev = cast(board, ACCIDENT)
    return a, b, c, big, uid


def test_fusion_accident_ignores_cost(board):
    a, b, c, big, uid = accident(board, 2)
    p = board.pending
    assert (p["reason"], p["player"]) == ("fusion_materials", 0)
    board.reject("choice.invalid", type="choose", player=0, cards=[a.uid])
    board.reject("choice.invalid", type="choose", player=0, cards=[a.uid, b.uid, c.uid])
    board.choose(cards=[a.uid, b.uid])
    board.choose(cards=[big])
    ev = board.choose(zone="battle")
    assert [e["reason"] for e in of(ev, "demon_trashed")] == ["fusion", "fusion"]
    assert board.p(0).battle.uid == big and [d.uid for d in board.p(0).bench] == [c.uid]
    assert board.p(0).score == board.p(1).score == 0 and uid in board.p(0).trash


def test_fusion_accident_can_give_up(board):
    a, b, c, big, uid = accident(board, 1)
    board.choose(cards=[])
    assert len(board.p(0).demons()) == 3 and board.p(0).hand == [big] and uid in board.p(0).trash


def test_fusion_accident_fails(board):
    a, b, c, big, uid = accident(board, 5)
    assert board.pending is None and len(board.p(0).demons()) == 3 and uid in board.p(0).trash


def test_fusion_accident_needs_two_demons_and_one_in_hand(board):
    board.demon(0, KETTSHI)
    big = board.hand(0, AZEL)
    reject_cast(board, ACCIDENT, "spell.no_effect")
    board.demon(0, KETTSHI, "bench")
    board.p(0).hand.remove(big)
    reject_cast(board, ACCIDENT, "spell.no_effect")


# ---------------------------------------------------------------- 全部氣絕、傷害

@pytest.mark.parametrize("card_id,hit,miss,immune", ((HAMAON, 5, 4, None), (MAHAMUDO, 4, 5, SERAPH)))
def test_faint_all_by_dice(board, card_id, hit, miss, immune):
    board.demon(1, SEKIRYU)
    other = board.demon(1, immune or MIZUCHI, "bench")
    mine = board.demon(0, MIZUCHI)
    board.dice(miss, hit)
    cast(board, card_id)
    assert board.pending is None and len(board.p(1).demons()) == 2
    cast(board, card_id)
    board.choose(target_player=1)
    assert [d.uid for d in board.p(1).demons()] == ([other.uid] if immune else [])
    assert board.p(0).battle.uid == mine.uid and board.p(0).score == 0


def test_hamaon_is_not_stopped_by_dark_barrier(board):
    board.demon(1, SERAPH)                                              # 【結界闇】擋不住聖
    board.dice(6)
    cast(board, HAMAON)                                                 # 只有一位有仲魔:不問
    assert not board.p(1).demons()


@pytest.mark.parametrize("card_id,amount", (("SC-023", 30), ("SC-024", 40)))
def test_magna(board, card_id, amount):
    foe = board.demon(1, SERAPH)
    board.dice(3, 2)
    cast(board, card_id)
    assert board.d(foe.uid).damage == 0
    ev = cast(board, card_id)[1]
    assert board.d(foe.uid).damage == amount and of(ev, "damage_dealt")[0]["attribute"] == "heat"


# ---------------------------------------------------------------- 結界

@pytest.mark.parametrize("card_id,attribute", (("SD-006", "dark"), ("SD-022", "heat"), ("SD-023", "wind"), ("SD-024", "water"),
                                               ("SC-017", "water"), ("SC-018", "heat"), ("SC-019", "wind")))
def test_barrier_demons(board, card_id, attribute):
    attacker = {"dark": MERKABAH, "heat": SEKIRYU, "wind": KETTSHI, "water": MIZUCHI}[attribute]
    board.demon(0, attacker)
    foe = board.demon(1, card_id, status=TAPPED)
    ev = board.do(type="attack")
    assert of(ev, "attack_nullified")[0]["barrier"] == attribute and board.d(foe.uid).damage == 0


@pytest.mark.parametrize("card_id,attribute", (("SD-050", "wind"), ("SC-028", "dark"), ("SC-031", "heat"), (WINGS, "water")))
def test_barrier_equips(board, card_id, attribute):
    holy = board.demon(0, RUKH)
    uid, _ = equip(board, card_id, holy)
    assert board.g.barriers_of(board.d(holy.uid)) == {attribute}
    cast(board, "FD-112", target=uid)                                   # パトラ:魔裝送墓地,結界跟著消失
    assert board.g.barriers_of(board.d(holy.uid)) == frozenset()


@pytest.mark.parametrize("attacker", (MERKABAH, MIZUCHI))
def test_two_barriers(board, attacker):
    board.demon(0, attacker)
    foe, _ = worn(board, 1, SERAPH, WINGS, status=TAPPED)
    ev = board.do(type="attack")
    assert "attack_nullified" in types(ev) and board.d(foe.uid).damage == 0


def test_two_barriers_do_not_stop_other_attributes(board):
    board.demon(0, SEKIRYU)
    foe, _ = worn(board, 1, SERAPH, WINGS, status=TAPPED)
    board.do(type="attack")
    assert board.d(foe.uid).damage == 40


def test_land_disables_equip_barrier(board):
    board.demon(0, MIZUCHI)
    foe, _ = worn(board, 1, SERAPH, WINGS, status=TAPPED)
    cast(board, ICE_LAND)
    assert board.g.barriers_of(board.d(foe.uid)) == {"dark"}
    board.do(type="attack")
    assert board.d(foe.uid).damage == 40                                # 20 + アイスランド 20


def test_equip_barrier_stops_spell_damage_and_magic(board):
    foe, _ = worn(board, 1, RUKH, WINGS)
    ev = cast(board, "FD-129", target=foe.uid)[1]                       # ブフ:水 10
    assert of(ev, "damage_nullified")[0]["barrier"] == "water"
    ev = magic(board, "FD-036", target=foe.uid)[1]                      # イチゴフロスト(水)的魔法
    assert of(ev, "magic_nullified")[0]["barrier"] == "water" and board.d(foe.uid).damage == 0


def test_snapshot_lists_barriers(board):
    worn(board, 0, SERAPH, WINGS)
    board.demon(1, MIZUCHI)
    s = snapshot(board.g, 0)
    assert s["players"][0]["battle"]["barriers"] == ["dark", "water"] and s["players"][1]["battle"]["barriers"] == []
    assert "barrier" not in s["players"][0]["battle"]


# ---------------------------------------------------------------- 必殺

@pytest.mark.parametrize("card_id,foe,attack", (
    ("SC-006", UNICORN, 80), ("SC-016", UNICORN, 50),
    ("SC-010", MERKABAH, 80), ("SC-012", MERKABAH, 40), ("SC-013", MERKABAH, 50)))
def test_bonus_finishers(board, card_id, foe, attack):
    board.demon(0, card_id)
    board.demon(1, foe, status=TAPPED)
    assert of(board.do(type="attack"), "damage_dealt")[0]["amount"] == attack


def test_bonus_finisher_not_used_against_others(board):
    board.demon(0, "SC-010")
    board.demon(1, SERAPH, status=TAPPED)
    ev = board.do(type="attack")
    assert "finisher_used" not in types(ev) and of(ev, "damage_dealt")[0]["amount"] == 50


@pytest.mark.parametrize("roll,attack", ((1, 20), (3, 20), (5, 20), (2, 10)))
def test_onibi(board, roll, attack):
    board.demon(0, "SD-021")
    board.demon(1, SEKIRYU, status=TAPPED)
    board.dice(roll)
    assert of(board.do(type="attack"), "damage_dealt")[0]["amount"] == attack


# ---------------------------------------------------------------- 限定屬性的魔裝

BY_ATTRIBUTE = {"water": MIZUCHI, "heat": SEKIRYU, "holy": RUKH, "dark": MERKABAH, "wind": "FD-054"}
JA = {"聖": "holy", "闇": "dark", "熱": "heat", "風": "wind", "水": "water"}


def test_equip_attribute_matches_effect_text():
    expected = {}
    for c in load_cards().values():
        m = re.match(r"([聖闇熱風水])の仲魔に魔装する。", c.effect_ja or "") if c.type == "equip" else None
        if m:
            expected[c.id] = JA[m.group(1)]
            assert c.attribute == expected[c.id], c.id                  # 與左下的屬性圖示一致
    assert EQUIP_ATTRIBUTE == expected and len(expected) == 15
    assert set(EQUIP_BARRIERS) == {"SD-050", "SC-028", "SC-031", "SC-032"}


@pytest.mark.parametrize("card_id,attack,hp", (
    ("SD-044", 40, -10), ("SD-046", 30, 0), ("SD-047", 40, 40), ("SD-048", 20, 20), ("SD-049", 30, -10),
    ("SC-034", 40, 0), ("SC-035", 60, 0), ("SC-036", 30, 30)))
def test_stat_equips(board, card_id, attack, hp):
    attribute = EQUIP_ATTRIBUTE[card_id]
    d = board.demon(0, BY_ATTRIBUTE[attribute])
    before = board.g.attack_of(d), board.g.hp_of(d)
    wrong = board.demon(1, next(v for k, v in BY_ATTRIBUTE.items() if k != attribute))
    board.mana(0, *([BLUE] * 8))
    uid = board.hand(0, card_id)
    assert [c["target"] for c in legal_commands(board.g) if c["type"] == "equip"] == [d.uid]
    board.reject("equip.attribute", type="equip", card=uid, target=wrong.uid)
    board.do(type="equip", card=uid, target=d.uid)
    d = board.d(d.uid)
    assert (board.g.attack_of(d), board.g.hp_of(d)) == (before[0] + attack, before[1] + hp)


def test_shadow_curtain_fits_any_attribute(board):
    for i, card_id in enumerate(BY_ATTRIBUTE.values()):
        d = board.demon(i % 2, card_id, "battle" if i < 2 else "bench")
        equip(board, "SD-045", d)
        assert board.g.hp_of(board.d(d.uid)) == load_cards()[card_id].hp + 40


def test_equip_attribute_can_go_on_opponents_demon(board):
    foe = board.demon(1, MERKABAH, damage=40)                           # 闇 50/50
    equip(board, "SD-044", foe)                                         # HP -10 → 氣絕
    assert board.p(1).battle is None and board.p(0).score == 4


def test_equip_attribute_no_candidate_hint(board):
    board.demon(0, MIZUCHI)
    board.mana(0, *([BLUE] * 4))
    uid = board.hand(0, HAMMER)
    hint = next(h for h in snapshot(board.g, 0)["blocked"] if h.get("card") == uid)
    assert hint["code"] == "equip.attribute"


def lost_target(board, *others):
    """裝ドワーフハンマー時,對手翻開天誅殺使目標氣絕。"""
    target = board.demon(0, SEKIRYU)
    rest = [board.demon(0, o, "bench") for o in others]
    board.seal(1, TENCHU)
    board.dice(1)
    uid, _ = equip(board, HAMMER, target)
    board.choose(use=True)
    if board.pending is not None and board.pending["reason"] == "effect_target":
        board.choose(target=target.uid)
    return uid, rest


def test_equip_retarget_only_matching_attribute(board):
    uid, (heat, water) = lost_target(board, "SD-023", MIZUCHI)
    p = board.pending
    assert (p["reason"], p["selections"]) == ("equip_lost", [{"target": heat.uid}])
    board.reject("choice.invalid", type="choose", player=0, use=True, target=water.uid)
    board.choose(use=True, target=heat.uid)
    assert board.d(heat.uid).equips == [uid]


def test_equip_lost_without_matching_attribute_goes_to_trash(board):
    uid, (water,) = lost_target(board, MIZUCHI)
    assert board.pending is None and uid in board.p(0).trash and board.d(water.uid).equips == []


# ---------------------------------------------------------------- 橫置來使用的魔裝

def use_equip(board, d, uid, **fields):
    return board.do(type="use_magic", demon=d.uid, equip=uid, **fields)


@pytest.mark.parametrize("target", (0, 1))
def test_snow_kanzashi(board, target):
    d, uid = worn(board, 0, MIZUCHI, KANZASHI)
    deck = list(board.p(target).deck)
    ev = use_equip(board, d, uid, target_player=target)
    assert of(ev, "deck_discarded")[0]["cards"] == deck[:1] and board.p(target).deck == deck[1:]
    assert board.d(d.uid).status == TAPPED
    board.reject("magic.not_ready", type="use_magic", demon=d.uid, equip=uid, target_player=target)


def test_frost_doll(board):
    d, uid = worn(board, 0, MIZUCHI, DOLL)
    deck = list(board.p(0).deck)
    use_equip(board, d, uid)
    assert board.p(0).hand == deck[:1] and board.d(d.uid).status == TAPPED


def test_blizzard_aura_discards_at_random(board):
    d, uid = worn(board, 0, MIZUCHI, AURA)
    hand = [board.hand(1, c) for c in (RED, BLUE, COIN, MIZUCHI)]
    seen = set()
    for seed in range(12):
        board.g.rng.seed(seed)
        board.p(1).hand, board.d(d.uid).status = list(hand), READY
        ev = use_equip(board, d, uid, target_player=1)
        assert board.pending is None and "hand_revealed" not in types(ev)
        gone = of(ev, "hand_discarded")[0]["cards"]
        assert len(gone) == 1 and sorted(board.p(1).hand + gone) == sorted(hand) and gone[0] in board.p(1).trash
        seen.add(gone[0])
    assert len(seen) > 1                                                # 不是固定捨某一張


def test_blizzard_aura_empty_hand(board):
    d, uid = worn(board, 0, MIZUCHI, AURA)
    board.reject("spell.no_effect", type="use_magic", demon=d.uid, equip=uid, target_player=1)


@pytest.mark.parametrize("card_id", (KANZASHI, AURA, DOLL))
def test_tap_equips_need_water_and_controller(board, card_id):
    board.mana(0, *([BLUE] * 8))
    uid = board.hand(0, card_id)
    heat = board.demon(0, SEKIRYU)
    board.reject("equip.attribute", type="equip", card=uid, target=heat.uid)
    foe, worn_uid = worn(board, 1, MIZUCHI, card_id)
    board.hand(1, RED)
    assert not [c for c in legal_commands(board.g) if c["type"] == "use_magic"]      # 裝在對手仲魔上的由對手使用
    board.reject("target.invalid", type="use_magic", demon=foe.uid, equip=worn_uid)
