"""效果系統:以卡號登記的效果節點(見 card-effects design)。"""
from .registry import (
    ANY_DEMON, ANY_EQUIP, ANY_MAGIC_STONE, ANY_MAGNETITE, ANY_PLAYER, ANY_SOURCE, MAGIC, NONE, OPP_BENCH,
    OWN_DEMON, OWN_READY_BENCH, SELF, SPELLS, SWAPPABLE_BENCH, Effect, TargetSpec, is_implemented,
)
from . import cards as _cards  # noqa: F401  登記已實作的卡

__all__ = [
    "ANY_DEMON", "ANY_EQUIP", "ANY_MAGIC_STONE", "ANY_MAGNETITE", "ANY_PLAYER", "ANY_SOURCE", "MAGIC", "NONE",
    "OPP_BENCH", "OWN_DEMON", "OWN_READY_BENCH", "SELF", "SPELLS", "SWAPPABLE_BENCH", "Effect", "TargetSpec",
    "is_implemented",
]
