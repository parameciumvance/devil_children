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
ANY_PLAYER = TargetSpec("ANY_PLAYER", PLAYER, lambda g, p, s: [0, 1])
ANY_SOURCE = TargetSpec("ANY_SOURCE", SOURCE, lambda g, p, s: _sources(g), empty_no_effect=True)
ANY_MAGNETITE = TargetSpec("ANY_MAGNETITE", SOURCE, lambda g, p, s: _sources(g, "マグネタイト"),
                           empty_no_effect=True)
ANY_MAGIC_STONE = TargetSpec("ANY_MAGIC_STONE", SOURCE, lambda g, p, s: _sources(g, "魔石"), empty_no_effect=True)
ANY_EQUIP = TargetSpec("ANY_EQUIP", EQUIP, lambda g, p, s: [u for d in _demons(g, (0, 1)) for u in d.equips],
                       empty_no_effect=True)


@dataclass(frozen=True)
class Effect:
    target: TargetSpec
    steps: tuple


SPELLS: dict[str, Effect] = {}      # 降魔卡號 -> 效果
MAGIC: dict[str, Effect] = {}       # 仲魔卡號 -> 該仲魔的【魔法】


def _register(table: dict[str, Effect], card_id: str, effect: Effect) -> None:
    if card_id in table:
        raise ValueError(f"重複登記 {card_id}")
    table[card_id] = effect


def register_spell(card_id: str, effect: Effect) -> None:
    _register(SPELLS, card_id, effect)


def register_magic(card_id: str, effect: Effect) -> None:
    _register(MAGIC, card_id, effect)


def is_implemented(card: CardDef) -> bool:
    if card.type in ("source", "equip"):
        return True             # 目前收錄的魔裝效果都只有數值加減
    if card.type == "demon":
        if card.ability is None or card.ability.kind == "barrier":
            return True
        return card.ability.kind == "magic" and card.id in MAGIC      # 必殺尚未實作
    if card.type == "spell":
        return card.id in SPELLS
    return False                # 封魔:只能放置,發動尚未實作
