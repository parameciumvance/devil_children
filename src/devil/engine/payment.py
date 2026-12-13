"""魔源付費:紅 / 藍寶石從上魔力場移到下魔力場,金幣直接送進墓地。

寶石付自己顏色或白;金幣只付白,一張最多 3 點。一次付費用不完的魔力作廢。
魔法產生的魔力(PlayerState.pool)先抵費用:紅 / 藍各抵自己顏色或白;做了需要費用的行動就全部消失(官方 Q&A)。
"""
from __future__ import annotations

from ..cards import CardDef, Mana
from .errors import IllegalCommand
from .state import Game

RED, BLUE, COIN = "red", "blue", "coin"


def source_kind(card: CardDef) -> str:
    gain = card.source_gain
    if gain.red:
        return RED
    if gain.blue:
        return BLUE
    return COIN          # マッカ:送進墓地換白


def _covers(cost: Mana, reds: int, blues: int, coins: int) -> bool:
    red_left, blue_left = reds - cost.red, blues - cost.blue
    if red_left < 0 or blue_left < 0:
        return False
    return red_left + blue_left + 3 * coins >= cost.white


def _counts(game: Game, uids: list[int]) -> tuple[int, int, int]:
    kinds = [source_kind(game.card(u)) for u in uids]
    return kinds.count(RED), kinds.count(BLUE), kinds.count(COIN)


def after_pool(game: Game, player: int, cost: Mana) -> Mana:
    """扣掉魔法產生的魔力之後,還要用魔源支付的費用。"""
    pool = game.state.players[player].pool
    spare = max(0, pool["red"] - cost.red) + max(0, pool["blue"] - cost.blue)
    return Mana(max(0, cost.red - pool["red"]), max(0, cost.blue - pool["blue"]), max(0, cost.white - spare))


def clear_pool(game: Game, batch: list[dict], player: int, reason: str) -> None:
    """魔法產生的魔力消失(reason:cost = 做了需要費用的行動;turn_end = 回合結束)。"""
    pool = game.state.players[player].pool
    if pool["red"] or pool["blue"]:
        game.emit(batch, "mana_pool_cleared", player=player, red=pool["red"], blue=pool["blue"], reason=reason)
        pool["red"] = pool["blue"] = 0


def check_payment(game: Game, player: int, cost: Mana, uids: list[int]) -> None:
    ps = game.state.players[player]
    cost = after_pool(game, player, cost)
    if len(set(uids)) != len(uids) or any(u not in ps.mana_up for u in uids):
        raise IllegalCommand("payment.invalid", "只能用自己上魔力場的魔源,且不可重複")
    if not _covers(cost, *_counts(game, uids)):
        raise IllegalCommand("payment.insufficient", "魔源不足以支付費用")
    for u in uids:
        rest = [x for x in uids if x != u]
        if _covers(cost, *_counts(game, rest)):
            raise IllegalCommand("payment.excess", "指定了不需要的魔源")


def auto_payment(game: Game, player: int, cost: Mana) -> list[int] | None:
    """自動挑選剛好足夠的魔源;付不起時回傳 None。"""
    cost = after_pool(game, player, cost)
    by_kind: dict[str, list[int]] = {RED: [], BLUE: [], COIN: []}
    for u in game.state.players[player].mana_up:
        by_kind[source_kind(game.card(u))].append(u)
    reds, blues, coins = by_kind[RED], by_kind[BLUE], by_kind[COIN]
    if not _covers(cost, len(reds), len(blues), len(coins)):
        return None
    picked = reds[:cost.red] + blues[:cost.blue]
    reds, blues = reds[cost.red:], blues[cost.blue:]
    # 寶石夠付白就不用金幣;不夠時金幣用最少張數,寶石只補金幣付不完的部分(不多付)
    coin_count = max(0, -(-(cost.white - len(reds) - len(blues)) // 3))
    white = max(0, cost.white - 3 * coin_count)
    while white:
        pool = reds if len(reds) >= len(blues) else blues
        picked.append(pool.pop(0))
        white -= 1
    return picked + coins[:coin_count]


def payment_options(game: Game, player: int, cost: Mana) -> list[list[int]]:
    """所有合法的支付方式(以 payment 指定會被接受的組合),以種類張數區分、每種取上魔力場順序的前幾張。
    第一種是自動挑選的結果,其餘依金幣少到多、紅寶石多到少;付不起時是空清單。"""
    auto = auto_payment(game, player, cost)
    if auto is None:
        return []
    cost = after_pool(game, player, cost)
    by_kind: dict[str, list[int]] = {RED: [], BLUE: [], COIN: []}
    for u in game.state.players[player].mana_up:
        by_kind[source_kind(game.card(u))].append(u)
    reds, blues, coins = by_kind[RED], by_kind[BLUE], by_kind[COIN]
    spare_r, spare_b, w = len(reds) - cost.red, len(blues) - cost.blue, cost.white
    combos = []                                    # (紅, 藍, 金幣) 的張數
    for k in range(max(0, -(-(w - spare_r - spare_b) // 3)), min(len(coins), -(-w // 3)) + 1):
        g = max(0, w - 3 * k)
        for r in range(min(spare_r, g), max(0, g - spare_b) - 1, -1):
            combos.append((cost.red + r, cost.blue + g - r, k))
    kinds = [source_kind(game.card(u)) for u in auto]
    first = (kinds.count(RED), kinds.count(BLUE), kinds.count(COIN))
    return [auto] + [reds[:r] + blues[:b] + coins[:k] for r, b, k in combos if (r, b, k) != first]


def resolve_payment(game: Game, player: int, cost: Mana, uids: list[int] | None) -> list[int]:
    if uids is None:
        picked = auto_payment(game, player, cost)
        if picked is None:
            raise IllegalCommand("payment.insufficient", "魔源不足以支付費用")
        return picked
    check_payment(game, player, cost, list(uids))
    return list(uids)


def pay(game: Game, batch: list[dict], player: int, cost: Mana, payment: list[int] | None) -> None:
    """支付 cost:payment 是指定的魔源(None = 自動挑選)。費用不是 0 時,魔法產生的魔力用掉或作廢。"""
    uids = resolve_payment(game, player, cost, payment)
    ps = game.state.players[player]
    for u in uids:
        ps.mana_up.remove(u)
        if source_kind(game.card(u)) == COIN:
            game.state.players[game.owner(u)].trash.append(u)
        else:
            ps.mana_down.append(u)
    if uids:
        game.emit(batch, "mana_paid", player=player, sources=list(uids))
    if cost.total:
        clear_pool(game, batch, player, "cost")
