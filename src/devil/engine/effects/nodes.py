"""效果節點:frozen dataclass,不含卡號。

check(game, ctx):不能用時拋 IllegalCommand(在付費之前呼叫)。
run(game, batch, ctx):結算並發出事件。
ctx 是可 JSON 序列化的 dict:player(使用者)、source(效果來源:降魔的卡 uid 或使用魔法的仲魔 uid)、
target(目標的 uid:仲魔、魔源或魔裝;沒有時為 None)、target_player(目標魔力戰士;沒有時為 None)、
attack_target(以效果發動攻擊時指定的攻擊對象)、source_kind(spell / magic)、attribute(效果來源的屬性)。
結算中 Attack 會設 ctx["attacked"] = True,引擎據此在降魔進墓地後結束回合。

run 的回傳值:None = 這一步結算完;dict = 要問玩家的選擇(引擎把答案寫進 ctx[key] 後重新呼叫同一步);
PUSHED = 這一步已把框架(戰鬥)推上結算堆疊,堆疊回到這裡時接著跑下一步;
WAIT = 擲骰之後開了封魔的回應時機,堆疊回到這裡時重跑同一步。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..errors import IllegalCommand
from ..state import Game

COUNTER = 10        # 一個傷害標示 = 10 點(Project Decision)
PUSHED = "pushed"
WAIT = "wait"


def _ask(ctx: dict, key: str, kind: str, player: int, reason: str, **spec) -> dict:
    return {"kind": kind, "player": player, "key": key, "source": ctx["source"], "reason": reason, **spec}


def _ids(game: Game, uids: list[int]) -> list[str]:
    """給看得到的人的卡號:手牌與牌堆裡的卡,畫面只靠 uid 認不出是哪一張。"""
    return [game.cards[u].card_id for u in uids]


def _hand_others(game: Game, ctx: dict, player: int) -> list[int]:
    """player 的手牌,不含正在使用的那張降魔。"""
    return [u for u in game.state.players[player].hand if u != ctx["source"]]


def _target(game: Game, ctx: dict):
    found = game.find_demon(ctx["target"])
    if found is None:
        raise IllegalCommand("target.invalid", "目標必須是場上的仲魔", reason="field_demon")
    return found


def _blocked(game: Game, batch: list[dict], ctx: dict, d, attribute) -> bool:
    """這個效果對 d 的傷害被結界、ホーリーバリア或仲魔的能力擋下時發出 damage_nullified 並回傳 True。"""
    why = game.damage_block(d, attribute, seal=ctx["source_kind"] == "seal")
    if why is None:
        return False
    game.emit(batch, "damage_nullified", demon=d.uid, by=ctx["source"], **why)
    return True


def _roll(game: Game, batch: list[dict], ctx: dict) -> bool:
    """擲骰並把點數寫進 ctx["roll"]。封魔以外的效果擲出後先開回應時機(マモンの要求),這時回傳 False,
    節點要回傳 WAIT,時機結束後重跑時才讀點數。"""
    from ..engine import open_dice
    if "roll" in ctx:
        return True
    if ctx["source_kind"] == "seal":
        ctx["roll"] = game.roll(batch, ctx["player"], ctx["source"])
        return True
    if game.state.dice is None:
        open_dice(game, batch, ctx["player"], ctx["source"])
        return False
    ctx["roll"], game.state.dice = game.state.dice["value"], None
    return True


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
        if _blocked(game, batch, ctx, d, self.attribute):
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
            raise IllegalCommand("spell.no_effect", "目標沒有傷害標示", reason="no_counters")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        controller, d = _target(game, ctx)
        amount = d.damage if self.count is None else min(d.damage, self.count * COUNTER)
        d.damage -= amount
        game.emit(batch, "damage_removed", player=controller, demon=d.uid, amount=amount, total=d.damage)


@dataclass(frozen=True)
class Draw:
    """使用者從自己的牌堆上方抽 count 張;不足時抽到牌堆空為止,不判負(Project Decision)。
    both:雙方都抽,從使用者開始。"""
    count: int
    both: bool = False

    def check(self, game: Game, ctx: dict) -> None:
        pass

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        for p in _user_first(game, ctx) if self.both else [ctx["player"]]:
            ps = game.state.players[p]
            for _ in range(min(self.count, len(ps.deck))):
                uid = ps.deck.pop(0)
                ps.hand.append(uid)
                game.emit(batch, "card_drawn", player=p, card=uid)


def _mill(game: Game, batch: list[dict], player: int, count: int, by: int) -> None:
    """把 player 牌堆上方的 count 張依序送進墓地;不足時送到空為止(不會當場落敗)。"""
    ps = game.state.players[player]
    cards, ps.deck = ps.deck[:count], ps.deck[count:]
    for u in cards:
        game.state.players[game.owner(u)].trash.append(u)
    game.emit(batch, "deck_discarded", player=player, cards=cards, by=by)


@dataclass(frozen=True)
class Mill:
    """target_player 的牌堆上方 count 張送進墓地;牌堆是空的就不能指定(Inferred)。"""
    count: int

    def check(self, game: Game, ctx: dict) -> None:
        if not game.state.players[ctx["target_player"]].deck:
            raise IllegalCommand("spell.no_effect", "該魔力戰士的牌堆是空的", reason="player_no_deck")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        _mill(game, batch, ctx["target_player"], self.count, ctx["source"])


@dataclass(frozen=True)
class MillForDamage:
    """使用者選一個數量(至少 1,Inferred),把自己牌堆上方這麼多張送進墓地;看了之後可以再追加(官方 Q&A:
    不用先宣告張數),直到選 0 或牌堆空了,再對目標造成 合計張數 × mult 的一次傷害。"""
    attribute: str
    mult: int = 10

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)
        if not game.state.players[ctx["player"]].deck:
            raise IllegalCommand("spell.no_effect", "自己的牌堆是空的", reason="own_no_deck")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        ps = game.state.players[ctx["player"]]
        if "count" not in ctx:
            if len(ps.deck) > 1:
                return _ask(ctx, "count", "count", ctx["player"], "mill_damage", min=1, max=len(ps.deck),
                            demon=ctx["target"])
            ctx["count"] = 1
        count = ctx["count"]
        if count:
            _mill(game, batch, ctx["player"], count, ctx["source"])
            ctx["total"] = ctx.get("total", 0) + count
            if ps.deck:
                return _ask(ctx, "count", "count", ctx["player"], "mill_more", min=0, max=len(ps.deck),
                            demon=ctx["target"], total=ctx["total"])
        return Damage(self.attribute, ctx["total"] * self.mult).run(game, batch, ctx)


@dataclass(frozen=True)
class PeekDeck:
    """使用者看一副牌堆最上面的 count 張(不到就看剩下的全部),內容只有使用者知道。
    whose:own / opponent / target(target_player)。then:None = 照原樣放回;order = 以任意順序放回;
    trash = 送進墓地或放回。空的牌堆不能看(Confirmed,使用者 2026-12-19)。"""
    count: int
    whose: str
    then: str | None = None

    def _player(self, ctx: dict) -> int:
        return {"own": ctx["player"], "opponent": 1 - ctx["player"], "target": ctx["target_player"]}[self.whose]

    def check(self, game: Game, ctx: dict) -> None:
        if game.state.players[self._player(ctx)].deck:
            return
        if self.whose == "own":
            raise IllegalCommand("spell.no_effect", "自己的牌堆是空的", reason="own_no_deck")
        raise IllegalCommand("spell.no_effect", "該魔力戰士的牌堆是空的", reason="player_no_deck")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        p = self._player(ctx)
        ps = game.state.players[p]
        if "peeked" not in ctx:
            ctx["peeked"] = ps.deck[:self.count]
            game.emit(batch, "deck_peeked", player=p, to=ctx["player"], cards=list(ctx["peeked"]),
                      card_ids=_ids(game, ctx["peeked"]))
        cards = ctx["peeked"]
        if self.then == "order" and len(cards) > 1:
            if "order" not in ctx:
                return _ask(ctx, "order", "order", ctx["player"], "reorder", cards=list(cards),
                            card_ids=_ids(game, cards), deck=p)
            # 以 uid 放回最上面,不假設看過的卡還在原位(NPC 試跑的複本會重洗牌堆)
            ps.deck = ctx["order"] + [u for u in ps.deck if u not in cards]
            game.emit(batch, "deck_reordered", player=p, by=ctx["source"], count=len(cards))
        elif self.then == "trash":
            if "option" not in ctx:
                return _ask(ctx, "option", "option", ctx["player"], "peek_trash", options=["trash", "keep"],
                            cards=list(cards), card_ids=_ids(game, cards), deck=p)
            if ctx["option"] == "trash":
                ps.deck = list(cards) + [u for u in ps.deck if u not in cards]
                _mill(game, batch, p, len(cards), ctx["source"])
        return None


@dataclass(frozen=True)
class RevealTop:
    """翻開使用者牌堆最上面 1 張給雙方看:是魔源就一定加入手牌,不是就放回最上面(官方 Q&A)。"""

    def check(self, game: Game, ctx: dict) -> None:
        if not game.state.players[ctx["player"]].deck:
            raise IllegalCommand("spell.no_effect", "自己的牌堆是空的", reason="own_no_deck")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        self.check(game, ctx)
        ps = game.state.players[ctx["player"]]
        uid = ps.deck[0]
        taken = game.card(uid).type == "source"
        if taken:
            ps.hand.append(ps.deck.pop(0))
        game.emit(batch, "deck_revealed", player=ctx["player"], cards=[uid], card_ids=_ids(game, [uid]),
                  by=ctx["source"], taken=taken)


@dataclass(frozen=True)
class ExtraSource:
    """使用者這回合可以多放 1 張マグネタイト或魔石(可以累加,回合結束時消失)。"""

    def check(self, game: Game, ctx: dict) -> None:
        pass

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        ps = game.state.players[ctx["player"]]
        ps.extra_sources += 1
        game.emit(batch, "extra_source_allowed", player=ctx["player"], by=ctx["source"], count=ps.extra_sources)


@dataclass(frozen=True)
class GainScore:
    """使用者獲得 amount 點得點(立刻判定勝負)。"""
    amount: int

    def check(self, game: Game, ctx: dict) -> None:
        pass

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        from ..engine import _gain_score
        _gain_score(game, batch, ctx["player"], self.amount, ctx["source"])


@dataclass(frozen=True)
class ResetScores:
    """雙方的得點變成 0。"""

    def check(self, game: Game, ctx: dict) -> None:
        pass

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        for ps in game.state.players:
            ps.score = 0
        game.emit(batch, "scores_reset", by=ctx["source"])


@dataclass(frozen=True)
class SetStatus:
    """使目標變成 status(asleep / tapped / ready);已經是該狀態時不能使用。"""
    status: str

    def check(self, game: Game, ctx: dict) -> None:
        _, d = _target(game, ctx)
        if d.status == self.status:
            raise IllegalCommand("spell.no_effect", "目標已經是這個狀態", reason="already")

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
    raise IllegalCommand("target.invalid", "目標不是場上的魔源或魔裝", reason="not_source_or_equip")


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
            raise IllegalCommand("spell.no_effect", "場上沒有仲魔", reason="no_demon")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        from ..engine import _faint
        hit = []
        for p, d in _all_demons(game, ctx):
            if _blocked(game, batch, ctx, d, self.attribute):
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
            raise IllegalCommand("spell.no_effect", "沒有可以送進墓地的魔源", reason="no_source")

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
            raise IllegalCommand("spell.no_effect", "場上沒有魔裝", reason="no_equip")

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
            raise IllegalCommand("target.invalid", "目標必須是魔裝", reason="equip")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        uid = ctx["target"]
        _, _, d = _remove_card(game, uid)
        owner = game.owner(uid)
        game.state.players[owner].hand.append(uid)
        game.emit(batch, "equip_returned", card=uid, demon=d.uid, owner=owner)
        _equip_removed(game, batch, uid, game.find_demon(d.uid)[0], d)
        _recheck(game, batch, [d], ctx)


def _take_off(game: Game, controller: int, d) -> None:
    """仲魔不經墓地離場:從場上拿走,魔裝送進所有者的墓地;疊放的卡由呼叫端放到手牌或牌堆。"""
    ps = game.state.players[controller]
    if ps.battle is d:
        ps.battle = None
    else:
        ps.bench.remove(d)
    for u in d.equips:
        game.state.players[game.owner(u)].trash.append(u)


@dataclass(frozen=True)
class ReturnToDeck:
    """目標仲魔離場:疊放的卡依疊放的順序放到各自所有者的牌堆最上面(原本最上面的那張在最上面),魔裝送墓地,不給得點。"""

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        controller, d = _target(game, ctx)
        _take_off(game, controller, d)
        for u in d.stack:
            game.state.players[game.owner(u)].deck.insert(0, u)
        game.emit(batch, "demon_to_deck", player=controller, demon=d.uid, cards=list(d.stack), trashed=list(d.equips))


@dataclass(frozen=True)
class TrashDemon:
    """目標仲魔送進墓地(不是氣絕,也不是傷害),沒有人得點。"""

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        from ..engine import _remove_demon
        controller, d = _target(game, ctx)
        _remove_demon(game, batch, controller, d, "seal")


@dataclass(frozen=True)
class ReturnDemon:
    """目標仲魔離場:疊放的卡回各自所有者的手牌,魔裝送墓地,傷害清除,不給得點(Project Decision)。"""

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        controller, d = _target(game, ctx)
        _take_off(game, controller, d)
        for u in d.stack:
            game.state.players[game.owner(u)].hand.append(u)
        game.emit(batch, "demon_returned", player=controller, demon=d.uid, cards=list(d.stack),
                  trashed=list(d.equips))


@dataclass(frozen=True)
class DiscardHand:
    """target_player 的手牌全部送進墓地;沒有手牌時不能使用。"""

    def check(self, game: Game, ctx: dict) -> None:
        if not game.state.players[ctx["target_player"]].hand:
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有手牌", reason="player_no_hand")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        ps = game.state.players[ctx["target_player"]]
        cards, ps.hand = list(ps.hand), []
        for u in cards:
            game.state.players[game.owner(u)].trash.append(u)
        game.emit(batch, "hand_discarded", player=ctx["target_player"], cards=cards)


@dataclass(frozen=True)
class FaintTarget:
    """以 attribute 屬性的傷害使目標氣絕(不論 HP);同屬性結界使其無效。得點依效果氣絕的規則。
    attribute=None:不是傷害,結界擋不住;score=False:氣絕不給得點。"""
    attribute: str | None
    score: bool = True

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        from ..engine import _faint
        controller, d = _target(game, ctx)
        if self.attribute is not None and _blocked(game, batch, ctx, d, self.attribute):
            return
        game.emit(batch, "effect_faint", demon=d.uid, by=ctx["source"], attribute=self.attribute)
        _faint(game, batch, controller, d, ctx["player"] if self.score and ctx["player"] != controller else None)


@dataclass(frozen=True)
class Sacrifice:
    """把使用者自己的一隻仲魔送進墓地(不是氣絕,沒有人得點);有兩隻以上可以選時由使用者選。
    不能選效果的目標那一隻(Inferred)。沒有可以送的仲魔時,後面的步驟不結算。"""

    def _cands(self, game: Game, ctx: dict) -> list[int]:
        return [d.uid for d in game.state.players[ctx["player"]].demons() if d.uid != ctx["target"]]

    def check(self, game: Game, ctx: dict) -> None:
        if not self._cands(game, ctx):
            raise IllegalCommand("spell.no_effect", "沒有可以送進墓地的自己的仲魔", reason="no_sacrifice")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..engine import _remove_demon
        cands = self._cands(game, ctx)
        if not cands:
            raise IllegalCommand("spell.no_effect", "沒有可以送進墓地的自己的仲魔", reason="no_sacrifice")
        if "sacrifice" not in ctx:
            if len(cands) == 1:
                ctx["sacrifice"] = cands[0]
            else:
                return _ask(ctx, "sacrifice", "demon", ctx["player"], "sacrifice", candidates=cands)
        found = game.find_demon(ctx["sacrifice"])
        _remove_demon(game, batch, found[0], found[1], "sacrifice")


@dataclass(frozen=True)
class GainMana:
    """使用者得到 1 點 color(red / blue)的魔力:留在魔力池,到做了需要費用的行動或回合結束為止。"""
    color: str

    def check(self, game: Game, ctx: dict) -> None:
        pass

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        pool = game.state.players[ctx["player"]].pool
        pool[self.color] += 1
        game.emit(batch, "mana_gained", player=ctx["player"], color=self.color, amount=1, by=ctx["source"], **pool)


@dataclass(frozen=True)
class SwapZone:
    """目標備戰區仲魔與其控制者的交戰區仲魔交換位置;狀態與傷害保留。"""

    def check(self, game: Game, ctx: dict) -> None:
        controller, d = _target(game, ctx)
        ps = game.state.players[controller]
        if ps.battle is None or d not in ps.bench:
            raise IllegalCommand("target.invalid", "要指定交戰區有仲魔的一方的備戰區仲魔", reason="bench_of_battle_side")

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
                raise IllegalCommand("spell.no_effect", "交戰區沒有能攻擊的仲魔", reason="no_attacker")
        else:
            d = _target(game, ctx)[1]
        from .registry import equip_flag
        if d.status != "ready" or equip_flag(game, d, "no_attack") is not None:
            raise IllegalCommand("spell.no_effect", "這隻仲魔不能攻擊", reason="cannot_attack")
        return d

    def _defender(self, game: Game, ctx: dict):
        from ..engine import _choose_defender
        if self.attacker == "battle":
            if ctx.get("attack_target") is not None:
                raise IllegalCommand("attack.target", "攻擊對象就是目標", reason="implicit")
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

def _late_candidates(game: Game, ctx: dict, steps, strict: bool = False) -> tuple[str, list]:
    """先擲骰的效果在擲骰之後可以選的對象:(ctx 欄位, 候選)。魔法會被結界擋下的仲魔也可以選(選了無效)。
    strict:沒有任何候選時拋出錯誤(有候選被排除時沿用那個錯誤碼)。"""
    from ..engine import TABLES, _magic_blocked
    from .registry import PLAYER
    table, card_id = ctx["effect"]
    spec = TABLES[table][card_id].target
    source = game.find_demon(ctx["source"]) if ctx["source_kind"] == "magic" else None
    field = "target_player" if spec.kind == PLAYER else "target"
    out, error = [], IllegalCommand("spell.no_effect", "沒有可以作用的對象", reason="no_target")
    for cand in spec.candidates(game, ctx["player"], source[1] if source else None):
        trial = dict(ctx, **{field: cand})
        try:
            if not _magic_blocked(game, trial):
                for step in steps:
                    step.check(game, trial)
        except IllegalCommand as exc:
            error = exc
            continue
        out.append(cand)
    if strict and not out:
        raise error
    return field, out


def _late_target(game: Game, batch: list[dict], ctx: dict, steps):
    """擲骰之後選對象。回傳 True = 對象已定、可以結算;False = 不結算;dict = 要問使用者。"""
    from ..engine import _magic_blocked
    if ctx.get("late_done") or ctx.get("effect") is None:
        return True
    field, cands = _late_candidates(game, ctx, steps)
    if ctx[field] is None:
        if not cands:
            game.emit(batch, "effect_fizzled", source=ctx["source"])
            return False
        if len(cands) > 1:
            return _ask(ctx, field, "player" if field == "target_player" else "demon", ctx["player"],
                        "effect_target", candidates=cands)
        ctx[field] = cands[0]
    ctx["late_done"] = True
    barrier = _magic_blocked(game, ctx)
    if barrier:
        game.emit(batch, "magic_nullified", demon=ctx["target"], by=ctx["source"], barrier=barrier)
        return False
    return True


def _late(ctx: dict) -> bool:
    """這個效果是不是「擲骰之後才選對象」(ctx["effect"] 指向登記的效果)。"""
    if ctx.get("effect") is None:
        return False
    from ..engine import TABLES
    table, card_id = ctx["effect"]
    return TABLES[table][card_id].late_target


@dataclass(frozen=True)
class Dice:
    """使用者擲骰:點數在 faces 內時結算 steps,否則結算 otherwise。
    效果有對象時,對象在擲骰之後才選(官方 Q&A);使用時只要求場上有可以選的對象。"""
    faces: tuple
    steps: tuple
    otherwise: tuple = ()
    rolls_first = True

    def check(self, game: Game, ctx: dict) -> None:
        if _late(ctx):
            _late_candidates(game, ctx, self.steps, strict=True)
            return
        for step in self.steps:
            step.check(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict):
        if not _roll(game, batch, ctx):
            return WAIT
        ctx.setdefault("dice_i", 0)
        steps = self.steps if ctx["roll"] in self.faces else self.otherwise
        if steps and steps is self.steps and _late(ctx):
            picked = _late_target(game, batch, ctx, steps)
            if picked is not True:
                return picked or None
        while ctx["dice_i"] < len(steps):
            result = steps[ctx["dice_i"]].run(game, batch, ctx)
            if isinstance(result, dict):
                return result
            ctx["dice_i"] += 1
        return None


@dataclass(frozen=True)
class RollDamage:
    """擲骰,對使用者之後選的仲魔造成 點數 × mult 的無屬性傷害(對象在擲骰之後才選)。"""
    mult: int = 10
    rolls_first = True

    def check(self, game: Game, ctx: dict) -> None:
        if _late(ctx):
            _late_candidates(game, ctx, (), strict=True)
            return
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict):
        if not _roll(game, batch, ctx):
            return WAIT
        picked = _late_target(game, batch, ctx, ())
        if picked is not True:
            return picked or None
        return Damage(None, ctx["roll"] * self.mult).run(game, batch, ctx)


@dataclass(frozen=True)
class SleepAll:
    """target_player 的仲魔全部沉睡;沒有還沒沉睡的仲魔時不能使用。"""

    def check(self, game: Game, ctx: dict) -> None:
        if all(d.status == "asleep" for d in game.state.players[ctx["target_player"]].demons()):
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有可以沉睡的仲魔", reason="player_no_sleep_target")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        p = ctx["target_player"]
        for d in game.state.players[p].demons():
            if ctx["source_kind"] == "magic" and ctx["attribute"] in game.barriers_of(d):
                game.emit(batch, "magic_nullified", demon=d.uid, by=ctx["source"], barrier=ctx["attribute"])
                continue        # 有同屬性結界的仲魔不受這個魔法影響(官方 Q&A)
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
            raise IllegalCommand("spell.no_effect", "該魔力戰士場上沒有仲魔", reason="player_no_demon")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..engine import _faint
        p = ctx["target_player"] if self.who == "target_player" else ctx["player"]
        for d in list(game.state.players[p].demons()):
            if self.attribute is not None and _blocked(game, batch, ctx, d, self.attribute):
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
class Grant:
    """目標仲魔到回合結束為止得到一種狀態。guard:不受傷害(ホーリーバリア);
    first_strike:被攻擊時先制反擊(クイックバスター)。"""
    what: str

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict):
        controller, d = _target(game, ctx)
        d.mods.append({self.what: True, "until": "turn"})
        game.emit(batch, "demon_granted", player=controller, demon=d.uid, what=self.what, by=ctx["source"])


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
            raise IllegalCommand("spell.no_effect", f"手牌不足 {self.discard} 張可以捨", {"need": self.discard},
                                 reason="hand_short")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        if "discard" not in ctx:
            return _ask(ctx, "discard", "cards", ctx["player"], "discard", zone="hand",
                        candidates=_hand_others(game, ctx, ctx["player"]), min=self.discard, max=self.discard)
        _discard(game, batch, ctx["player"], ctx["discard"])
        return Draw(self.draw).run(game, batch, ctx)


@dataclass(frozen=True)
class DiscardAnyDraw:
    """使用者從手牌捨任意張(至少 1 張,Inferred),再抽同樣的張數。"""

    def check(self, game: Game, ctx: dict) -> None:
        if not _hand_others(game, ctx, ctx["player"]):
            raise IllegalCommand("spell.no_effect", "沒有手牌可以捨", reason="no_hand")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        if "discard" not in ctx:
            hand = _hand_others(game, ctx, ctx["player"])
            return _ask(ctx, "discard", "cards", ctx["player"], "discard", zone="hand",
                        candidates=hand, min=1, max=len(hand))
        _discard(game, batch, ctx["player"], ctx["discard"])
        return Draw(len(ctx["discard"])).run(game, batch, ctx)


@dataclass(frozen=True)
class RandomDiscard:
    """捨 target_player 的 1 張手牌,使用者不看手牌選 = 由對局的亂數決定(Inferred)。"""

    def check(self, game: Game, ctx: dict) -> None:
        if not _hand_others(game, ctx, ctx["target_player"]):
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有手牌", reason="player_no_hand")

    def run(self, game: Game, batch: list[dict], ctx: dict) -> None:
        p = ctx["target_player"]
        _discard(game, batch, p, [game.rng.choice(_hand_others(game, ctx, p))])


@dataclass(frozen=True)
class DiscardForDamage:
    """使用者從手牌捨任意張(至少 1 張),對目標造成 張數 × mult 的無屬性傷害。"""
    mult: int = 10

    def check(self, game: Game, ctx: dict) -> None:
        _target(game, ctx)
        if not _hand_others(game, ctx, ctx["player"]):
            raise IllegalCommand("spell.no_effect", "沒有手牌可以捨", reason="no_hand")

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
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有手牌", reason="player_no_hand")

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
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有手牌", reason="player_no_hand")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        p = ctx["target_player"]
        cards = _hand_others(game, ctx, p)
        game.emit(batch, "hand_revealed", player=p, to=ctx["player"], cards=cards, card_ids=_ids(game, cards))


@dataclass(frozen=True)
class Retrieve:
    """使用者從自己的墓地選 1–max 張符合條件的卡加入手牌。type:卡的類型;race:種族(完全相符);attribute:屬性。"""
    type: str
    max: int = 1
    race: str | None = None
    attribute: str | None = None

    def _cands(self, game: Game, ctx: dict) -> list[int]:
        return [u for u in game.state.players[ctx["player"]].trash
                if game.card(u).type == self.type and (self.race is None or game.card(u).race == self.race)
                and (self.attribute is None or game.card(u).attribute == self.attribute)]

    def check(self, game: Game, ctx: dict) -> None:
        if not self._cands(game, ctx):
            raise IllegalCommand("spell.no_effect", "墓地沒有可以選的卡", reason="trash_empty")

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
class _Checked:
    """只有 check 的包裝(給「擲骰之後選對象」篩候選用)。"""
    fn: object

    def check(self, game: Game, ctx: dict) -> None:
        self.fn(game, ctx)


@dataclass(frozen=True)
class RemoveUpTo:
    """取下目標 1–limit 個傷害標示,個數由使用者選;limit="roll" 時先擲骰,上限是點數。"""
    limit: int | str

    @property
    def rolls_first(self) -> bool:
        return self.limit == "roll"

    def _check_target(self, game: Game, ctx: dict) -> None:
        _, d = _target(game, ctx)
        if d.damage <= 0:
            raise IllegalCommand("spell.no_effect", "目標沒有傷害標示", reason="no_counters")

    def check(self, game: Game, ctx: dict) -> None:
        if self.rolls_first and _late(ctx):
            _late_candidates(game, ctx, (_Checked(self._check_target),), strict=True)
            return
        self._check_target(game, ctx)

    def run(self, game: Game, batch: list[dict], ctx: dict):
        if self.limit == "roll" and not _roll(game, batch, ctx):
            return WAIT
        if self.rolls_first:
            picked = _late_target(game, batch, ctx, (_Checked(self._check_target),))
            if picked is not True:
                return picked or None
        controller, d = _target(game, ctx)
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
            raise IllegalCommand("spell.no_effect", "沒有可以移動的傷害標示", reason="no_counters_to_move")
        if self.to == "own" and not self._dest_cands(game, ctx):
            raise IllegalCommand("spell.no_effect", "沒有可以接收傷害標示的仲魔", reason="no_receiver")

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
            raise IllegalCommand("target.invalid", "接收的仲魔不在場上", reason="receiver_gone")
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
    使用者場上已有 3 隻仲魔時不能使用。max_score:只能選目前得點(調和的看合計)在這個數字以下的仲魔。"""
    max_score: int | None = None

    def check(self, game: Game, ctx: dict) -> None:
        from ..state import FIELD_LIMIT
        controller, d = _target(game, ctx)
        if controller == ctx["player"]:
            raise IllegalCommand("target.invalid", "交涉的對象必須是對手的仲魔", reason="negotiate_opponent")
        if len(game.state.players[ctx["player"]].demons()) >= FIELD_LIMIT:
            raise IllegalCommand("negotiate.field_full", "自己場上要在 2 隻以下才能交涉")
        if self.max_score is not None and game.score_of(d) > self.max_score:
            raise IllegalCommand("spell.no_effect", f"沒有得點 {self.max_score} 以下的仲魔",
                                 {"max": self.max_score}, reason="no_low_score")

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
    召喚費用(不分顏色的總數)≤「送墓仲魔的召喚費用合計(調和的只算一隻)+ 隻數」的仲魔。
    sizes:可以送墓的隻數;any_cost:不限制叫出的仲魔的召喚費用(合体事故)。"""
    sizes: tuple = (2, 3)
    any_cost: bool = False

    def _budget(self, game: Game, demons) -> int:
        return sum(game.face(d).cost.total for d in demons) + len(demons)

    def _eligible(self, game: Game, ctx: dict, demons) -> list[int]:
        budget = self._budget(game, demons)
        return [u for u in game.state.players[ctx["player"]].hand
                if game.card(u).type == "demon" and (self.any_cost or game.card(u).cost.total <= budget)]

    def check(self, game: Game, ctx: dict) -> None:
        mine = game.state.players[ctx["player"]].demons()
        # 預算隨送墓的仲魔只增不減:全部送墓(最多 3 隻)都不夠時就沒有任何選法
        if len(mine) < 2 or not self._eligible(game, ctx, mine):
            raise IllegalCommand("spell.no_effect", "沒有可以合體的組合", reason="no_fusion")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..engine import _remove_demon
        from ..state import Demon
        ps = game.state.players[ctx["player"]]
        mine = ps.demons()
        if "materials" not in ctx:
            from itertools import combinations
            combos = [[d.uid for d in c] for k in self.sizes for c in combinations(mine, k)
                      if self._eligible(game, ctx, c)]
            if not combos:
                raise IllegalCommand("spell.no_effect", "沒有可以合體的組合", reason="no_fusion")
            # 空的組合 = 不合體(合體被封魔回應之後也可以放棄,官方 Q&A)
            return _ask(ctx, "materials", "cards", ctx["player"], "fusion_materials", zone="field",
                        candidates=[d.uid for d in mine], min=0, max=min(max(self.sizes), len(mine)), combos=[[]] + combos)
        if not ctx["materials"]:
            return None
        chosen = [d for d in mine if d.uid in ctx["materials"]]
        eligible = self._eligible(game, ctx, chosen)
        if not eligible:
            raise IllegalCommand("choice.invalid", "這個組合叫不出手牌中的任何仲魔", reason="fusion_combo")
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
            raise IllegalCommand("spell.no_effect", "沒有剛使用的降魔", reason="no_spell")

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
class TrashPlayed:
    """今出された仲魔1体 / 魔装をトラッシュに送る(actions 是對應的行動;不給得點)。封魔在仲魔出場之前結算:
    正要召喚、調和、升階或裝備的那張卡直接進墓地,沒有出過場;調和、升階時場上原本的仲魔不受影響。"""
    actions: tuple

    def _play(self, game: Game, ctx: dict):
        f = _frame(game, "play", uid=ctx["trigger"].get("card"))
        return f if f is not None and f["action"] in self.actions and not f["trashed"] else None

    def check(self, game: Game, ctx: dict) -> None:
        if self._play(game, ctx) is None:
            if "equip" in self.actions:
                raise IllegalCommand("spell.no_effect", "沒有正要裝備的魔裝", reason="no_entering_equip")
            raise IllegalCommand("spell.no_effect", "沒有正要出場的仲魔", reason="no_entering_demon")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        f = self._play(game, ctx)
        f["trashed"] = True
        owner = game.owner(f["uid"])
        game.state.players[owner].trash.append(f["uid"])
        game.emit(batch, "card_trashed", card=f["uid"], owner=owner, player=f["player"], zone="play",
                  by=ctx["source"])


@dataclass(frozen=True)
class Intercept:
    """デビライザー / キングライザー:被攻擊時從手牌叫出一隻 HP+hp 或攻擊力 +attack 的仲魔應戰
    (場上已有 3 隻也可以);那隻仲魔回合結束時送墓地(不給得點)。"""
    hp: int = 0
    attack: int = 0

    def _cands(self, game: Game, ctx: dict) -> list[int]:
        return [u for u in game.state.players[ctx["player"]].hand if game.card(u).type == "demon"]

    def check(self, game: Game, ctx: dict) -> None:
        f = _frame(game, "battle")
        if f is None or f["player"] == ctx["player"]:
            raise IllegalCommand("spell.no_effect", "只能在被攻擊時使用", reason="not_attacked")
        if not self._cands(game, ctx):
            raise IllegalCommand("spell.no_effect", "手牌沒有仲魔", reason="no_demon_in_hand")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..state import Demon
        ps = game.state.players[ctx["player"]]
        if "summon" not in ctx:
            return _ask(ctx, "summon", "cards", ctx["player"], "intercept", zone="hand",
                        candidates=self._cands(game, ctx), min=1, max=1)
        uid = ctx["summon"][0]
        ps.hand.remove(uid)
        d = Demon(uid=uid, stack=[uid], mods=[{k: v for k, v in (("attack", self.attack), ("hp", self.hp)) if v} | {"until": "turn"}], temp=True)
        zone = "battle" if ps.battle is None else "bench"
        _place(ps, d, zone)
        _frame(game, "battle")["defender"] = uid
        game.emit(batch, "demon_summoned", player=ctx["player"], card=uid, zone=zone, by=ctx["source"], temp=True)


@dataclass(frozen=True)
class OnAttacker:
    """攻擊宣告之後,對攻擊的仲魔結算 steps(把牠當成目標)。attacker / defender:攻擊 / 被攻擊的仲魔要是這個屬性。"""
    steps: tuple
    attacker: str | None = None
    defender: str | None = None

    def check(self, game: Game, ctx: dict) -> None:
        f = _frame(game, "battle")
        if f is None or f["player"] == ctx["player"]:
            raise IllegalCommand("spell.no_effect", "只能在被攻擊時使用", reason="not_attacked")
        for uid, want in ((f["attacker"], self.attacker), (f["defender"], self.defender)):
            found = game.find_demon(uid) if uid is not None else None
            if want is not None and (found is None or game.attribute_of(found[1]) != want):
                raise IllegalCommand("spell.no_effect", "戰鬥中的仲魔不是指定的屬性", reason="battle_attribute")
        for step in self.steps:
            step.check(game, dict(ctx, target=f["attacker"]))

    def run(self, game: Game, batch: list[dict], ctx: dict):
        ctx["target"] = _frame(game, "battle")["attacker"]
        for step in self.steps:             # 目前的用法都不會中途詢問,只有最後一步可以
            result = step.run(game, batch, ctx)
            if result is not None:
                return result


@dataclass(frozen=True)
class DrainSources:
    """目標仲魔的控制者的魔源(上、下魔力場)送 1 到 count 張進墓地,由使用者選(官方 Q&A)。"""
    count: int

    def _cands(self, game: Game, ctx: dict) -> list[int]:
        ps = game.state.players[_target(game, ctx)[0]]
        return ps.mana_up + ps.mana_down

    def check(self, game: Game, ctx: dict) -> None:
        if not self._cands(game, ctx):
            raise IllegalCommand("spell.no_effect", "沒有可以送進墓地的魔源", reason="no_source")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        cands = self._cands(game, ctx)
        if "sources" not in ctx:
            if len(cands) > 1:
                return _ask(ctx, "sources", "cards", ctx["player"], "drain_sources", zone="mana", candidates=cands,
                            min=1, max=min(self.count, len(cands)))
            ctx["sources"] = cands
        for u in ctx["sources"]:
            _trash(game, batch, u)


@dataclass(frozen=True)
class TrashSeal:
    """target_player 蓋在封魔區的卡送進所有者的墓地(不是封魔的卡也可以)。"""

    def check(self, game: Game, ctx: dict) -> None:
        if game.state.players[ctx["target_player"]].seal is None:
            raise IllegalCommand("spell.no_effect", "該魔力戰士沒有蓋著的封魔", reason="player_no_seal")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        p = ctx["target_player"]
        uid, game.state.players[p].seal = game.state.players[p].seal, None
        owner = game.owner(uid)
        game.state.players[owner].trash.append(uid)
        game.emit(batch, "card_trashed", card=uid, owner=owner, player=p, zone="seal", by=ctx["source"])


@dataclass(frozen=True)
class Reroll:
    """マモンの要求:取消剛擲的點數,由同一位玩家再擲一次。"""

    def check(self, game: Game, ctx: dict) -> None:
        if ctx["trigger"]["kind"] != "dice" or game.state.dice is None:
            raise IllegalCommand("spell.no_effect", "沒有剛擲出的骰子", reason="no_dice")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        dice = game.state.dice
        dice["value"] = game.roll(batch, dice["player"], dice["by"], reroll=True)


@dataclass(frozen=True)
class NullifyBattle:
    """スモークボム:這場戰鬥的傷害、得點、必殺全部無效。傷害之前翻開:戰鬥不結算;
    反擊之前或戰鬥之後(回合結束之前)翻開:盤面回到戰鬥結算之前,被打倒的仲魔回到場上(官方 Q&A)。"""

    def check(self, game: Game, ctx: dict) -> None:
        kind = ctx["trigger"]["kind"]
        if kind == "attack" and _frame(game, "battle") is not None:
            return
        if kind in ("counter", "end_turn") and game.state.battle_snapshot is not None:
            return
        raise IllegalCommand("spell.no_effect", "只能在戰鬥中或戰鬥之後使用", reason="not_in_battle")

    def run(self, game: Game, batch: list[dict], ctx: dict):
        from ..engine import _undo_battle
        f = _frame(game, "battle")
        if f is not None:
            f["smoke"] = True
        undone = ctx["trigger"]["kind"] != "attack"
        if undone:
            _undo_battle(game, ctx["player"], ctx["source"])
        game.emit(batch, "battle_nullified", by=ctx["source"], undone=undone)


# ---------------------------------------------------------------- 【必殺】
# usable(game, me, other, role):role 是 attack(攻擊)、counter(反擊)、first(先制反擊)。
# rolls = True 的必殺由引擎先擲骰(之後可以用マモンの要求回應),點數在 frame["roll"]。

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
class CounterBonus:
    """自己每放 1 個傷害標示,アタックを +amount(到這場戰鬥結束);攻擊時才能用,次數由控制者決定(0 = 不使用)。
    放到氣絕時在攻擊之前氣絕,沒有人得點(官方 Q&A)。"""
    amount: int

    def usable(self, game: Game, me, other, role: str) -> bool:
        return role == "attack"

    def prompt(self, game: Game, player: int, me) -> dict:
        most = max(1, -(-(game.hp_of(me) - me.damage) // COUNTER))      # 放到氣絕為止
        return {"kind": "count", "player": player, "source": me.uid, "reason": "finisher_counters",
                "min": 0, "max": most, "demon": me.uid}

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        from ..engine import _faint
        n = frame.pop("answer")
        me.damage += n * COUNTER
        game.emit(batch, "damage_dealt", player=player, demon=me.uid, amount=n * COUNTER, total=me.damage,
                  by=me.uid, attribute=None)
        me.mods.append({"attack": self.amount * n, "until": "battle"})
        game.emit(batch, "stat_modified", player=player, demon=me.uid, attack=self.amount * n, hp=0, by=me.uid)
        if me.damage >= game.hp_of(me):
            _faint(game, batch, player, me, None)


@dataclass(frozen=True)
class DiceBonus:
    """擲骰,點數在 faces 內時アタックを +amount。"""
    faces: tuple
    amount: int
    rolls = True

    def usable(self, game: Game, me, other, role: str) -> bool:
        return True

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        if frame["roll"] in self.faces:
            me.mods.append({"attack": self.amount, "until": "battle"})
            game.emit(batch, "stat_modified", player=player, demon=me.uid, attack=self.amount, hp=0, by=me.uid)


@dataclass(frozen=True)
class DiceAttack:
    """擲骰,點數 × mult 成為攻擊力(這場戰鬥中):卡面攻擊力是 0,所以是加上 點數 × mult;魔裝與加減值照算(官方 Q&A)。"""
    mult: int = 10
    rolls = True

    def usable(self, game: Game, me, other, role: str) -> bool:
        return True

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        value = frame["roll"] * self.mult
        me.mods.append({"attack": value, "until": "battle"})
        game.emit(batch, "stat_modified", player=player, demon=me.uid, attack=value, hp=0, by=me.uid)


@dataclass(frozen=True)
class CopyAttack:
    """以對手(被攻擊的仲魔)的攻擊力攻擊(含對手的魔裝),自己的魔裝與加減值再加上去(官方 Q&A);反擊時不能用。"""

    def usable(self, game: Game, me, other, role: str) -> bool:
        return role == "attack" and other is not None

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        value = game.attack_of(other)
        me.mods.append({"attack": value, "until": "battle"})
        game.emit(batch, "stat_modified", player=player, demon=me.uid, attack=value, hp=0, by=me.uid)


@dataclass(frozen=True)
class DiceSleep:
    """擲骰,點數在 faces 內時被攻擊的仲魔沉睡;只能在攻擊時用。
    被攻擊的仲魔有同屬性結界(攻擊無效)時必殺也無效(官方 Q&A)。"""
    faces: tuple
    rolls = True

    def usable(self, game: Game, me, other, role: str) -> bool:
        return role == "attack" and other is not None and game.attribute_of(me) not in game.barriers_of(other)

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        if frame["roll"] in self.faces and other.status != "asleep":
            other.status = "asleep"
            game.emit(batch, "demon_status", player=1 - player, demon=other.uid, status="asleep", by=me.uid)


@dataclass(frozen=True)
class NoCounter:
    """反撃されない:這次攻擊不會被反擊,先制反擊也不行(官方 Q&A)。"""
    no_counter = True

    def usable(self, game: Game, me, other, role: str) -> bool:
        return role == "attack" and other is not None

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        frame["no_counter"] = True


@dataclass(frozen=True)
class FirstStrike:
    """攻撃より先に反撃出来る:被攻擊時先反擊(順序由引擎的 _f_battle 處理);自己攻擊時沒有作用(官方 Q&A)。"""
    first_strike = True

    def usable(self, game: Game, me, other, role: str) -> bool:
        return role == "first"

    def apply(self, game: Game, batch: list[dict], player: int, me, other, frame: dict) -> None:
        pass
