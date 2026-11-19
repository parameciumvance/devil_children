"""效果登記表與「這張卡的效果是否已實作」的唯一判斷。降魔與仲魔的【魔法】共用 Effect。"""
from __future__ import annotations

from dataclasses import dataclass

from ...cards import CardDef

ANY_DEMON = "any_demon"         # 雙方交戰區、備戰區的任一仲魔
SELF = "self"                   # 只能對使用魔法的這隻仲魔自己
NONE = "none"                   # 沒有目標(例如抽牌)


@dataclass(frozen=True)
class Effect:
    target: str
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
