"""效果登記表與「這張卡的效果是否已實作」的唯一判斷。"""
from __future__ import annotations

from dataclasses import dataclass

from ...cards import CardDef

ANY_DEMON = "any_demon"         # 雙方交戰區、備戰區的任一仲魔


@dataclass(frozen=True)
class SpellEffect:
    target: str
    steps: tuple


SPELLS: dict[str, SpellEffect] = {}


def register_spell(card_id: str, effect: SpellEffect) -> None:
    if card_id in SPELLS:
        raise ValueError(f"重複登記 {card_id}")
    SPELLS[card_id] = effect


def is_implemented(card: CardDef) -> bool:
    if card.type in ("source", "equip"):
        return True             # 目前收錄的魔裝效果都只有數值加減
    if card.type == "demon":
        return card.ability is None or card.ability.kind == "barrier"
    if card.type == "spell":
        return card.id in SPELLS
    return False                # 封魔:只能放置,發動尚未實作
