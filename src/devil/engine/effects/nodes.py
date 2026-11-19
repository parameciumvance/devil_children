"""效果節點:frozen dataclass,不含卡號。

check(game, ctx):不能用時拋 IllegalCommand(在付費之前呼叫)。
run(game, batch, ctx):結算並發出事件。
ctx 是可 JSON 序列化的 dict:player(使用者)、source(效果來源:降魔的卡 uid 或使用魔法的仲魔 uid)、
target(目標仲魔 uid;沒有目標時為 None)、source_kind(spell / magic)、attribute(效果來源的屬性)。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..errors import IllegalCommand
from ..state import Game

COUNTER = 10        # 一個傷害標示 = 10 點(Project Decision)


def _target(game: Game, ctx: dict):
    found = game.find_demon(ctx["target"])
    if found is None:
        raise IllegalCommand("target.invalid", "目標必須是場上的仲魔")
    return found


@dataclass(frozen=True)
class Damage:
    """對目標造成 attribute 屬性的 amount 點傷害;同屬性結界使其無效。"""
    attribute: str
    amount: int

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        from ..engine import _check_faint
        controller, d = _target(game, ctx)
        barrier = game.barrier_of(d)
        if barrier == self.attribute:
            game.emit(batch, "damage_nullified", demon=d.uid, by=ctx["source"], barrier=barrier)
            return
        d.damage += self.amount
        game.emit(batch, "damage_dealt", player=controller, demon=d.uid, amount=self.amount,
                  total=d.damage, by=ctx["source"], attribute=self.attribute)
        _check_faint(game, batch, d, ctx["player"])


@dataclass(frozen=True)
class RemoveCounters:
    """取下目標 count 個傷害標示(最低 0;None = 全部);沒有傷害時不能使用。"""
    count: int | None

    def check(self, game: Game, ctx: dict) -> None:
        _, d = _target(game, ctx)
        if d.damage <= 0:
            raise IllegalCommand("spell.no_effect", "目標沒有傷害標示")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        controller, d = _target(game, ctx)
        amount = d.damage if self.count is None else min(d.damage, self.count * COUNTER)
        d.damage -= amount
        game.emit(batch, "damage_removed", player=controller, demon=d.uid, amount=amount, total=d.damage)


@dataclass(frozen=True)
class Draw:
    """使用者從自己的牌堆上方抽 count 張;不足時抽到牌堆空為止,不判負(Project Decision)。"""
    count: int

    def check(self, game: Game, ctx: dict) -> None:
        pass

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        ps = game.state.players[ctx["player"]]
        for _ in range(min(self.count, len(ps.deck))):
            uid = ps.deck.pop(0)
            ps.hand.append(uid)
            game.emit(batch, "card_drawn", player=ctx["player"], card=uid)


@dataclass(frozen=True)
class SetStatus:
    """使目標變成 status(asleep / tapped / ready);已經是該狀態時不能使用。"""
    status: str

    def check(self, game: Game, ctx: dict) -> None:
        _, d = _target(game, ctx)
        if d.status == self.status:
            raise IllegalCommand("spell.no_effect", "目標已經是這個狀態")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        controller, d = _target(game, ctx)
        d.status = self.status
        game.emit(batch, "demon_status", player=controller, demon=d.uid, status=self.status, by=ctx["source"])
