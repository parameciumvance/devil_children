"""產生英文的卡片文字 data/cards.en.json(只供閱讀;實作一律以日文卡面為準)。

卡號 → {name, effect, magic, race}:
- name:data/names_en.json 的英文卡名(手寫;方針見 change add-en 的 design.md)。
- effect:由 effect_ja 以規則式整句對照產生。文中提到的卡名換成英文卡名,魔法名換成英文魔法名。
  輸出還有假名、漢字或全形標點(沒譯到)時報錯,不寫出檔案。
- magic:仲魔的英文魔法名;沒有魔法時為 null。
- race:仲魔的英文種族名(其他類型為 null)。

新增卡片後重跑:.venv/bin/python tools/translate_effects_en.py;沒譯到時補 RULES。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
PATH = DATA / "cards.json"
NAMES = DATA / "names_en.json"
OUT = DATA / "cards.en.json"

ATTR = {"聖": "Holy", "闇": "Dark", "熱": "Fire", "風": "Wind", "水": "Water"}
RACE = {"カミ": "God", "テンシ": "Divine", "アクマ": "Akuma", "ヨウマ": "Yoma", "レイ": "Specter", "オニ": "Oni",
        "リュウ": "Ryu", "ミュート": "Mute", "ボス": "Boss"}
# 升階要的仲魔(卡名與 names_en.json 一致)
RANK = {"クール": "Cool", "ベール": "Veil", "スフィンクス": "Sphinx"}
COLOR = {"赤": "Red", "青": "Blue", "白": "White"}
# 沒有同名卡片的魔法名(有同名卡片的用 names_en.json 的卡名)
MAGIC = {
    "マジッククロック": "Magic Clock", "ニョロニャーン": "Nyoro-Nyaan", "ジゴクノゴウカ": "Hellfire",
    "メガサイクロン": "Mega Cyclone", "グロリアスホーリネス": "Glorious Holiness", "エルプトサン": "Erupt Sun",
    "セイスイゲキ": "Seisuigeki", "デスブリザード": "Death Blizzard", "コールドブレス": "Cold Breath",
    "デザートリドー": "Desert Rido", "ロスディッシャー": "Ross Disher", "サイミンハ": "Hypno Wave",
    "ワンドランサー": "Wand Lancer", "ウォーターダンス": "Water Dance", "ウィナーズソング": "Winner's Song",
    "ケライノ": "Celaeno", "キャッツプライド": "Cat's Pride", "ディアラマ": "Diarama",
    "ジゴクノゴウセツ": "Hell Blizzard", "ダムプロト": "Damproto", "ウィズダーク": "Wizdark",
    "フラスティー": "Frusty", "ブロークンハート": "Broken Heart", "エグザーストガス": "Exhaust Gas",
    "デザートリドラ": "Desert Ridra", "タンタン": "Tan-Tan",
}
# 「自分を含め全部の〜」「好きな〜1つ」的對象
THINGS = {"魔源": ("Source", "Sources"), "魔装": ("Equip", "Equips"), "魔石": ("Life Stone", "Life Stones"),
          "マグネタイト": ("Magnetite", "Magnetite"), "マッカ": ("Macca", "Macca")}
WIDE = str.maketrans("０１２３４５６７８９＋－（）", "0123456789+-()")
NON_LATIN = re.compile(r"[　-〿぀-ヿ㐀-䶿一-鿿＀-￯]")
LC = "\x00"      # 下一個字母轉小寫(擲骰條件後面接的句子)

A = r"(?P<a>[聖闇熱風水])"
F = r"(?P<f>\d(?:(?:, | or )\d)*)"
DICE = r"ダイスを振(?:り|って)" + F + r"が出たら、?"

# (正規表示式, 句型):句型以 str.format 代入群組;a 換成英文屬性,{s_x} 是 x 不等於 1 時的複數 s
RULES: list[tuple[str, str]] = [
    # 整句(含擲骰的特殊句型先比對)
    (r"ターンの初めに" + DICE + r"ダメージカウンターを(?P<n>\d+)つ取る。",
     "At the start of the turn, roll the die. On a {f}, remove {n} damage counter{s_n}."),
    (r"ターンの初めに" + DICE + r"眠る。", "At the start of the turn, roll the die. On a {f}, this Demon falls asleep."),
    (r"ダイスを振り、出た目×10がアタックになる。", "Roll the die. This Demon's Attack becomes the result ×10."),
    (r"ダイスを振り、出た目の数×10のダメージを好きな仲魔1体に与える。",
     "Roll the die and deal damage equal to the result ×10 to any 1 Demon."),
    (r"ダイスを振り、出た目のダメージカウンターを好きな仲魔1体から取る。",
     "Roll the die and remove that many damage counters from any 1 Demon."),
    (r"取る数はダイスの目より少なくても良い。", "You may remove fewer than the result."),
    (F + r"なら自分の仲魔全部を気絶させる。", "On a {f}, all of your Demons faint."),
    (DICE, "Roll the die. On a {f}, " + LC),
    # 真王封印(SD、SC)
    (r"攻撃より先に反撃出来る。", "This Demon can counterattack before the attack."),
    (r"好きな仲魔1体は攻撃よりも先に反撃出来る。", "Any 1 Demon can counterattack before the attack."),
    (r"封魔によるダメージを無効にする。", "Nullifies damage from Seals."),
    (r"伏せてある封魔1つをトラッシュに送る。", "Put 1 face-down Seal into the Trash."),
    (r"封魔によって割り込む事が出来ない。", "Seals cannot be used in response."),
    (r"アタックとHPの数値が入れ替わる。", "Swap the values of Attack and HP."),
    (r"魔装の分も入れ替わる。", "Bonuses from Equips are swapped too."),
    (r"攻撃に対し自分の手札からアタックを\+(?P<n>\d+)した仲魔1体を出して応戦する。",
     "When attacked, put 1 Demon from your hand onto the field with Attack +{n} to fight back."),
    (r"出した仲魔が気絶しなくてもターンの終わりにトラッシュに送る、この場合は得点にはならない。",
     "Even if that Demon does not faint, put it into the Trash at the end of the turn. This scores no points."),
    (r"好きな" + A + r"の仲魔1体は、このターンの間ダメージを受けない。", "Any 1 {a} Demon takes no damage this turn."),
    (A + r"の仲魔が攻撃された時、攻撃した仲魔を(?P<b>[聖闇熱風水])のダメージで気絶させる。",
     "When a {a} Demon is attacked, the attacking Demon faints from {b} damage."),
    (r"好きな" + A + r"の仲魔1体のHPを\+(?P<n>\d+)する。", "Any 1 {a} Demon gets HP +{n}."),
    (r"好きな" + A + r"の仲魔1体のアタックを\+(?P<n>\d+)する。", "Any 1 {a} Demon gets Attack +{n}."),
    (A + r"の仲魔が攻撃された時、攻撃した仲魔を所有者の山札の上に置く。",
     "When a {a} Demon is attacked, put the attacking Demon on top of its owner's Deck."),
    (r"魔装はトラッシュに送り、ハーモナイズは全部戻す。",
     "Its Equips go to the Trash, and all harmonized cards are returned."),
    (r"今出された魔装をトラッシュに送る。", "Put the Equip that was just played into the Trash."),
    (r"攻撃した" + A + r"の仲魔1体をトラッシュに送る。", "Put 1 attacking {a} Demon into the Trash."),
    (A + r"の仲魔が攻撃したとき、そのマスターの魔源を(?P<n>\d+)つトラッシュに送る。",
     "When a {a} Demon attacks, put {n} of that Master's Sources into the Trash."),
    (r"トラッシュに送る魔源は1つでも良い。", "You may choose to put only 1 Source into the Trash."),
    (r"攻撃した" + A + r"の仲魔1体を所有者の手札に戻す。", "Return 1 attacking {a} Demon to its owner's hand."),
    (r"攻撃した" + A + r"の仲魔1体を気絶させる。", "1 attacking {a} Demon faints."),
    (r"攻撃した" + A + r"の仲魔1体を所有者の山札の上に置く。", "Put 1 attacking {a} Demon on top of its owner's Deck."),
    (r"今振ったダイスを無効にして、もう一度振りなおす。", "Nullify the die just rolled and roll it again."),
    (r"【ランクアップ　(?P<k>クール|ベール|スフィンクス)】", "[Rank Up: {k}]"),
    (r"自分の場に出ている(?P<k>クール|ベール|スフィンクス)をトラッシュして手札からこの仲魔を場に出せる。",
     "You may put {k} on your field into the Trash to put this Demon from your hand onto the field."),
    (r"この時自分の山札の上から(?P<n>\d+)枚引く。", "When you do, draw {n} card{s_n} from the top of your Deck."),
    (r"トラッシュした仲魔は得点にはならない。", "The trashed Demon scores no points."),
    (r"全部のマスターはターンの初めに山札の上から(?P<n>\d+)枚多く引く。",
     "Every Master draws {n} extra card{s_n} from the top of their Deck at the start of their turn."),
    (r"場に出たときに自分の山札の上から(?P<n>\d+)枚引く。\n召喚かハーモナイズに使う。",
     "When this Demon enters the field, draw {n} card{s_n} from the top of your Deck.\nApplies to a summon or a harmonize."),
    (r"このガネーシャが場からトラッシュに送られる時に、自分の手札から1枚捨てて所有者の手札に戻せる。",
     "When this Ganesha is put from the field into the Trash, "
     "you may discard 1 card from your hand to return it to its owner's hand."),
    (r"ハーモナイズしていた時は1枚だけ戻す。", "If it was harmonized, return only 1 card."),
    (r"気絶した時の得点は取られる。", "The points for its fainting are still taken."),
    (r"自分の山札の上から1枚めくって全部のマスターに見せる。",
     "Turn over the top card of your Deck and show it to every Master."),
    (r"それが魔源なら(?:ば)?手札に加える。", "If it is a Source, add it to your hand."),
    (r"自分の山札の上から(?P<n>\d+)枚めくって見る。", "Look at the top {n} card{s_n} of your Deck."),
    (r"相手マスター1人の山札の上から(?P<n>\d+)枚めくって見る。",
     "Look at the top {n} card{s_n} of 1 opposing Master's Deck."),
    (r"好きなマスター1人の山札の上から1枚めくって見る。", "Look at the top card of any 1 Master's Deck."),
    (r"好きなマスター1人の山札の上から(?P<n>\d+)枚めくって見る。",
     "Look at the top {n} card{s_n} of any 1 Master's Deck."),
    (r"その後好きな順番で戻す。", "Then put them back in any order."),
    (r"その後捨てるか元に戻す。", "Then discard it or put it back."),
    (r"自分の手札からマグネタイトか魔石を1枚多く場に出せる。",
     "You may play 1 extra Magnetite or Life Stone from your hand."),
    (r"魔力場から手札に戻して魔力〔白〕〔白〕を手に入れる。",
     "Return this from the Mana Field to your hand to gain 2 White mana."),
    (r"魔力場からトラッシュに送って魔力〔(?P<c>赤|青)〕〔白〕を手に入れる。",
     "Put this from the Mana Field into the Trash to gain 1 {c} and 1 White mana."),
    (r"自分の山札の上からトラッシュに送り、その数×10だけ好きな仲魔1体に" + A + r"のダメージを与える。",
     "Put any number of cards from the top of your Deck into the Trash, "
     "then deal {a} damage equal to that number ×10 to any 1 Demon."),
    (r"魔装した仲魔を横にして(?=好きな山札|好きなマスター1人の手札|自分の山札)", "Tap the equipped Demon to " + LC),
    (r"好きなマスター1人の山札の上から(?P<n>\d+)枚捨てる。",
     "Discard {n} card{s_n} from the top of any 1 Master's Deck."),
    (r"好きな山札の上から(?P<n>\d+)枚捨てる。", "Discard {n} card{s_n} from the top of any Deck."),
    (r"好きなマスター1人の手札を1枚捨てる。", "Discard 1 card from any 1 Master's hand."),
    (r"捨てるカードは手札を見ないで選べる。", "Choose the card without looking at the hand."),
    (r"(?P<n>\d+)点獲得する。", "Gain {n} point{s_n}."),
    (r"全部のマスターの得点を0にする。", "Set every Master's points to 0."),
    (r"自分のトラッシュから" + A + r"の仲魔(?P<n>\d+)枚を選び手札に戻す。",
     "Choose {n} {a} Demon{s_n} from your Trash and return them to your hand."),
    (r"戻す仲魔は(?P<n>\d+)枚より少なくても良い。", "You may return fewer than {n}."),
    (r"(?P<n>\d+)点以下の好きな仲魔1体を自分の陣地に置いて自分の仲魔とする。",
     "Put any 1 Demon worth {n} points or less on your side; it becomes your Demon."),
    (r"全部のマスターは山札の上から(?P<n>\d+)枚引く。",
     "Every Master draws {n} card{s_n} from the top of their Deck."),
    (r"自分の場の仲魔2体をトラッシュして手札から好きな仲魔1体を場に出せる。",
     "You may put 2 of your Demons on the field into the Trash to put any 1 Demon from your hand onto the field."),
    (r"自分の手札から好きなだけ捨てて、山札の上からその数だけ引く。",
     "Discard any number of cards from your hand, then draw that many cards from the top of your Deck."),
    (A + r"の仲魔に魔装する。", "Equip only to a {a} Demon."),
    # 能力的標頭
    (r"【結界" + A + r"】(?P=a)の攻撃、魔法、ダメージを無効にする。", "[Barrier: {a}] Nullify {a} attacks, Magic and damage."),
    (r"【必殺】", "[Finisher]"), (r"【交渉】", "[Negotiate]"), (r"【合体】", "[Fusion]"),
    # 傷害、氣絕
    (r"魔装した仲魔を横にして好きな仲魔1体に" + A + r"のダメージ(?P<n>\d+)点を与える。",
     "Tap the equipped Demon to deal {n} {a} damage to any 1 Demon."),
    (r"好きな仲魔1体に" + A + r"のダメージ(?P<n>\d+)点を与える。", "Deal {n} {a} damage to any 1 Demon."),
    (r"自分を含め全部の仲魔に" + A + r"のダメージ(?P<n>\d+)点を与える。", "Deal {n} {a} damage to all Demons, including your own."),
    (r"仲魔が気絶しても得点にはならない。", "Demons that faint from this score no points."),
    (r"好きな仲魔1体を" + A + r"のダメージで気絶させる。", "Make any 1 Demon faint with {a} damage."),
    (r"好きなマスター1人の仲魔全部を" + A + r"のダメージで気絶させる。", "Make all Demons of any 1 Master faint with {a} damage."),
    (r"好きなマスター1人の仲魔全部を気絶させる。", "Make all Demons of any 1 Master faint."),
    (r"自分の仲魔1体をトラッシュして好きな仲魔1体を気絶させる。", "Put 1 of your Demons into the Trash and make any 1 Demon faint."),
    (r"両方とも得点にはならない。", "Neither scores points."),
    (r"ただし得点にはならない。", "However, no points are scored."),
    (r"これは魔装した仲魔のマスターが使える。", "The Master of the equipped Demon can use this."),
    # 沉睡、橫置
    (r"好きなマスター1人の仲魔を全部眠らせる。", "Put all Demons of any 1 Master to sleep."),
    (r"好きな仲魔1体を眠らせる。", "Put any 1 Demon to sleep."),
    (r"\(眠りはカードを逆さにする\)", "(Asleep: turn the card upside down.)"),
    (r"攻撃された仲魔は眠る。", "The attacked Demon falls asleep."),
    (r"好きな仲魔1体を縦にする。", "Untap any 1 Demon."),
    (r"好きな仲魔1体を横にする。", "Tap any 1 Demon."),
    # 傷害標示
    (r"ダメージカウンターを(?P<n>\d+)つ乗せて、アタックを(?P<x>[+-]\d+)する。",
     "Put {n} damage counter{s_n} on this Demon to give it {x} Attack."),
    (r"好きな仲魔1体のダメージカウンターを全部取る。", "Remove all damage counters from any 1 Demon."),
    (r"好きな仲魔1体のダメージカウンターを(?P<n>\d+)つ取る。", "Remove {n} damage counter{s_n} from any 1 Demon."),
    (r"ダメージカウンターを全部取る。", "Remove all damage counters."),
    (r"取る数は1つでも良い。", "You may remove just 1 instead."),
    (r"このセイレーンにしか使えない。", "Can only be used on this Siren."),
    (r"このウィンディーネにしか使えない。", "Can only be used on this Undine."),
    (r"好きな仲魔1体のダメージカウンターをいくつでもこのプリンスに移す。",
     "Move any number of damage counters from any 1 Demon to this Prince."),
    (r"気絶させてはいけない。", "You must not make it faint."),
    (r"好きな仲魔1体のダメージカウンターを自分の仲魔1体に好きなだけ移す。",
     "Move as many damage counters as you like from any 1 Demon to 1 of your Demons."),
    # 攻擊力、HP
    (r"好きな仲魔1体のアタックを(?P<x>[+-]\d+)、HPを(?P<y>[+-]\d+)する。", "Give any 1 Demon {x} Attack and {y} HP."),
    (r"好きな仲魔1体のアタックを(?P<x>[+-]\d+)する。", "Give any 1 Demon {x} Attack."),
    (r"好きな仲魔1体のHPを(?P<y>[+-]\d+)する。", "Give any 1 Demon {y} HP."),
    (r"ターンの終わりにHPが元に戻って気絶しても得点にはならない。",
     "If it faints when its HP returns to normal at the end of the turn, no points are scored."),
    (r"相手が" + A + r"ならアタックを(?P<x>[+-]\d+)する。", "If the opposing Demon is {a}, this Demon gets {x} Attack."),
    (r"アタックを(?P<x>[+-]\d+)、HPを(?P<y>[+-]\d+)する。", "{x} Attack, {y} HP."),
    (r"アタックを(?P<x>[+-]\d+)する。", "{x} Attack."),
    (r"HPを(?P<y>[+-]\d+)する。", "{y} HP."),
    (r"自分を含め全部の仲魔 " + A + r"のアタックを\+(?P<n>\d+)して、全部の【結界(?P=a)】を無効にする。",
     "All {a} Demons, including your own, get +{n} Attack, and all [Barrier: {a}] are nullified."),
    # 戰鬥
    (r"相手のアタックで攻撃できる。", "This Demon can attack using the opposing Demon's Attack."),
    (r"反撃には使えない。", "Cannot be used when counterattacking."),
    (r"攻撃にしか使えない。", "Can only be used when attacking."),
    (r"1つのターンに何度でも使える。", "Can be used any number of times per turn."),
    (r"反撃されない。", "Cannot be counterattacked."),
    (r"相手ベンチの仲魔1体に攻撃できる。", "You may attack 1 Demon on the opponent's Bench."),
    (r"自分のベンチの仲魔1体が攻撃できる。", "1 Demon on your Bench may attack."),
    (r"この戦闘中に起こったダメージ、得点、必殺を全部無効にする。",
     "Nullify all damage, points and Finishers from this battle."),
    # 手牌、牌堆、墓地
    (r"好きなマスター1人の手札を全部捨てさせる。", "Make any 1 Master discard their whole hand."),
    (r"好きなマスター1人の手札を1枚捨てさせる。", "Make any 1 Master discard 1 card."),
    (r"\(捨てるカードは相手が選ぶ\)", "(The opponent chooses the card to discard.)"),
    (r"好きなマスター1人の手札を見ることができる。", "You may look at the hand of any 1 Master."),
    (r"自分の手札から好きなだけ捨てて、その枚数×10のダメージを好きな仲魔1体に与える。",
     "Discard any number of cards from your hand, then deal damage equal to that number ×10 to any 1 Demon."),
    (r"自分の手札を全部捨てて山札の上から(?P<n>\d+)枚引く。",
     "Discard your whole hand, then draw {n} card{s_n} from the top of your Deck."),
    (r"自分の手札から(?P<d>\d+)枚捨てて山札の上から(?P<n>\d+)枚引く。",
     "Discard {d} card{s_d} from your hand, then draw {n} card{s_n} from the top of your Deck."),
    (r"捨てるカードは(?P<n>\d+)枚必要。", "You must discard {n} card{s_n}."),
    (r"自分の山札の上から(?P<n>\d+)枚引く。", "Draw {n} card{s_n} from the top of your Deck."),
    (r"自分のトラッシュから『(?P<r>[^』]+)』の仲魔1体を選び手札に戻す。",
     "Choose 1 {r} Demon from your Trash and return it to your hand."),
    (r"自分のトラッシュから好きな仲魔1体を手札に戻す。", "Return any 1 Demon from your Trash to your hand."),
    (r"自分のトラッシュから好きな魔源を(?P<n>\d+)つ選び手札に加える。",
     "Choose {n} Source{s_n} from your Trash and add them to your hand."),
    (r"1つでもかまわない。", "You may choose just 1."),
    # 魔源、魔裝
    (r"自分を含め全部の(?P<w>魔源|魔装|マグネタイト|魔石)をトラッシュに送る。",
     "Put all {wp} into the Trash, including your own."),
    (r"好きな魔源1つを破壊する。", "Destroy any 1 Source."),
    (r"好きな(?P<w>マグネタイト|魔石|魔装|マッカ)1つをトラッシュに送る。", "Put any 1 {w} into the Trash."),
    (r"好きな魔装1つをカード所有者の手札に戻す。", "Return any 1 Equip to its owner's hand."),
    (r"好きな仲魔1体をカード所有者の手札に戻す。", "Return any 1 Demon to its owner's hand."),
    (r"自分の仲魔1体をカード所有者の手札に戻す。", "Return 1 of your Demons to its owner's hand."),
    (r"好きなマスター1人の、ベンチとバトルサークルの仲魔を入れ替える。",
     "Swap the Demons in the Bench and the Battle Circle of any 1 Master."),
    # 交涉、合體
    (r"好きな仲魔1体を自分の陣地に置いて自分の仲魔とする。", "Put any 1 Demon on your side; it becomes your Demon."),
    (r"\(トラッシュに送る時やゲーム終了後にカードは所有者に返す\)",
     "(When it is put into the Trash, or after the game, return the card to its owner.)"),
    (r"自分の場の仲魔(?P<k>\d or \d)体をトラッシュして手札から仲魔1体を場に出せる。",
     "You may put {k} of your Demons on the field into the Trash to put 1 Demon from your hand onto the field."),
    (r"トラッシュした仲魔の「召喚コストの合計」と「数」を足し、それ以下の召喚コストの仲魔を選ぶ。",
     "Add the total summon cost of the trashed Demons to their number, "
     "and choose a Demon whose summon cost is that sum or less."),
    (r"魔力の種類は何でも良い。", "Any color of mana counts."),
    (r"ハーモナイズされた仲魔の召喚コストは1体だけ数える。",
     "For a harmonized Demon, count the summon cost of only 1 card."),
    (r"トラッシュした仲魔は得点にならない。", "The trashed Demons score no points."),
    (r"自分のトラッシュにある、好きな仲魔1体に魔装して場に出す。",
     "Equip this to any 1 Demon in your Trash and put that Demon onto the field."),
    (r"魔装を外された時は仲魔をトラッシュに戻すが、得点にはならない。",
     "When this Equip is removed, the Demon returns to the Trash, but no points are scored."),
    (r"ターンの初めに縦にできない。", "Cannot be untapped at the start of the turn."),
    (r"攻撃に参加できない。", "Cannot take part in attacks."),
    # 封魔
    (r"攻撃に対し自分の手札からHPを(?P<y>[+-]\d+)した仲魔1体を出して応戦する。",
     "When attacked, put 1 Demon from your hand onto the field with {y} HP to intercept."),
    (r"出した仲魔が気絶しなくてもターンの終わりにトラッシュに送る。",
     "Put that Demon into the Trash at the end of the turn even if it did not faint."),
    (r"この場合は得点にはならない。", "In this case, no points are scored."),
    (r"自分の場に仲魔が3体出ていてもこの封魔は使える。", "This Seal can be used even if you have 3 Demons on the field."),
    (r"今出された魔源をトラッシュに送る。", "Put the Source just played into the Trash."),
    (r"今出された仲魔1体をトラッシュに送る。", "Put the 1 Demon just played into the Trash."),
    (r"得点にはならない。", "No points are scored."),
    (r"召喚かハーモナイズに使う。", "Use this against a summon or a harmonize."),
    (r"今出された降魔を無効にする。", "Nullify the Spell just used."),
    # 魔力
    (r"魔力場からトラッシュに送って魔力((?:〔白〕)+)を手に入れる。",
     "Put this from the Mana Field into the Trash to gain {w3} White mana."),
    (r"魔力場の上から下に移動して魔力〔(?P<c>赤|青)〕を手に入れる。",
     "Move this from the Upper to the Lower Mana Field to gain 1 {c} mana."),
    (r"魔力〔(?P<c>赤|青)〕を手に入れる。", "Gain 1 {c} mana."),
]


def _fill(template: str, m: re.Match) -> str:
    g = {k: v for k, v in m.groupdict().items() if v is not None}
    values = dict(g)
    if "a" in g:
        values["a"] = ATTR[g["a"]]
    if "b" in g:
        values["b"] = ATTR[g["b"]]
    if "r" in g:
        values["r"] = RACE[g["r"]]
    if "c" in g:
        values["c"] = COLOR[g["c"]]
    if "k" in g:
        values["k"] = RANK.get(g["k"], g["k"])
    if "w" in g:
        values["w"], values["wp"] = THINGS[g["w"]]
    if m.groups() and m.group(1) and "〔白〕" in m.group(1):
        values["w3"] = str(m.group(1).count("〔白〕"))
    for key, value in g.items():
        values[f"s_{key}"] = "" if value == "1" else "s"
    return template.format(**values)


def _dice_list(m: re.Match) -> str:
    nums = m.group(0).split("、")
    return ", ".join(nums[:-1]) + " or " + nums[-1]


def translate(text: str, magic_en: str | None) -> str:
    """把一張卡的 effect_ja 譯成英文;magic_en 是這張卡的英文魔法名。沒譯到時 ValueError。"""
    out = text.translate(WIDE).replace("ＨＰ", "HP")
    out = re.sub(r"\d(?:、\d)+", _dice_list, out)
    if magic_en:
        out = re.sub(r"【魔法】[^\n]+", lambda _: f"[Magic] {magic_en}", out, count=1)
    for pattern, template in RULES:
        out = re.sub(pattern, lambda m, t=template: _fill(t, m), out)
    out = re.sub(LC + r"(.)", lambda m: m.group(1).lower(), out)
    out = re.sub(r"\.(?=[A-Z(\[])", ". ", out)       # 日文句子之間沒有空白
    if NON_LATIN.search(out):
        raise ValueError(f"還有沒譯到的文字:{out!r}")
    return out


def build() -> tuple[Path, dict]:
    cards = json.loads(PATH.read_text(encoding="utf-8"))
    names = json.loads(NAMES.read_text(encoding="utf-8"))
    by_ja = {card["name_ja"]: names[card["id"]] for card in cards}
    out = {}
    for card in sorted(cards, key=lambda c: c["id"]):
        ability = card.get("ability") or {}
        magic = ability.get("name") if ability.get("kind") == "magic" else None
        magic_en = (by_ja.get(magic) or MAGIC[magic]) if magic else None
        try:
            effect = translate(card["effect_ja"], magic_en) if card["effect_ja"] else ""
        except ValueError as e:
            raise ValueError(f"{card['id']}:{e}") from None
        out[card["id"]] = {"name": names[card["id"]], "effect": effect, "magic": magic_en,
                           "race": RACE[card["race"]] if card.get("race") else None}
    return OUT, out


def main() -> None:
    path, out = build()
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"已寫出 {len(out)} 張卡的英文文字到 {path.name}", file=sys.stderr)


if __name__ == "__main__":
    main()
