"""game-engine / card-effects:【必殺】與封魔的翻開時機。"""
import pytest

from conftest import BLUE, RED, types

from devil.api.views import snapshot
from devil.engine import legal_commands
from devil.engine.state import ASLEEP, READY, TAPPED

MIZUCHI = "FD-053"      # 水 20/20 得點 2
KUDA = "FD-043"         # 熱 30/30 得點 2
GINGITSUNE = "FD-054"   # 風 40/40 得點 3
SEKIRYU = "FD-064"      # 熱 40/50 得點 4
UNICORN = "FD-056"      # 聖 40/10 得點 3
MERKABAH = "FD-023"     # 闇 50/50 得點 4
FENRIR, DOPPEL, NIGHTMARE, METCHI, ABADDON, MUMMY = "FD-009", "FD-011", "FD-016", "FD-018", "FD-020", "FD-028"
FRANKEN, ANGEL, ISSUN, KOAKUMA, MANDRAKE = "FD-040", "FD-044", "FD-046", "FD-051", "FD-083"
DEVILIZER, DEEPHOLE, OFUDA, MAKAFUJI, SPARTA, TENCHU, ICE_MAGATAMA, GUARD, SMOKE = (
    "FD-152", "FD-153", "FD-154", "FD-155", "FD-156", "FD-157", "FD-158", "FD-159", "FD-160")
AGI, AGILAO, LOWATTACK = "FD-135", "FD-116", "FD-119"


def reject_choose(board, code, player=None, **fields):
    board.reject(code, type="choose", player=board.pending["player"] if player is None else player, **fields)


def rolls(events):
    return [e["value"] for e in events if e["type"] == "dice_rolled"]


# ---------------------------------------------------------------- 【必殺】

@pytest.mark.parametrize("mine, foe", [(ANGEL, MERKABAH), ("FD-073", MERKABAH), ("FD-077", MERKABAH),
                                       (KOAKUMA, UNICORN), ("FD-060", UNICORN), ("FD-080", UNICORN)])
def test_conditional_bonus_on_attack(board, mine, foe):
    a = board.demon(0, mine)
    d = board.demon(1, foe, extra=2, status=TAPPED)
    base, bonus = board.g.attack_of(a), 30
    ev = board.do(type="attack")
    assert board.pending is None                                        # 自動生效,不詢問
    assert types(ev)[:4] == ["attack_declared", "finisher_used", "stat_modified", "damage_dealt"]
    used = next(e for e in ev if e["type"] == "finisher_used")
    assert (used["player"], used["demon"]) == (0, a.uid)
    assert d.damage == base + bonus
    assert board.g.attack_of(a) == base                                 # 戰鬥結束時消失


def test_finisher_is_not_a_choice(board):
    board.demon(0, ANGEL)
    d = board.demon(1, MERKABAH, extra=1, status=TAPPED)
    board.do(type="attack")
    assert board.d(d.uid).damage == 50                                  # 20 + 30:已經自動生效
    board.reject("pending.none", type="choose", player=board.st.turn_player, option="pass")


def test_conditional_bonus_not_used_when_condition_fails(board):
    board.demon(0, ANGEL)
    d = board.demon(1, SEKIRYU)
    ev = board.do(type="attack")
    assert "finisher_used" not in types(ev) and d.damage == 20 and "battle_ended" in types(ev)


def test_defender_uses_finisher_on_counter(board):
    a = board.demon(0, MERKABAH)                                        # 闇 50/50
    d = board.demon(1, ANGEL, extra=2)                                  # 聖 60/60,必殺 +30
    ev = board.do(type="attack")
    assert board.pending is None
    t = types(ev)
    assert t.index("counterattack") < t.index("finisher_used")
    used = next(e for e in ev if e["type"] == "finisher_used")
    assert (used["player"], used["demon"]) == (1, d.uid)
    assert board.p(0).battle is None and board.p(1).score == 4          # 60 + 30 ≥ 50


def test_dice_bonus(board):
    a = board.demon(0, FRANKEN)                                         # 30/30,1・3・5 → +20
    d = board.demon(1, SEKIRYU, extra=1, status=ASLEEP)                 # 沉睡:不會反擊
    board.dice(3)
    ev = board.do(type="attack")
    assert rolls(ev) == [3] and d.damage == 50
    board.do(type="end_turn")
    d.damage = 0
    board.dice(2)
    board.do(type="attack")
    assert d.damage == 30


@pytest.mark.parametrize("card_id", [ISSUN, MANDRAKE])
def test_dice_bonus_ten_on_direct_attack(board, card_id):
    board.demon(0, card_id)
    board.dice(1)
    ev = board.do(type="attack")
    assert "score_gained" in types(ev) and rolls(ev) == [1]


def test_doppelganger_copies_attack_only_when_attacking(board):
    a = board.demon(0, DOPPEL)
    d = board.demon(1, GINGITSUNE, extra=1)                             # 80/80
    ev = board.do(type="attack")
    assert "finisher_used" in types(ev)
    assert d.damage == 80 and board.p(0).score == 3 * 2
    # 反擊時不能用
    board.demon(1, MIZUCHI)                                             # 現在是玩家 1 的回合
    assert board.st.turn_player == 1
    ev = board.do(type="attack")
    assert "counterattack" in types(ev) and "finisher_used" not in types(ev)


def test_doppelganger_not_offered_on_direct_attack(board):
    board.demon(0, DOPPEL)
    ev = board.do(type="attack")
    assert "finisher_used" not in types(ev) and "battle_ended" in types(ev)


@pytest.mark.parametrize("card_id", [NIGHTMARE, MUMMY])
def test_dice_sleep_stops_counter(board, card_id):
    board.demon(0, card_id)
    d = board.demon(1, SEKIRYU, extra=1)
    board.dice(2)
    ev = board.do(type="attack")
    assert d.status == TAPPED                                           # 沉睡;對手回合開始時轉成橫置
    assert "counterattack" not in types(ev)
    sleep = next(e for e in ev if e["type"] == "demon_status")
    assert (sleep["demon"], sleep["status"], sleep["player"]) == (d.uid, ASLEEP, 1)


def test_dice_sleep_miss_and_not_on_counter(board):
    a = board.demon(0, NIGHTMARE, extra=1)
    d = board.demon(1, SEKIRYU, extra=1)
    board.dice(5)
    ev = board.do(type="attack")
    assert "counterattack" in types(ev) and d.status == READY
    ev = board.do(type="attack")                                        # 玩家 1 攻擊ナイトメア
    assert "finisher_used" not in types(ev) and rolls(ev) == []         # 反擊時不能用必殺


@pytest.mark.parametrize("card_id", [METCHI, ABADDON])
def test_no_counter(board, card_id):
    a = board.demon(0, card_id)
    d = board.demon(1, SEKIRYU)
    ev = board.do(type="attack")
    assert "finisher_used" in types(ev)
    assert "counterattack" not in types(ev) and a.damage == 0 and d.damage > 0


def test_finisher_with_low_attack_spell(board):
    board.demon(0, ANGEL)
    board.demon(1, SEKIRYU)
    d = board.demon(1, MERKABAH, "bench")
    board.mana(0, BLUE, BLUE, BLUE)
    uid = board.hand(0, LOWATTACK)
    ev = board.do(type="cast_spell", card=uid, target=d.uid)
    assert "finisher_used" in types(ev)
    assert d.damage == 50 and types(ev)[-1] == "card_drawn" and board.st.turn_player == 1


# ---------------------------------------------------------------- 封魔:回應對手的行動

def test_deep_hole_trashes_placed_source(board):
    seal = board.seal(1, DEEPHOLE)
    src = board.hand(0, RED)
    ev = board.do(type="place_source", card=src)
    p = board.pending
    assert (p["kind"], p["player"], p["seal"], p["trigger"], p["selections"]) == ("seal", 1, seal, "source", [{}])
    assert snapshot(board.g, 0)["pending"] == {"kind": "wait", "player": 1}
    assert [c for c in legal_commands(board.g)] == [
        {"type": "choose", "use": False, "player": 1}, {"type": "choose", "use": True, "player": 1}]
    board.reject("turn.not_yours", type="end_turn", player=0)
    reject_choose(board, "choice.invalid")
    ev = board.choose(use=True)
    assert types(ev) == ["seal_flipped", "card_trashed"]
    assert src in board.p(0).trash and seal in board.p(1).trash and board.p(1).seal is None
    board.reject("source.already_placed", type="place_source", card=board.hand(0, RED))


def test_seal_declined_is_asked_again_each_timing(board):
    board.seal(1, GUARD)
    board.demon(1, MIZUCHI)
    board.mana(0, RED, RED, RED, RED)
    board.do(type="place_source", card=board.hand(0, RED))
    assert board.pending["kind"] == "seal"
    board.choose(use=False)
    assert board.pending is None and board.p(1).seal is not None
    board.do(type="summon", card=board.hand(0, MIZUCHI), zone="battle")
    board.choose(use=False, skip_turn=True)                             # 沒有「本回合不再詢問」:多的欄位沒有作用
    board.do(type="summon", card=board.hand(0, MIZUCHI), zone="bench")
    assert board.pending["kind"] == "seal" and board.pending["trigger"] == "summon"
    board.choose(use=False)
    board.do(type="attack")
    assert board.pending["kind"] == "seal" and board.pending["trigger"] == "attack"


def test_ask_always_asks_when_seal_has_no_use(board):
    """線上房(seal_ask_always):蓋著的卡在這個時機沒有合法用法也詢問,只能回答不翻開。"""
    board.st.seal_ask_always = True
    seal = board.seal(1, DEEPHOLE)                                      # 只能回應放置魔源
    board.mana(0, RED, RED)
    card = board.hand(0, MIZUCHI)
    ev = board.do(type="summon", card=card, zone="battle")
    p = board.pending
    assert (p["kind"], p["player"], p["seal"], p["trigger"], p["selections"]) == ("seal", 1, seal, "summon", [])
    assert board.p(0).battle is None                                    # 還沒結算
    assert snapshot(board.g, 0)["pending"] == {"kind": "wait", "player": 1}     # 對手看不出能不能用
    assert legal_commands(board.g) == [{"type": "choose", "use": False, "player": 1}]
    reject_choose(board, "choice.invalid", use=True)
    reject_choose(board, "choice.invalid")
    board.reject("turn.not_yours", type="end_turn", player=0)
    ev = board.choose(use=False)
    assert "demon_summoned" in types(ev) and "seal_flipped" not in types(ev)
    assert board.p(0).battle.uid == card and board.p(1).seal == seal and board.pending is None


def test_ask_always_asks_at_every_timing(board):
    board.st.seal_ask_always = True
    board.seal(1, DEEPHOLE)
    board.demon(0, MIZUCHI)
    board.demon(1, GINGITSUNE)                                          # 撐得住,會反擊
    board.do(type="place_source", card=board.hand(0, RED))
    assert board.pending["selections"] == [{}]                          # 能用的時機照舊
    board.choose(use=False)
    asked = []
    board.do(type="attack")
    while board.pending is not None:
        assert board.pending["kind"] == "seal" and board.pending["selections"] == []
        asked.append(board.pending["trigger"] if not board.pending["info"].get("after_battle") else "after_battle")
        board.choose(use=False)
    assert asked == ["attack", "counter", "after_battle"]


def test_ask_always_asks_for_non_seal_card_in_seal_zone(board):
    """蓋著的不是封魔時也詢問(否則對手從「沒有被問」就知道那張不是封魔)。"""
    board.st.seal_ask_always = True
    uid = board.seal(1, MIZUCHI)
    board.do(type="place_source", card=board.hand(0, RED))
    assert (board.pending["kind"], board.pending["seal"], board.pending["selections"]) == ("seal", uid, [])
    reject_choose(board, "choice.invalid", use=True)
    board.choose(use=False)
    assert board.pending is None and board.p(1).seal == uid


def test_ask_always_does_not_ask_without_set_card(board):
    board.st.seal_ask_always = True
    board.seal(0, GUARD)                                                # 回合玩家自己的封魔不問
    board.do(type="place_source", card=board.hand(0, RED))
    assert board.pending is None


def test_new_game_ask_always_flag(decks):
    from devil.engine import new_game
    from devil.npc.simulate import clone
    import random
    assert new_game(decks, seed=1).state.seal_ask_always is False
    g = new_game(decks, seed=1, seal_ask_always=True)
    assert g.state.seal_ask_always is True
    assert clone(g, random.Random(0)).state.seal_ask_always is True


def test_seal_not_offered_when_not_applicable(board):
    board.seal(1, DEEPHOLE)
    board.mana(0, RED, RED)
    board.do(type="summon", card=board.hand(0, MIZUCHI), zone="battle")
    assert board.pending is None
    board.seal(0, GUARD)                                                # 自己回合進行中不能翻自己的封魔
    board.do(type="place_source", card=board.hand(0, RED))
    assert board.pending["player"] == 1


def test_ofuda_trashes_summoned_demon(board):
    board.seal(1, OFUDA)
    board.mana(0, RED, RED)
    uid = board.hand(0, MIZUCHI)
    board.do(type="summon", card=uid, zone="battle")
    assert board.pending["info"] == {"card": uid, "action": "summon"}
    ev = board.choose(use=True)
    assert board.p(0).battle is None and uid in board.p(0).trash and board.p(1).score == 0
    assert types(ev) == ["seal_flipped", "card_trashed"] and ev[1]["zone"] == "play"    # 沒有出過場
    assert board.p(0).mana_up == []                                     # 費用已付


def test_ofuda_on_harmonize_trashes_only_new_card(board):
    board.seal(1, OFUDA)
    d = board.demon(0, MIZUCHI, damage=30, extra=1)                     # 40/40,傷害 30
    board.mana(0, RED, RED, RED)
    uid = board.hand(0, MIZUCHI)
    board.do(type="harmonize", card=uid, target=d.uid)
    ev = board.choose(use=True)
    assert len(d.stack) == 2 and uid in board.p(0).trash and board.p(0).battle is d
    assert next(e for e in ev if e["type"] == "card_trashed")["zone"] == "play"
    assert "demon_harmonized" not in types(ev)


def test_makafuji_nullifies_spell(board):
    seal = board.seal(1, MAKAFUJI)
    d = board.demon(1, MIZUCHI)
    board.mana(0, BLUE)
    uid = board.hand(0, AGI)
    ev = board.do(type="cast_spell", card=uid, target=d.uid)
    assert types(ev) == ["mana_paid", "spell_cast"] and board.pending["trigger"] == "spell"
    ev = board.choose(use=True)
    assert types(ev) == ["seal_flipped", "spell_nullified"]
    assert d.damage == 0 and uid in board.p(0).trash and seal in board.p(1).trash
    assert board.st.stack == [] and board.pending is None


def test_guard_capsule_saves_demon_then_expires_without_score(board):
    board.seal(1, GUARD)
    d = board.demon(1, MIZUCHI)
    board.demon(0, SEKIRYU)
    board.mana(0, BLUE, BLUE, BLUE)
    board.do(type="cast_spell", card=board.hand(0, AGILAO), target=d.uid)     # 30 ≥ HP 20
    p = board.pending
    assert {"target": d.uid} in p["selections"] and len(p["selections"]) == 2
    reject_choose(board, "choice.invalid", use=True)
    reject_choose(board, "choice.invalid", use=True, target=999)
    ev = board.choose(use=True, target=d.uid)
    d = board.d(d.uid)
    assert d.damage == 30 and board.g.hp_of(d) == 60 and board.p(1).battle is d
    ev = board.do(type="end_turn")
    assert board.p(1).battle is None and board.p(0).score == 0          # HP 復原後氣絕,不給得點
    assert types(ev)[:3] == ["turn_ended", "effects_expired", "demon_fainted"]


def test_ice_magatama_makes_spell_fizzle(board):
    board.seal(1, ICE_MAGATAMA)
    mine = board.demon(0, MIZUCHI)                                      # HP 20
    board.mana(0, BLUE, BLUE)
    board.do(type="cast_spell", card=board.hand(0, "FD-100"), target=mine.uid)      # タルカジャ
    ev = board.choose(use=True, target=mine.uid)
    assert board.p(0).battle is None and board.p(1).score == 2          # 封魔的使用者得點
    assert types(ev)[-1] == "effect_fizzled" and board.st.stack == []


# ---------------------------------------------------------------- 封魔:戰鬥

def test_smoke_bomb_nullifies_battle(board):
    seal = board.seal(1, SMOKE)
    a = board.demon(0, ANGEL)
    d = board.demon(1, MERKABAH)
    board.do(type="attack")
    ev = board.choose(use=True)
    assert types(ev)[:2] == ["seal_flipped", "battle_nullified"]
    assert board.pending is None and "finisher_used" not in types(ev)   # 必殺也無效:不問
    assert d.damage == 0 and a.damage == 0 and board.st.turn_player == 1
    assert "battle_ended" in types(ev)


def test_smoke_bomb_blocks_direct_attack_score(board):
    board.seal(1, SMOKE)
    board.demon(0, SEKIRYU)
    board.do(type="attack")
    board.choose(use=True)
    assert board.p(0).score == 0


def test_devilizer_intercepts_direct_attack(board):
    board.seal(1, DEVILIZER)
    board.demon(0, KUDA)                                                # 攻 30
    blocker = board.hand(1, MIZUCHI)                                    # 20/20 → HP 50
    board.hand(1, RED)
    board.do(type="attack")
    assert board.pending["selections"] == [{}]
    board.choose(use=True)
    p = board.pending
    assert (p["kind"], p["player"], p["candidates"], p["zone"]) == ("cards", 1, [blocker], "hand")
    ev = board.choose(cards=[blocker])
    assert board.p(0).score == 0 and "counterattack" in types(ev)
    hit = next(e for e in ev if e["type"] == "damage_dealt")
    assert (hit["demon"], hit["amount"]) == (blocker, 30)
    assert blocker in board.p(1).trash and board.p(1).demons() == []    # 回合結束時送墓地
    assert [e["reason"] for e in ev if e["type"] == "demon_trashed"] == ["temp"]
    assert board.p(0).score == 0 and board.st.turn_player == 1


def test_devilizer_with_full_field_and_faint_scores(board):
    board.seal(1, DEVILIZER)
    board.demon(0, GINGITSUNE, extra=1)                                 # 攻 80
    front = board.demon(1, SEKIRYU)
    board.demon(1, SEKIRYU, "bench"), board.demon(1, SEKIRYU, "bench")
    blocker = board.hand(1, MIZUCHI)
    board.do(type="attack")
    board.choose(use=True)
    ev = board.choose(cards=[blocker])
    assert front.damage == 0 and blocker in board.p(1).trash
    assert board.p(0).score == 2                                        # 應戰的仲魔被打倒:照常得點
    assert len(board.p(1).demons()) == 3


def test_devilizer_only_when_attacked_and_needs_demon_in_hand(board):
    board.seal(0, DEVILIZER)
    board.hand(0, MIZUCHI)
    board.demon(0, SEKIRYU)
    ev = board.do(type="attack")
    assert board.pending is None                                        # 攻擊方不能用
    board.seal(0, DEVILIZER)
    board.p(0).hand.clear()
    board.demon(1, SEKIRYU)
    board.do(type="attack")
    assert board.pending is None                                        # 手牌沒有仲魔


def test_seal_kills_attacker_cancels_battle(board):
    board.seal(1, ICE_MAGATAMA)
    a = board.demon(0, MIZUCHI)
    d = board.demon(1, SEKIRYU)
    board.do(type="attack")
    ev = board.choose(use=True, target=a.uid)
    assert "battle_cancelled" in types(ev) and d.damage == 0 and board.p(1).score == 2
    assert board.st.turn_player == 1
