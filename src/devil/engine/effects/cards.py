"""本批登記的卡(依卡號排序)。效果文以卡面日文為準。"""
from .nodes import Damage, RemoveCounters
from .registry import ANY_DEMON, SpellEffect, register_spell

# アギラオ:好きな仲魔1体に熱のダメージ３０点を与える。
register_spell("FD-116", SpellEffect(ANY_DEMON, (Damage("heat", 30),)))
# ブフ:好きな仲魔１体に水のダメージ１０点を与える。
register_spell("FD-129", SpellEffect(ANY_DEMON, (Damage("water", 10),)))
# ブフーラ:好きな仲魔１体に水のダメージ３０点を与える。
register_spell("FD-134", SpellEffect(ANY_DEMON, (Damage("water", 30),)))
# アギ:好きな仲魔1体に熱のダメージ10点を与える。
register_spell("FD-135", SpellEffect(ANY_DEMON, (Damage("heat", 10),)))
# ディア:好きな仲魔１体のダメージカウンターを１つ取る。
register_spell("FD-136", SpellEffect(ANY_DEMON, (RemoveCounters(1),)))
