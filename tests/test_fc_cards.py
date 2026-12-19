"""card-effects / game-engine:降魔傳的轉卡機版(FC-001–042)的效果,與它們帶進來的規則(魔法產生的魔力、由控制者決定次數的必殺、
回合開始時要選數量的效果、魔裝給的橫置效果、攻擊方在回應中沉睡)。"""
import pytest

from conftest import BLUE, COIN, RED, types

from devil.api.views import snapshot
from devil.cards import Deck, load_cards, validate_deck
from devil.engine import legal_commands
from devil.engine.effects import is_implemented
from devil.engine.state import ASLEEP, READY, TAPPED
from devil.npc.simulate import clone

MIZUCHI = "FD-053"      # 水 20/20 得點 2
SEKIRYU = "FD-064"      # 熱 40/50 得點 4
UNICORN = "FD-056"      # 聖 40/10 得點 3
MERKABAH = "FD-023"     # 闇 50/50 得點 4
KETTSHI = "FD-058"      # 風 10/10,費用紅 2,魔法キャッツプライド
MAKAFUJI, AGI, YAKATA = "FD-155", "FD-135", "FD-121"
COOL, FROST_ACE, ONI, SIREN, BEEL, RABBIT, BAHAN = (f"FC-00{n}" for n in range(1, 8))
SHISA, PETIT_FROST, SALAMANDER, TENGU, GHOUL, KAMAITACHI, PIXIE = (
    "FC-009", "FC-010", "FC-011", "FC-013", "FC-014", "FC-015", "FC-017")
HANMA, MAHANMA, JIBAKU, JUNKIES, WARA, CHIGAESHI, ZIO, TARUNDA, SUKUNDA, HAMA, ZIONGA = (
    f"FC-0{n}" for n in range(25, 36))
INCENSE, KUCHINAWA, KNIFE, NIHIL, KO_HAT, COLD_SLEEP, ATTACK_CAPSULE = (f"FC-0{n}" for n in range(36, 43))


def cast(board, card_id, **fields):
    board.mana(0, *([BLUE] * 6))
    uid = board.hand(0, card_id)
    return uid, board.late(type="cast_spell", card=uid, **fields)


def reject_cast(board, card_id, code, **fields):
    board.mana(0, *([BLUE] * 6))
    board.reject(code, type="cast_spell", card=board.hand(0, card_id), **fields)


def magic(board, card_id, zone="battle", **fields):
    board.mana(0, *([RED] * 6))
    d = board.demon(0, card_id, zone)
    return d, board.do(type="use_magic", demon=d.uid, **fields)


def reject_choose(board, code, player=None, **fields):
    board.reject(code, type="choose", player=board.pending["player"] if player is None else player, **fields)


def rolls(events):
    return [e["value"] for e in events if e["type"] == "dice_rolled"]


def of(events, type_):
    return [e for e in events if e["type"] == type_]


def test_all_fc_cards_are_implemented():
    cards = load_cards()
    fc = [c for c in cards.values() if c.id.startswith("FC-")]
    assert len(fc) == 42 and all(is_implemented(c) for c in fc)


# ---------------------------------------------------------------- 仲魔的【魔法】(沿用既有的節點)

@pytest.mark.parametrize("card_id, attribute, amount, paid", [
    (COOL, "heat", 30, 4), (FROST_ACE, "water", 30, 4), (PETIT_FROST, "water", 10, 1), (SALAMANDER, "heat", 10, 2)])
def test_damage_magic(board, card_id, attribute, amount, paid):
    t = board.demon(1, SEKIRYU, "bench", extra=1)        # HP 100
    d, ev = magic(board, card_id, target=t.uid)
    dealt = of(ev, "damage_dealt")[0]
    assert (dealt["amount"], dealt["attribute"], dealt["demon"]) == (amount, attribute, t.uid)
    assert t.damage == amount and d.status == TAPPED and len(board.p(0).mana_down) == paid


@pytest.mark.parametrize("card_id, blocker", [(FROST_ACE, KAMAITACHI), (PETIT_FROST, PIXIE)])
def test_damage_magic_nullified_by_fc_barrier(board, card_id, blocker):
    t = board.demon(1, blocker)                          # 結界水
    d, ev = magic(board, card_id, "bench", target=t.uid)
    assert "magic_nullified" in types(ev) and t.damage == 0 and d.status == TAPPED


def test_beel_removes_all_counters_and_shisa_adds_attack(board):
    t = board.demon(0, SEKIRYU, "bench", damage=40)
    _, ev = magic(board, BEEL, target=t.uid)
    assert t.damage == 0 and of(ev, "damage_removed")[0]["amount"] == 40
    base = board.g.attack_of(t)
    s = board.demon(0, SHISA, "bench")
    board.do(type="use_magic", demon=s.uid, target=t.uid)
    assert board.g.attack_of(t) == base + 20
    board.do(type="end_turn")
    assert board.g.attack_of(t) == base                  # 到回合結束為止


# ---------------------------------------------------------------- 【必殺】

@pytest.mark.parametrize("mine, foe", [("FC-008", MERKABAH), ("FC-023", MERKABAH), ("FC-024", MERKABAH),
                                       ("FC-018", UNICORN), ("FC-022", UNICORN)])
def test_conditional_bonus(board, mine, foe):
    a = board.demon(0, mine)
    d = board.demon(1, foe, extra=2)
    base = board.g.attack_of(a)
    ev = board.do(type="attack")
    assert board.pending is None and "finisher_used" in types(ev)       # 自動生效,不詢問
    assert of(ev, "damage_dealt")[0]["amount"] == base + 30 and d.damage == base + 30


@pytest.mark.parametrize("mine", ["FC-008", "FC-018"])
def test_conditional_bonus_not_used_against_other_attribute(board, mine):
    a = board.demon(0, mine)
    d = board.demon(1, SEKIRYU, extra=1)
    ev = board.do(type="attack")
    assert "finisher_used" not in types(ev) and d.damage == board.g.attack_of(a)


def test_oni_controller_chooses_how_many_counters(board):
    a = board.demon(0, ONI)                              # 熱 20/50
    d = board.demon(1, SEKIRYU, extra=1, status=TAPPED)  # HP 100,不反擊
    ev = board.do(type="attack")
    p = board.pending
    assert types(ev) == ["attack_declared"]
    assert (p["kind"], p["player"], p["reason"], p["min"], p["max"], p["demon"]) == (
        "count", 0, "finisher_counters", 0, 5, a.uid)
    reject_choose(board, "choice.invalid", count=6)
    reject_choose(board, "choice.invalid", count=-1)
    reject_choose(board, "turn.not_yours", player=1, count=1)            # 由オニ的控制者決定
    ev = board.choose(count=2)
    a, d = board.d(a.uid), board.d(d.uid)
    assert types(ev)[:3] == ["finisher_used", "damage_dealt", "stat_modified"]
    assert a.damage == 20 and d.damage == 40                             # 自己 2 個標示,攻擊力 20 + 20
    assert board.g.attack_of(a) == 20                                    # 戰鬥結束後加成消失
    assert board.st.turn_player == 1 and board.p(0).score == 0


def test_oni_zero_means_not_used(board):
    a = board.demon(0, ONI)
    d = board.demon(1, SEKIRYU, extra=1, status=TAPPED)
    board.do(type="attack")
    ev = board.choose(count=0)
    assert "finisher_used" not in types(ev) and a.damage == 0 and d.damage == 20


def test_oni_max_is_limited_by_remaining_hp(board):
    board.demon(0, ONI, damage=30)
    board.demon(1, SEKIRYU, extra=1)
    board.do(type="attack")
    assert board.pending["max"] == 2


def test_oni_faints_itself_before_attacking_and_nobody_scores(board):
    a = board.demon(0, ONI)
    d = board.demon(1, MIZUCHI)                          # HP 20:要是攻擊了就會氣絕
    board.do(type="attack")
    ev = board.choose(count=5)
    assert board.p(0).battle is None and a.uid in board.p(0).trash
    assert d.damage == 0 and board.p(1).battle is d                      # 攻擊之前就氣絕,沒有攻擊也沒有反擊
    assert "counterattack" not in types(ev) and "score_gained" not in types(ev)
    assert board.p(0).score == 0 and board.p(1).score == 0
    assert board.st.turn_player == 1 and board.st.stack == []


def test_oni_faints_itself_on_direct_attack_no_score(board):
    board.demon(0, ONI, damage=40)
    board.do(type="attack")
    assert board.pending["max"] == 1
    board.choose(count=1)
    assert board.p(0).score == 0 and board.p(0).battle is None


def test_oni_not_usable_on_counter(board):
    a = board.demon(0, SEKIRYU)                          # 40/50
    oni = board.demon(1, ONI)
    ev = board.do(type="attack")
    assert board.pending is None and "finisher_used" not in types(ev)
    assert "counterattack" in types(ev) and oni.damage == 40 and a.damage == 20     # 反擊只有原本的攻擊力


def test_oni_in_legal_commands_and_snapshot(board):
    a = board.demon(0, ONI)
    board.demon(1, SEKIRYU, extra=1)
    assert snapshot(board.g, 0)["players"][0]["battle"]["finisher"] is True
    board.do(type="attack")
    assert [c["count"] for c in legal_commands(board.g)] == [0, 1, 2, 3, 4, 5]
    assert snapshot(board.g, 1)["pending"] == {"kind": "wait", "player": 0}
    assert a.damage == 0


# ---------------------------------------------------------------- セイレーン:回合開始時

def test_siren_removes_up_to_two_counters_chosen_by_controller(board):
    d = board.demon(1, SIREN, damage=30)
    board.dice(2)
    ev = board.do(type="end_turn")
    p = board.pending
    assert rolls(ev) == [2] and "card_drawn" not in types(ev)            # 結算完才抽牌
    assert (p["kind"], p["player"], p["reason"], p["min"], p["max"], p["demon"]) == (
        "count", 1, "remove_counters", 1, 2, d.uid)
    reject_choose(board, "choice.invalid", count=0)
    reject_choose(board, "choice.invalid", count=3)
    reject_choose(board, "turn.not_yours", player=0, count=1)
    ev = board.choose(count=1)
    d = board.d(d.uid)
    assert d.damage == 20 and types(ev) == ["damage_removed", "card_drawn"]
    assert board.st.turn_player == 1 and board.st.stack == [] and board.pending is None


def test_siren_takes_two(board):
    d = board.demon(1, SIREN, damage=40)
    board.dice(3)
    board.do(type="end_turn")
    board.choose(count=2)
    assert board.d(d.uid).damage == 20


@pytest.mark.parametrize("roll", [4, 5, 6])
def test_siren_miss(board, roll):
    d = board.demon(1, SIREN, damage=30)
    board.dice(roll)
    ev = board.do(type="end_turn")
    assert rolls(ev) == [roll] and board.pending is None and d.damage == 30 and "card_drawn" in types(ev)


def test_siren_single_counter_is_not_asked_and_works_while_asleep(board):
    d = board.demon(1, SIREN, damage=10, status=ASLEEP)
    board.dice(1)
    ev = board.do(type="end_turn")
    assert board.pending is None and d.damage == 0 and d.status == TAPPED
    assert types(ev).index("damage_removed") < types(ev).index("card_drawn")


def test_siren_rolls_even_without_counters_and_only_on_own_turn(board):
    d = board.demon(1, SIREN)
    board.dice(1)
    ev = board.do(type="end_turn")
    assert rolls(ev) == [1] and "damage_removed" not in types(ev) and d.damage == 0
    ev = board.do(type="end_turn")                       # 玩家 0 的回合開始:不擲骰
    assert rolls(ev) == []


def test_siren_only_heals_itself(board):
    d = board.demon(1, SIREN, damage=10)
    other = board.demon(1, SEKIRYU, "bench", damage=30)
    board.dice(1)
    board.do(type="end_turn")
    assert d.damage == 0 and other.damage == 30


# ---------------------------------------------------------------- とけいウサギ / バハン:魔法產生的魔力

def test_rabbit_gains_blue_mana_without_cost(board):
    r = board.demon(0, RABBIT)
    ev = board.do(type="use_magic", demon=r.uid)
    assert types(ev) == ["magic_used", "demon_status", "mana_gained"]
    assert of(ev, "mana_gained")[0] == {"type": "mana_gained", "player": 0, "color": "blue", "amount": 1, "by": r.uid,
                                        "red": 0, "blue": 1, "white": 0}
    assert board.p(0).pool == {"red": 0, "blue": 1, "white": 0} and r.status == TAPPED
    assert snapshot(board.g, 1)["players"][0]["pool"] == {"red": 0, "blue": 1, "white": 0}
    board.reject("magic.not_ready", type="use_magic", demon=r.uid)


def test_pool_mana_pays_a_cost_and_is_listed_as_legal(board):
    r = board.demon(0, RABBIT)
    t = board.demon(1, SEKIRYU)
    zio = board.hand(0, ZIO)                             # 費用藍 1
    assert not any(c["type"] == "cast_spell" for c in legal_commands(board.g))
    board.reject("payment.insufficient", type="cast_spell", card=zio, target=t.uid)
    board.do(type="use_magic", demon=r.uid)
    assert {"type": "cast_spell", "card": zio, "target": t.uid, "player": 0} in legal_commands(board.g)
    ev = board.do(type="cast_spell", card=zio, target=t.uid)
    assert "mana_paid" not in types(ev)                                  # 沒有動用魔源
    assert of(ev, "mana_pool_cleared")[0] == {"type": "mana_pool_cleared", "player": 0, "red": 0, "blue": 1,
                                              "white": 0, "reason": "cost"}
    assert board.p(0).pool == {"red": 0, "blue": 0, "white": 0} and board.d(t.uid).damage == 10


def test_bahan_red_mana_covers_red_or_white_and_combines_with_sources(board):
    b = board.demon(0, BAHAN, "bench")
    red, = board.mana(0, RED)
    card = board.hand(0, KETTSHI)                        # 費用紅 2
    board.reject("payment.insufficient", type="summon", card=card, zone="battle")
    board.do(type="use_magic", demon=b.uid)
    assert board.p(0).pool == {"red": 1, "blue": 0, "white": 0}
    board.do(type="summon", card=card, zone="battle")
    assert board.p(0).battle.uid == card and board.p(0).mana_down == [red] and board.p(0).pool["red"] == 0


def test_pool_mana_pays_white(board):
    b = board.demon(0, BAHAN, "bench")
    blue, = board.mana(0, BLUE)
    t = board.demon(1, SEKIRYU)
    board.do(type="use_magic", demon=b.uid)
    board.do(type="cast_spell", card=board.hand(0, TARUNDA), target=t.uid)     # 藍 1 白 1:白用紅的魔力付
    assert board.p(0).mana_down == [blue] and board.g.attack_of(t) == 10


def test_pool_mana_cannot_pay_wrong_colour(board):
    b = board.demon(0, BAHAN, "bench")
    t = board.demon(1, SEKIRYU)
    board.do(type="use_magic", demon=b.uid)
    board.reject("payment.insufficient", type="cast_spell", card=board.hand(0, ZIO), target=t.uid)   # 要藍
    assert board.p(0).pool == {"red": 1, "blue": 0, "white": 0}


def test_unspent_pool_mana_is_lost_after_a_costed_action(board):
    r1, r2 = board.demon(0, RABBIT), board.demon(0, RABBIT, "bench")
    t = board.demon(1, SEKIRYU)
    board.do(type="use_magic", demon=r1.uid)
    ev = board.do(type="use_magic", demon=r2.uid)        # 沒有費用的行動:魔力留著,可以累積(官方 Q&A)
    assert "mana_pool_cleared" not in types(ev) and board.p(0).pool["blue"] == 2
    ev = board.do(type="cast_spell", card=board.hand(0, ZIO), target=t.uid)    # 只要藍 1
    assert of(ev, "mana_pool_cleared")[0]["blue"] == 2 and board.p(0).pool["blue"] == 0
    board.reject("payment.insufficient", type="cast_spell", card=board.hand(0, ZIO), target=t.uid)


def test_pool_mana_makes_extra_sources_excess(board):
    r = board.demon(0, RABBIT)
    blue, = board.mana(0, BLUE)
    t = board.demon(1, SEKIRYU)
    zio = board.hand(0, ZIO)
    board.do(type="use_magic", demon=r.uid)
    board.reject("payment.excess", type="cast_spell", card=zio, target=t.uid, payment=[blue])
    board.do(type="cast_spell", card=zio, target=t.uid, payment=[])
    assert board.p(0).mana_up == [blue]


def test_pool_mana_survives_a_free_spell(board):
    r = board.demon(0, RABBIT)
    board.demon(0, MIZUCHI, "bench")
    board.demon(0, MIZUCHI, "bench")
    board.hand(0, SEKIRYU)
    board.do(type="use_magic", demon=r.uid)
    board.do(type="cast_spell", card=board.hand(0, YAKATA))              # アヤシイ館:費用 0
    assert board.pending is not None and board.p(0).pool["blue"] == 1    # 合體不需要費用,魔力留著(官方 Q&A)


def test_pool_mana_disappears_at_turn_end(board):
    r = board.demon(0, RABBIT)
    board.do(type="use_magic", demon=r.uid)
    ev = board.do(type="end_turn")
    assert of(ev, "mana_pool_cleared")[0]["reason"] == "turn_end" and board.p(0).pool == {"red": 0, "blue": 0, "white": 0}
    assert types(ev).index("turn_ended") < types(ev).index("mana_pool_cleared") < types(ev).index("turn_started")


def test_pool_mana_cannot_set_a_seal_and_is_lost_by_setting_one(board):
    r = board.demon(0, RABBIT)
    seal = board.hand(0, COLD_SLEEP)
    board.do(type="use_magic", demon=r.uid)
    assert not any(c["type"] == "set_seal" for c in legal_commands(board.g))
    board.reject("seal.sacrifice", type="set_seal", card=seal)           # 魔力不能當蓋封魔的費用(官方 Q&A)
    src, = board.mana(0, RED)
    ev = board.do(type="set_seal", card=seal, sacrifice=src)
    assert types(ev) == ["seal_set", "mana_pool_cleared"] and board.p(0).pool["blue"] == 0


def test_npc_clone_copies_pool(board):
    import random
    r = board.demon(0, RABBIT)
    board.do(type="use_magic", demon=r.uid)
    sim = clone(board.g, random.Random(1))
    assert sim.state.players[0].pool == {"red": 0, "blue": 1, "white": 0}
    sim.state.players[0].pool["blue"] = 0
    assert board.p(0).pool["blue"] == 1


# ---------------------------------------------------------------- 降魔

def test_hanma_faints_and_scores(board):
    t = board.demon(1, SEKIRYU)
    uid, ev = cast(board, HANMA, target=t.uid)
    assert of(ev, "effect_faint")[0]["attribute"] == "holy"
    assert board.p(1).battle is None and board.p(0).score == 4 and uid in board.p(0).trash


def test_hanma_on_own_demon_gives_no_score(board):
    t = board.demon(0, SEKIRYU)
    cast(board, HANMA, target=t.uid)
    assert board.p(0).battle is None and board.p(0).score == 0 and board.p(1).score == 0


def test_mahanma_faints_all_of_chosen_player_without_score(board):
    mine = board.demon(0, MIZUCHI)
    a, b = board.demon(1, SEKIRYU), board.demon(1, MIZUCHI, "bench")
    _, ev = cast(board, MAHANMA, target_player=1)
    assert board.p(1).demons() == [] and board.p(0).battle is mine
    assert [e["demon"] for e in of(ev, "demon_fainted")] == [a.uid, b.uid]
    assert board.p(0).score == 0 and "score_gained" not in types(ev)


def test_mahanma_can_target_self_and_needs_a_demon(board):
    board.demon(0, MIZUCHI)
    reject_cast(board, MAHANMA, "spell.no_effect", target_player=1)
    reject_cast(board, MAHANMA, "target.invalid")
    cast(board, MAHANMA, target_player=0)
    assert board.p(0).demons() == []


def test_jibaku_trashes_own_demon_and_faints_target_without_score(board):
    mine = board.demon(0, MIZUCHI)
    t = board.demon(1, SEKIRYU)
    _, ev = cast(board, JIBAKU, target=t.uid)
    assert board.pending is None                                         # 只有一隻可以送:不用問
    trashed = of(ev, "demon_trashed")[0]
    assert (trashed["demon"], trashed["reason"]) == (mine.uid, "sacrifice")
    assert of(ev, "effect_faint")[0]["attribute"] is None
    assert board.p(0).demons() == [] and board.p(1).demons() == []
    assert board.p(0).score == 0 and board.p(1).score == 0
    assert types(ev).index("demon_trashed") < types(ev).index("demon_fainted")


def test_jibaku_user_chooses_which_own_demon(board):
    a, b = board.demon(0, MIZUCHI), board.demon(0, SEKIRYU, "bench")
    t = board.demon(1, SEKIRYU)
    cast(board, JIBAKU, target=t.uid)
    p = board.pending
    assert (p["kind"], p["player"], p["reason"], p["candidates"]) == ("demon", 0, "sacrifice", [a.uid, b.uid])
    reject_choose(board, "choice.invalid", target=t.uid)
    reject_choose(board, "turn.not_yours", player=1, target=a.uid)
    board.choose(target=b.uid)
    assert board.p(0).demons() == [a] and board.p(1).demons() == []


def test_jibaku_can_faint_own_demon_but_not_the_trashed_one(board):
    a, b = board.demon(0, MIZUCHI), board.demon(0, SEKIRYU, "bench")
    cast(board, JIBAKU, target=a.uid)                    # 目標是自己的 a:送進墓地的只能是 b
    assert board.pending is None and board.p(0).demons() == []


def test_jibaku_needs_an_own_demon_other_than_the_target(board):
    t = board.demon(1, SEKIRYU)
    reject_cast(board, JIBAKU, "spell.no_effect", target=t.uid)          # 自己沒有仲魔
    only = board.demon(0, MIZUCHI)
    board.p(1).battle = None
    reject_cast(board, JIBAKU, "spell.no_effect", target=only.uid)       # 唯一的仲魔不能既是代價又是目標
    reject_cast(board, JIBAKU, "target.invalid")


def test_jibaku_nullified_by_makafuji_leaves_both_demons(board):
    board.seal(1, MAKAFUJI)
    mine = board.demon(0, MIZUCHI)
    t = board.demon(1, SEKIRYU)
    cast(board, JIBAKU, target=t.uid)
    board.choose(use=True)
    assert board.p(0).battle is mine and board.p(1).battle is t          # 官方 Q&A:雙方的仲魔都留在場上


def test_jibaku_is_not_damage_so_barrier_does_not_stop_it(board):
    board.demon(0, MIZUCHI)
    t = board.demon(1, GHOUL)                            # 結界風
    cast(board, JIBAKU, target=t.uid)
    assert board.p(1).demons() == []


def test_battle_junkies_trashes_a_macca_only(board):
    coin, = board.mana(1, COIN)
    red, = board.mana(1, RED)
    reject_cast(board, JUNKIES, "target.invalid", target=red)
    reject_cast(board, JUNKIES, "target.invalid")
    _, ev = cast(board, JUNKIES, target=coin)
    assert board.p(1).mana_up == [red] and coin in board.p(1).trash


def test_battle_junkies_without_macca(board):
    red, = board.mana(1, RED)
    reject_cast(board, JUNKIES, "spell.no_effect", target=red)


def test_wara_doll_trashes_every_magic_stone(board):
    red, coin = board.mana(1, RED, COIN)
    theirs, = board.mana(1, BLUE, down=True)
    cast(board, WARA)
    stones = [u for ps in board.st.players for u in ps.mana_up + ps.mana_down if board.g.card(u).name_ja == "魔石"]
    assert stones == [] and theirs in board.p(1).trash
    assert board.p(1).mana_up == [red, coin]                             # マグネタイト與マッカ不受影響


def test_wara_doll_always_has_the_stones_that_paid_for_it(board):
    board.mana(0, *([BLUE] * 4))
    uid = board.hand(0, WARA)
    board.do(type="cast_spell", card=uid)                # 付費用的魔石在下魔力場,一樣送進墓地
    assert board.p(0).mana_up == [] and board.p(0).mana_down == []


def test_chigaeshi_readies_a_demon(board):
    t = board.demon(0, MIZUCHI, status=ASLEEP)
    cast(board, CHIGAESHI, target=t.uid)
    assert t.status == READY


@pytest.mark.parametrize("card_id, amount", [(ZIO, 10), (ZIONGA, 30)])
def test_wind_damage_spells(board, card_id, amount):
    t = board.demon(1, SEKIRYU)
    blocked = board.demon(1, GHOUL, "bench")             # 結界風
    _, ev = cast(board, card_id, target=t.uid)
    assert t.damage == amount and of(ev, "damage_dealt")[0]["attribute"] == "wind"
    _, ev = cast(board, card_id, target=blocked.uid)
    assert blocked.damage == 0 and "damage_nullified" in types(ev)


@pytest.mark.parametrize("card_id, amount", [(TARUNDA, 30), (SUKUNDA, 20)])
def test_attack_down_spells(board, card_id, amount):
    t = board.demon(1, SEKIRYU)                          # 攻擊力 40
    cast(board, card_id, target=t.uid)
    assert board.g.attack_of(t) == 40 - amount
    cast(board, card_id, target=t.uid)
    assert board.g.attack_of(t) == 0                     # 不會變成負的
    board.do(type="end_turn")
    assert board.g.attack_of(t) == 40


@pytest.mark.parametrize("roll, faints", [(4, True), (5, True), (6, True), (1, False), (2, False), (3, False)])
def test_hama_dice(board, roll, faints):
    t = board.demon(1, SEKIRYU)
    board.dice(roll)
    uid, ev = cast(board, HAMA, target=t.uid)
    assert rolls(ev) == [roll] and (board.p(1).battle is None) is faints
    assert board.p(0).score == (4 if faints else 0) and uid in board.p(0).trash


# ---------------------------------------------------------------- 魔裝

@pytest.mark.parametrize("card_id, attack, hp", [(KUCHINAWA, 30, -10), (KNIFE, 10, 0), (NIHIL, 0, -10),
                                                 (KO_HAT, 0, 10)])
def test_stat_equips(board, card_id, attack, hp):
    d = board.demon(0, SEKIRYU)                          # 40/50
    board.mana(0, *([BLUE] * 3))
    board.do(type="equip", card=board.hand(0, card_id), target=d.uid)
    assert (board.g.attack_of(d), board.g.hp_of(d)) == (40 + attack, 50 + hp)


def incense(board, player=0, card_id=MIZUCHI, zone="battle", **kw):
    d = board.demon(player, card_id, zone, **kw)
    uid = board.new(player, INCENSE)
    d.equips.append(uid)
    return d, uid


def test_incense_taps_the_demon_to_deal_water_damage(board):
    d, eq = incense(board)
    t = board.demon(1, SEKIRYU)
    ev = board.do(type="use_magic", demon=d.uid, equip=eq, target=t.uid)
    assert types(ev) == ["magic_used", "demon_status", "damage_dealt"]
    used = of(ev, "magic_used")[0]
    assert (used["demon"], used["equip"], used["target"]) == (d.uid, eq, t.uid)
    dealt = of(ev, "damage_dealt")[0]
    assert (dealt["amount"], dealt["attribute"], dealt["by"]) == (10, "water", eq)
    assert t.damage == 10 and d.status == TAPPED and eq in d.equips      # 魔裝留著,沒有費用
    board.reject("magic.not_ready", type="use_magic", demon=d.uid, equip=eq, target=t.uid)


def test_incense_scores_when_it_faints_an_opposing_demon(board):
    d, eq = incense(board)
    t = board.demon(1, MIZUCHI, damage=10)
    board.do(type="use_magic", demon=d.uid, equip=eq, target=t.uid)
    assert board.p(1).battle is None and board.p(0).score == 2


def test_incense_water_damage_blocked_by_barrier_not_by_user_attribute(board):
    d, eq = incense(board, card_id=SEKIRYU)              # 熱的仲魔用:傷害仍是水
    water = board.demon(1, KAMAITACHI)                   # 結界水
    heat = board.demon(1, "FC-020", "bench")             # 結界熱
    ev = board.do(type="use_magic", demon=d.uid, equip=eq, target=water.uid)
    assert "damage_nullified" in types(ev) and water.damage == 0 and d.status == TAPPED
    d.status = READY
    board.do(type="use_magic", demon=d.uid, equip=eq, target=heat.uid)
    assert heat.damage == 10


def test_incense_needs_ready_demon_wearing_it_and_a_target(board):
    d, eq = incense(board, status=TAPPED)
    other = board.demon(0, MIZUCHI, "bench")
    t = board.demon(1, SEKIRYU)
    board.reject("magic.not_ready", type="use_magic", demon=d.uid, equip=eq, target=t.uid)
    board.reject("magic.none", type="use_magic", demon=other.uid, equip=eq, target=t.uid)
    board.reject("magic.none", type="use_magic", demon=other.uid, equip=999, target=t.uid)
    board.d(d.uid).status = READY
    board.reject("target.invalid", type="use_magic", demon=d.uid, equip=eq)
    board.reject("target.invalid", type="use_magic", demon=d.uid, equip=eq, target=999)


def test_incense_is_used_by_the_controller_of_the_equipped_demon(board):
    d, eq = incense(board, player=1)                     # 裝在對手的仲魔上:自己不能用(官方 Q&A)
    t = board.demon(0, SEKIRYU)
    board.reject("target.invalid", type="use_magic", demon=d.uid, equip=eq, target=t.uid)
    assert not any(c.get("equip") == eq for c in legal_commands(board.g))
    board.do(type="end_turn")                            # 對手的回合:由對手使用
    assert {"type": "use_magic", "demon": d.uid, "equip": eq, "target": t.uid, "player": 1} in legal_commands(board.g)
    board.do(type="use_magic", demon=d.uid, equip=eq, target=t.uid)
    assert board.d(t.uid).damage == 10 and board.d(d.uid).status == TAPPED


def test_incense_or_own_magic_not_both(board):
    d, eq = incense(board, card_id=PETIT_FROST)          # 自己的魔法ブフ(白 1)
    board.mana(0, RED)
    t = board.demon(1, SEKIRYU)
    cmds = [c for c in legal_commands(board.g) if c["type"] == "use_magic" and c["target"] == t.uid]
    assert cmds == [{"type": "use_magic", "demon": d.uid, "target": t.uid, "player": 0},
                    {"type": "use_magic", "demon": d.uid, "equip": eq, "target": t.uid, "player": 0}]
    ev = board.do(type="use_magic", demon=d.uid, equip=eq, target=t.uid)
    assert "mana_paid" not in types(ev) and t.damage == 10
    board.reject("magic.not_ready", type="use_magic", demon=d.uid, target=t.uid)     # 已經橫置(官方 FAQ)


def test_incense_fizzles_when_removed_in_response(board):
    d, eq = incense(board)
    t = board.demon(1, SEKIRYU)
    board.seal(1, "FD-158")                              # 氷の勾玉:水 30,打倒裝著御香的ミズチ
    board.do(type="use_magic", demon=d.uid, equip=eq, target=t.uid)
    ev = board.choose(use=True, target=d.uid)
    assert "effect_fizzled" in types(ev) and t.damage == 0


def test_incense_equipped_from_hand_then_used(board):
    d = board.demon(0, MIZUCHI)
    t = board.demon(1, SEKIRYU)
    board.mana(0, BLUE, BLUE, BLUE)
    eq = board.hand(0, INCENSE)
    board.do(type="equip", card=eq, target=d.uid)
    board.do(type="use_magic", demon=d.uid, equip=eq, target=t.uid)
    assert t.damage == 10


# ---------------------------------------------------------------- 封魔

def test_attack_capsule_adds_sixty(board):
    board.seal(1, ATTACK_CAPSULE)
    a = board.demon(0, SEKIRYU)                          # HP 50
    d = board.demon(1, MIZUCHI, extra=2)                 # 20×3 / HP 60
    board.do(type="attack")
    assert {"target": d.uid} in board.pending["selections"]
    board.choose(use=True, target=d.uid)
    board.choose(use=False) if board.pending else None
    assert board.p(0).battle is None and board.p(1).score == 4           # 反擊 60 + 60
    assert board.g.attack_of(board.d(d.uid)) == 60                       # 回合結束後消失


def test_cold_sleep_on_attacker_stops_attack_but_defender_counters(board):
    board.seal(1, COLD_SLEEP)
    a = board.demon(0, SEKIRYU)                          # 40/50
    d = board.demon(1, MIZUCHI, extra=2)                 # 60/60
    board.do(type="attack")
    ev = board.choose(use=True, target=a.uid)
    stopped = of(ev, "attack_stopped")[0]
    assert (stopped["demon"], stopped["status"]) == (a.uid, ASLEEP)
    assert board.d(d.uid).damage == 0 and "finisher_used" not in types(ev)       # 攻擊沒有進行
    assert "counterattack" in types(ev) and board.p(0).battle is None    # 反擊 60 ≥ HP 50
    assert board.p(1).score == 4 and board.st.turn_player == 1


def test_cold_sleep_on_attacker_stops_direct_attack_score(board):
    board.seal(1, COLD_SLEEP)
    a = board.demon(0, SEKIRYU)
    board.do(type="attack")
    ev = board.choose(use=True, target=a.uid)
    assert board.p(0).score == 0 and "score_gained" not in types(ev) and board.st.turn_player == 1
    assert board.d(a.uid).status == ASLEEP


def test_cold_sleep_on_attacker_no_counter_when_defender_not_ready(board):
    board.seal(1, COLD_SLEEP)
    a = board.demon(0, SEKIRYU)
    d = board.demon(1, MIZUCHI, extra=2, status=TAPPED)
    board.do(type="attack")
    ev = board.choose(use=True, target=a.uid)
    assert "counterattack" not in types(ev) and board.d(a.uid).damage == 0 and board.d(d.uid).damage == 0


def test_cold_sleep_on_defender_stops_counter(board):
    board.seal(1, COLD_SLEEP)
    a = board.demon(0, MIZUCHI)
    d = board.demon(1, SEKIRYU)
    board.do(type="attack")
    ev = board.choose(use=True, target=d.uid)
    slept = [e for e in of(ev, "demon_status") if e["status"] == ASLEEP]
    assert [e["demon"] for e in slept] == [d.uid] and board.d(d.uid).damage == 20
    assert "counterattack" not in types(ev) and board.d(a.uid).damage == 0
    assert board.d(d.uid).status == TAPPED                               # 自己的回合開始:沉睡 → 橫置


def test_cold_sleep_before_oni_finisher(board):
    board.seal(1, COLD_SLEEP)
    a = board.demon(0, ONI)
    board.demon(1, MIZUCHI, status=TAPPED)
    board.do(type="attack")
    board.choose(use=True, target=a.uid)
    assert board.pending is None and board.d(a.uid).damage == 0          # 沉睡了:不問必殺的次數


# ---------------------------------------------------------------- 牌組

def test_same_name_limit_counts_fd_and_fc_together():
    cards = load_cards()
    assert cards["FD-001"].name_ja == cards["FC-001"].name_ja == "クール"
    deck = Deck("x", "x", (("FD-001", 3), ("FC-001", 2), ("FD-162", 35)))
    problems = validate_deck(deck, cards)
    assert problems == [{"key": "deck.too_many_copies", "params": {"name_ja": "クール", "count": 5, "max": 4}}]
    ok = Deck("x", "x", (("FD-001", 2), ("FC-001", 2), ("FD-162", 36)))
    assert validate_deck(ok, cards) == []
