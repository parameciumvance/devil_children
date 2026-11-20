"""已實作效果的卡(依卡號排序)。效果文以卡面日文為準。"""
from ..state import ASLEEP, READY, TAPPED
from .nodes import (
    Attack, Damage, DamageAll, DiscardHand, Draw, FaintTarget, RemoveCounters, ReturnDemon, ReturnEquip, SetStatus,
    SwapZone, TrashAllEquips, TrashSources, TrashTarget,
)
from .registry import (
    ANY_DEMON, ANY_EQUIP, ANY_MAGIC_STONE, ANY_MAGNETITE, ANY_PLAYER, ANY_SOURCE, NONE, OPP_BENCH, OWN_DEMON,
    OWN_READY_BENCH, SELF, SWAPPABLE_BENCH, Effect, register_magic, register_spell,
)

# ---------------------------------------------------------------- 仲魔的【魔法】

# クール【魔法】アギラオ:好きな仲魔1体に熱のダメージ30点を与える。
register_magic("FD-001", Effect(ANY_DEMON, (Damage("heat", 30),)))
# ルシファー【魔法】ジゴクノゴウカ:好きなマスター１人の手札を全部捨てさせる。
register_magic("FD-002", Effect(ANY_PLAYER, (DiscardHand(),)))
# ゼブル【魔法】メガサイクロン:自分を含め全部の魔源をトラッシュに送る。
register_magic("FD-003", Effect(NONE, (TrashSources(),)))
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

# 天使のワッカ:自分を含め全部の魔源をトラッシュに送る。
register_spell("FD-084", Effect(NONE, (TrashSources(),)))
# ナマズのヒゲ:自分を含め全部のマグネタイトをトラッシュに送る。
register_spell("FD-087", Effect(NONE, (TrashSources("マグネタイト"),)))
# 裁きの勾玉:好きな魔源１つを破壊する。(「破壊」= 送進所有者的墓地,Project Decision)
register_spell("FD-088", Effect(ANY_SOURCE, (TrashTarget(),)))
# ガイアの勾玉:好きなマグネタイト１つをトラッシュに送る。
register_spell("FD-089", Effect(ANY_MAGNETITE, (TrashTarget(),)))
# 恨みの勾玉:好きな魔石１つをトラッシュに送る。
register_spell("FD-090", Effect(ANY_MAGIC_STONE, (TrashTarget(),)))
# ムドラ:好きな仲魔１体を闇のダメージで気絶させる。
register_spell("FD-091", Effect(ANY_DEMON, (FaintTarget("dark"),)))
# タカジョー・ゼット:自分の山札の上から２枚引く。
register_spell("FD-094", Effect(NONE, (Draw(2),)))
# ドルミナー:好きな仲魔１体を眠らせる。
register_spell("FD-097", Effect(ANY_DEMON, (SetStatus(ASLEEP),)))
# マハラギオン:自分を含め全部の仲魔に熱のダメージ４０点を与える。仲魔が気絶しても得点にはならない。
register_spell("FD-101", Effect(NONE, (DamageAll("heat", 40),)))
# マカイゲート:好きな仲魔１体をカード所有者の手札に戻す。
register_spell("FD-107", Effect(ANY_DEMON, (ReturnDemon(),)))
# ディアラハン:好きな仲魔１体のダメージカウンターを全部取る。
register_spell("FD-110", Effect(ANY_DEMON, (RemoveCounters(None),)))
# パトラ:好きな魔装１つをトラッシュに送る。
register_spell("FD-112", Effect(ANY_EQUIP, (TrashTarget(),)))
# オルゴールルーム:好きな仲魔１体を横にする。
register_spell("FD-113", Effect(ANY_DEMON, (SetStatus(TAPPED),)))
# デカジャ:好きな魔装１つをカード所有者の手札に戻す。
register_spell("FD-117", Effect(ANY_EQUIP, (ReturnEquip(),)))
# サークルストーン:好きなマスター１人の、ベンチとバトルサークルの仲魔を入れ替える。
register_spell("FD-118", Effect(SWAPPABLE_BENCH, (SwapZone(),)))
# ローアタック:相手ベンチの仲魔１体に攻撃できる。
register_spell("FD-119", Effect(OPP_BENCH, (Attack("battle"),)))
# カオスブレイク:自分のベンチの仲魔１体が攻撃できる。
register_spell("FD-120", Effect(OWN_READY_BENCH, (Attack("target"),)))
# アギラオ:好きな仲魔1体に熱のダメージ３０点を与える。
register_spell("FD-116", Effect(ANY_DEMON, (Damage("heat", 30),)))
# マハジオ:自分を含め全部の仲魔に風のダメージ２０点を与える。仲魔が気絶しても得点にはならない。
register_spell("FD-126", Effect(NONE, (DamageAll("wind", 20),)))
# ブフ:好きな仲魔１体に水のダメージ１０点を与える。
register_spell("FD-129", Effect(ANY_DEMON, (Damage("water", 10),)))
# メパトラ:自分を含め全部の魔装をトラッシュに送る。
register_spell("FD-130", Effect(NONE, (TrashAllEquips(),)))
# マハブフ:自分を含め全部の仲魔に水のダメージ２０点を与える。仲魔が気絶しても得点にはならない。
register_spell("FD-131", Effect(NONE, (DamageAll("water", 20),)))
# デビホン:自分の仲魔１体をカード所有者の手札に戻す。
register_spell("FD-132", Effect(OWN_DEMON, (ReturnDemon(),)))
# マハラギ:自分を含め全部の仲魔に熱のダメージ２０点を与える。仲魔が気絶しても得点にはならない。
register_spell("FD-133", Effect(NONE, (DamageAll("heat", 20),)))
# ブフーラ:好きな仲魔１体に水のダメージ３０点を与える。
register_spell("FD-134", Effect(ANY_DEMON, (Damage("water", 30),)))
# アギ:好きな仲魔1体に熱のダメージ10点を与える。
register_spell("FD-135", Effect(ANY_DEMON, (Damage("heat", 10),)))
# ディア:好きな仲魔１体のダメージカウンターを１つ取る。
register_spell("FD-136", Effect(ANY_DEMON, (RemoveCounters(1),)))
