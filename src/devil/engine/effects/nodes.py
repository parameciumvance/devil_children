"""效果節點:frozen dataclass,不含卡號。

check(game, ctx):不能用時拋 IllegalCommand(在付費之前呼叫)。
run(game, batch, ctx):結算並發出事件。
ctx 是可 JSON 序列化的 dict:player(使用者)、source(效果來源:降魔的卡 uid 或使用魔法的仲魔 uid)、
target(目標的 uid:仲魔、魔源或魔裝;沒有時為 None)、target_player(目標魔力戰士;沒有時為 None)、
attack_target(以效果發動攻擊時指定的攻擊對象)、source_kind(spell / magic)、attribute(效果來源的屬性)。
結算中 Attack 會設 ctx["attacked"] = True,引擎據此在降魔進墓地後結束回合。

run 的回傳值:None = 這一步結算完;dict = 要問玩家的選擇(引擎把答案寫進 ctx[key] 後重新呼叫同一步);
PUSHED = 這一步已把框架(戰鬥)推上結算堆疊,堆疊回到這裡時接著跑下一步。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..errors import IllegalCommand
from ..state import Game

COUNTER = 10        # 一個傷害標示 = 10 點(Project Decision)
PUSHED = "pushed"


def _ask(ctx: dict, key: str, kind: str, player: int, reason: str, **spec) -> dict:
    return {"kind": kind, "player": player, "key": key, "source": ctx["source"], "reason": reason, **spec}


def _hand_others(game: Game, ctx: dict, player: int) -> list[int]:
    """player 的手牌,不含正在使用的那張降魔。"""
    return [u for u in game.state.players[player].hand if u != ctx["source"]]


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
        if barrier is not None and barrier == self.attribute:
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
    _equip_removed(game, batch, uid, p, d)
    return d


def _equip_removed(game: Game, batch: list[dict], uid: int, controller: int, d) -> None:
    """魔裝離開仲魔後:ネクロマ被取下時仲魔回墓地,不給得點。"""
    from ..engine import _remove_demon
    from .registry import EQUIP_FLAGS
    if d is not None and EQUIP_FLAGS.get(game.cards[uid].card_id) == "necroma" and game.find_demon(d.uid):
        _remove_demon(game, batch, controller, d, "necroma")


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
            if barrier is not None and barrier == self.attribute:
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
        _equip_removed(game, batch, uid, game.find_demon(d.uid)[0], d)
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
        if barrier is not None and barrier == self.attribute:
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
            if d is None:
                raise IllegalCommand("spell.no_effect", "交戰區沒有能攻擊的仲魔")
        else:
            d = _target(game, ctx)[1]
        from .registry import equip_flag
        if d.status != "ready" or equip_flag(game, d, "no_attack") is not None:
            raise IllegalCommand("spell.no_effect", "這隻仲魔不能攻擊")
        return d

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
        from ..engine import push_battle
        push_battle(game, ctx["player"], self._attacker(game, ctx), self._defender(game, ctx))
        ctx["attacked"] = True
        return PUSHED


# ---------------------------------------------------------------- 擲骰

@dataclass(frozen=True)
class Dice:
    """使用者擲骰:點數在 faces 內時結算 steps,否則結算 otherwise。目標在擲骰前就要合法(check 只看 steps)。"""
    faces: tuple
    steps: tuple
    otherwise: tuple = ()

    def check(self, game: Game, ctx: dict) -> None:
        for step in self.steps:
            step.check(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict):
        if "roll" not in ctx:
            ctx["roll"] = game.roll(batch, ctx["player"], ctx["source"])
            ctx["dice_i"] = 0
        steps = self.steps if ctx["roll"] in self.faces else self.otherwise
        while ctx["dice_i"] < len(steps):
            result = steps[ctx["dice_i"]].run(game, batch, ctx)
            if isinstance(result, dict):
                return result
            ctx["dice_i"] += 1
        return None


@dataclass(frozen=True)
class RollDamage:
    """擲骰,對目標造成 點數 × mult 的無屬性傷害。"""
    mult: int = 10

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict):
        value = game.roll(batch, ctx["player"], ctx["source"])
        return Damage(None, value * self.mult).run(game, batch, ctx)


@dataclass(frozen=True)
class SleepAll:
    """target_player 的仲魔全部沉睡;沒有還沒沉睡的仲魔時不能使用。"""

    def check(self, game: Game, ctx: dict) -> None:
        if all(d.status == "asleep" for d in game.state.players[ctx["target_player"]].demons()):
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有可以沉睡的仲魔")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        p = ctx["target_player"]
        for d in game.state.players[p].demons():
            if d.status != "asleep":
                d.status = "asleep"
                game.emit(batch, "demon_status", player=p, demon=d.uid, status="asleep", by=ctx["source"])


@dataclass(frozen=True)
class FaintAll:
    """who 的仲魔全部氣絕,不給得點;attribute 指定時同屬性結界使其無效。who:target_player / self(使用者)。"""
    attribute: str | None
    who: str = "target_player"

    def check(self, game: Game, ctx: dict) -> None:
        if self.who == "target_player" and not game.state.players[ctx["target_player"]].demons():
            raise IllegalCommand("spell.no_effect", "該魔力戰士場上沒有仲魔")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..engine import _faint
        p = ctx["target_player"] if self.who == "target_player" else ctx["player"]
        for d in list(game.state.players[p].demons()):
            barrier = game.barrier_of(d)
            if barrier is not None and barrier == self.attribute:
                game.emit(batch, "damage_nullified", demon=d.uid, by=ctx["source"], barrier=barrier)
                continue
            game.emit(batch, "effect_faint", demon=d.uid, by=ctx["source"], attribute=self.attribute)
            _faint(game, batch, p, d, None)


# ---------------------------------------------------------------- 回合內的數值變化

@dataclass(frozen=True)
class ModStat:
    """目標的攻擊力 / HP 加減,到回合結束為止。"""
    attack: int = 0
    hp: int = 0

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict):
        controller, d = _target(game, ctx)
        d.mods.append({k: v for k, v in (("attack", self.attack), ("hp", self.hp)) if v} | {"until": "turn"})
        game.emit(batch, "stat_modified", player=controller, demon=d.uid, attack=self.attack, hp=self.hp,
                  by=ctx["source"])


@dataclass(frozen=True)
class Land:
    """到回合結束為止:全部 attribute 屬性仲魔的攻擊力 +20,全部【結界 attribute】無效。"""
    attribute: str

    def check(self, game: Game, ctx: dict) -> None:
        pass

    def run(self, game: Game, batch: list[dict], ctx: dict):
        game.state.lands.append(self.attribute)
        game.emit(batch, "land_set", attribute=self.attribute, by=ctx["source"])


# ---------------------------------------------------------------- 手牌與墓地

def _discard(game: Game, batch: list[dict], player: int, cards: list[int]) -> None:
    ps = game.state.players[player]
    for u in cards:
        ps.hand.remove(u)
        game.state.players[game.owner(u)].trash.append(u)
    game.emit(batch, "hand_discarded", player=player, cards=list(cards))


@dataclass(frozen=True)
class DiscardAllDraw:
    """使用者捨掉全部手牌,再從牌堆上方抽 count 張。"""
    count: int

    def check(self, game: Game, ctx: dict) -> None:
        pass

    def run(self, game: Game, batch: list[dict], ctx: dict):
        cards = _hand_others(game, ctx, ctx["player"])
        if cards:
            _discard(game, batch, ctx["player"], cards)
        return Draw(self.count).run(game, batch, ctx)


@dataclass(frozen=True)
class DiscardDraw:
    """使用者從手牌選 discard 張捨掉(必須剛好這麼多),再抽 draw 張。"""
    discard: int
    draw: int

    def check(self, game: Game, ctx: dict) -> None:
        if len(_hand_others(game, ctx, ctx["player"])) < self.discard:
            raise IllegalCommand("spell.no_effect", f"手牌不足 {self.discard} 張可以捨")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        if "discard" not in ctx:
            return _ask(ctx, "discard", "cards", ctx["player"], "discard", zone="hand",
                        candidates=_hand_others(game, ctx, ctx["player"]), min=self.discard, max=self.discard)
        _discard(game, batch, ctx["player"], ctx["discard"])
        return Draw(self.draw).run(game, batch, ctx)


@dataclass(frozen=True)
class DiscardForDamage:
    """使用者從手牌捨任意張(至少 1 張),對目標造成 張數 × mult 的無屬性傷害。"""
    mult: int = 10

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)
        if not _hand_others(game, ctx, ctx["player"]):
            raise IllegalCommand("spell.no_effect", "沒有手牌可以捨")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        if "discard" not in ctx:
            hand = _hand_others(game, ctx, ctx["player"])
            return _ask(ctx, "discard", "cards", ctx["player"], "discard", zone="hand",
                        candidates=hand, min=1, max=len(hand))
        _discard(game, batch, ctx["player"], ctx["discard"])
        return Damage(None, len(ctx["discard"]) * self.mult).run(game, batch, ctx)


@dataclass(frozen=True)
class ForcedDiscard:
    """target_player 捨 1 張手牌,由被捨的那位玩家自己選。"""

    def check(self, game: Game, ctx: dict) -> None:
        if not _hand_others(game, ctx, ctx["target_player"]):
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有手牌")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        p = ctx["target_player"]
        if "discard" not in ctx:
            return _ask(ctx, "discard", "cards", p, "forced_discard", zone="hand",
                        candidates=_hand_others(game, ctx, p), min=1, max=1)
        _discard(game, batch, p, ctx["discard"])


@dataclass(frozen=True)
class RevealHand:
    """使用者看 target_player 的手牌。"""

    def check(self, game: Game, ctx: dict) -> None:
        if not _hand_others(game, ctx, ctx["target_player"]):
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有手牌")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        p = ctx["target_player"]
        game.emit(batch, "hand_revealed", player=p, to=ctx["player"], cards=_hand_others(game, ctx, p))


@dataclass(frozen=True)
class Retrieve:
    """使用者從自己的墓地選 min–max 張符合條件的卡加入手牌。type:卡的類型;race:種族(完全相符)。"""
    type: str
    max: int = 1
    race: str | None = None

    def _cands(self, game: Game, ctx: dict) -> list[int]:
        return [u for u in game.state.players[ctx["player"]].trash
                if game.card(u).type == self.type and (self.race is None or game.card(u).race == self.race)]

    def check(self, game: Game, ctx: dict) -> None:
        if not self._cands(game, ctx):
            raise IllegalCommand("spell.no_effect", "墓地沒有可以選的卡")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        ps = game.state.players[ctx["player"]]
        if "retrieve" not in ctx:
            cands = self._cands(game, ctx)
            return _ask(ctx, "retrieve", "cards", ctx["player"], "retrieve", zone="trash",
                        candidates=cands, min=1, max=min(self.max, len(cands)))
        for u in ctx["retrieve"]:
            ps.trash.remove(u)
            ps.hand.append(u)
        game.emit(batch, "cards_retrieved", player=ctx["player"], cards=list(ctx["retrieve"]))


# ---------------------------------------------------------------- 傷害標示

def _counters(d) -> int:
    return d.damage // COUNTER


@dataclass(frozen=True)
class RemoveUpTo:
    """取下目標 1–limit 個傷害標示,個數由使用者選;limit="roll" 時先擲骰,上限是點數。"""
    limit: int | str

    def check(self, game: Game, ctx: dict) -> None:
        _, d = _target(game, ctx)
        if d.damage <= 0:
            raise IllegalCommand("spell.no_effect", "目標沒有傷害標示")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        controller, d = _target(game, ctx)
        if self.limit == "roll" and "roll" not in ctx:
            ctx["roll"] = game.roll(batch, ctx["player"], ctx["source"])
        most = min(ctx["roll"] if self.limit == "roll" else self.limit, _counters(d))
        if most <= 0:
            return None
        if "count" not in ctx:
            if most == 1:
                ctx["count"] = 1
            else:
                return _ask(ctx, "count", "count", ctx["player"], "remove_counters", min=1, max=most, demon=d.uid)
        amount = ctx["count"] * COUNTER
        d.damage -= amount
        game.emit(batch, "damage_removed", player=controller, demon=d.uid, amount=amount, total=d.damage)


@dataclass(frozen=True)
class MoveCounters:
    """把目標的傷害標示移到另一隻仲魔,個數由使用者選(至少 1 個)。
    to="source":移到使用魔法的仲魔自己,不可以讓牠氣絕;to="own":移到使用者選的一隻自己的仲魔(可以氣絕)。"""
    to: str

    def _dest_cands(self, game: Game, ctx: dict) -> list[int]:
        return [d.uid for d in game.state.players[ctx["player"]].demons() if d.uid != ctx["target"]]

    def _most(self, game: Game, ctx: dict, src) -> int:
        most = _counters(src)
        if self.to == "source":
            me = game.find_demon(ctx["source"])[1]
            most = min(most, (game.hp_of(me) - me.damage - 1) // COUNTER)
        return most

    def check(self, game: Game, ctx: dict) -> None:
        _, src = _target(game, ctx)
        if self._most(game, ctx, src) <= 0:
            raise IllegalCommand("spell.no_effect", "沒有可以移動的傷害標示")
        if self.to == "own" and not self._dest_cands(game, ctx):
            raise IllegalCommand("spell.no_effect", "沒有可以接收傷害標示的仲魔")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..engine import _check_faint
        _, src = _target(game, ctx)
        if self.to == "source":
            ctx["dest"] = ctx["source"]
        elif "dest" not in ctx:
            cands = self._dest_cands(game, ctx)
            if len(cands) == 1:
                ctx["dest"] = cands[0]
            else:
                return _ask(ctx, "dest", "demon", ctx["player"], "move_counters_to", candidates=cands)
        most = self._most(game, ctx, src)
        if "count" not in ctx:
            if most == 1:
                ctx["count"] = 1
            else:
                return _ask(ctx, "count", "count", ctx["player"], "move_counters", min=1, max=most, demon=src.uid)
        found = game.find_demon(ctx["dest"])
        if found is None:
            raise IllegalCommand("target.invalid", "接收的仲魔不在場上")
        amount = ctx["count"] * COUNTER
        src.damage -= amount
        found[1].damage += amount
        game.emit(batch, "counters_moved", source=src.uid, demon=found[1].uid, amount=amount,
                  source_total=src.damage, total=found[1].damage)
        _check_faint(game, batch, found[1], ctx["player"])


# ---------------------------------------------------------------- 交涉與合體

def _free_zones(ps, leaving=()) -> list[str]:
    zones = []
    if ps.battle is None or ps.battle.uid in leaving:
        zones.append("battle")
    from ..state import BENCH_LIMIT
    if len([d for d in ps.bench if d.uid not in leaving]) < BENCH_LIMIT:
        zones.append("bench")
    return zones


def _place(ps, d, zone: str) -> None:
    if zone == "battle":
        ps.battle = d
    else:
        ps.bench.append(d)


@dataclass(frozen=True)
class Negotiate:
    """【交渉】把目標(對手的仲魔)移到使用者的場上,狀態、傷害、魔裝都保留;放在使用者選的空位。
    使用者場上已有 3 隻仲魔時不能使用。"""

    def check(self, game: Game, ctx: dict) -> None:
        from ..state import FIELD_LIMIT
        controller, _ = _target(game, ctx)
        if controller == ctx["player"]:
            raise IllegalCommand("target.invalid", "交涉的對象必須是對手的仲魔")
        if len(game.state.players[ctx["player"]].demons()) >= FIELD_LIMIT:
            raise IllegalCommand("negotiate.field_full", "自己場上要在 2 隻以下才能交涉")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        controller, d = _target(game, ctx)
        me = game.state.players[ctx["player"]]
        zones = _free_zones(me)
        if "zone" not in ctx:
            if len(zones) == 1:
                ctx["zone"] = zones[0]
            else:
                return _ask(ctx, "zone", "zone", ctx["player"], "negotiate_zone", options=zones, demon=d.uid)
        opp = game.state.players[controller]
        if opp.battle is d:
            opp.battle = None
        else:
            opp.bench.remove(d)
        _place(me, d, ctx["zone"])
        game.emit(batch, "demon_taken", player=ctx["player"], from_player=controller, demon=d.uid,
                  zone=ctx["zone"], by=ctx["source"])


@dataclass(frozen=True)
class Fusion:
    """【合体】把自己場上 2–3 隻仲魔送進墓地(不給得點),從手牌免費叫出一隻
    召喚費用(不分顏色的總數)≤「送墓仲魔的召喚費用合計(調和的只算一隻)+ 隻數」的仲魔。"""

    def _budget(self, game: Game, demons) -> int:
        return sum(game.card(d.uid).cost.total for d in demons) + len(demons)

    def _eligible(self, game: Game, ctx: dict, demons) -> list[int]:
        budget = self._budget(game, demons)
        return [u for u in game.state.players[ctx["player"]].hand
                if game.card(u).type == "demon" and game.card(u).cost.total <= budget]

    def check(self, game: Game, ctx: dict) -> None:
        mine = game.state.players[ctx["player"]].demons()
        # 預算隨送墓的仲魔只增不減:全部送墓(最多 3 隻)都不夠時就沒有任何選法
        if len(mine) < 2 or not self._eligible(game, ctx, mine):
            raise IllegalCommand("spell.no_effect", "沒有可以合體的組合")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..engine import _remove_demon
        from ..state import Demon
        ps = game.state.players[ctx["player"]]
        mine = ps.demons()
        if "materials" not in ctx:
            from itertools import combinations
            combos = [[d.uid for d in c] for k in (2, 3) for c in combinations(mine, k)
                      if self._eligible(game, ctx, c)]
            return _ask(ctx, "materials", "cards", ctx["player"], "fusion_materials", zone="field",
                        candidates=[d.uid for d in mine], min=2, max=min(3, len(mine)), combos=combos)
        chosen = [d for d in mine if d.uid in ctx["materials"]]
        eligible = self._eligible(game, ctx, chosen)
        if not eligible:
            raise IllegalCommand("choice.invalid", "這個組合叫不出手牌中的任何仲魔")
        if "summon" not in ctx:
            return _ask(ctx, "summon", "cards", ctx["player"], "fusion_summon", zone="hand",
                        candidates=eligible, min=1, max=1)
        zones = _free_zones(ps, ctx["materials"])
        if "zone" not in ctx:
            if len(zones) == 1:
                ctx["zone"] = zones[0]
            else:
                return _ask(ctx, "zone", "zone", ctx["player"], "summon_zone", options=zones)
        for d in chosen:
            _remove_demon(game, batch, ctx["player"], d, "fusion")
        uid = ctx["summon"][0]
        ps.hand.remove(uid)
        _place(ps, Demon(uid=uid, stack=[uid]), ctx["zone"])
        game.emit(batch, "demon_summoned", player=ctx["player"], card=uid, zone=ctx["zone"], by=ctx["source"])


# ---------------------------------------------------------------- 封魔專用

def _frame(game: Game, kind: str, **match):
    """結算堆疊中最靠上、符合條件的框架。"""
    for f in reversed(game.state.stack):
        if f["kind"] == kind and all(f.get(k) == v for k, v in match.items()):
            return f
    return None


@dataclass(frozen=True)
class NullifySpell:
    """今出された降魔を無効にする:剛使用的降魔不結算,直接進墓地。"""

    def check(self, game: Game, ctx: dict) -> None:
        if _frame(game, "spell", uid=ctx["trigger"].get("card")) is None:
            raise IllegalCommand("spell.no_effect", "沒有剛使用的降魔")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        f = _frame(game, "spell", uid=ctx["trigger"]["card"])
        f["nullified"] = True
        game.emit(batch, "spell_nullified", card=f["uid"], by=ctx["source"])


@dataclass(frozen=True)
class TrashPlacedSource:
    """今出された魔源をトラッシュに送る。"""

    def check(self, game: Game, ctx: dict) -> None:
        _locate(game, ctx["trigger"].get("card"))

    def run(self, game: Game, batch: list[dict], ctx: dict):
        _trash(game, batch, ctx["trigger"]["card"])


@dataclass(frozen=True)
class TrashSummoned:
    """今出された仲魔1体をトラッシュに送る(不給得點)。召喚:整隻送墓地;調和:只有剛疊上的那張送墓地。"""

    def check(self, game: Game, ctx: dict) -> None:
        if game.find_demon(ctx["trigger"].get("demon")) is None:
            raise IllegalCommand("spell.no_effect", "沒有剛出場的仲魔")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..engine import _faint, _remove_demon
        t = ctx["trigger"]
        controller, d = game.find_demon(t["demon"])
        if not t.get("harmonize"):
            _remove_demon(game, batch, controller, d, "seal")
            return
        d.stack.remove(t["card"])
        owner = game.owner(t["card"])
        game.state.players[owner].trash.append(t["card"])
        game.emit(batch, "card_trashed", card=t["card"], owner=owner, player=controller, zone="stack", demon=d.uid)
        if d.damage >= game.hp_of(d):
            _faint(game, batch, controller, d, None)


@dataclass(frozen=True)
class Intercept:
    """デビライザー:被攻擊時從手牌叫出一隻 HP+hp 的仲魔應戰(場上已有 3 隻也可以);
    那隻仲魔回合結束時送墓地(不給得點)。"""
    hp: int

    def _cands(self, game: Game, ctx: dict) -> list[int]:
        return [u for u in game.state.players[ctx["player"]].hand if game.card(u).type == "demon"]

    def check(self, game: Game, ctx: dict) -> None:
        f = _frame(game, "battle")
        if f is None or f["player"] == ctx["player"]:
            raise IllegalCommand("spell.no_effect", "只能在被攻擊時使用")
        if not self._cands(game, ctx):
            raise IllegalCommand("spell.no_effect", "手牌沒有仲魔")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..state import Demon
        ps = game.state.players[ctx["player"]]
        if "summon" not in ctx:
            return _ask(ctx, "summon", "cards", ctx["player"], "intercept", zone="hand",
                        candidates=self._cands(game, ctx), min=1, max=1)
        uid = ctx["summon"][0]
        ps.hand.remove(uid)
        d = Demon(uid=uid, stack=[uid], mods=[{"hp": self.hp, "until": "turn"}], temp=True)
        zone = "battle" if ps.battle is None else "bench"
        _place(ps, d, zone)
        _frame(game, "battle")["defender"] = uid
        game.emit(batch, "demon_summoned", player=ctx["player"], card=uid, zone=zone, by=ctx["source"], temp=True)


@dataclass(frozen=True)
class NullifyBattle:
    """スモークボム:這場戰鬥的傷害、得點、必殺全部無效。"""

    def check(self, game: Game, ctx: dict) -> None:
        if _frame(game, "battle") is None:
            raise IllegalCommand("spell.no_effect", "只能在戰鬥中使用")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        _frame(game, "battle")["smoke"] = True
        game.emit(batch, "battle_nullified", by=ctx["source"])


# ---------------------------------------------------------------- 【必殺】

def _use(game: Game, batch: list[dict], player: int, me) -> None:
    game.emit(batch, "finisher_used", player=player, demon=me.uid)


@dataclass(frozen=True)
class BonusIf:
    """相手が attribute ならアタックを +amount(攻擊與反擊都能用)。"""
    attribute: str
    amount: int

    def usable(self, game: Game, me, other, role: str) -> bool:
        return other is not None and game.attribute_of(other) == self.attribute

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        me.mods.append({"attack": self.amount, "until": "battle"})
        game.emit(batch, "stat_modified", player=player, demon=me.uid, attack=self.amount, hp=0, by=me.uid)


@dataclass(frozen=True)
class DiceBonus:
    """擲骰,點數在 faces 內時アタックを +amount。"""
    faces: tuple
    amount: int

    def usable(self, game: Game, me, other, role: str) -> bool:
        return True

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        if game.roll(batch, player, me.uid) in self.faces:
            me.mods.append({"attack": self.amount, "until": "battle"})
            game.emit(batch, "stat_modified", player=player, demon=me.uid, attack=self.amount, hp=0, by=me.uid)


@dataclass(frozen=True)
class DiceAttack:
    """擲骰,點數 × mult 成為攻擊力(這場戰鬥中)。"""
    mult: int = 10

    def usable(self, game: Game, me, other, role: str) -> bool:
        return True

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        value = game.roll(batch, player, me.uid) * self.mult
        me.mods.append({"attack_set": value, "until": "battle"})
        game.emit(batch, "attack_set", player=player, demon=me.uid, attack=value, by=me.uid)


@dataclass(frozen=True)
class CopyAttack:
    """以對手(被攻擊的仲魔)的攻擊力攻擊;反擊時不能用。"""

    def usable(self, game: Game, me, other, role: str) -> bool:
        return role == "attack" and other is not None

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        value = game.attack_of(other)
        me.mods.append({"attack_set": value, "until": "battle"})
        game.emit(batch, "attack_set", player=player, demon=me.uid, attack=value, by=me.uid)


@dataclass(frozen=True)
class DiceSleep:
    """擲骰,點數在 faces 內時被攻擊的仲魔沉睡;只能在攻擊時用。"""
    faces: tuple

    def usable(self, game: Game, me, other, role: str) -> bool:
        return role == "attack" and other is not None

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        if game.roll(batch, player, me.uid) in self.faces and other.status != "asleep":
            other.status = "asleep"
            game.emit(batch, "demon_status", player=1 - player, demon=other.uid, status="asleep", by=me.uid)


@dataclass(frozen=True)
class NoCounter:
    """反撃されない:這次攻擊不會被反擊。"""

    def usable(self, game: Game, me, other, role: str) -> bool:
        return role == "attack" and other is not None

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        frame["no_counter"] = True
