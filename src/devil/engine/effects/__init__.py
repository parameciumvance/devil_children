"""效果系統:以卡號登記的效果節點(見 card-effects design)。"""
from .registry import (
    ANY_DEMON, ANY_EQUIP, ANY_MACCA, ANY_MAGIC_STONE, ANY_MAGNETITE, ANY_PLAYER, ANY_SOURCE, EQUIP_ATTRIBUTE,
    ENTER_DRAW, EQUIP_BARRIERS, EQUIP_FLAGS, EQUIP_MAGIC,
    FINISHERS, MAGIC, NONE,
    OPP_BENCH, OPP_DEMON, OTHER_DEMON, OWN_DEMON, OWN_READY_BENCH, RANK_UP, SALVAGE, SEALS, SELF, SPELLS,
    SWAPPABLE_BENCH, TRIGGERS, TURN_DRAW, TURN_START, Effect,
    TargetSpec, equip_flag, fits_equip, is_implemented,
)
from . import cards as _cards  # noqa: F401  登記已實作的卡

__all__ = [
    "ANY_DEMON", "ANY_EQUIP", "ANY_MACCA", "ANY_MAGIC_STONE", "ANY_MAGNETITE", "ANY_PLAYER", "ANY_SOURCE", "EQUIP_FLAGS",
    "EQUIP_ATTRIBUTE", "EQUIP_BARRIERS", "EQUIP_MAGIC", "fits_equip",
    "FINISHERS", "MAGIC", "NONE", "OPP_BENCH", "OPP_DEMON", "OTHER_DEMON", "OWN_DEMON", "OWN_READY_BENCH", "SEALS",
    "ENTER_DRAW", "RANK_UP", "SALVAGE", "TURN_DRAW",
    "SELF", "SPELLS", "SWAPPABLE_BENCH", "TRIGGERS", "TURN_START", "Effect", "TargetSpec", "equip_flag",
    "is_implemented",
]
