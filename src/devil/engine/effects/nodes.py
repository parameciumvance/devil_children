"""效果節點:frozen dataclass,不含卡號。

check(game, ctx):不能用時拋 IllegalCommand(在付費之前呼叫)。
run(game, batch, ctx):結算並發出事件。
ctx 是可 JSON 序列化的 dict:player(使用者)、source(效果來源:降魔的卡 uid 或使用魔法的仲魔 uid)、
target(目標的 uid:仲魔、魔源或魔裝;沒有時為 None)、target_player(目標魔力戰士;沒有時為 None)、
attack_target(以效果發動攻擊時指定的攻擊對象)、source_kind(spell / magic)、attribute(效果來源的屬性)。
結算中 Attack 會設 ctx["attacked"] = True,引擎據此在降魔進墓地後結束回合。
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


# ---------------------------------------------------------------- 全體與非仲魔的目標

def _user_first(game: Game, ctx: dict) -> list[int]:
    return [ctx["player"], 1 - ctx["player"]]


def _all_demons(game: Game, ctx: dict) -> list[tuple[int, object]]:
    return [(p, d) for p in _user_first(game, ctx) for d in game.state.players[p].demons()]


def _locate(game: Game, uid: int):
    """魔源或魔裝的位置:("mana_up" | "mana_down", 控制者, None) 或 ("equip", 控制者, 仲魔)。"""
    for p, ps in enumerate(game.state.players):
        if uid in ps.mana_up:
            return "mana_up", p, None
        if uid in ps.mana_down:
            return "mana_down", p, None
        for d in ps.demons():
            if uid in d.equips:
                return "equip", p, d
    raise IllegalCommand("target.invalid", "目標不是場上的魔源或魔裝")


def _remove_card(game: Game, uid: int):
    zone, p, d = _locate(game, uid)
    ps = game.state.players[p]
    if zone == "equip":
        d.equips.remove(uid)
    else:
        getattr(ps, zone).remove(uid)
    return zone, p, d


def _trash(game: Game, batch: list[dict], uid: int) -> object:
    """把魔源或魔裝送進所有者的墓地;回傳失去魔裝的仲魔(魔源時為 None)。"""
    zone, p, d = _remove_card(game, uid)
    owner = game.owner(uid)
    game.state.players[owner].trash.append(uid)
    extra = {"demon": d.uid} if d else {}
    game.emit(batch, "card_trashed", card=uid, owner=owner, player=p, zone=zone, **extra)
    return d


def _recheck(game: Game, batch: list[dict], demons, ctx: dict) -> None:
    """魔裝離場後重新判定氣絕;得點給使用者(使自己的仲魔氣絕時無人得分)。"""
    from ..engine import _check_faint
    seen = set()
    for d in demons:
        if d is not None and d.uid not in seen:
            seen.add(d.uid)
            _check_faint(game, batch, d, ctx["player"])


@dataclass(frozen=True)
class DamageAll:
    """對雙方所有仲魔造成傷害,全部造成後才判定氣絕;score=False 時氣絕不給得點。"""
    attribute: str
    amount: int
    score: bool = False

    def check(self, game: Game, ctx: dict) -> None:
        if not _all_demons(game, ctx):
            raise IllegalCommand("spell.no_effect", "場上沒有仲魔")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        from ..engine import _faint
        hit = []
        for p, d in _all_demons(game, ctx):
            barrier = game.barrier_of(d)
            if barrier == self.attribute:
                game.emit(batch, "damage_nullified", demon=d.uid, by=ctx["source"], barrier=barrier)
                continue
            d.damage += self.amount
            game.emit(batch, "damage_dealt", player=p, demon=d.uid, amount=self.amount,
                      total=d.damage, by=ctx["source"], attribute=self.attribute)
            hit.append((p, d))
        for p, d in hit:
            if d.damage >= game.hp_of(d):
                scorer = ctx["player"] if self.score and ctx["player"] != p else None
                _faint(game, batch, p, d, scorer)


@dataclass(frozen=True)
class TrashSources:
    """雙方上 / 下魔力場的魔源(name 指定時只限卡名完全相符者)全部送進所有者的墓地。"""
    name: str | None = None

    def _matches(self, game: Game, ctx: dict) -> list[int]:
        return [u for p in _user_first(game, ctx) for ps in [game.state.players[p]]
                for u in ps.mana_up + ps.mana_down if self.name is None or game.card(u).name_ja == self.name]

    def check(self, game: Game, ctx: dict) -> None:
        if not self._matches(game, ctx):
            raise IllegalCommand("spell.no_effect", "沒有可以送進墓地的魔源")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        for u in self._matches(game, ctx):
            _trash(game, batch, u)


@dataclass(frozen=True)
class TrashTarget:
    """目標魔源或魔裝送進所有者的墓地。"""

    def check(self, game: Game, ctx: dict) -> None:
        _locate(game, ctx["target"])

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        _recheck(game, batch, [_trash(game, batch, ctx["target"])], ctx)


@dataclass(frozen=True)
class TrashAllEquips:
    """雙方所有魔裝送進所有者的墓地。"""

    def check(self, game: Game, ctx: dict) -> None:
        if not any(d.equips for _, d in _all_demons(game, ctx)):
            raise IllegalCommand("spell.no_effect", "場上沒有魔裝")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        touched = []
        for _, d in _all_demons(game, ctx):
            for u in list(d.equips):
                touched.append(_trash(game, batch, u))
        _recheck(game, batch, touched, ctx)


@dataclass(frozen=True)
class ReturnEquip:
    """目標魔裝回所有者的手牌。"""

    def check(self, game: Game, ctx: dict) -> None:
        if _locate(game, ctx["target"])[0] != "equip":
            raise IllegalCommand("target.invalid", "目標必須是魔裝")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        uid = ctx["target"]
        _, _, d = _remove_card(game, uid)
        owner = game.owner(uid)
        game.state.players[owner].hand.append(uid)
        game.emit(batch, "equip_returned", card=uid, demon=d.uid, owner=owner)
        _recheck(game, batch, [d], ctx)


@dataclass(frozen=True)
class ReturnDemon:
    """目標仲魔離場:疊放的卡回各自所有者的手牌,魔裝送墓地,傷害清除,不給得點(Project Decision)。"""

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        controller, d = _target(game, ctx)
        ps = game.state.players[controller]
        if ps.battle is d:
            ps.battle = None
        else:
            ps.bench.remove(d)
        for u in d.stack:
            game.state.players[game.owner(u)].hand.append(u)
        for u in d.equips:
            game.state.players[game.owner(u)].trash.append(u)
        game.emit(batch, "demon_returned", player=controller, demon=d.uid, cards=list(d.stack),
                  trashed=list(d.equips))


@dataclass(frozen=True)
class DiscardHand:
    """target_player 的手牌全部送進墓地;沒有手牌時不能使用。"""

    def check(self, game: Game, ctx: dict) -> None:
        if not game.state.players[ctx["target_player"]].hand:
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有手牌")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        ps = game.state.players[ctx["target_player"]]
        cards, ps.hand = list(ps.hand), []
        for u in cards:
            game.state.players[game.owner(u)].trash.append(u)
        game.emit(batch, "hand_discarded", player=ctx["target_player"], cards=cards)


@dataclass(frozen=True)
class FaintTarget:
    """以 attribute 屬性的傷害使目標氣絕(不論 HP);同屬性結界使其無效。得點依效果氣絕的規則。"""
    attribute: str

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        from ..engine import _faint
        controller, d = _target(game, ctx)
        barrier = game.barrier_of(d)
        if barrier == self.attribute:
            game.emit(batch, "damage_nullified", demon=d.uid, by=ctx["source"], barrier=barrier)
            return
        game.emit(batch, "effect_faint", demon=d.uid, by=ctx["source"], attribute=self.attribute)
        _faint(game, batch, controller, d, ctx["player"] if ctx["player"] != controller else None)


@dataclass(frozen=True)
class SwapZone:
    """目標備戰區仲魔與其控制者的交戰區仲魔交換位置;狀態與傷害保留。"""

    def check(self, game: Game, ctx: dict) -> None:
        controller, d = _target(game, ctx)
        ps = game.state.players[controller]
        if ps.battle is None or d not in ps.bench:
            raise IllegalCommand("target.invalid", "要指定交戰區有仲魔的一方的備戰區仲魔")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        controller, d = _target(game, ctx)
        ps = game.state.players[controller]
        i = ps.bench.index(d)
        old = ps.battle
        ps.battle, ps.bench[i] = d, old
        game.emit(batch, "demon_moved", player=controller, demon=d.uid, zone="battle", swapped=old.uid)


@dataclass(frozen=True)
class Attack:
    """以效果發動攻擊。attacker="battle":自己交戰區的仲魔攻擊目標(ローアタック);
    attacker="target":目標(自己的備戰區仲魔)依一般攻擊規則攻擊,需要時以 attack_target 指定對象。"""
    attacker: str
    uses_attack_target = True

    def _attacker(self, game: Game, ctx: dict):
        ps = game.state.players[ctx["player"]]
        if self.attacker == "battle":
            d = ps.battle
            if d is None or d.status != "ready":
                raise IllegalCommand("spell.no_effect", "交戰區沒有能攻擊的仲魔")
            return d
        return _target(game, ctx)[1]

    def _defender(self, game: Game, ctx: dict):
        from ..engine import _choose_defender
        if self.attacker == "battle":
            if ctx.get("attack_target") is not None:
                raise IllegalCommand("attack.target", "攻擊對象就是目標")
            return _target(game, ctx)[1]
        return _choose_defender(game.state.players[1 - ctx["player"]], ctx.get("attack_target"))

    def attack_options(self, game: Game, ctx: dict) -> list:
        opp = game.state.players[1 - ctx["player"]]
        if self.attacker == "target" and opp.battle is None and opp.bench:
            return [d.uid for d in opp.bench]
        return [None]

    def check(self, game: Game, ctx: dict) -> None:
        self._attacker(game, ctx)
        self._defender(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        from ..engine import _battle
        _battle(game, batch, ctx["player"], self._attacker(game, ctx), self._defender(game, ctx))
        ctx["attacked"] = True
