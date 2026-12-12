from conftest import types

from devil.engine.state import TAPPED

TROLL = "FD-039"        # 熱 50/30/4
GENBU = "FD-027"        # 水 40/50/4
KUDA = "FD-043"         # 熱 30/30/2
MIZUCHI = "FD-053"      # 水 20/20/2
YUKINKO = "FD-061"      # 水 10/20/1
SANDDRAGON = "FD-049"   # 熱 10/30/1
MAKARA = "FD-042"       # 水 20/20/2【結界熱】
BAKU = "FD-047"         # 水 10/30/1【結界熱】


def test_attack_knocks_out_no_counter(board):
    a = board.demon(0, GENBU)                               # 40
    d = board.demon(1, KUDA)                                # HP 30
    events = board.do(type="attack")
    assert board.p(1).battle is None and d.uid in board.p(1).trash
    assert board.p(0).score == 2 and a.damage == 0
    assert "counterattack" not in types(events)
    assert board.st.turn_player == 1                        # 戰鬥後回合結束


def test_exact_remaining_hp_faints(board):
    board.demon(0, MIZUCHI)                                 # 20
    board.demon(1, SANDDRAGON, damage=10)                   # HP 30,已 10
    board.do(type="attack")
    assert board.p(1).battle is None and board.p(0).score == 1


def test_counterattack_faints_attacker(board):
    a = board.demon(0, YUKINKO)                             # 10/20/1
    d = board.demon(1, KUDA)                                # 30/30
    events = board.do(type="attack")
    assert d.damage == 10
    assert board.p(0).battle is None and a.uid in board.p(0).trash
    assert board.p(1).score == 1 and board.p(0).score == 0
    assert "counterattack" in types(events)


def test_counter_damage_accumulates(board):
    a = board.demon(0, SANDDRAGON)                          # 10/30
    d = board.demon(1, YUKINKO)                             # 10/20
    board.do(type="attack")
    assert (a.damage, d.damage) == (10, 10)
    board.do(type="end_turn")
    board.do(type="attack")                                 # 再打一次:d 累積 20 → 氣絕
    assert board.p(1).battle is None and board.p(0).score == 1


def test_tapped_defender_does_not_counter(board):
    a = board.demon(0, YUKINKO)
    board.demon(1, KUDA, status=TAPPED)
    events = board.do(type="attack")
    assert "counterattack" not in types(events) and a.damage == 0


def test_no_opponent_demon_scores_own_points(board):
    board.demon(0, GENBU)
    board.do(type="attack")
    assert board.p(0).score == 4


def test_bench_target_when_battle_zone_empty(board):
    board.demon(0, GENBU)
    b1 = board.demon(1, YUKINKO, "bench")
    b2 = board.demon(1, KUDA, "bench")
    board.reject("attack.target", type="attack")
    board.reject("attack.target", type="attack", target=9999)
    board.do(type="attack", target=b2.uid)
    assert board.p(1).bench == [b1] and board.p(0).score == 2


def test_bench_target_survives_and_counters(board):
    a = board.demon(0, YUKINKO)                             # 10/20
    b = board.demon(1, KUDA, "bench")                       # 30/30
    board.do(type="attack", target=b.uid)
    assert b.damage == 10 and board.p(0).battle is None and board.p(1).score == 1


def test_cannot_target_bench_when_battle_zone_occupied(board):
    board.demon(0, GENBU)
    board.demon(1, YUKINKO)
    b = board.demon(1, KUDA, "bench")
    board.reject("attack.target", type="attack", target=b.uid)


def test_attacker_must_be_ready(board):
    board.reject("attack.no_attacker", type="attack")
    board.demon(0, GENBU, status=TAPPED)
    board.reject("attack.not_ready", type="attack")


def test_barrier_nullifies_attack_but_counter_happens(board):
    a = board.demon(0, KUDA)                                # 熱 30/30
    d = board.demon(1, MAKARA)                              # 結界熱,20/20
    events = board.do(type="attack")
    assert d.damage == 0 and "attack_nullified" in types(events)
    assert a.damage == 20                                   # マカラ 仍反擊


def test_barrier_nullifies_counter(board):
    a = board.demon(0, BAKU)                                # 結界熱 10/30
    d = board.demon(1, KUDA)                                # 熱 30/30
    events = board.do(type="attack")
    assert d.damage == 10 and a.damage == 0
    assert types(events).count("attack_nullified") == 1


def test_reaching_20_wins(board):
    board.p(0).score = 18
    board.demon(0, GENBU)
    board.demon(1, MIZUCHI)
    events = board.do(type="attack")
    assert board.st.phase == "game_over" and board.st.winner == 0
    assert events[-1]["type"] == "game_over" and "turn_started" not in types(events)
    board.reject("game.over", type="end_turn", player=1)


def test_counter_score_can_win(board):
    board.p(1).score = 19
    board.demon(0, YUKINKO)
    board.demon(1, KUDA)
    board.do(type="attack")
    assert board.st.winner == 1 and board.st.win_reason == "score"


def test_faint_sends_stack_and_equips_to_owners(board):
    board.demon(0, TROLL, extra=1)                          # 100 攻擊
    d = board.demon(1, MIZUCHI, extra=1)
    equip = board.new(0, "FD-147")                          # 玩家 0 擁有、裝在對手仲魔上
    d.equips.append(equip)
    board.do(type="attack")
    assert set(d.stack) <= set(board.p(1).trash) and equip in board.p(0).trash
    assert board.p(0).score == 4


def test_direct_attack_rejects_target(board):
    a = board.demon(0, TROLL)
    board.reject("attack.target", type="attack", target=a.uid)
