from conftest import BLUE, RED, types

MIZUCHI = "FD-053"      # 水 20/20/2,白 1 + 紅 1
YUKINKO = "FD-061"      # 水 10/20/1,紅 1


def test_summon_to_battle_and_bench(board):
    board.mana(0, RED, RED, RED, RED)
    a, b = board.hand(0, YUKINKO), board.hand(0, YUKINKO)
    board.do(type="summon", card=a, zone="battle")
    board.do(type="summon", card=b, zone="bench")
    ps = board.p(0)
    assert ps.battle.uid == a and [d.uid for d in ps.bench] == [b]
    assert ps.hand == [] and len(ps.mana_down) == 2


def test_summon_zone_occupied(board):
    board.mana(0, RED)
    board.demon(0, MIZUCHI)
    uid = board.hand(0, YUKINKO)
    board.reject("summon.zone_occupied", type="summon", card=uid, zone="battle")


def test_summon_field_full(board):
    board.mana(0, RED)
    board.demon(0, MIZUCHI)
    board.demon(0, MIZUCHI, "bench")
    board.demon(0, MIZUCHI, "bench")
    uid = board.hand(0, YUKINKO)
    board.reject("summon.field_full", type="summon", card=uid, zone="bench")


def test_summon_wrong_card(board):
    board.mana(0, RED)
    src = board.hand(0, RED)
    board.reject("card.wrong_type", type="summon", card=src, zone="battle")
    board.reject("card.not_in_hand", type="summon", card=9999, zone="battle")


def test_harmonize_two(board):
    board.mana(0, RED, RED, RED)
    d = board.demon(0, MIZUCHI, damage=10)
    uid = board.hand(0, MIZUCHI)
    board.do(type="harmonize", card=uid, target=d.uid)       # 白 1 + 紅 1 + 白 1
    assert d.stack[-1] == uid and board.p(0).mana_up == []
    g = board.g
    assert (g.attack_of(d), g.hp_of(d), g.score_of(d)) == (40, 40, 4)
    assert d.damage == 10                                    # 傷害保留


def test_harmonize_rules(board):
    board.mana(0, RED, RED, RED, RED)
    other = board.demon(0, YUKINKO)
    full = board.demon(0, MIZUCHI, "bench", extra=2)
    uid = board.hand(0, MIZUCHI)
    board.reject("harmonize.name", type="harmonize", card=uid, target=other.uid)
    board.reject("harmonize.full", type="harmonize", card=uid, target=full.uid)
    enemy = board.demon(1, MIZUCHI)
    board.reject("target.invalid", type="harmonize", card=uid, target=enemy.uid)


def test_equip_adds_stats(board):
    board.mana(0, BLUE, BLUE, RED, RED)
    d = board.demon(0, MIZUCHI)
    uid = board.hand(0, "FD-147")                            # ハイドアーマー +10/+30
    board.do(type="equip", card=uid, target=d.uid)
    assert d.equips == [uid]
    assert (board.g.attack_of(d), board.g.hp_of(d)) == (30, 50)


def test_equip_on_opponent_can_faint_and_scores(board):
    board.mana(0, BLUE, BLUE, RED, RED)
    enemy = board.demon(1, MIZUCHI, damage=10)               # 剩 10 HP
    scythe = board.hand(0, "FD-143")                         # 死神の鎌 -20/-20
    events = board.do(type="equip", card=scythe, target=enemy.uid)
    assert board.p(1).battle is None
    assert scythe in board.p(0).trash and enemy.uid in board.p(1).trash
    assert board.p(0).score == 2
    assert types(events)[-2:] == ["demon_fainted", "score_gained"]


def test_equip_own_demon_faint_no_score(board):
    board.mana(0, BLUE, BLUE, RED, RED)
    d = board.demon(0, YUKINKO)                              # HP 20
    board.do(type="equip", card=board.hand(0, "FD-143"), target=d.uid)
    assert board.p(0).battle is None
    assert board.p(0).score == 0 and board.p(1).score == 0


def test_attack_floor_zero(board):
    board.mana(0, BLUE, BLUE, RED, RED)
    d = board.demon(0, "FD-032")                             # ネクベト 0/30
    board.do(type="equip", card=board.hand(0, "FD-143"), target=d.uid)
    assert board.g.attack_of(d) == 0 and board.g.hp_of(d) == 10


def test_set_seal(board):
    up = board.mana(0, RED)
    down = board.mana(0, BLUE, down=True)
    s1, s2 = board.hand(0, "FD-158"), board.hand(0, "FD-159")
    board.do(type="set_seal", card=s1, sacrifice=down[0])
    ps = board.p(0)
    assert ps.seal == s1 and down[0] in ps.trash
    board.do(type="set_seal", card=s2, sacrifice=up[0])
    assert ps.seal == s2 and s1 in ps.trash and up[0] in ps.trash


def test_set_seal_needs_sacrifice(board):
    s = board.hand(0, "FD-158")
    enemy_source = board.mana(1, RED)[0]
    board.reject("seal.sacrifice", type="set_seal", card=s, sacrifice=enemy_source)


def test_swap(board):
    a = board.demon(0, MIZUCHI)
    b = board.demon(0, YUKINKO, "bench", status="asleep")
    board.do(type="swap", target=b.uid)                      # 沉睡的仲魔也能換位
    ps = board.p(0)
    assert ps.battle is b and ps.bench == [a]
    board.do(type="swap", target=b.uid)                      # 交戰區 → 備戰區(有空位)
    assert ps.battle is None and ps.bench == [a, b]
    board.do(type="swap", target=a.uid)                      # 交戰區空著:移上去
    assert ps.battle is a and ps.bench == [b]


def test_swap_battle_to_full_bench_rejected(board):
    a = board.demon(0, MIZUCHI)
    board.demon(0, YUKINKO, "bench")
    board.demon(0, YUKINKO, "bench")
    board.reject("swap.invalid", type="swap", target=a.uid)


def test_effect_cards_unsupported(board, monkeypatch):
    from devil.engine.effects import SPELLS
    monkeypatch.delitem(SPELLS, "FD-100")                   # 模擬尚未登記效果的降魔
    board.mana(0, BLUE, BLUE)
    target = board.demon(1, MIZUCHI)
    spell = board.hand(0, "FD-100")
    board.reject("effect.unsupported", type="cast_spell", card=spell, target=target.uid)
    board.reject("command.unknown", type="fusion")          # 合體改以降魔(アヤシイ館)使用
    board.reject("command.unknown", type="dance")
