"""效果節點:frozen dataclass,不含卡號。

check(game, ctx):不能用時拋 IllegalCommand(在付費之前呼叫)。
run(game, batch, ctx):結算並發出事件。
ctx 是可 JSON 序列化的 dict:player(使用者)、source(效果來源的卡 uid)、target(目標仲魔 uid)。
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
    """取下目標 count 個傷害標示(最低 0);沒有傷害時不能使用。"""
    count: int

    def check(self, game: Game, ctx: dict) -> None:
        _, d = _target(game, ctx)
        if d.damage <= 0:
            raise IllegalCommand("spell.no_effect", "目標沒有傷害標示")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        controller, d = _target(game, ctx)
        amount = min(d.damage, self.count * COUNTER)
        d.damage -= amount
        game.emit(batch, "damage_removed", player=controller, demon=d.uid, amount=amount, total=d.damage)
