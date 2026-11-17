"""魔源付費:紅 / 藍寶石從上魔力場移到下魔力場,金幣直接送進墓地。

寶石付自己顏色或白;金幣只付白,一張最多 3 點。一次付費用不完的魔力作廢。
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


def check_payment(game: Game, player: int, cost: Mana, uids: list[int]) -> None:
    ps = game.state.players[player]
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
    by_kind: dict[str, list[int]] = {RED: [], BLUE: [], COIN: []}
    for u in game.state.players[player].mana_up:
        by_kind[source_kind(game.card(u))].append(u)
    reds, blues, coins = by_kind[RED], by_kind[BLUE], by_kind[COIN]
    if not _covers(cost, len(reds), len(blues), len(coins)):
        return None
    picked = reds[:cost.red] + blues[:cost.blue]
    reds, blues = reds[cost.red:], blues[cost.blue:]
    white = cost.white
    while white and (reds or blues):
        pool = reds if len(reds) >= len(blues) else blues
        picked.append(pool.pop(0))
        white -= 1
    picked += coins[:-(-white // 3)] if white else []
    return picked


def resolve_payment(game: Game, player: int, cost: Mana, uids: list[int] | None) -> list[int]:
    if uids is None:
        picked = auto_payment(game, player, cost)
        if picked is None:
            raise IllegalCommand("payment.insufficient", "魔源不足以支付費用")
        return picked
    check_payment(game, player, cost, list(uids))
    return list(uids)


def pay(game: Game, batch: list[dict], player: int, uids: list[int]) -> None:
    ps = game.state.players[player]
    for u in uids:
        ps.mana_up.remove(u)
        if source_kind(game.card(u)) == COIN:
            game.state.players[game.owner(u)].trash.append(u)
        else:
            ps.mana_down.append(u)
    if uids:
        game.emit(batch, "mana_paid", player=player, sources=list(uids))
