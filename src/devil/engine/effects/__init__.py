"""效果系統:以卡號登記的效果節點(見 card-effects design)。"""
from .registry import ANY_DEMON, SPELLS, SpellEffect, is_implemented
from . import cards as _cards  # noqa: F401  登記本批的卡

__all__ = ["ANY_DEMON", "SPELLS", "SpellEffect", "is_implemented"]
