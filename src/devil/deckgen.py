"""隨機生成牌組(deck-builder「隨機生成牌組」;比例見 random-deck 的 design D2,取自預組的平均)。"""
import random
from collections import Counter

from devil.cards import CardDef

# (類型, 召喚費用合計的範圍, 張數);仲魔依費用分段
SLOTS = [
    ("demon", (1, 2), 7),
    ("demon", (3, 4), 6),
    ("demon", (5, 99), 3),
    ("spell", None, 6),
    ("equip", None, 3),
    ("seal", None, 1),
]
GEMS = 13              # 紅 / 藍寶石合計;另有金幣 1 張
GEM_MIN, GEM_MAX = 3, GEMS - 3


def _source_ids(cards: dict[str, CardDef]) -> tuple[str, str, str]:
    """(紅寶石, 藍寶石, 金幣) 的卡號,依卡號取第一張。"""
    red = blue = coin = None
    for cid in sorted(cards):
        card = cards[cid]
        if card.type != "source":
            continue
        gain = card.source_gain
        if gain.red:
            red = red or cid
        elif gain.blue:
            blue = blue or cid
        else:
            coin = coin or cid
    return red, blue, coin


def generate_deck(rng: random.Random, cards: dict[str, CardDef]) -> list[tuple[str, int]]:
    """回傳一副 40 張的合法牌組 [(卡號, 張數)],依卡號排序。"""
    picked: Counter[str] = Counter()
    names: set[str] = set()
    for type_, costs, size in SLOTS:
        pool = sorted(cid for cid, c in cards.items()
                      if c.type == type_ and (costs is None or costs[0] <= c.cost.total <= costs[1]))
        rng.shuffle(pool)
        left = size
        for cid in pool:
            if not left:
                break
            if cards[cid].name_ja in names:          # 同名只選一種卡號
                continue
            n = min(left, rng.choice((1, 2)))
            picked[cid] = n
            names.add(cards[cid].name_ja)
            left -= n
        if left:
            raise ValueError(f"{type_} {costs} 的卡不夠生成牌組")
    red_cost = sum(cards[cid].cost.red * n for cid, n in picked.items())
    blue_cost = sum(cards[cid].cost.blue * n for cid, n in picked.items())
    reds = round(GEMS * red_cost / (red_cost + blue_cost)) if red_cost + blue_cost else GEMS // 2 + 1
    reds = min(GEM_MAX, max(GEM_MIN, reds))
    red, blue, coin = _source_ids(cards)
    picked[red] += reds
    picked[blue] += GEMS - reds
    picked[coin] += 1
    return sorted(picked.items())
