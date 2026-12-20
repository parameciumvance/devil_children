"""效果登記表、目標範圍與「這張卡的效果是否已實作」的唯一判斷。降魔與仲魔的【魔法】共用 Effect。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ...cards import CardDef

# 目標的種類:決定指令用哪個欄位指定目標
DEMON, PLAYER, SOURCE, EQUIP, NO_TARGET = "demon", "player", "source", "equip", "none"


@dataclass(frozen=True)
class TargetSpec:
    """目標範圍:kind 決定欄位(demon / source / equip 用 target,player 用 target_player);
    candidates(game, player, source) 列出範圍內的對象(source 是使用魔法的仲魔,降魔時為 None)。
    empty_no_effect:範圍內沒有任何對象時,使用本身是 spell.no_effect(而不是 target.invalid)。"""
    name: str
    kind: str
    candidates: Callable
    empty_no_effect: bool = False

    def __repr__(self) -> str:
        return self.name


def _demons(game, players):
    return [d for p in players for d in game.state.players[p].demons()]


def _sources(game, name=None):
    return [u for ps in game.state.players for u in ps.mana_up + ps.mana_down
            if name is None or game.card(u).name_ja == name]


ANY_DEMON = TargetSpec("ANY_DEMON", DEMON, lambda g, p, s: [d.uid for d in _demons(g, (0, 1))])
SELF = TargetSpec("SELF", DEMON, lambda g, p, s: [s.uid])
NONE = TargetSpec("NONE", NO_TARGET, lambda g, p, s: [None])
OWN_DEMON = TargetSpec("OWN_DEMON", DEMON, lambda g, p, s: [d.uid for d in _demons(g, (p,))])
OPP_BENCH = TargetSpec("OPP_BENCH", DEMON, lambda g, p, s: [d.uid for d in g.state.players[1 - p].bench])
OWN_READY_BENCH = TargetSpec("OWN_READY_BENCH", DEMON,
                             lambda g, p, s: [d.uid for d in g.state.players[p].bench if d.status == "ready"])
SWAPPABLE_BENCH = TargetSpec("SWAPPABLE_BENCH", DEMON,
                             lambda g, p, s: [d.uid for ps in g.state.players if ps.battle for d in ps.bench])
OPP_DEMON = TargetSpec("OPP_DEMON", DEMON, lambda g, p, s: [d.uid for d in _demons(g, (1 - p,))])
OTHER_DEMON = TargetSpec("OTHER_DEMON", DEMON, lambda g, p, s: [d.uid for d in _demons(g, (0, 1)) if d.uid != s.uid])
_BY_ATTRIBUTE = {a: TargetSpec(f"ANY_{a.upper()}_DEMON", DEMON,
                               lambda g, p, s, a=a: [d.uid for d in _demons(g, (0, 1)) if g.attribute_of(d) == a],
                               empty_no_effect=True) for a in ("holy", "dark", "heat", "wind", "water")}


def any_demon_of(attribute: str) -> TargetSpec:
    """「好きなXの仲魔1体」。"""
    return _BY_ATTRIBUTE[attribute]


SEALED_PLAYER = TargetSpec("SEALED_PLAYER", PLAYER,
                           lambda g, p, s: [i for i in (0, 1) if g.state.players[i].seal is not None],
                           empty_no_effect=True)
ANY_PLAYER = TargetSpec("ANY_PLAYER", PLAYER, lambda g, p, s: [0, 1])
ANY_SOURCE = TargetSpec("ANY_SOURCE", SOURCE, lambda g, p, s: _sources(g), empty_no_effect=True)
ANY_MAGNETITE = TargetSpec("ANY_MAGNETITE", SOURCE, lambda g, p, s: _sources(g, "マグネタイト"),
                           empty_no_effect=True)
ANY_MAGIC_STONE = TargetSpec("ANY_MAGIC_STONE", SOURCE, lambda g, p, s: _sources(g, "魔石"), empty_no_effect=True)
ANY_MACCA = TargetSpec("ANY_MACCA", SOURCE, lambda g, p, s: _sources(g, "マッカ"), empty_no_effect=True)
ANY_EQUIP = TargetSpec("ANY_EQUIP", EQUIP, lambda g, p, s: [u for d in _demons(g, (0, 1)) for u in d.equips],
                       empty_no_effect=True)


@dataclass(frozen=True)
class Effect:
    target: TargetSpec
    steps: tuple
    triggers: tuple = ()        # 封魔:可以翻開的時機(見 TRIGGERS)

    no_response: bool = False   # 使用時不開封魔的回應時機(デビゲノム)

    @property
    def late_target(self) -> bool:
        """先擲骰的效果:對象在擲骰之後才選(官方 Q&A,2001),使用時不指定目標。"""
        return self.target.kind != NO_TARGET and bool(self.steps) and getattr(self.steps[0], "rolls_first", False)


# 封魔可以翻開的時機(都在對手的回合):對手從手牌使用卡片、使用魔法(宣告後、結算前)、攻擊宣告後、
# 反擊之前、進入回合結束之前(官方 Q&A)。換位不是可以回應的行動。
TRIGGERS = ("source", "summon", "equip", "spell", "magic", "set_seal", "end_turn", "attack", "counter")
DICE = "dice"       # 擲骰之後的時機:只有マモンの要求,不算在「任何時機」裡

SPELLS: dict[str, Effect] = {}      # 降魔卡號 -> 效果
MAGIC: dict[str, Effect] = {}       # 仲魔卡號 -> 該仲魔的【魔法】
SEALS: dict[str, Effect] = {}       # 封魔卡號 -> 效果
FINISHERS: dict[str, object] = {}   # 仲魔卡號 -> 【必殺】
# 仲魔卡號 -> 控制者回合開始時的效果 f(game, batch, player, demon, ctx);要問控制者時回傳 pending(答案寫進 ctx[key])
TURN_START: dict[str, object] = {}
# 【ランクアップ】仲魔卡號 -> 要送墓的仲魔的日文卡名(完全相符)
RANK_UP: dict[str, str] = {}
ENTER_DRAW: dict[str, int] = {}     # 仲魔卡號 -> 以召喚或調和出場時抽的張數
TURN_DRAW: dict[str, int] = {}      # 仲魔卡號 -> 在場時,每位玩家回合開始多抽的張數
SALVAGE: set[str] = set()           # 從場上送進墓地時,控制者可以捨 1 張手牌把牠收回所有者手牌的仲魔
SEAL_PROOF: set[str] = set()        # 封魔的傷害對牠無效的仲魔
SWAP_EQUIPS: set[str] = set()       # 使魔裝的仲魔的攻擊力與 HP 互換的魔裝
EQUIP_FLAGS: dict[str, str] = {}    # 魔裝卡號 -> 持續效果的旗標(necroma / no_untap / no_attack)
EQUIP_ATTRIBUTE: dict[str, str] = {}        # 魔裝卡號 -> 只能裝在這個屬性的仲魔上(效果文「Xの仲魔に魔装する」)
EQUIP_BARRIERS: dict[str, str] = {}         # 魔裝卡號 -> 給魔裝的仲魔的【結界】屬性
EQUIP_MAGIC: dict[str, Effect] = {}     # 魔裝卡號 -> 把魔裝的仲魔橫置來使用的效果(由該仲魔的控制者使用)


def _register(table: dict[str, Effect], card_id: str, effect: Effect) -> None:
    if card_id in table:
        raise ValueError(f"重複登記 {card_id}")
    table[card_id] = effect


def register_spell(card_id: str, effect: Effect) -> None:
    _register(SPELLS, card_id, effect)


def register_magic(card_id: str, effect: Effect) -> None:
    _register(MAGIC, card_id, effect)


def register_seal(card_id: str, effect: Effect) -> None:
    _register(SEALS, card_id, effect)


def register_equip_magic(card_id: str, effect: Effect) -> None:
    _register(EQUIP_MAGIC, card_id, effect)


def register_finisher(card_id: str, finisher) -> None:
    _register(FINISHERS, card_id, finisher)


def equip_flag(game, demon, flag: str) -> int | None:
    """仲魔身上帶有該旗標的魔裝 uid(沒有時為 None)。"""
    return next((u for u in demon.equips if EQUIP_FLAGS.get(game.cards[u].card_id) == flag), None)


def fits_equip(game, card_id: str, demon) -> bool:
    """這張魔裝能不能裝在這隻仲魔上(看仲魔目前的屬性)。"""
    return EQUIP_ATTRIBUTE.get(card_id) in (None, game.attribute_of(demon))


def is_implemented(card: CardDef) -> bool:
    if card.type == "source":
        return True
    if card.type == "equip":
        # 只有數值加減的魔裝不需要登記;有效果文的要有旗標或登記效果
        return (card.attack_mod is not None or card.hp_mod is not None or card.id in EQUIP_FLAGS
                or card.id in EQUIP_MAGIC or card.id in EQUIP_BARRIERS or card.id in SWAP_EQUIPS)
    if card.type == "demon":
        if card.ability is None:
            return not card.effect_ja or any(card.id in t for t in (TURN_START, ENTER_DRAW, TURN_DRAW, SALVAGE, SEAL_PROOF))
        if card.ability.kind == "barrier":
            return True
        return card.id in (MAGIC if card.ability.kind == "magic" else FINISHERS)
    if card.type == "spell":
        return card.id in SPELLS
    return card.id in SEALS
