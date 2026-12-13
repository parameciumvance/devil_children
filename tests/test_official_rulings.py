"""game-engine / card-effects:依 2001 年官方 Q&A 的裁定(封魔的時機、先回應後出場、對象消失時改選、
擲骰之後選對象、スモークボム的回溯、起手重抽等)。"""
import copy

import pytest

from conftest import BLUE, COIN, RED, types

from devil.cards import load_cards
from devil.engine import legal_commands, new_game, submit
from devil.engine.state import ASLEEP, READY, TAPPED

MIZUCHI = "FD-053"      # 水 20/20 得點 2
KUDA = "FD-043"         # 熱 30/30 得點 2
GINGITSUNE = "FD-054"   # 風 40/40 得點 3
SEKIRYU = "FD-064"      # 熱 40/50 得點 4
MAKARA = "FD-042"       # 水 20/20【結界熱】
KOKATORISU = "FD-048"   # 熱 20/20【結界風】
FENRIR, DOPPEL, NIGHTMARE, METCHI, MUMMY, SHEEP = "FD-009", "FD-011", "FD-016", "FD-018", "FD-028", "FD-029"
TARUKAJA, CASHBANK, AGI, YAKATA, SHURA, KUSANAGI, NECROMA = (
    "FD-100", "FD-103", "FD-135", "FD-121", "FD-146", "FD-137", "FD-140")
DEEPHOLE, OFUDA, SPARTA, TENCHU, ICE, GUARD, SMOKE = (
    "FD-153", "FD-154", "FD-156", "FD-157", "FD-158", "FD-159", "FD-160")


def reject_choose(board, code, **fields):
    board.reject(code, type="choose", player=board.pending["player"], **fields)


# ---------------------------------------------------------------- 封魔只能在對手的回合翻開

def test_attacker_cannot_flip_own_seal_in_own_battle(board):
    board.seal(0, SPARTA)
    board.demon(0, MIZUCHI)
    d = board.demon(1, SEKIRYU)
    ev = board.do(type="attack")
    assert board.pending is None and d.damage == 20 and board.p(0).seal is not None
    assert "seal_flipped" not in types(ev)


def test_swap_cannot_be_responded_to(board):
    board.seal(1, GUARD)
    board.demon(1, MIZUCHI)
    d = board.demon(0, MIZUCHI, "bench")
    board.do(type="swap", target=d.uid)
    assert board.pending is None and board.p(0).battle.uid == d.uid


# ---------------------------------------------------------------- 反擊之前、戰鬥之後的回應時機

def test_seal_before_counterattack(board):
    board.seal(1, ICE)
    a = board.demon(0, MIZUCHI)                                         # 20/20
    d = board.demon(1, SEKIRYU)
    board.do(type="attack")
    assert board.pending["trigger"] == "attack"
    ev = board.choose(use=False)
    assert types(ev) == ["damage_dealt"] and board.d(d.uid).damage == 20
    p = board.pending
    assert (p["kind"], p["player"], p["trigger"]) == ("seal", 1, "counter")
    ev = board.choose(use=True, target=a.uid)                           # 反擊之前打倒攻擊的仲魔
    assert "counterattack" not in types(ev) and board.p(0).battle is None
    assert board.p(1).score == 2 and board.st.turn_player == 1


def test_seal_after_battle_before_turn_end(board):
    board.seal(1, ICE)
    a = board.demon(0, SEKIRYU)
    d = board.demon(1, SEKIRYU)
    board.do(type="attack")
    board.choose(use=False)                                             # 攻擊宣告後
    ev = board.choose(use=False)                                        # 反擊之前
    assert "counterattack" in types(ev) and types(ev)[-1] == "battle_ended"
    p = board.pending
    assert (p["trigger"], p["info"]) == ("end_turn", {"after_battle": True})
    ev = board.choose(use=True, target=a.uid)                           # 40 + 30 ≥ 50
    assert board.p(0).battle is None and board.p(1).score == 4 and board.st.turn_player == 1


def test_seal_makes_defender_unable_to_counter(board):
    board.seal(1, GUARD)
    a = board.demon(0, MIZUCHI)
    d = board.demon(1, SEKIRYU)
    board.do(type="attack")
    board.choose(use=False)
    board.d(d.uid).status = TAPPED                                      # 回應中變成不能反擊(以直接改狀態代替)
    ev = board.choose(use=False)
    assert "counterattack" not in types(ev) and board.d(a.uid).damage == 0


# ---------------------------------------------------------------- スモークボム

def test_smoke_bomb_after_battle_revives_and_cancels_score(board):
    seal = board.seal(1, SMOKE)
    a = board.demon(0, SEKIRYU)
    d = board.demon(1, MIZUCHI)
    board.do(type="attack")
    ev = board.choose(use=False)
    assert board.p(1).battle is None and board.p(0).score == 2          # 先被打倒、對手得點
    assert board.pending["trigger"] == "end_turn"
    ev = board.choose(use=True)
    flip = next(e for e in ev if e["type"] == "battle_nullified")
    assert flip["undone"] is True
    back = board.p(1).battle
    assert back is not None and back.uid == d.uid and back.damage == 0  # 回到場上
    assert board.p(0).score == 0 and d.uid not in board.p(1).trash
    assert seal in board.p(1).trash and board.p(1).seal is None
    assert board.st.turn_player == 1 and board.st.battle_snapshot is None


def test_smoke_bomb_before_counter_undoes_damage(board):
    board.seal(1, SMOKE)
    a = board.demon(0, MIZUCHI)
    d = board.demon(1, SEKIRYU)
    board.do(type="attack")
    board.choose(use=False)
    assert board.d(d.uid).damage == 20 and board.pending["trigger"] == "counter"
    ev = board.choose(use=True)
    assert board.d(d.uid).damage == 0 and board.d(a.uid).damage == 0
    assert "counterattack" not in types(ev) and board.st.turn_player == 1


def test_smoke_bomb_can_cancel_winning_score(board):
    board.seal(1, SMOKE)
    board.p(0).score = 18
    board.demon(0, SEKIRYU)
    board.demon(1, MIZUCHI)
    board.do(type="attack")
    ev = board.choose(use=False)
    assert board.p(0).score == 20 and board.st.winner is None           # 戰鬥後的回應時機結束才判勝負
    ev = board.choose(use=True)
    assert board.p(0).score == 18 and board.st.winner is None and board.st.turn_player == 1


def test_win_by_battle_score_after_response_window(board):
    board.seal(1, SMOKE)
    board.p(0).score = 18
    board.demon(0, SEKIRYU)
    board.demon(1, MIZUCHI)
    board.do(type="attack")
    board.choose(use=False)
    ev = board.choose(use=False)
    assert board.st.winner == 0 and types(ev) == ["game_over"]


def test_smoke_bomb_not_offered_outside_battle(board):
    board.seal(1, SMOKE)
    board.demon(0, SEKIRYU)
    board.do(type="end_turn")
    assert board.pending is None and board.st.turn_player == 1


# ---------------------------------------------------------------- 對象消失時改選或放棄

def _buff_then_ice(board):
    board.seal(1, ICE)
    a = board.demon(0, MIZUCHI)                                         # HP 20:被氷の勾玉打倒
    board.mana(0, BLUE, BLUE)
    spell = board.hand(0, TARUKAJA)
    board.do(type="cast_spell", card=spell, target=a.uid)
    return a, spell


def test_retarget_when_target_is_removed_by_seal(board):
    b = board.demon(0, SEKIRYU, "bench")
    c = board.demon(1, SEKIRYU)
    a, spell = _buff_then_ice(board)
    ev = board.choose(use=True, target=a.uid)
    p = board.pending
    assert (p["kind"], p["player"], p["reason"], p["source"]) == ("retarget", 0, "target_lost", spell)
    assert sorted(s["target"] for s in p["selections"]) == sorted([b.uid, c.uid])
    assert {"type": "choose", "use": False, "player": 0} in legal_commands(board.g)
    reject_choose(board, "choice.invalid", use=True, target=a.uid)
    board.reject("turn.not_yours", type="choose", player=1, use=False)
    ev = board.choose(use=True, target=b.uid)
    assert types(ev) == ["effect_retargeted", "stat_modified"] and ev[0]["target"] == b.uid
    assert board.g.attack_of(board.d(b.uid)) == 70 and spell in board.p(0).trash


def test_abandon_when_target_is_removed_by_seal(board):
    b = board.demon(0, SEKIRYU, "bench")
    a, spell = _buff_then_ice(board)
    board.choose(use=True, target=a.uid)
    ev = board.choose(use=False)
    assert types(ev) == ["effect_fizzled"] and board.g.attack_of(board.d(b.uid)) == 40
    assert spell in board.p(0).trash and board.st.stack == []


def test_no_retarget_while_target_remains(board):
    board.seal(1, ICE)
    a = board.demon(0, SEKIRYU)                                         # HP 50:氷の勾玉打不倒
    b = board.demon(0, MIZUCHI, "bench")
    board.mana(0, BLUE, BLUE)
    board.do(type="cast_spell", card=board.hand(0, TARUKAJA), target=a.uid)
    ev = board.choose(use=True, target=b.uid)                           # 打倒的不是降魔的對象
    assert board.pending is None and board.g.attack_of(board.d(a.uid)) == 70


# ---------------------------------------------------------------- 封魔在卡片出場之前結算

def test_summoned_demon_is_not_on_field_during_response(board):
    board.seal(1, ICE)
    other = board.demon(0, SEKIRYU, "bench")
    board.mana(0, RED, RED)
    uid = board.hand(0, MIZUCHI)
    ev = board.do(type="summon", card=uid, zone="battle")
    assert types(ev) == ["mana_paid", "card_played"]
    assert ev[1] == {"type": "card_played", "player": 0, "card": uid, "action": "summon", "zone": "battle"}
    p = board.pending
    assert p["selections"] == [{"target": other.uid}] and p["info"] == {"card": uid, "action": "summon"}
    assert board.p(0).battle is None and uid not in board.p(0).hand
    reject_choose(board, "choice.invalid", use=True, target=uid)        # 正在召喚的那隻不能指定
    ev = board.choose(use=False)
    assert types(ev) == ["demon_summoned"] and board.p(0).battle.uid == uid


def test_seal_not_offered_when_only_the_summoned_demon_would_be_targetable(board):
    board.seal(1, ICE)
    board.mana(0, RED, RED)
    uid = board.hand(0, MIZUCHI)
    ev = board.do(type="summon", card=uid, zone="battle")
    assert board.pending is None and types(ev)[-1] == "demon_summoned"


def test_harmonize_target_removed_then_summon_instead(board):
    board.seal(1, ICE)
    a = board.demon(0, MIZUCHI)                                         # 20/20:調和前就被打倒
    board.mana(0, RED, RED, RED)
    uid = board.hand(0, MIZUCHI)
    board.do(type="harmonize", card=uid, target=a.uid)
    ev = board.choose(use=True, target=a.uid)
    assert board.p(1).score == 2                                        # 只有場上那隻的得點
    p = board.pending
    assert (p["kind"], p["player"], p["reason"], p["options"]) == ("zone", 0, "harmonize_lost",
                                                                  ["battle", "bench", "trash"])
    ev = board.choose(zone="bench")
    assert types(ev) == ["demon_summoned"]
    assert [d.uid for d in board.p(0).bench] == [uid] and board.p(0).bench[0].stack == [uid]


def test_harmonize_target_removed_then_trash(board):
    board.seal(1, ICE)
    a = board.demon(0, MIZUCHI)
    board.mana(0, RED, RED, RED)
    uid = board.hand(0, MIZUCHI)
    board.do(type="harmonize", card=uid, target=a.uid)
    board.choose(use=True, target=a.uid)
    ev = board.choose(zone="trash")
    assert uid in board.p(0).trash and board.p(0).demons() == []
    assert ev == [{"type": "card_trashed", "card": uid, "owner": 0, "player": 0, "zone": "play"}]


def test_harmonize_survives_response_then_stacks(board):
    board.seal(1, ICE)
    a = board.demon(0, SEKIRYU)                                         # HP 50
    board.mana(0, *([RED] * 7))
    uid = board.hand(0, SEKIRYU)
    board.do(type="harmonize", card=uid, target=a.uid)
    ev = board.choose(use=True, target=a.uid)
    a = board.d(a.uid)
    assert a.stack == [a.uid, uid] and a.damage == 30 and types(ev)[-1] == "demon_harmonized"


def test_equip_target_removed_then_attach_to_another(board):
    board.seal(1, ICE)
    a = board.demon(0, MIZUCHI)
    b = board.demon(0, SEKIRYU, "bench")
    board.mana(0, BLUE, BLUE)
    eq = board.hand(0, SHURA)
    ev = board.do(type="equip", card=eq, target=a.uid)
    assert types(ev) == ["mana_paid", "card_played"] and board.d(a.uid).equips == []
    board.choose(use=True, target=a.uid)
    p = board.pending
    assert (p["kind"], p["player"], p["reason"], p["selections"]) == ("retarget", 0, "equip_lost",
                                                                     [{"target": b.uid}])
    ev = board.choose(use=True, target=b.uid)
    assert board.d(b.uid).equips == [eq] and types(ev) == ["demon_equipped"]


def test_equip_target_removed_then_abandon(board):
    board.seal(1, ICE)
    a = board.demon(0, MIZUCHI)
    board.demon(0, SEKIRYU, "bench")
    board.mana(0, BLUE, BLUE)
    eq = board.hand(0, SHURA)
    board.do(type="equip", card=eq, target=a.uid)
    board.choose(use=True, target=a.uid)
    board.choose(use=False)
    assert eq in board.p(0).trash and board.st.stack == []


def test_equip_hp_bonus_does_not_protect_from_response(board):
    board.seal(1, ICE)
    a = board.demon(0, MIZUCHI)                                         # HP 20;草薙の剣 會讓 HP 變 70
    board.mana(0, *([BLUE] * 7))
    eq = board.hand(0, KUSANAGI)
    board.do(type="equip", card=eq, target=a.uid)
    ev = board.choose(use=True, target=a.uid)                           # 魔裝還沒裝上:30 ≥ 20
    assert board.p(0).battle is None and eq in board.p(0).trash and board.p(1).score == 2


def test_necroma_enters_after_response(board):
    board.seal(1, ICE)
    other = board.demon(0, SEKIRYU, "bench")
    dead = board.trash(0, MIZUCHI)
    board.mana(0, *([BLUE] * 6))
    nec = board.hand(0, NECROMA)
    board.do(type="equip", card=nec, target=dead, zone="battle")
    assert board.pending["selections"] == [{"target": other.uid}] and dead in board.p(0).trash
    ev = board.choose(use=False)
    assert types(ev) == ["demon_summoned", "demon_equipped"] and board.p(0).battle.uid == dead


# ---------------------------------------------------------------- 擲骰之後才選對象

def test_roll_first_then_choose_target(board):
    a = board.demon(1, SEKIRYU)
    b = board.demon(1, MIZUCHI, "bench")
    board.mana(0, BLUE, BLUE, BLUE)
    uid = board.hand(0, "FD-128")                                       # ザン:1、2、3 → 風 20
    board.dice(2)
    ev = board.do(type="cast_spell", card=uid)
    assert types(ev) == ["mana_paid", "spell_cast", "dice_rolled"] and ev[1]["target"] is None
    p = board.pending
    assert (p["kind"], p["player"], p["reason"], sorted(p["candidates"])) == (
        "demon", 0, "effect_target", sorted([a.uid, b.uid]))
    ev = board.choose(target=b.uid)
    assert board.p(1).bench == [] and board.p(0).score == 2


def test_roll_first_miss_asks_nothing(board):
    board.demon(1, SEKIRYU), board.demon(1, MIZUCHI, "bench")
    board.mana(0, BLUE, BLUE, BLUE)
    board.dice(5)
    ev = board.do(type="cast_spell", card=board.hand(0, "FD-128"))
    assert board.pending is None and "damage_dealt" not in types(ev)


def test_roll_first_legal_commands_have_no_target(board):
    board.demon(1, SEKIRYU), board.demon(1, MIZUCHI, "bench")
    board.mana(0, BLUE, BLUE, BLUE)
    uid = board.hand(0, "FD-128")
    casts = [c for c in legal_commands(board.g) if c["type"] == "cast_spell"]
    assert casts == [{"type": "cast_spell", "card": uid, "player": 0}]


def test_tenchu_rolls_then_owner_chooses(board):
    board.seal(1, TENCHU)
    mine = board.demon(0, SEKIRYU)
    theirs = board.demon(1, MIZUCHI)
    board.dice(4)
    board.do(type="end_turn")
    assert board.pending["selections"] == [{}]
    ev = board.choose(use=True)
    assert types(ev) == ["seal_flipped", "dice_rolled"]
    p = board.pending
    assert (p["kind"], p["player"], sorted(p["candidates"])) == ("demon", 1, sorted([mine.uid, theirs.uid]))
    ev = board.choose(target=mine.uid)
    assert board.p(0).battle is None and board.p(1).score == 4
    assert next(e for e in ev if e["type"] == "effect_faint")["attribute"] == "holy"


def test_tenchu_miss(board):
    board.seal(1, TENCHU)
    mine = board.demon(0, SEKIRYU)
    board.dice(5)
    board.do(type="end_turn")
    ev = board.choose(use=True)
    assert board.pending is None and board.p(0).battle.uid == mine.uid and board.st.turn_player == 1


def test_roll_first_magic_target_with_barrier_is_nullified(board):
    d = board.demon(1, MAKARA)                                          # 【結界熱】
    board.demon(1, SEKIRYU, "bench")
    me = board.demon(0, "FD-026", "bench")                              # ジャックランタン(熱):1、3、5 → 熱 10
    board.dice(1)
    board.do(type="use_magic", demon=me.uid)
    assert d.uid in board.pending["candidates"]                         # 可以選,選了無效
    ev = board.choose(target=d.uid)
    assert types(ev) == ["magic_nullified"] and board.d(d.uid).damage == 0


# ---------------------------------------------------------------- 必殺與攻擊力

def test_fenrir_roll_adds_to_equipped_attack(board):
    a = board.demon(0, FENRIR)
    a.equips.append(board.new(0, SHURA))                                # 攻 +20
    d = board.demon(1, SEKIRYU, extra=1, status=TAPPED)
    board.dice(6)
    ev = board.do(type="attack")
    assert board.d(d.uid).damage == 80                                  # 20 + 6 × 10
    assert board.g.attack_of(board.d(a.uid)) == 20


def test_doppelganger_adds_own_equipment(board):
    a = board.demon(0, DOPPEL)
    a.equips.append(board.new(0, SHURA))                                # 自己的魔裝 +20
    d = board.demon(1, GINGITSUNE, status=TAPPED)
    d.equips.append(board.new(1, SHURA))                                # 對手 40 + 20
    board.do(type="attack")
    assert board.p(1).battle is None or board.d(d.uid).damage == 80     # 60 + 20 ≥ HP 40
    assert board.p(0).score == 3


@pytest.mark.parametrize("mine, foe", [(MUMMY, MAKARA), (NIGHTMARE, KOKATORISU)])
def test_dice_sleep_finisher_nullified_by_barrier(board, mine, foe):
    a = board.demon(0, mine, extra=2)
    d = board.demon(1, foe)                                             # 同屬性結界:攻擊無效
    board.dice(1)
    ev = board.do(type="attack")
    t = types(ev)
    assert "finisher_used" not in t and "dice_rolled" not in t and "attack_nullified" in t
    assert "counterattack" in t and board.d(a.uid).damage == 20         # 沒有沉睡,照樣反擊
    assert board.st.dice_queue == [1]


def test_no_counter_finisher_still_works_against_barrier(board):
    a = board.demon(0, METCHI)                                          # 風;反撃されない
    board.demon(1, KOKATORISU)                                          # 【結界風】
    ev = board.do(type="attack")
    assert "finisher_used" in types(ev) and "counterattack" not in types(ev)
    assert board.d(a.uid).damage == 0


def test_attack_never_negative_step_by_step(board):
    d = board.demon(0, MIZUCHI)                                         # 攻 20
    d.mods = [{"attack": -30, "until": "turn"}, {"attack": 30, "until": "turn"}]
    assert board.g.attack_of(d) == 30                                   # 先降到 0,再從 0 加 30
    d.mods = [{"attack": 30, "until": "turn"}, {"attack": -30, "until": "turn"}]
    assert board.g.attack_of(d) == 20


def test_all_target_magic_skips_demons_with_matching_barrier(board):
    a = board.demon(1, KOKATORISU)                                      # 【結界風】
    b = board.demon(1, SEKIRYU, "bench")
    me = board.demon(0, SHEEP, "bench")                                 # 風的魔法
    board.mana(0, *([RED] * 6))
    board.dice(1)
    ev = board.do(type="use_magic", demon=me.uid)
    if board.pending is not None:
        ev = board.choose(target_player=1)
    assert board.d(a.uid).status == READY and board.d(b.uid).status == ASLEEP
    assert [e["demon"] for e in ev if e["type"] == "magic_nullified"] == [a.uid]


# ---------------------------------------------------------------- 起手重抽

VANILLA = ["FD-041", "FD-043", "FD-047", "FD-049", "FD-050", "FD-053", "FD-054", "FD-055", "FD-059"]


def _thin_deck():
    return [c for c in VANILLA for _ in range(4)] + [RED] * 4           # 36 仲魔 + 4 魔源


def _game_where(cond):
    for seed in range(200):
        g = new_game((_thin_deck(), _thin_deck()), seed=seed, first_player=0)
        if cond(g):
            return g
    raise AssertionError("找不到符合條件的起手")


def _no_source(g, p):
    return not any(g.card(u).type == "source" for u in g.state.players[p].hand)


def test_mulligan_offered_to_players_without_source(board):
    g = _game_where(lambda g: g.state.pending is not None and g.state.pending["player"] == 0)
    p = g.state.pending
    assert p == {"kind": "option", "player": 0, "options": ["redraw", "keep"], "reason": "mulligan"}
    assert g.state.turn == 0 and "turn_started" not in types(g.log)
    assert legal_commands(g) == [{"type": "choose", "option": "redraw", "player": 0},
                                 {"type": "choose", "option": "keep", "player": 0}]
    before = list(g.state.players[0].hand)
    ev = submit(g, {"type": "choose", "player": 0, "option": "redraw"})
    assert ev[0] == {"type": "mulligan", "player": 0}
    ps = g.state.players[0]
    assert len(ps.hand) == 7 and len(ps.deck) == 33 and ps.hand != before
    while g.state.pending is not None and g.state.pending.get("reason") == "mulligan":
        assert g.state.pending["player"] == 1                           # 每人只能重抽一次
        submit(g, {"type": "choose", "player": 1, "option": "keep"})
    assert g.state.turn >= 1


def test_mulligan_keep_starts_game_with_same_hand(board):
    g = _game_where(lambda g: g.state.pending is not None and g.state.pending["player"] == 0
                    and not _no_source(g, 1))
    before = list(g.state.players[0].hand)
    ev = submit(g, {"type": "choose", "player": 0, "option": "keep"})
    assert "mulligan" not in types(ev) and types(ev)[0] == "turn_started"
    assert "first_turn_no_source" in types(ev)                          # 保留:先攻首回合沒有魔源,直接結束
    assert g.state.players[0].hand == before


def test_no_mulligan_when_both_have_source(board):
    g = _game_where(lambda g: g.state.pending is None)
    assert g.state.turn == 1 and "mulligan" not in types(g.log)


# ---------------------------------------------------------------- 其他

def test_cash_bank_can_take_back_the_coin_that_paid_for_it(board):
    stone, coin = board.mana(0, BLUE, COIN)
    uid = board.hand(0, CASHBANK)                                       # 費用 藍 1 + 白 1;墓地沒有魔源
    assert {"type": "cast_spell", "card": uid, "player": 0} in legal_commands(board.g)
    board.do(type="cast_spell", card=uid)
    assert board.pending["candidates"] == [coin]
    board.choose(cards=[coin])
    assert coin in board.p(0).hand


def test_cash_bank_still_needs_a_source_in_trash(board):
    board.mana(0, BLUE, BLUE)
    uid = board.hand(0, CASHBANK)
    board.reject("spell.no_effect", type="cast_spell", card=uid)


def test_cash_bank_listed_with_coin_payment_when_gems_suffice(board):
    """寶石夠付時自動挑選不用金幣;改用金幣付就能用,所以列出並帶 payment(change choose-payment)。"""
    s1, s2, coin = board.mana(0, BLUE, BLUE, COIN)
    uid = board.hand(0, CASHBANK)                                       # 費用 藍 1 + 白 1;墓地沒有魔源
    cmds = [c for c in legal_commands(board.g) if c["type"] == "cast_spell"]
    assert cmds == [{"type": "cast_spell", "card": uid, "payment": [s1, coin], "player": 0}]
    board.do(**cmds[0])
    assert board.pending["candidates"] == [coin] and board.p(0).mana_up == [s2]


def test_fusion_can_be_abandoned(board):
    a = board.demon(0, MIZUCHI)
    b = board.demon(0, KUDA, "bench")
    board.hand(0, SEKIRYU)
    board.mana(0, *([BLUE] * 6))
    uid = board.hand(0, YAKATA)
    board.do(type="cast_spell", card=uid)
    assert [] in board.pending["combos"] and board.pending["min"] == 0
    ev = board.choose(cards=[])
    assert len(board.p(0).demons()) == 2 and uid in board.p(0).trash and board.st.stack == []


def test_any_card_can_be_set_face_down_but_not_flipped(board):
    board.mana(0, RED, RED)
    stone = board.p(0).mana_up[0]
    bluff = board.hand(0, MIZUCHI)
    ev = board.do(type="set_seal", card=bluff, sacrifice=stone)
    assert board.p(0).seal == bluff and types(ev) == ["seal_set"]
    board.do(type="end_turn")
    board.demon(1, SEKIRYU)
    board.demon(0, SEKIRYU)
    ev = board.do(type="attack")                                        # 玩家 1 攻擊:假的封魔不會被問
    assert board.pending is None and board.p(0).seal == bluff
