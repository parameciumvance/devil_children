"""已實作效果的卡(依卡號排序)。效果文以卡面日文為準。"""
from ..state import ASLEEP, READY, TAPPED
from .nodes import (
    COUNTER, Attack, BonusIf, CopyAttack, CounterBonus, Damage, DamageAll, Dice, DiceAttack, DiceBonus, DiceSleep,
    DiscardAllDraw, DiscardAnyDraw, DiscardDraw, DiscardForDamage, DiscardHand, DrainSources, Draw, ExtraSource, FaintAll, FaintTarget, FirstStrike, ForcedDiscard, Fusion,
    GainMana, GainScore, Grant, Intercept, Land, Mill, MillForDamage, ModStat, MoveCounters, Negotiate, NoCounter, NullifyBattle, NullifySpell, OnAttacker, PeekDeck, RandomDiscard,
    RemoveCounters, RemoveUpTo, Reroll, ResetScores, Retrieve, ReturnDemon, ReturnEquip, ReturnToDeck, RevealHand, RevealTop, RollDamage, Sacrifice, SetStatus,
    SleepAll, SwapZone, TrashAllEquips, TrashDemon, TrashPlacedSource, TrashPlayed, TrashSeal, TrashSources,
    TrashTarget,
)
from .registry import (
    ANY_DEMON, ANY_EQUIP, ANY_MACCA, ANY_MAGIC_STONE, ANY_MAGNETITE, ANY_PLAYER, ANY_SOURCE, DICE, ENTER_DRAW, EQUIP_ATTRIBUTE, EQUIP_BARRIERS, EQUIP_FLAGS, NONE,
    OPP_BENCH, OPP_DEMON, OTHER_DEMON, OWN_DEMON, OWN_READY_BENCH, RANK_UP, SALVAGE, SEALED_PLAYER, SEAL_PROOF, SELF, SWAP_EQUIPS,
    SWAPPABLE_BENCH, TRIGGERS, TURN_DRAW, TURN_START, Effect, any_demon_of,
    register_equip_magic, register_finisher, register_magic, register_seal, register_spell,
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

# ミカエル【魔法】グロリアスホーリネス:自分のトラッシュから『テンシ』の仲魔1体を選び手札に戻す。
register_magic("FD-005", Effect(NONE, (Retrieve("demon", race="テンシ"),)))
# ザントマン【魔法】ドルミナー:ダイスを振り1、2、3が出たら、好きな仲魔1体を眠らせる。
register_magic("FD-012", Effect(ANY_DEMON, (Dice((1, 2, 3), (SetStatus(ASLEEP),)),)))
# ヘル【魔法】デスブリザード:自分の手札から好きなだけ捨てて、その枚数×10のダメージを好きな仲魔1体に与える。
register_magic("FD-014", Effect(ANY_DEMON, (DiscardForDamage(),)))
# ニスロク【魔法】ロスディッシャー:好きな仲魔1体のアタックを－10する。
register_magic("FD-024", Effect(ANY_DEMON, (ModStat(attack=-10),)))
# ネコマタ【魔法】マリンカリン:好きなマスター1人の手札を1枚捨てさせる。(捨てるカードは相手が選ぶ)
register_magic("FD-025", Effect(ANY_PLAYER, (ForcedDiscard(),)))
# ジャックランタン【魔法】アギ:ダイスを振り1、3、5が出たら、好きな仲魔1体に熱のダメージ10点を与える。
register_magic("FD-026", Effect(ANY_DEMON, (Dice((1, 3, 5), (Damage("heat", 10),)),)))
# かぞえヒツジ【魔法】サイミンハ:ダイスを振り1、2、3が出たら、好きなマスター1人の仲魔を全部眠らせる。
register_magic("FD-029", Effect(ANY_PLAYER, (Dice((1, 2, 3), (SleepAll(),)),)))
# プリンス【魔法】ワンドランサー:好きな仲魔1体のダメージカウンターをいくつでもこのプリンスに移す。気絶させてはいけない。
register_magic("FD-034", Effect(OTHER_DEMON, (MoveCounters("source"),)))
# ケットシー【魔法】キャッツプライド:好きな仲魔1体のアタックを＋１０する。
register_magic("FD-058", Effect(ANY_DEMON, (ModStat(attack=10),)))
# ウオッチャー【魔法】ディアラマ:好きな仲魔1体のダメージカウンターを2つ取る。取る数は1つでも良い。
register_magic("FD-071", Effect(ANY_DEMON, (RemoveUpTo(2),)))

# 降魔傳的轉卡機版(FC)
# クール【魔法】アギラオ:好きな仲魔1体に熱のダメージ30点を与える。
register_magic("FC-001", Effect(ANY_DEMON, (Damage("heat", 30),)))
# フロストエース【魔法】ブフーラ:好きな仲魔1体に水のダメージ30点を与える。
register_magic("FC-002", Effect(ANY_DEMON, (Damage("water", 30),)))
# ベール【魔法】ディアラハン:好きな仲魔1体のダメージカウンターを全部取る。
register_magic("FC-005", Effect(ANY_DEMON, (RemoveCounters(None),)))
# とけいウサギ【魔法】マジッククロック:魔力〔青〕を手に入れる。
register_magic("FC-006", Effect(NONE, (GainMana("blue"),)))
# バハン【魔法】ニョロニャーン:魔力〔赤〕を手に入れる。
register_magic("FC-007", Effect(NONE, (GainMana("red"),)))
# シーサー【魔法】スクカジャ:好きな仲魔１体のアタックを＋２０する。
register_magic("FC-009", Effect(ANY_DEMON, (ModStat(attack=20),)))
# プチフロスト【魔法】ブフ:好きな仲魔1体に水のダメージ10点を与える。
register_magic("FC-010", Effect(ANY_DEMON, (Damage("water", 10),)))
# サラマンダー【魔法】アギ:好きな仲魔1体に熱のダメージ10点を与える。
register_magic("FC-011", Effect(ANY_DEMON, (Damage("heat", 10),)))

# ---------------------------------------------------------------- 降魔

# 降魔傳的轉卡機版(FC)
# ハンマ:好きな仲魔１体を聖のダメージで気絶させる。
register_spell("FC-025", Effect(ANY_DEMON, (FaintTarget("holy"),)))
# マハンマ:好きなマスター１人の仲魔全部を聖のダメージで気絶させる。ただし得点にはならない。
register_spell("FC-026", Effect(ANY_PLAYER, (FaintAll("holy"),)))
# ジバク:自分の仲魔１体をトラッシュして好きな仲魔１体を気絶させる。両方とも得点にはならない。
register_spell("FC-027", Effect(ANY_DEMON, (Sacrifice(), FaintTarget(None, score=False))))
# バトルジャンキーズ:好きなマッカ１つをトラッシュに送る。
register_spell("FC-028", Effect(ANY_MACCA, (TrashTarget(),)))
# ワラ人形:自分を含め全部の魔石をトラッシュに送る。
register_spell("FC-029", Effect(NONE, (TrashSources("魔石"),)))
# 地返しの玉:好きな仲魔１体を縦にする。
register_spell("FC-030", Effect(ANY_DEMON, (SetStatus(READY),)))
# ジオ:好きな仲魔１体に風のダメージ10点を与える。
register_spell("FC-031", Effect(ANY_DEMON, (Damage("wind", 10),)))
# タルンダ:好きな仲魔１体のアタックを－３０する。
register_spell("FC-032", Effect(ANY_DEMON, (ModStat(attack=-30),)))
# スクンダ:好きな仲魔1体のアタックを－２０する。
register_spell("FC-033", Effect(ANY_DEMON, (ModStat(attack=-20),)))
# ハマ:ダイスを振り4、5、6が出たら好きな仲魔１体を聖のダメージで気絶させる。
register_spell("FC-034", Effect(ANY_DEMON, (Dice((4, 5, 6), (FaintTarget("holy"),)),)))
# ジオンガ:好きな仲魔１体に風のダメージ30点を与える。
register_spell("FC-035", Effect(ANY_DEMON, (Damage("wind", 30),)))

# イニシエの言葉:ダイスを振り１、３、５が出たら好きなマスター１人の仲魔全部を気絶させる。２、４、６なら自分の仲魔全部を気絶させる。ただし得点にはならない。
register_spell("FD-085", Effect(ANY_PLAYER, (Dice((1, 3, 5), (FaintAll(None),), (FaintAll(None, "self"),)),)))
# ムドオン:ダイスを振り１、２、３が出たら好きなマスター１人の仲魔全部を闇のダメージで気絶させる。ただし得点にはならない。
register_spell("FD-086", Effect(ANY_PLAYER, (Dice((1, 2, 3), (FaintAll("dark"),)),)))
# ヴィネコン:自分の手札を全部捨てて山札の上から５枚引く。
register_spell("FD-092", Effect(NONE, (DiscardAllDraw(5),)))
# 甲斐 刹那:ダイスを振り、出た目の数×１０のダメージを好きな仲魔１体に与える。
register_spell("FD-093", Effect(ANY_DEMON, (RollDamage(10),)))
# 要 未来:ダイスを振り、出た目のダメージカウンターを好きな仲魔１体から取る。取る数はダイスの目より少なくても良い。
register_spell("FD-095", Effect(ANY_DEMON, (RemoveUpTo("roll"),)))
# フォレストランド:自分を含め全部の仲魔 風のアタックを＋２０して、全部の【結界風】を無効にする。
register_spell("FD-096", Effect(NONE, (Land("wind"),)))
# アイスランド:自分を含め全部の仲魔 水のアタックを＋２０して、全部の【結界水】を無効にする。
register_spell("FD-098", Effect(NONE, (Land("water"),)))
# ファイヤーランド:自分を含め全部の仲魔 熱のアタックを＋２０して、全部の【結界熱】を無効にする。
register_spell("FD-099", Effect(NONE, (Land("heat"),)))
# タルカジャ:好きな仲魔1体のアタックを＋３０する。
register_spell("FD-100", Effect(ANY_DEMON, (ModStat(attack=30),)))
# ザンマ:ダイスを振り１、２、３が出たら好きな仲魔１体に風のダメージ５０点を与える。
register_spell("FD-102", Effect(ANY_DEMON, (Dice((1, 2, 3), (Damage("wind", 50),)),)))
# キャッシュバンク:自分のトラッシュから好きな魔源を２つ選び手札に加える。１つでもかまわない。
register_spell("FD-103", Effect(NONE, (Retrieve("source", max=2),)))
# 俺と来ないか！【交渉】ダイスを振り１、２、３、４が出たら好きな仲魔１体を自分の陣地に置いて自分の仲魔とする。
register_spell("FD-104", Effect(OPP_DEMON, (Dice((1, 2, 3, 4), (Negotiate(),)),)))
# ダークパレス:自分の手札から２枚捨てて山札の上から３枚引く。捨てるカードは２枚必要。
register_spell("FD-105", Effect(NONE, (DiscardDraw(2, 3),)))
# リカーム:自分のトラッシュから好きな仲魔１体を手札に戻す。
register_spell("FD-106", Effect(NONE, (Retrieve("demon"),)))
# コンゴトモヨロシク【交渉】ダイスを振り１、２、３、４、５が出たら(同上)
register_spell("FD-108", Effect(OPP_DEMON, (Dice((1, 2, 3, 4, 5), (Negotiate(),)),)))
# ジアイ:好きな仲魔１体のダメージカウンターを自分の仲魔１体に好きなだけ移す。
register_spell("FD-109", Effect(ANY_DEMON, (MoveCounters("own"),)))
# スクカジャ:好きな仲魔１体のアタックを＋２０する。
register_spell("FD-111", Effect(ANY_DEMON, (ModStat(attack=20),)))
# デビダス:好きなマスター１人の手札を見ることができる。
register_spell("FD-114", Effect(ANY_PLAYER, (RevealHand(),)))
# マリンカリン:好きなマスター１人の手札を１枚捨てさせる。(捨てるカードは相手が選ぶ)
register_spell("FD-115", Effect(ANY_PLAYER, (ForcedDiscard(),)))
# アヤシイ館【合体】自分の場の仲魔２、３体をトラッシュして手札から仲魔１体を場に出せる。(以下略,見 Fusion)
register_spell("FD-121", Effect(NONE, (Fusion(),)))
# アヤシイ研究所【合体】(同上)
register_spell("FD-122", Effect(NONE, (Fusion(),)))
# これでお前も仲魔だぜ【交渉】ダイスを振り１、２、３が出たら(同上)
register_spell("FD-123", Effect(OPP_DEMON, (Dice((1, 2, 3), (Negotiate(),)),)))
# 俺達仲魔じゃないか【交渉】ダイスを振り１、２が出たら(同上)
register_spell("FD-124", Effect(OPP_DEMON, (Dice((1, 2), (Negotiate(),)),)))
# 仲魔になってくれよ【交渉】ダイスを振り１が出たら(同上)
register_spell("FD-125", Effect(OPP_DEMON, (Dice((1,), (Negotiate(),)),)))
# ムド:ダイスを振り１、２、３が出たら好きな仲魔１体を闇のダメージで気絶させる。
register_spell("FD-127", Effect(ANY_DEMON, (Dice((1, 2, 3), (FaintTarget("dark"),)),)))
# ザン:ダイスを振り１、２、３が出たら好きな仲魔１体に風のダメージ２０点を与える。
register_spell("FD-128", Effect(ANY_DEMON, (Dice((1, 2, 3), (Damage("wind", 20),)),)))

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

# ---------------------------------------------------------------- 封魔

# デビライザー:攻撃に対し自分の手札からＨＰを＋３０した仲魔1体を出して応戦する。出した仲魔が気絶しなくてもターンの終わりに
# トラッシュに送る。この場合は得点にはならない。自分の場に仲魔が3体出ていてもこの封魔は使える。
register_seal("FD-152", Effect(NONE, (Intercept(30),), ("attack",)))
# ディープホール:今出された魔源をトラッシュに送る。
register_seal("FD-153", Effect(NONE, (TrashPlacedSource(),), ("source",)))
# 魔除けのお札:今出された仲魔1体をトラッシュに送る。得点にはならない。召喚かハーモナイズに使う。
register_seal("FD-154", Effect(NONE, (TrashPlayed(("summon", "harmonize", "rank_up")),), ("summon",)))
# マカフージ:今出された降魔を無効にする。
register_seal("FD-155", Effect(NONE, (NullifySpell(),), ("spell",)))
# スパルタハウス:好きな仲魔1体のアタックを＋３０、ＨＰを＋２０する。ターンの終わりにＨＰが元に戻って気絶しても得点にはならない。
register_seal("FD-156", Effect(ANY_DEMON, (ModStat(attack=30, hp=20),), TRIGGERS))
# 天誅殺:ダイスを振って1、2、3、4が出たら、好きな仲魔1体を聖のダメージで気絶させる。
register_seal("FD-157", Effect(ANY_DEMON, (Dice((1, 2, 3, 4), (FaintTarget("holy"),)),), TRIGGERS))
# 氷の勾玉:好きな仲魔１体に水のダメージ３０点を与える。
register_seal("FD-158", Effect(ANY_DEMON, (Damage("water", 30),), TRIGGERS))
# ガードカプセル:好きな仲魔１体のＨＰを＋４０する。ターンの終わりにＨＰが元に戻って気絶しても得点にはならない。
register_seal("FD-159", Effect(ANY_DEMON, (ModStat(hp=40),), TRIGGERS))
# スモークボム:この戦闘中に起こったダメージ、得点、必殺を全部無効にする。
register_seal("FD-160", Effect(NONE, (NullifyBattle(),), ("attack", "counter", "end_turn")))

# コールドスリープ:好きな仲魔１体を眠らせる。(眠りはカードを逆さにする)
register_seal("FC-041", Effect(ANY_DEMON, (SetStatus(ASLEEP),), TRIGGERS))
# アタックカプセル:好きな仲魔１体のアタックを＋６０する。
register_seal("FC-042", Effect(ANY_DEMON, (ModStat(attack=60),), TRIGGERS))

# ---------------------------------------------------------------- 【必殺】

# フェンリル:ダイスを振り、出た目×10がアタックになる。
register_finisher("FD-009", DiceAttack(10))
# ドッペルゲンガー:相手のアタックで攻撃できる。反撃には使えない。
register_finisher("FD-011", CopyAttack())
# ナイトメア / ミイラ:ダイスを振り1、2、3が出たら攻撃された仲魔は眠る。攻撃にしか使えない。
register_finisher("FD-016", DiceSleep((1, 2, 3)))
register_finisher("FD-028", DiceSleep((1, 2, 3)))
# メッチー / アバドン:反撃されない。
register_finisher("FD-018", NoCounter())
register_finisher("FD-020", NoCounter())
# フランケン:ダイスを振り1、3、5が出たら、アタックを＋２０する。
register_finisher("FD-040", DiceBonus((1, 3, 5), 20))
# いっすんぼうし / マンドレイク:ダイスを振り1、3、5が出たら、アタックを＋１０する。
register_finisher("FD-046", DiceBonus((1, 3, 5), 10))
register_finisher("FD-083", DiceBonus((1, 3, 5), 10))
# エンゼル / ヴァーチャー / バステト / ケツアルカトル / ペガサス / タタリモッケ:相手が闇ならアタックを＋３０する。
for _cid in ("FD-044", "FD-073", "FD-077", "FC-008", "FC-023", "FC-024"):
    register_finisher(_cid, BonusIf("dark", 30))
# コアクマ / デュナミス / アヌビス / ヒポグリフ / シュラ:相手が聖ならアタックを＋３０する。
for _cid in ("FD-051", "FD-060", "FD-080", "FC-018", "FC-022"):
    register_finisher(_cid, BonusIf("holy", 30))
# オニ:ダメージカウンターを１つ乗せて、アタックを＋１０する。攻撃にしか使えない。１つのターンに何度でも使える。
register_finisher("FC-003", CounterBonus(10))

# ---------------------------------------------------------------- 回合開始時的效果與魔裝的效果


def _ankou(game, batch, player, d, ctx) -> None:
    """アンクー:ターンの初めにダイスを振り1、2、3、4、5が出たら眠る。"""
    if game.roll(batch, player, d.uid) in (1, 2, 3, 4, 5) and d.status != ASLEEP:
        d.status = ASLEEP
        game.emit(batch, "demon_status", player=player, demon=d.uid, status=ASLEEP, by=d.uid)


def _siren(game, batch, player, d, ctx) -> dict | None:
    """セイレーン:ターンの初めにダイスを振り1、2、3が出たら、ダメージカウンターを２つ取る。取る数は1つでも良い。
    このセイレーンにしか使えない。"""
    if "roll" not in ctx:
        ctx["roll"] = game.roll(batch, player, d.uid)
    most = min(2, d.damage // COUNTER)
    if ctx["roll"] not in (1, 2, 3) or most <= 0:
        return None
    if "count" not in ctx:
        if most > 1:
            return {"kind": "count", "player": player, "key": "count", "source": d.uid, "reason": "remove_counters",
                    "min": 1, "max": most, "demon": d.uid}
        ctx["count"] = 1
    d.damage -= ctx["count"] * COUNTER
    game.emit(batch, "damage_removed", player=player, demon=d.uid, amount=ctx["count"] * COUNTER, total=d.damage)
    return None


TURN_START["FD-006"] = _ankou
TURN_START["FC-004"] = _siren
# マジックの御香:魔装した仲魔を横にして好きな仲魔１体に水のダメージ１０点を与える。これは魔装した仲魔のマスターが使える。
register_equip_magic("FC-036", Effect(ANY_DEMON, (Damage("water", 10),)))
# ネクロマ:自分のトラッシュにある、好きな仲魔1体に魔装して場に出す。魔装を外された時は仲魔をトラッシュに戻すが、得点にはならない。
EQUIP_FLAGS["FD-140"] = "necroma"
# パララマ:ターンの初めに縦にできない。
EQUIP_FLAGS["FD-142"] = "no_untap"
# ジバブー:攻撃に参加できない。
EQUIP_FLAGS["FD-145"] = "no_attack"

# ================================================================ 真王封印(SD、SC)

# ---------------- 【魔法】
# ルシファーフロスト【魔法】ジゴクノゴウセツ:自分の山札の上からトラッシュに送り、その数×１０だけ好きな仲魔１体に水のダメージを与える。
register_magic("SD-000", Effect(ANY_DEMON, (MillForDamage("water"),)))
# ベリアル【魔法】ダムプロト:好きなマスター１人の山札の上から４枚捨てる。
register_magic("SD-002", Effect(ANY_PLAYER, (Mill(4),)))
# イシス【魔法】ウィズダーク:好きな山札の上から３枚捨てる。
register_magic("SD-005", Effect(ANY_PLAYER, (Mill(3),)))
# ラタトスク【魔法】フラスティー:好きなマスター１人の山札の上から１枚捨てる。
register_magic("SD-019", Effect(ANY_PLAYER, (Mill(1),)))
# ゼパール【魔法】ブロークンハート:好きな山札の上から１枚捨てる。
register_magic("SD-020", Effect(ANY_PLAYER, (Mill(1),)))
# スチュパリデス【魔法】エグザーストガス:好きな山札の上から２枚捨てる。
register_magic("SC-008", Effect(ANY_PLAYER, (Mill(2),)))

# ---------------- 降魔
# ラグナロク:ダイスを振って１が出たら、２０点獲得する。
register_spell("SD-026", Effect(NONE, (Dice((1,), (GainScore(20),)),)))
# ハルマゲドン:ダイスを振って１、２が出たら、全部のマスターの得点を０にする。
register_spell("SD-027", Effect(NONE, (Dice((1, 2), (ResetScores(),)),)))
# エレジー:好きなマスター１人の山札の上から３枚捨てる。
register_spell("SD-028", Effect(ANY_PLAYER, (Mill(3),)))
# ナガヒサ:自分のトラッシュから聖の仲魔３枚を選び手札に戻す。戻す仲魔は３枚より少なくても良い。
register_spell("SD-029", Effect(NONE, (Retrieve("demon", max=3, attribute="holy"),)))
# まやかしの森:好きなマスター１人の山札の上から２枚捨てる。
register_spell("SD-032", Effect(ANY_PLAYER, (Mill(2),)))
# あなたも一緒に来ない？【交渉】ダイスを振り１、２、３が出たら、２点以下の好きな仲魔１体を自分の陣地に置いて自分の仲魔とする。
register_spell("SD-033", Effect(OPP_DEMON, (Dice((1, 2, 3), (Negotiate(max_score=2),)),)))
# あなたの力が必要なの【交渉】ダイスを振り１、２、３が出たら好きな仲魔１体を自分の陣地に置いて自分の仲魔とする。
register_spell("SD-034", Effect(OPP_DEMON, (Dice((1, 2, 3), (Negotiate(),)),)))
# スピードカプセル:全部のマスターは山札の上から１枚引く。
register_spell("SD-036", Effect(NONE, (Draw(1, both=True),)))
# 合体事故【合体】ダイスを振り１、２、３が出たら、自分の場の仲魔２体をトラッシュして手札から好きな仲魔１体を場に出せる。
register_spell("SD-037", Effect(NONE, (Dice((1, 2, 3), (Fusion(sizes=(2,), any_cost=True),)),)))
# ベリアルの罠:ダイスを振って１、２、３が出たら、好きなマスター１人の山札の上から４枚捨てる。
register_spell("SD-040", Effect(ANY_PLAYER, (Dice((1, 2, 3), (Mill(4),)),)))
# ハマオン:ダイスを振り５、６が出たら好きなマスター１人の仲魔全部を聖のダメージで気絶させる。ただし得点にはならない。
register_spell("SD-042", Effect(ANY_PLAYER, (Dice((5, 6), (FaintAll("holy"),)),)))
# マハムド:ダイスを振り１、２、３、４が出たら、好きなマスター１人の仲魔全部を闇のダメージで気絶させる。ただし得点にはならない。
register_spell("SC-020", Effect(ANY_PLAYER, (Dice((1, 2, 3, 4), (FaintAll("dark"),)),)))
# 緊急突撃:自分の手札から好きなだけ捨てて、山札の上からその数だけ引く。
register_spell("SC-021", Effect(NONE, (DiscardAnyDraw(),)))
# マグナ:ダイスを振り１、２が出たら好きな仲魔１体に熱のダメージ３０点を与える。
register_spell("SC-023", Effect(ANY_DEMON, (Dice((1, 2), (Damage("heat", 30),)),)))
# マグナス:ダイスを振り１、２が出たら好きな仲魔１体に熱のダメージ４０点を与える。
register_spell("SC-024", Effect(ANY_DEMON, (Dice((1, 2), (Damage("heat", 40),)),)))
# スピードの御香:全部のマスターは山札の上から２枚引く。
register_spell("SC-025", Effect(NONE, (Draw(2, both=True),)))
# ゴーストタウン:好きなマスター１人の山札の上から１枚捨てる。
register_spell("SC-027", Effect(ANY_PLAYER, (Mill(1),)))

# ---------------- 【必殺】
# オニビ:ダイスを振り1、3、5が出たら、アタックを＋１０する。
register_finisher("SD-021", DiceBonus((1, 3, 5), 10))
# ヴリトラ / シュラオー:相手が聖ならアタックを＋３０する。
for _cid in ("SC-006", "SC-016"):
    register_finisher(_cid, BonusIf("holy", 30))
# インドラ / デーバ / デーバオー:相手が闇ならアタックを＋３０する。
for _cid in ("SC-010", "SC-012", "SC-013"):
    register_finisher(_cid, BonusIf("dark", 30))

# ---------------- 魔裝
# 「Xの仲魔に魔装する。」(加減數值寫在卡片資料)
EQUIP_ATTRIBUTE |= {
    "SD-043": "water", "SD-044": "dark", "SD-046": "heat", "SD-047": "wind", "SD-048": "wind", "SD-049": "dark",
    "SD-050": "holy", "SC-028": "holy", "SC-029": "water", "SC-030": "water", "SC-031": "holy", "SC-032": "holy",
    "SC-034": "heat", "SC-035": "heat", "SC-036": "wind",
}
# 大天使のブラ【結界風】、宝玉【結界闇】、ウリエルの鎧【結界熱】、天使の翼【結界水】
EQUIP_BARRIERS |= {"SD-050": "wind", "SC-028": "dark", "SC-031": "heat", "SC-032": "water"}
# 雪のカンザシ:魔装した仲魔を横にして好きな山札の上から１枚捨てる。
register_equip_magic("SD-043", Effect(ANY_PLAYER, (Mill(1),)))
# 吹雪のオーラ:魔装した仲魔を横にして好きなマスター１人の手札を１枚捨てる。捨てるカードは手札を見ないで選べる。
register_equip_magic("SC-029", Effect(ANY_PLAYER, (RandomDiscard(),)))
# フロスト人形:魔装した仲魔を横にして自分の山札の上から１枚引く。
register_equip_magic("SC-030", Effect(NONE, (Draw(1),)))

# ---------------- 升階、登場、回合開始、離場
# 【ランクアップ X】自分の場に出ているXをトラッシュして手札からこの仲魔を場に出せる。この時自分の山札の上から１枚引く。
# デスケルベロス、デスグリフォン、デススフィンクス
RANK_UP |= {"SD-007": "クール", "SD-008": "ベール", "SC-001": "スフィンクス"}
# ビビサナ、ラセツ、ラセツオー:場に出たときに自分の山札の上からN枚引く。召喚かハーモナイズに使う。
ENTER_DRAW |= {"SC-005": 2, "SC-014": 1, "SC-015": 1}
# アスモデウス、ダイアナ:全部のマスターはターンの初めに山札の上から１枚多く引く。
TURN_DRAW |= {"SD-009": 1, "SD-010": 1}
# ガネーシャ:場からトラッシュに送られる時に、自分の手札から１枚捨てて所有者の手札に戻せる。ハーモナイズしていた時は１枚だけ戻す。
SALVAGE.add("SD-011")
# デスケルベロス【魔法】アギラオ:好きな仲魔１体に熱のダメージ３０点を与える。
register_magic("SD-007", Effect(ANY_DEMON, (Damage("heat", 30),)))
# デスグリフォン【魔法】ディアラハン:好きな仲魔１体のダメージカウンターを全部取る。
register_magic("SD-008", Effect(ANY_DEMON, (RemoveCounters(None),)))
# デススフィンクス【魔法】デザートリドラ:自分の山札の上から２枚引く。
register_magic("SC-001", Effect(NONE, (Draw(2),)))

# ---------------- 看牌堆、魔源
# ヴァンオー【魔法】タンタン / ユグドラシル:自分の山札の上から１枚めくって全部のマスターに見せる。それが魔源なら手札に加える。
register_magic("SC-004", Effect(NONE, (RevealTop(),)))
register_spell("SD-035", Effect(NONE, (RevealTop(),)))
# メシアの角:自分の山札の上から３枚めくって見る。その後好きな順番で戻す。
register_spell("SD-030", Effect(NONE, (PeekDeck(3, "own", "order"),)))
# メシアの瞳:相手マスター１人の山札の上から３枚めくって見る。その後好きな順番で戻す。
register_spell("SD-031", Effect(NONE, (PeekDeck(3, "opponent", "order"),)))
# ゴールデン盗賊団:好きなマスター１人の山札の上から１枚めくって見る。その後捨てるか元に戻す。
register_spell("SC-022", Effect(ANY_PLAYER, (PeekDeck(1, "target", "trash"),)))
# イシスのピラミッド:好きなマスター１人の山札の上から３枚めくって見る。
register_spell("SC-026", Effect(ANY_PLAYER, (PeekDeck(3, "target"),)))
# 金のリンゴパイ:自分の手札からマグネタイトか魔石を１枚多く場に出せる。
register_spell("SD-041", Effect(NONE, (ExtraSource(),)))

# ================================================================ 真王封印(SD、SC)第三批

# パワー / パイモン / ガルム【必殺】攻撃より先に反撃出来る。
for _cid in ("SD-004", "SD-013", "SD-018"):
    register_finisher(_cid, FirstStrike())
# デモゴルゴン / スキュラ / アルケー:封魔によるダメージを無効にする。
SEAL_PROOF |= {"SD-003", "SD-014", "SC-011"}
# 死者の天秤:アタックとＨＰの数値が入れ替わる。魔装の分も入れ替わる。
SWAP_EQUIPS.add("SC-033")
# 魔力探知機:伏せてある封魔１つをトラッシュに送る。
register_spell("SD-038", Effect(SEALED_PLAYER, (TrashSeal(),)))
# デビゲノム:伏せてある封魔１つをトラッシュに送る。封魔によって割り込む事が出来ない。
register_spell("SD-039", Effect(SEALED_PLAYER, (TrashSeal(),), no_response=True))

# ---------------- 封魔
# キングライザー:攻撃に対し自分の手札からアタックを＋６０した仲魔１体を出して応戦する。
register_seal("SD-051", Effect(NONE, (Intercept(attack=60),), ("attack",)))
# ホーリーバリア:好きな聖の仲魔１体は、このターンの間ダメージを受けない。
register_seal("SD-052", Effect(any_demon_of("holy"), (Grant("guard"),), TRIGGERS))
# シャドーブレイク:闇の仲魔が攻撃された時、攻撃した仲魔を闇のダメージで気絶させる。ただし得点にはならない。
register_seal("SD-053", Effect(NONE, (OnAttacker((FaintTarget("dark", score=False),), defender="dark"),), ("attack",)))
# マーブルランド:好きな風の仲魔１体のHPを＋３０する。この時自分の山札の上から１枚引く。
# ターンの終わりにＨＰが元に戻って気絶しても得点にはならない。
register_seal("SD-054", Effect(any_demon_of("wind"), (ModStat(hp=30), Draw(1)), TRIGGERS))
# エリューズニル:水の仲魔が攻撃された時、攻撃した仲魔を所有者の山札の上に置く。
# 魔装はトラッシュに送り、ハーモナイズは全部戻す。この時自分の山札の上から１枚引く。
register_seal("SD-055", Effect(NONE, (OnAttacker((ReturnToDeck(),), defender="water"), Draw(1)), ("attack",)))
# 噴火:好きな熱の仲魔１体のアタックを＋６０する。この時自分の山札の上から１枚引く。
register_seal("SD-056", Effect(any_demon_of("heat"), (ModStat(attack=60), Draw(1)), TRIGGERS))
# クイックバスター:好きな仲魔１体は攻撃よりも先に反撃出来る。(反擊之前、回合結束之前才翻沒有作用,不能翻)
register_seal("SD-057", Effect(ANY_DEMON, (Grant("first_strike"),),
                               tuple(t for t in TRIGGERS if t not in ("counter", "end_turn"))))
# デクンダ:今出された魔装をトラッシュに送る。この時自分の山札の上から１枚引く。
register_seal("SD-058", Effect(NONE, (TrashPlayed(("equip", "necroma")), Draw(1)), ("equip",)))
# ウォーターウォール:攻撃した熱の仲魔１体をトラッシュに送る。ただし得点にはならない。
register_seal("SC-037", Effect(NONE, (OnAttacker((TrashDemon(),), attacker="heat"),), ("attack",)))
# アシッドレイン:水の仲魔が攻撃したとき、そのマスターの魔源を２つトラッシュに送る。トラッシュに送る魔源は１つでも良い。
register_seal("SC-038", Effect(NONE, (OnAttacker((DrainSources(2),), attacker="water"),), ("attack",)))
# 荒廃した闘争:攻撃した風の仲魔１体を所有者の手札に戻す。魔装はトラッシュに送り、ハーモナイズは全部戻す。
# この時自分の山札の上から２枚引く。
register_seal("SC-039", Effect(NONE, (OnAttacker((ReturnDemon(),), attacker="wind"), Draw(2)), ("attack",)))
# ライトパレス:攻撃した闇の仲魔１体を気絶させる。
register_seal("SC-040", Effect(NONE, (OnAttacker((FaintTarget(None),), attacker="dark"),), ("attack",)))
# ダークゲート:攻撃した聖の仲魔１体を所有者の山札の上に置く。魔装はトラッシュに送り、ハーモナイズは全部戻す。
# この時自分の山札の上から２枚引く。
register_seal("SC-041", Effect(NONE, (OnAttacker((ReturnToDeck(),), attacker="holy"), Draw(2)), ("attack",)))
# マモンの要求:今振ったダイスを無効にして、もう一度振りなおす。
register_seal("SC-042", Effect(NONE, (Reroll(),), (DICE,)))
