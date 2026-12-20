"""魔源付費。每種魔源有固定的產出與付完的去處(SOURCES):寶石移到下魔力場,金幣與水晶送進墓地,天然石回手牌。

紅 / 藍的魔力付自己顏色或白,白的魔力只付白。一次付費用不完的魔力作廢。
魔法產生的魔力(PlayerState.pool)先抵費用,規則相同;做了需要費用的行動就全部消失(官方 Q&A)。
"""
from __future__ import annotations

from typing import Iterator

from ..cards import CardDef, Mana
from .errors import IllegalCommand
from .state import Game

RED, BLUE, COIN, STONE, RED_CRYSTAL, BLUE_CRYSTAL = "red", "blue", "coin", "stone", "red_crystal", "blue_crystal"
DOWN, TRASH, HAND = "down", "trash", "hand"

# 產出(紅, 藍, 白)-> (種類, 付完的去處);測試檢查與效果文一致
SOURCES: dict[tuple[int, int, int], tuple[str, str]] = {
    (1, 0, 0): (RED, DOWN),                 # マグネタイト
    (0, 1, 0): (BLUE, DOWN),                # 魔石
    (0, 0, 3): (COIN, TRASH),               # マッカ
    (0, 0, 2): (STONE, HAND),               # 天然石
    (1, 0, 1): (RED_CRYSTAL, TRASH),        # 紅水晶
    (0, 1, 1): (BLUE_CRYSTAL, TRASH),       # 蒼水晶
}
KINDS = tuple(kind for kind, _ in SOURCES.values())


def _source(card: CardDef) -> tuple[str, str]:
    gain = card.source_gain
    return SOURCES[gain.red, gain.blue, gain.white]


def source_kind(card: CardDef) -> str:
    return _source(card)[0]


def where_paid(card: CardDef) -> str:
    """付完之後的去處:down(下魔力場)/ trash(墓地)/ hand(所有者的手牌)。"""
    return _source(card)[1]


def _covers(cost: Mana, red: int, blue: int, white: int) -> bool:
    red_left, blue_left = red - cost.red, blue - cost.blue
    return red_left >= 0 and blue_left >= 0 and red_left + blue_left + white >= cost.white


def _yield(game: Game, uids: list[int]) -> tuple[int, int, int]:
    gains = [game.card(u).source_gain for u in uids]
    return sum(g.red for g in gains), sum(g.blue for g in gains), sum(g.white for g in gains)


def after_pool(game: Game, player: int, cost: Mana) -> Mana:
    """扣掉魔法產生的魔力之後,還要用魔源支付的費用。"""
    pool = game.state.players[player].pool
    spare = max(0, pool["red"] - cost.red) + max(0, pool["blue"] - cost.blue) + pool["white"]
    return Mana(max(0, cost.red - pool["red"]), max(0, cost.blue - pool["blue"]), max(0, cost.white - spare))


def clear_pool(game: Game, batch: list[dict], player: int, reason: str) -> None:
    """魔法產生的魔力消失(reason:cost = 做了需要費用的行動;turn_end = 回合結束)。"""
    pool = game.state.players[player].pool
    if any(pool.values()):
        game.emit(batch, "mana_pool_cleared", player=player, **pool, reason=reason)
        pool.update(red=0, blue=0, white=0)


def check_payment(game: Game, player: int, cost: Mana, uids: list[int]) -> None:
    ps = game.state.players[player]
    cost = after_pool(game, player, cost)
    if len(set(uids)) != len(uids) or any(u not in ps.mana_up for u in uids):
        raise IllegalCommand("payment.invalid", "只能用自己上魔力場的魔源,且不可重複")
    if not _covers(cost, *_yield(game, uids)):
        raise IllegalCommand("payment.insufficient", "魔源不足以支付費用")
    for u in uids:
        rest = [x for x in uids if x != u]
        if _covers(cost, *_yield(game, rest)):
            raise IllegalCommand("payment.excess", "指定了不需要的魔源")


def _by_kind(game: Game, player: int) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {kind: [] for kind in KINDS}
    for u in game.state.players[player].mana_up:
        out[source_kind(game.card(u))].append(u)
    return out


def _mixes(have: dict[str, list[int]], cost: Mana) -> Iterator[tuple[tuple, int, int, int]]:
    """付得起的配置:寶石以外的張數(金幣、天然石、紅水晶、蒼水晶),以及這時剛好需要的寶石
    (付紅的、付藍的、付白的張數)。"""
    reds, blues = len(have[RED]), len(have[BLUE])
    w = cost.white
    for k in range(min(len(have[COIN]), -(-w // 3)) + 1):
        for s in range(min(len(have[STONE]), -(-w // 2)) + 1):
            for rc in range(min(len(have[RED_CRYSTAL]), cost.red + w) + 1):
                for bc in range(min(len(have[BLUE_CRYSTAL]), cost.blue + w) + 1):
                    r, b = max(0, cost.red - rc), max(0, cost.blue - bc)
                    spare = max(0, rc - cost.red) + max(0, bc - cost.blue)      # 水晶付不完有色的部分拿來付白
                    g = max(0, w - 3 * k - 2 * s - rc - bc - spare)
                    if r <= reds and b <= blues and g <= reds - r + blues - b:
                        yield (k, s, rc, bc), r, b, g


def auto_payment(game: Game, player: int, cost: Mana) -> list[int] | None:
    """自動挑選剛好足夠的魔源;付不起時回傳 None。送進墓地的最少,其次回手牌的最少,再其次用的寶石最少、浪費最少。"""
    cost = after_pool(game, player, cost)
    have = _by_kind(game, player)
    best = min(_mixes(have, cost), default=None, key=lambda m: (
        m[0][0] + m[0][2] + m[0][3], m[0][1], m[1] + m[2] + m[3], 3 * m[0][0] + 2 * sum(m[0][1:]), m[0]))
    if best is None:
        return None
    others, r, b, white = best
    reds, blues = have[RED], have[BLUE]
    picked = reds[:r] + blues[:b]
    reds, blues = reds[r:], blues[b:]
    while white:                                    # 付白的寶石從剩得多的顏色拿
        pool = reds if len(reds) >= len(blues) else blues
        picked.append(pool.pop(0))
        white -= 1
    return picked + _take(have, others)


def _take(have: dict[str, list[int]], others: tuple) -> list[int]:
    return [u for kind, n in zip((COIN, STONE, RED_CRYSTAL, BLUE_CRYSTAL), others) for u in have[kind][:n]]


def _exact(cost: Mana, counts: tuple) -> bool:
    """counts(依 KINDS 的張數)的每一張都必要:任一種少一張就付不起。"""
    def covers(counts: list[int]) -> bool:
        return _covers(cost, *(sum(n * gain[i] for n, gain in zip(counts, SOURCES)) for i in range(3)))
    return not any(n and covers([*counts[:i], n - 1, *counts[i + 1:]]) for i, n in enumerate(counts))


def payment_options(game: Game, player: int, cost: Mana) -> list[list[int]]:
    """所有合法的支付方式(以 payment 指定會被接受的組合),以種類張數區分、每種取上魔力場順序的前幾張。
    第一種是自動挑選的結果,其餘依送進墓地的少到多、回手牌的少到多、紅寶石多到少;付不起時是空清單。"""
    auto = auto_payment(game, player, cost)
    if auto is None:
        return []
    cost = after_pool(game, player, cost)
    have = _by_kind(game, player)
    reds, blues = have[RED], have[BLUE]
    combos = []                                     # 依 KINDS 的張數
    for others, r, b, g in _mixes(have, cost):
        for extra in range(min(len(reds) - r, g), max(0, g - (len(blues) - b)) - 1, -1):
            counts = (r + extra, b + g - extra, *others)
            if _exact(cost, counts):
                combos.append(counts)
    combos.sort(key=lambda c: (c[2] + c[4] + c[5], c[3], -c[0], c))
    kinds = [source_kind(game.card(u)) for u in auto]
    first = tuple(kinds.count(kind) for kind in KINDS)
    return [auto] + [reds[:c[0]] + blues[:c[1]] + _take(have, c[2:]) for c in combos if c != first]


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
        place = where_paid(game.card(u))
        if place == DOWN:
            ps.mana_down.append(u)
        else:
            owner = game.state.players[game.owner(u)]
            (owner.trash if place == TRASH else owner.hand).append(u)
    if uids:
        game.emit(batch, "mana_paid", player=player, sources=list(uids))
    if cost.total:
        clear_pool(game, batch, player, "cost")
