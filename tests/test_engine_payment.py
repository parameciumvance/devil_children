from conftest import BLUE, COIN, RED, types

# FD-068 デュラハン:白 6 + 紅 1;FD-030 モコイ:白 2 + 紅 3;FD-053 ミズチ:白 1 + 紅 1
# FD-135 アギ 是降魔;FD-147 ハイドアーマー:白 2 + 藍 2


def test_coin_pays_white_and_goes_to_trash(board):
    red, coin = board.mana(0, RED, COIN)
    uid = board.hand(0, "FD-041")                    # ネコショウグン 白 2 + 紅 1
    board.do(type="summon", card=uid, zone="battle", payment=[red, coin])
    ps = board.p(0)
    assert ps.mana_down == [red] and coin in ps.trash and ps.mana_up == []


def test_excess_payment_rejected(board):
    reds = board.mana(0, RED, RED, RED)
    uid = board.hand(0, "FD-053")
    board.reject("payment.excess", type="summon", card=uid, zone="battle", payment=reds)


def test_insufficient_payment_rejected(board):
    blues = board.mana(0, BLUE, BLUE)
    uid = board.hand(0, "FD-053")                    # 紅色費用不能用藍寶石付
    board.reject("payment.insufficient", type="summon", card=uid, zone="battle", payment=blues)
    board.reject("payment.insufficient", type="summon", card=uid, zone="battle")


def test_payment_must_come_from_own_mana_up(board):
    down = board.mana(0, RED, RED, down=True)
    uid = board.hand(0, "FD-053")
    board.reject("payment.invalid", type="summon", card=uid, zone="battle", payment=down)


def test_auto_payment_prefers_gems_over_coin(board):
    red, blue, coin = board.mana(0, RED, BLUE, COIN)
    uid = board.hand(0, "FD-053")                    # 白 1 + 紅 1
    events = board.do(type="summon", card=uid, zone="battle")
    assert board.p(0).mana_up == [coin]
    assert sorted(next(e for e in events if e["type"] == "mana_paid")["sources"]) == sorted([red, blue])


def test_auto_payment_uses_coin_when_needed(board):
    board.mana(0, RED, COIN, COIN)
    uid = board.hand(0, "FD-068")                    # 白 6 + 紅 1
    board.do(type="summon", card=uid, zone="battle")
    ps = board.p(0)
    assert ps.mana_up == [] and len(ps.trash) == 2


def test_source_once_per_turn(board):
    a, b = board.hand(0, RED), board.hand(0, BLUE)
    events = board.do(type="place_source", card=a)
    assert types(events) == ["source_placed"] and board.p(0).mana_up == [a]
    board.reject("source.already_placed", type="place_source", card=b)
    board.do(type="end_turn")
    board.do(type="end_turn")
    board.do(type="place_source", card=b)            # 下一個自己的回合可以再放


GARUDA = "FD-037"                                    # ガルーダ:白 2 + 紅 2


def test_auto_payment_does_not_overpay_gems_with_coin(board):
    red1, red2, blue, coin = board.mana(0, RED, RED, BLUE, COIN)
    uid = board.hand(0, GARUDA)
    events = board.do(type="summon", card=uid, zone="battle")
    paid = next(e for e in events if e["type"] == "mana_paid")["sources"]
    assert sorted(paid) == sorted([red1, red2, coin])
    assert board.p(0).mana_up == [blue] and coin in board.p(0).trash


def test_auto_payment_keeps_coin_when_gems_suffice(board):
    reds, blues, coin = board.mana(0, RED, RED), board.mana(0, BLUE, BLUE), board.mana(0, COIN)
    uid = board.hand(0, GARUDA)
    board.do(type="summon", card=uid, zone="battle")
    assert board.p(0).mana_up == coin and sorted(board.p(0).mana_down) == sorted(reds + blues)


def test_auto_payment_always_passes_explicit_check(board):
    """付得起的每一種組合:自動挑出的魔源以 payment 指定時一定被接受(不多付、不少付)。"""
    from itertools import product

    from devil.cards import Mana
    from devil.engine.payment import auto_payment, check_payment

    ps = board.p(0)
    checked = 0
    for r, b, c, cr, cb, cw, pr, pb in product(range(4), range(4), range(3), range(3), range(3), range(7), range(2), range(2)):
        ps.mana_up.clear()
        board.mana(0, *[RED] * r, *[BLUE] * b, *[COIN] * c)
        ps.pool.update(red=pr, blue=pb)
        cost = Mana(cr, cb, cw)
        picked = auto_payment(board.g, 0, cost)
        if picked is None:
            continue
        check_payment(board.g, 0, cost, picked)
        checked += 1
    assert checked > 1000
