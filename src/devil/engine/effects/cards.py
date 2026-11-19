"""已實作效果的卡(依卡號排序)。效果文以卡面日文為準。"""
from ..state import ASLEEP, READY, TAPPED
from .nodes import Damage, Draw, RemoveCounters, SetStatus
from .registry import ANY_DEMON, NONE, SELF, Effect, register_magic, register_spell

# ---------------------------------------------------------------- 仲魔的【魔法】

# クール【魔法】アギラオ:好きな仲魔1体に熱のダメージ30点を与える。
register_magic("FD-001", Effect(ANY_DEMON, (Damage("heat", 30),)))
# ウリエル【魔法】エルプトサン:好きな仲魔1体に熱のダメージ40点を与える。
register_magic("FD-008", Effect(ANY_DEMON, (Damage("heat", 40),)))
# ジャックフロスト【魔法】ブフ:好きな仲魔1体に水のダメージ10点を与える。
register_magic("FD-010", Effect(ANY_DEMON, (Damage("water", 10),)))
# セイギュウカイ【魔法】セイスイゲキ:好きな仲魔1体に水のダメージ50点を与える。
register_magic("FD-013", Effect(ANY_DEMON, (Damage("water", 50),)))
# ベール【魔法】ディアラハン:好きな仲魔1体のダメージカウンターを全部取る。
register_magic("FD-015", Effect(ANY_DEMON, (RemoveCounters(None),)))
# キングフロスト【魔法】コールドプレス:好きな仲魔1体に水のダメージ20点を与える。
register_magic("FD-017", Effect(ANY_DEMON, (Damage("water", 20),)))
# スフィンクス【魔法】デザートリドー:自分の山札の上から１枚引く。
register_magic("FD-021", Effect(NONE, (Draw(1),)))
# アルケニー【魔法】ドルミナー:好きな仲魔１体を眠らせる。
register_magic("FD-033", Effect(ANY_DEMON, (SetStatus(ASLEEP),)))
# イチゴフロスト【魔法】ブフ:好きな仲魔1体に水のダメージ10点を与える。
register_magic("FD-036", Effect(ANY_DEMON, (Damage("water", 10),)))
# ウィンディーネ【魔法】ウォーターダンス:ダメージカウンターを全部取る。このウィンディーネにしか使えない。
register_magic("FD-038", Effect(SELF, (RemoveCounters(None),)))
# ニケー【魔法】ウィナーズソング:好きな仲魔１体を縦にする。
register_magic("FD-045", Effect(ANY_DEMON, (SetStatus(READY),)))
# ハーピー【魔法】ケライノ:好きな仲魔１体を横にする。
register_magic("FD-052", Effect(ANY_DEMON, (SetStatus(TAPPED),)))
# フェアリー【魔法】ディア:好きな仲魔１体のダメージカウンターを１つ取る。
register_magic("FD-057", Effect(ANY_DEMON, (RemoveCounters(1),)))

# ---------------------------------------------------------------- 降魔

# タカジョー・ゼット:自分の山札の上から２枚引く。
register_spell("FD-094", Effect(NONE, (Draw(2),)))
# ドルミナー:好きな仲魔１体を眠らせる。
register_spell("FD-097", Effect(ANY_DEMON, (SetStatus(ASLEEP),)))
# ディアラハン:好きな仲魔１体のダメージカウンターを全部取る。
register_spell("FD-110", Effect(ANY_DEMON, (RemoveCounters(None),)))
# オルゴールルーム:好きな仲魔１体を横にする。
register_spell("FD-113", Effect(ANY_DEMON, (SetStatus(TAPPED),)))
# アギラオ:好きな仲魔1体に熱のダメージ３０点を与える。
register_spell("FD-116", Effect(ANY_DEMON, (Damage("heat", 30),)))
# ブフ:好きな仲魔１体に水のダメージ１０点を与える。
register_spell("FD-129", Effect(ANY_DEMON, (Damage("water", 10),)))
# ブフーラ:好きな仲魔１体に水のダメージ３０点を与える。
register_spell("FD-134", Effect(ANY_DEMON, (Damage("water", 30),)))
# アギ:好きな仲魔1体に熱のダメージ10点を与える。
register_spell("FD-135", Effect(ANY_DEMON, (Damage("heat", 10),)))
# ディア:好きな仲魔１体のダメージカウンターを１つ取る。
register_spell("FD-136", Effect(ANY_DEMON, (RemoveCounters(1),)))
