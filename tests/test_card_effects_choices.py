"""card-effects:擲骰、交涉、合體、回合內的加減值、手牌 / 墓地 / 傷害標示的選擇、魔裝的持續效果。"""
import dataclasses

import pytest

from conftest import BLUE, RED, types

from devil.api.views import filter_events, snapshot
from devil.engine import legal_commands
from devil.engine.state import ASLEEP, READY, TAPPED

MIZUCHI = "FD-053"      # 水 20/20 得點 2 費用 2
KUDA = "FD-043"         # 熱 30/30 得點 2 費用 4
GINGITSUNE = "FD-054"   # 風 40/40 得點 3 費用 5
SEKIRYU = "FD-064"      # 熱 40/50 得點 4 費用 6
VETALA = "FD-050"       # 熱 20/10 得點 2 費用 1
MAKARA = "FD-042"       # 水 20/20【結界熱】
VAMPIRE = "FD-075"      # 風 20/20【結界水】
KOKATORISU = "FD-048"   # 熱 20/20【結界風】
MERKABAH = "FD-023"     # 闇 50/50 テンシ
NISROCH, NEKOMATA, PRINCE, CAIT, WATCHER = "FD-024", "FD-025", "FD-034", "FD-058", "FD-071"
MICHAEL, ANKOU, SANDMAN, HEL, LANTERN, SHEEP = "FD-005", "FD-006", "FD-012", "FD-014", "FD-026", "FD-029"
INISHIE, MUDOON, VINECON, KAI, KANAME = "FD-085", "FD-086", "FD-092", "FD-093", "FD-095"
FOREST, ICE, FIRE, TARUKAJA, ZANMA, CASHBANK = "FD-096", "FD-098", "FD-099", "FD-100", "FD-102", "FD-103"
NEGO4, DARKPALACE, RECARM, NEGO5, JIAI, SUKUKAJA = "FD-104", "FD-105", "FD-106", "FD-108", "FD-109", "FD-111"
DEVIDAS, MARIN, YAKATA, LAB, NEGO3, NEGO2, NEGO1, MUDO, ZAN = (
    "FD-114", "FD-115", "FD-121", "FD-122", "FD-123", "FD-124", "FD-125", "FD-127", "FD-128")
NECROMA, PARALAMA, JIBABOO, SHURA, PATRA = "FD-140", "FD-142", "FD-145", "FD-146", "FD-112"


def cast(board, card_id, **fields):
    board.mana(0, *([BLUE] * 6))
    uid = board.hand(0, card_id)
    return uid, board.late(type="cast_spell", card=uid, **fields)


def reject_cast(board, card_id, code, **fields):
    board.mana(0, *([BLUE] * 6))
    uid = board.hand(0, card_id)
    board.reject(code, type="cast_spell", card=uid, **fields)


def magic(board, card_id, zone="battle", **fields):
    board.mana(0, *([RED] * 6))
    d = board.demon(0, card_id, zone)
    return d, board.late(type="use_magic", demon=d.uid, **fields)


def reject_choose(board, code, player=None, **fields):
    board.reject(code, type="choose", player=board.pending["player"] if player is None else player, **fields)


def rolls(events):
    return [e["value"] for e in events if e["type"] == "dice_rolled"]


# ---------------------------------------------------------------- 擲骰:成功才有效果

@pytest.mark.parametrize("card_id, amount, hit, miss", [(ZAN, 20, 3, 4), (ZANMA, 50, 1, 6)])
def test_dice_damage_spell(board, card_id, amount, hit, miss):
    d = board.demon(1, SEKIRYU, "bench", extra=1)
    board.demon(1, SEKIRYU)
    board.dice(hit)
    uid, ev = cast(board, card_id, target=d.uid)
    assert rolls(ev) == [hit] and ev[types(ev).index("dice_rolled")]["player"] == 0
    hits = [e for e in ev if e["type"] == "damage_dealt"]
    assert [(e["demon"], e["amount"], e["attribute"]) for e in hits] == [(d.uid, amount, "wind")]
    assert uid in board.p(0).trash
    d.damage = 0
    board.dice(miss)
    before = len(board.p(0).mana_up)
    uid2, ev = cast(board, card_id, target=d.uid)
    assert rolls(ev) == [miss] and "damage_dealt" not in types(ev)
    assert d.damage == 0 and uid2 in board.p(0).trash                   # 失敗:費用照付、降魔進墓地
    assert len(board.p(0).mana_up) < before + 6


def test_dice_spell_blocked_by_barrier(board):
    d = board.demon(1, KOKATORISU)
    board.dice(1)
    _, ev = cast(board, ZAN, target=d.uid)
    assert "damage_nullified" in types(ev) and d.damage == 0


def test_lantern_agi_odd_faces(board):
    d = board.demon(1, SEKIRYU)
    board.dice(5)
    me, ev = magic(board, LANTERN, "bench", target=d.uid)
    assert d.damage == 10 and me.status == TAPPED
    me.status = READY
    board.dice(2)
    ev = board.do(type="use_magic", demon=me.uid)
    assert board.pending is None and "effect_fizzled" not in types(ev)  # 失敗:不用選對象
    assert d.damage == 10 and me.status == TAPPED                        # 失敗仍然橫置


def test_mudo_faints_and_scores(board):
    d = board.demon(1, SEKIRYU)
    board.dice(3)
    _, ev = cast(board, MUDO, target=d.uid)
    assert board.p(1).battle is None and board.p(0).score == 4
    assert "effect_faint" in types(ev)


def test_mudo_miss_and_dark_barrier(board):
    d = board.demon(1, SEKIRYU)
    board.dice(4)
    cast(board, MUDO, target=d.uid)
    assert board.p(1).battle is d and board.p(0).score == 0
    card = board.g.db[SEKIRYU]
    board.g.db = dict(board.g.db, **{SEKIRYU: dataclasses.replace(
        card, ability=dataclasses.replace(board.g.db[MAKARA].ability, barrier_attribute="dark"))})
    board.dice(1)
    _, ev = cast(board, MUDO, target=d.uid)
    assert "damage_nullified" in types(ev) and board.p(1).battle is d


def test_sandman_sleep(board):
    d = board.demon(1, SEKIRYU)
    board.dice(2)
    me, ev = magic(board, SANDMAN, "bench", target=d.uid)
    assert d.status == ASLEEP
    me.status = READY
    other = board.demon(1, MIZUCHI, "bench")
    board.reject("target.invalid", type="use_magic", demon=me.uid, target=d.uid)        # 使用時不指定對象
    board.dice(1)
    board.do(type="use_magic", demon=me.uid)
    p = board.pending                                                    # 擲骰之後才選;已經沉睡的不能選
    assert (p["kind"], p["player"], p["reason"]) == ("demon", 0, "effect_target")
    assert sorted(p["candidates"]) == sorted([me.uid, other.uid])
    reject_choose(board, "choice.invalid", target=d.uid)
    board.choose(target=other.uid)
    assert board.d(other.uid).status == ASLEEP


def test_sheep_sleeps_all_of_one_player(board):
    a, b = board.demon(1, SEKIRYU), board.demon(1, MIZUCHI, "bench", status=ASLEEP)
    mine = board.demon(0, MIZUCHI, "bench")
    board.dice(1)
    me, ev = magic(board, SHEEP, target_player=1)
    assert a.status == ASLEEP and b.status == ASLEEP and mine.status == READY
    assert [e["demon"] for e in ev if e["type"] == "demon_status" and e["status"] == ASLEEP] == [a.uid]
    me.status = READY
    board.mana(0, *([RED] * 6))
    board.dice(2)
    ev = board.do(type="use_magic", demon=me.uid)        # 玩家 1 的全都睡了:能選的只剩自己,不用問
    assert board.pending is None and board.d(mine.uid).status == ASLEEP
    assert board.d(me.uid).status == ASLEEP                             # 自己也是自己的仲魔,一起沉睡


def test_inishie_odd_faints_chosen_player_without_score(board):
    board.demon(1, SEKIRYU), board.demon(1, MIZUCHI, "bench")
    mine = board.demon(0, MIZUCHI)
    board.dice(5)
    _, ev = cast(board, INISHIE, target_player=1)
    assert board.p(1).demons() == [] and board.p(0).battle is mine
    assert board.p(0).score == 0 and "score_gained" not in types(ev)


def test_inishie_even_faints_own(board):
    theirs = board.demon(1, SEKIRYU)
    board.demon(0, MIZUCHI), board.demon(0, KUDA, "bench")
    board.dice(2)
    cast(board, INISHIE, target_player=1)
    assert board.p(0).demons() == [] and board.p(1).battle is theirs
    assert board.p(1).score == 0


def test_inishie_needs_demons_on_chosen_side(board):
    reject_cast(board, INISHIE, "spell.no_effect")                      # 雙方場上都沒有仲魔
    reject_cast(board, MUDOON, "spell.no_effect")
    board.demon(0, MIZUCHI)
    reject_cast(board, INISHIE, "target.invalid", target_player=1)      # 使用時不指定對象


def test_mudoon_faints_all_without_score(board):
    board.demon(1, SEKIRYU), board.demon(1, MIZUCHI, "bench")
    board.dice(3)
    _, ev = cast(board, MUDOON, target_player=1)
    assert board.p(1).demons() == [] and board.p(0).score == 0
    assert [e["attribute"] for e in ev if e["type"] == "effect_faint"] == ["dark", "dark"]
    board.demon(1, SEKIRYU)
    board.dice(4)
    cast(board, MUDOON, target_player=1)
    assert len(board.p(1).demons()) == 1


def test_kai_setsuna_roll_times_ten_ignores_barrier(board):
    d = board.demon(1, MAKARA, extra=2)                                 # 60/60,【結界熱】
    board.dice(4)
    _, ev = cast(board, KAI, target=d.uid)
    hit = next(e for e in ev if e["type"] == "damage_dealt")
    assert hit["amount"] == 40 and hit["attribute"] is None and d.damage == 40


def test_kaname_mirai_choose_up_to_roll(board):
    d = board.demon(1, SEKIRYU, damage=40)
    board.dice(3)
    uid, ev = cast(board, KANAME, target=d.uid)
    p = board.pending
    assert (p["kind"], p["player"], p["min"], p["max"]) == ("count", 0, 1, 3)
    assert uid not in board.p(0).trash                                  # 還沒結算完
    board.reject("pending.required", type="end_turn")
    reject_choose(board, "turn.not_yours", player=1, count=1)
    reject_choose(board, "choice.invalid", count=4)
    reject_choose(board, "choice.invalid", count=0)
    ev = board.choose(count=2)
    assert board.d(d.uid).damage == 20 and board.pending is None and uid in board.p(0).trash
    assert types(ev) == ["damage_removed"]


def test_kaname_mirai_limited_by_counters(board):
    d = board.demon(1, SEKIRYU, damage=10)
    board.dice(6)
    cast(board, KANAME, target=d.uid)
    assert board.pending is None and d.damage == 0                      # 只有 1 個可取:不用問
    reject_cast(board, KANAME, "spell.no_effect")                       # 沒有帶傷害標示的仲魔


def test_choose_without_pending_rejected(board):
    board.reject("pending.none", type="choose", count=1)


def test_ankou_rolls_at_own_turn_start(board):
    d = board.demon(1, ANKOU, status=TAPPED)
    board.dice(5)
    ev = board.do(type="end_turn")
    states = [e["status"] for e in ev if e["type"] == "demon_status" and e["demon"] == d.uid]
    assert states == [READY, ASLEEP] and d.status == ASLEEP              # 先恢復,再擲骰
    assert types(ev).index("dice_rolled") < types(ev).index("card_drawn")
    board.do(type="end_turn")                                           # 換玩家 0 的回合:不擲骰
    board.dice(6)
    ev = board.do(type="end_turn")
    assert rolls(ev) == [6] and d.status == TAPPED                      # 沉睡 → 橫置,6 不睡


# ---------------------------------------------------------------- 交涉

def test_negotiate_takes_demon_with_everything(board):
    d = board.demon(1, SEKIRYU, damage=20, status=TAPPED)
    shell = board.new(1, SHURA)
    d.equips.append(shell)
    board.dice(4)
    uid, ev = cast(board, NEGO4, target=d.uid)
    assert board.pending["kind"] == "zone" and board.pending["options"] == ["battle", "bench"]
    ev = board.choose(zone="bench")
    assert board.p(1).battle is None and board.p(0).bench == [d]
    assert (d.damage, d.status, d.equips) == (20, TAPPED, [shell])
    assert ev[0] == {"type": "demon_taken", "player": 0, "from_player": 1, "demon": d.uid, "zone": "bench",
                     "by": uid}
    assert snapshot(board.g, "all")["players"][0]["bench"][0]["owner"] == 1


def test_negotiate_single_free_zone_and_owner_keeps_cards(board):
    board.demon(0, GINGITSUNE)
    d = board.demon(1, MIZUCHI, "bench")
    attacker = board.demon(1, SEKIRYU)
    board.dice(1)
    cast(board, NEGO1, target=d.uid)
    assert board.pending is None and board.p(0).bench == [d]            # 交戰區有仲魔:自動放備戰區
    board.do(type="swap", target=d.uid)
    board.do(type="end_turn")
    board.do(type="attack")                                             # 對手打倒被搶走的仲魔
    assert d.uid in board.p(1).trash and board.p(1).score == 2          # 卡回所有者的墓地,得點給打倒的人


@pytest.mark.parametrize("card_id, faces", [(NEGO1, {1}), (NEGO2, {1, 2}), (NEGO3, {1, 2, 3}),
                                            (NEGO4, {1, 2, 3, 4}), (NEGO5, {1, 2, 3, 4, 5})])
def test_negotiate_faces(board, card_id, faces):
    board.demon(0, GINGITSUNE)
    for face in range(1, 7):
        d = board.demon(1, MIZUCHI)
        board.p(0).bench.clear()
        board.dice(face)
        cast(board, card_id, target=d.uid)
        assert (board.p(0).bench == [d]) == (face in faces), face


def test_negotiate_limits(board):
    mine = board.demon(0, MIZUCHI)
    d = board.demon(1, SEKIRYU)
    reject_cast(board, NEGO5, "target.invalid", target=d.uid)           # 使用時不指定對象(擲骰之後才選)
    board.demon(0, MIZUCHI, "bench"), board.demon(0, MIZUCHI, "bench")
    reject_cast(board, NEGO5, "negotiate.field_full")
    assert not [c for c in legal_commands(board.g) if c["type"] == "cast_spell"]


# ---------------------------------------------------------------- 合體

def test_fusion_flow(board):
    a = board.demon(0, MIZUCHI, extra=1)                                # 調和 2 張:費用只算一隻(2)
    b = board.demon(0, KUDA, "bench")                                   # 費用 4
    c = board.demon(0, VETALA, "bench")                                 # 費用 1
    six = board.hand(0, SEKIRYU)                                        # 費用 6
    nine = board.hand(0, "FD-004")                                      # 費用 9
    uid, ev = cast(board, YAKATA)
    p = board.pending
    assert (p["kind"], p["min"], p["max"], sorted(p["candidates"])) == ("cards", 0, 3, sorted([a.uid, b.uid, c.uid]))
    reject_choose(board, "choice.invalid", cards=[a.uid])
    reject_choose(board, "choice.invalid", cards=[a.uid, c.uid])        # 2 + 1 + 2 隻 = 5:叫不出任何手牌
    board.choose(cards=[a.uid, b.uid])                                  # 2 + 4 + 2 隻 = 8
    assert board.pending["candidates"] == [six]                         # 費用 9 的叫不出來
    board.choose(cards=[six])
    assert board.pending["kind"] == "zone" and board.pending["options"] == ["battle", "bench"]
    ev = board.choose(zone="battle")
    assert [e["reason"] for e in ev if e["type"] == "demon_trashed"] == ["fusion", "fusion"]
    assert board.p(0).battle.uid == six and board.p(0).bench == [c]
    assert set(a.stack + b.stack) <= set(board.p(0).trash) and uid in board.p(0).trash
    assert board.p(0).score == board.p(1).score == 0 and nine in board.p(0).hand
    assert len(board.p(0).mana_up) == 6                                 # 合體卡與叫出的仲魔都不用付費


def test_fusion_three_materials(board):
    a, b, c = board.demon(0, MIZUCHI), board.demon(0, KUDA, "bench"), board.demon(0, VETALA, "bench")
    nine = board.hand(0, "FD-004")
    cast(board, LAB)
    board.choose(cards=[a.uid, b.uid, c.uid])                           # 2 + 4 + 1 + 3 隻 = 10
    board.choose(cards=[nine])
    board.choose(zone="bench")
    assert board.p(0).battle is None and [d.uid for d in board.p(0).bench] == [nine]


def test_fusion_unusable(board):
    board.demon(0, MIZUCHI)
    board.hand(0, VETALA)
    reject_cast(board, YAKATA, "spell.no_effect")                       # 只有 1 隻
    board.demon(0, VETALA, "bench")
    board.p(0).hand.clear()
    board.hand(0, "FD-004")
    reject_cast(board, YAKATA, "spell.no_effect")                       # 2 + 1 + 2 = 5 < 9


# ---------------------------------------------------------------- 回合內的加減值

@pytest.mark.parametrize("card_id, amount", [(TARUKAJA, 30), (SUKUKAJA, 20)])
def test_attack_buff_until_end_of_turn(board, card_id, amount):
    d = board.demon(0, MIZUCHI)
    foe = board.demon(1, SEKIRYU)
    _, ev = cast(board, card_id, target=d.uid)
    assert board.g.attack_of(d) == 20 + amount
    assert snapshot(board.g, "all")["players"][0]["battle"]["attack"] == 20 + amount
    ev = board.do(type="attack")
    assert foe.damage == 20 + amount
    assert "effects_expired" in types(ev) and board.g.attack_of(d) == 20 if board.g.find_demon(d.uid) else True


def test_magic_attack_mods(board):
    foe = board.demon(1, MIZUCHI)
    me, ev = magic(board, NISROCH, "bench", target=foe.uid)
    assert board.g.attack_of(foe) == 10
    me.status = READY
    board.do(type="use_magic", demon=me.uid, target=foe.uid)
    me.status = READY
    board.do(type="use_magic", demon=me.uid, target=foe.uid)
    assert board.g.attack_of(foe) == 0                                  # 最低 0
    cat = board.demon(0, CAIT, "bench")
    board.do(type="use_magic", demon=cat.uid, target=cat.uid)
    assert board.g.attack_of(cat) == 20
    board.do(type="end_turn")
    assert board.g.attack_of(foe) == 20 and board.g.attack_of(cat) == 10


@pytest.mark.parametrize("card_id, attribute, demon, barrier", [
    (FOREST, "wind", GINGITSUNE, KOKATORISU), (ICE, "water", MIZUCHI, VAMPIRE), (FIRE, "heat", KUDA, MAKARA)])
def test_land(board, card_id, attribute, demon, barrier):
    mine = board.demon(0, demon)
    wall = board.demon(1, barrier)
    other = board.demon(1, MERKABAH, "bench")
    base = board.g.attack_of(mine)
    _, ev = cast(board, card_id)
    assert {"type": "land_set", "attribute": attribute, "by": _} in ev
    assert board.g.attack_of(mine) == base + 20 and board.g.attack_of(other) == 50
    assert board.g.barriers_of(wall) == frozenset()
    late = board.demon(0, demon, "bench")                               # 之後出場的同屬性仲魔也 +20
    assert board.g.attack_of(late) == base + 20
    ev = board.do(type="attack")
    assert "attack_nullified" not in types(ev)                          # 結界無效:攻擊打得進去
    assert board.g.attack_of(late) == base and board.st.lands == []


# ---------------------------------------------------------------- 手牌

def test_vinecon_discards_all_and_draws_five(board):
    a, b = board.hand(0, MIZUCHI), board.hand(0, KUDA)
    top = board.p(0).deck[:5]
    uid, ev = cast(board, VINECON)
    assert board.p(0).hand == top and {a, b, uid} <= set(board.p(0).trash)
    assert [e["cards"] for e in ev if e["type"] == "hand_discarded"] == [[a, b]]


def test_vinecon_with_empty_hand(board):
    _, ev = cast(board, VINECON)
    assert "hand_discarded" not in types(ev) and len(board.p(0).hand) == 5


def test_dark_palace_discard_two_draw_three(board):
    a, b, c = board.hand(0, MIZUCHI), board.hand(0, KUDA), board.hand(0, RED)
    top = board.p(0).deck[:3]
    uid, ev = cast(board, DARKPALACE)
    p = board.pending
    assert (p["kind"], p["min"], p["max"], p["candidates"]) == ("cards", 2, 2, [a, b, c])
    reject_choose(board, "choice.invalid", cards=[a])
    reject_choose(board, "choice.invalid", cards=[a, a])
    reject_choose(board, "choice.invalid", cards=[a, uid])
    board.choose(cards=[a, c])
    assert board.p(0).hand == [b] + top and {a, c, uid} <= set(board.p(0).trash)


def test_dark_palace_needs_two_other_cards(board):
    board.hand(0, MIZUCHI)
    reject_cast(board, DARKPALACE, "spell.no_effect")


def test_hel_death_blizzard(board):
    foe = board.demon(1, SEKIRYU)
    a, b, c = board.hand(0, MIZUCHI), board.hand(0, KUDA), board.hand(0, RED)
    me, ev = magic(board, HEL, "bench", target=foe.uid)
    assert (board.pending["min"], board.pending["max"]) == (1, 3)
    ev = board.choose(cards=[a, b])
    hit = next(e for e in ev if e["type"] == "damage_dealt")
    assert hit["amount"] == 20 and hit["attribute"] is None and board.p(0).hand == [c]


def test_hel_blocked_by_water_barrier_and_needs_hand(board):
    wall = board.demon(1, VAMPIRE)
    plain = board.demon(1, SEKIRYU, "bench")
    me = board.demon(0, HEL, "bench")
    board.reject("spell.no_effect", type="use_magic", demon=me.uid, target=plain.uid)   # 沒有手牌
    board.hand(0, MIZUCHI)
    ev = board.do(type="use_magic", demon=me.uid, target=wall.uid)
    assert "magic_nullified" in types(ev) and board.pending is None and len(board.p(0).hand) == 1


@pytest.mark.parametrize("via", ["spell", "magic"])
def test_marin_karin_victim_chooses(board, via):
    a, b = board.hand(1, MIZUCHI), board.hand(1, KUDA)
    if via == "spell":
        cast(board, MARIN, target_player=1)
    else:
        magic(board, NEKOMATA, target_player=1)
    p = board.pending
    assert (p["kind"], p["player"], p["candidates"], p["min"], p["max"]) == ("cards", 1, [a, b], 1, 1)
    assert snapshot(board.g, 0)["pending"] == {"kind": "wait", "player": 1}
    assert snapshot(board.g, 0)["legal"] == [] and snapshot(board.g, 1)["awaited"] == 1
    reject_choose(board, "turn.not_yours", player=0, cards=[a])
    ev = board.choose(cards=[b])
    assert board.p(1).hand == [a] and b in board.p(1).trash
    assert ev[0] == {"type": "hand_discarded", "player": 1, "cards": [b]}


def test_marin_karin_on_self_and_empty(board):
    reject_cast(board, MARIN, "spell.no_effect", target_player=1)
    board.p(0).hand.clear()
    reject_cast(board, MARIN, "spell.no_effect", target_player=0)       # 自己只剩這張降魔
    board.p(0).hand.clear()
    mine = board.hand(0, MIZUCHI)
    cast(board, MARIN, target_player=0)
    assert board.pending["player"] == 0 and board.pending["candidates"] == [mine]


def test_devidas_reveals_hand_to_user_only(board):
    a, b = board.hand(1, MIZUCHI), board.hand(1, KUDA)
    uid, ev = cast(board, DEVIDAS, target_player=1)
    reveal = next(e for e in ev if e["type"] == "hand_revealed")
    assert reveal == {"type": "hand_revealed", "player": 1, "to": 0, "cards": [a, b],
                      "card_ids": [board.g.cards[u].card_id for u in (a, b)]}
    assert "cards" in next(e for e in filter_events(ev, 0) if e["type"] == "hand_revealed")
    assert "cards" in next(e for e in filter_events(ev, 1) if e["type"] == "hand_revealed")
    board.p(1).hand.clear()
    reject_cast(board, DEVIDAS, "spell.no_effect", target_player=1)


def test_devidas_hidden_from_third_viewer(board):
    board.hand(0, MIZUCHI)
    board.hand(0, KUDA)
    ev = [{"type": "hand_revealed", "player": 0, "to": 0, "cards": [1, 2]}]
    assert "cards" not in filter_events(ev, 1)[0]


# ---------------------------------------------------------------- 墓地

def test_cash_bank_one_or_two_sources(board):
    r1, r2, r3 = board.trash(0, RED), board.trash(0, BLUE), board.trash(0, RED)
    board.trash(0, MIZUCHI)
    board.trash(1, RED)
    uid, ev = cast(board, CASHBANK)
    p = board.pending
    assert (p["kind"], p["zone"], p["candidates"], p["min"], p["max"]) == ("cards", "trash", [r1, r2, r3], 1, 2)
    ev = board.choose(cards=[r1, r3])
    assert board.p(0).hand == [r1, r3] and r2 in board.p(0).trash
    assert ev[0] == {"type": "cards_retrieved", "player": 0, "cards": [r1, r3]}


def test_cash_bank_single_and_empty(board):
    reject_cast(board, CASHBANK, "spell.no_effect")
    r1 = board.trash(0, RED)
    cast(board, CASHBANK)
    assert board.pending["max"] == 1
    board.choose(cards=[r1])
    assert r1 in board.p(0).hand


def test_recarm_and_michael(board):
    plain, angel = board.trash(0, MIZUCHI), board.trash(0, MERKABAH)
    board.trash(0, RED)
    cast(board, RECARM)
    assert board.pending["candidates"] == [plain, angel]
    board.choose(cards=[plain])
    assert plain in board.p(0).hand
    me, _ = magic(board, MICHAEL)
    assert board.pending["candidates"] == [angel]                       # 只有種族テンシ
    board.choose(cards=[angel])
    assert angel in board.p(0).hand
    me.status = READY
    board.reject("spell.no_effect", type="use_magic", demon=me.uid)


# ---------------------------------------------------------------- 傷害標示

def test_watcher_diarama_one_or_two(board):
    d = board.demon(1, SEKIRYU, damage=30)
    me, _ = magic(board, WATCHER, "bench", target=d.uid)
    assert (board.pending["kind"], board.pending["min"], board.pending["max"]) == ("count", 1, 2)
    board.choose(count=1)
    assert d.damage == 20
    d.damage, me.status = 10, READY
    board.do(type="use_magic", demon=me.uid, target=d.uid)
    assert board.pending is None and d.damage == 0


def test_prince_takes_counters_without_fainting(board):
    d = board.demon(1, SEKIRYU, damage=40)
    me = board.demon(0, PRINCE, damage=10)                              # HP 40:最多再收 2 個
    board.mana(0, RED, RED)
    board.reject("target.invalid", type="use_magic", demon=me.uid, target=me.uid)
    board.do(type="use_magic", demon=me.uid, target=d.uid)
    d, me = board.d(d.uid), board.d(me.uid)
    assert (board.pending["min"], board.pending["max"]) == (1, 2)
    ev = board.choose(count=2)
    assert (d.damage, me.damage) == (20, 30) and board.p(0).battle is me
    assert ev[0]["type"] == "counters_moved" and ev[0]["amount"] == 20
    me.status = READY
    board.reject("spell.no_effect", type="use_magic", demon=me.uid, target=d.uid)       # 再收就氣絕


def test_jiai_moves_counters_to_own_demon(board):
    src = board.demon(1, SEKIRYU, damage=30)
    a, b = board.demon(0, GINGITSUNE), board.demon(0, MIZUCHI, "bench")
    cast(board, JIAI, target=src.uid)
    assert (board.pending["kind"], board.pending["candidates"]) == ("demon", [a.uid, b.uid])
    reject_choose(board, "choice.invalid", target=src.uid)
    board.choose(target=a.uid)
    assert (board.pending["kind"], board.pending["max"]) == ("count", 3)
    board.choose(count=3)
    assert (board.d(src.uid).damage, board.d(a.uid).damage) == (0, 30)


def test_jiai_can_faint_own_demon_without_score(board):
    src = board.demon(0, SEKIRYU, damage=20)
    small = board.demon(0, MIZUCHI, "bench")
    _, ev = cast(board, JIAI, target=src.uid)                           # 只有一隻可以接收:不用問
    assert board.pending["kind"] == "count"
    ev = board.choose(count=2)
    assert board.p(0).bench == [] and board.p(1).score == 0 and "score_gained" not in types(ev)


def test_jiai_unusable(board):
    clean = board.demon(1, SEKIRYU)
    board.demon(0, MIZUCHI)
    reject_cast(board, JIAI, "spell.no_effect", target=clean.uid)
    board.p(0).battle = None
    clean.damage = 10
    reject_cast(board, JIAI, "spell.no_effect", target=clean.uid)       # 沒有自己的仲魔可以接收


# ---------------------------------------------------------------- 魔裝的持續效果

def test_paralama_blocks_untap(board):
    d = board.demon(1, SEKIRYU, status=TAPPED)
    s = board.demon(1, MIZUCHI, "bench", status=ASLEEP)
    board.mana(0, BLUE, BLUE, BLUE, BLUE)
    board.do(type="equip", card=board.hand(0, PARALAMA), target=d.uid)
    board.do(type="equip", card=board.hand(0, PARALAMA), target=s.uid)
    board.do(type="end_turn")
    assert d.status == TAPPED and s.status == TAPPED                    # 橫置的轉不回來;沉睡照常轉成橫置


def test_jibaboo_blocks_attack_but_not_counter(board):
    d = board.demon(0, SEKIRYU)
    foe = board.demon(1, GINGITSUNE)
    d.equips.append(board.new(1, JIBABOO))
    board.reject("attack.forbidden", type="attack")
    assert not [c for c in legal_commands(board.g) if c["type"] == "attack"]
    board.do(type="end_turn")
    ev = board.do(type="attack")
    assert "counterattack" in types(ev) and board.p(0).score == 3      # 被攻擊時照常反擊(打倒ギンギツネ)


def test_necroma_revives_from_trash(board):
    dead = board.trash(0, SEKIRYU)
    board.trash(1, SEKIRYU)
    board.mana(0, *([BLUE] * 6))
    nec = board.hand(0, NECROMA)
    legal = [c for c in legal_commands(board.g) if c["type"] == "equip"]
    assert legal == [{"type": "equip", "card": nec, "target": dead, "zone": z, "player": 0} for z in ("battle", "bench")]
    board.reject("summon.zone", type="equip", card=nec, target=dead)
    board.reject("target.invalid", type="equip", card=nec, target=board.p(1).trash[-1], zone="battle")
    ev = board.do(type="equip", card=nec, target=dead, zone="battle")
    d = board.p(0).battle
    assert (d.uid, d.equips, d.damage, d.status) == (dead, [nec], 0, READY) and dead not in board.p(0).trash
    assert "demon_summoned" in types(ev)


def test_necroma_removed_sends_demon_back_without_score(board):
    dead = board.trash(1, SEKIRYU)
    nec = board.new(1, NECROMA)
    board.p(1).trash.remove(dead)
    from devil.engine import Demon
    board.p(1).battle = Demon(uid=dead, stack=[dead], equips=[nec])
    _, ev = cast(board, PATRA, target=nec)
    assert board.p(1).battle is None and {dead, nec} <= set(board.p(1).trash)
    assert board.p(0).score == 0
    assert [e["reason"] for e in ev if e["type"] == "demon_trashed"] == ["necroma"]


def test_necroma_demon_faints_normally(board):
    dead = board.new(1, MIZUCHI)
    from devil.engine import Demon
    board.p(1).battle = Demon(uid=dead, stack=[dead], equips=[board.new(1, NECROMA)])
    board.demon(0, SEKIRYU)
    board.do(type="attack")
    assert board.p(0).score == 2
