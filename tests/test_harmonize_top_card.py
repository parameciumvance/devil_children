"""game-engine「調和」:同名但內容不同的卡疊在一起時,屬性、召喚費用、特殊能力只看最上面那張,
攻擊力、HP、得點相加(官方 FAQ,2003)。FD 內同名卡內容相同,這裡用測試專用的同名異版卡。"""
from dataclasses import replace

import pytest

from conftest import BLUE, RED, types

from devil.api.views import snapshot
from devil.engine import Demon, legal_commands
from devil.engine.state import TAPPED

MIZUCHI, KUDA, ANGEL, MERKABAH = "FD-053", "FD-043", "FD-044", "FD-023"
FROST, MOKOI, ANKOU, DULLAHAN, YAKATA = "FD-010", "FD-030", "FD-006", "FD-068", "FD-121"


def variant(board, new_id: str, like: str, named: str) -> str:
    """登記一張測試用的卡:內容與 `like` 相同,卡名與 `named` 相同(同名的另一個版本)。"""
    board.g.db = dict(board.g.db)                                       # 不動共用的卡表
    board.g.db[new_id] = replace(board.g.db[like], id=new_id, name_ja=board.g.db[named].name_ja)
    return new_id


def stacked(board, player: int, bottom: str, top: str, zone: str = "battle", **kw) -> Demon:
    """場上疊了兩張的仲魔:`bottom` 先出場,`top` 是後來調和上去的(最上面)。"""
    d = board.demon(player, bottom, zone, **kw)
    d.stack.append(board.new(player, top))
    return d


def test_attribute_from_top_card_and_stats_summed(board):
    top = variant(board, "T-MIZUCHI-HEAT", KUDA, MIZUCHI)               # 熱 30/30 得點 2,卡名ミズチ
    d = stacked(board, 0, MIZUCHI, top)                                 # 下面:水 20/20 得點 2
    assert board.g.attribute_of(d) == "heat"
    assert (board.g.attack_of(d), board.g.hp_of(d), board.g.score_of(d)) == (50, 50, 4)
    view = snapshot(board.g, 0)["players"][0]["battle"]
    assert (view["attribute"], view["attack"], view["hp"], view["score"]) == ("heat", 50, 50, 4)
    assert view["cards"] == [MIZUCHI, top]                              # 最後一張是最上面
    d2 = stacked(board, 1, top, MIZUCHI)                                # 反過來疊:看的是ミズチ(水)
    assert board.g.attribute_of(d2) == "water"


@pytest.mark.parametrize("angel_on_top", [True, False])
def test_finisher_from_top_card(board, angel_on_top):
    plain = variant(board, "T-ANGEL-PLAIN", MIZUCHI, ANGEL)             # 沒有必殺的エンゼル
    a = stacked(board, 0, plain, ANGEL) if angel_on_top else stacked(board, 0, ANGEL, plain)
    board.demon(1, MERKABAH, extra=2, status=TAPPED)                    # 闇:エンゼル的必殺會發動
    assert snapshot(board.g, 0)["players"][0]["battle"]["finisher"] is angel_on_top
    ev = board.do(type="attack")
    assert ("finisher_used" in types(ev)) is angel_on_top
    dealt = next(e for e in ev if e["type"] == "damage_dealt")
    assert dealt["amount"] == 40 + (30 if angel_on_top else 0)          # 攻擊力相加;必殺 +30 只在最上面是エンゼル時


@pytest.mark.parametrize("frost_on_top", [True, False])
def test_magic_from_top_card(board, frost_on_top):
    plain = variant(board, "T-FROST-PLAIN", MIZUCHI, FROST)             # 沒有魔法的ジャックフロスト
    d = stacked(board, 0, plain, FROST) if frost_on_top else stacked(board, 0, FROST, plain)
    foe = board.demon(1, KUDA)
    board.mana(0, BLUE, BLUE)
    offered = [c for c in legal_commands(board.g) if c["type"] == "use_magic" and c["demon"] == d.uid]
    assert bool(offered) is frost_on_top
    if frost_on_top:
        ev = board.do(type="use_magic", demon=d.uid, target=foe.uid)
        assert "magic_used" in types(ev) and foe.damage == 10
    else:
        board.reject("magic.none", type="use_magic", demon=d.uid)


@pytest.mark.parametrize("mokoi_on_top", [True, False])
def test_barrier_from_top_card(board, mokoi_on_top):
    plain = variant(board, "T-MOKOI-PLAIN", MIZUCHI, MOKOI)             # 沒有結界的モコイ
    d = stacked(board, 0, plain, MOKOI) if mokoi_on_top else stacked(board, 0, MOKOI, plain)
    assert board.g.barriers_of(d) == ({"wind"} if mokoi_on_top else set())
    assert snapshot(board.g, 0)["players"][0]["battle"]["barriers"] == (["wind"] if mokoi_on_top else [])


@pytest.mark.parametrize("ankou_on_top", [True, False])
def test_turn_start_effect_from_top_card(board, ankou_on_top):
    plain = variant(board, "T-ANKOU-PLAIN", MIZUCHI, ANKOU)             # 沒有效果的アンクー
    d = stacked(board, 1, plain, ANKOU) if ankou_on_top else stacked(board, 1, ANKOU, plain)
    board.dice(1)
    ev = board.do(type="end_turn")                                      # 玩家 1 的回合開始
    assert ("dice_rolled" in types(ev)) is ankou_on_top
    assert (board.d(d.uid).status == "asleep") is ankou_on_top


def test_fusion_counts_cost_of_top_card(board):
    """合體的費用計算「調和的只算一隻」:算最上面那張的召喚費用。"""
    cheap = variant(board, "T-KUDA-CHEAP", MIZUCHI, KUDA)               # 費用 2 的クダキツネ(原本 4)
    a = stacked(board, 0, cheap, KUDA)                                  # 最上面費用 4
    b = stacked(board, 0, KUDA, cheap, "bench")                         # 最上面費用 2
    c = board.demon(0, MIZUCHI, "bench")                                # 費用 2
    seven = board.hand(0, DULLAHAN)                                     # 費用 7
    board.late(type="cast_spell", card=board.hand(0, YAKATA))
    combos = [sorted(x["cards"]) for x in legal_commands(board.g)]
    assert sorted([a.uid, c.uid]) in combos                             # 4 + 2 + 2 隻 = 8 ≥ 7
    assert sorted([b.uid, c.uid]) not in combos                         # 2 + 2 + 2 隻 = 6 < 7
    reject = dict(type="choose", player=0, cards=[b.uid, c.uid])
    board.reject("choice.invalid", **reject)
    board.choose(cards=[a.uid, c.uid])
    assert board.pending["candidates"] == [seven]


def test_harmonize_pays_cost_of_card_played_and_puts_it_on_top(board):
    """後出的那張疊在最上面;費用是後出那張的召喚費用加 1 白(官方 FAQ 的『エンゼル』例)。"""
    other = variant(board, "T-ANGEL-HEAT", KUDA, ANGEL)                 # 熱、費用 紅 1 白 3 的エンゼル
    d = board.demon(0, ANGEL)                                           # 聖、費用 紅 2
    card = board.hand(0, other)
    board.mana(0, RED, RED)                                             # 付得起エンゼル原本的 紅 2 + 白 1? 不夠:要 紅 1 白 4
    board.reject("payment.insufficient", type="harmonize", card=card, target=d.uid)
    board.mana(0, BLUE, BLUE, BLUE)
    ev = board.do(type="harmonize", card=card, target=d.uid)
    assert "demon_harmonized" in types(ev)
    d = board.d(d.uid)
    assert d.stack[-1] == card and board.g.attribute_of(d) == "heat"
    assert len(board.p(0).mana_up) == 0                                 # 5 點全付
