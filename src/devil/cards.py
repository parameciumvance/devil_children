"""卡片資料(`data/cards.json`)與預組(`data/decks/*.json`)的載入與驗證。"""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

TYPES = {"demon", "spell", "equip", "seal", "source"}
ATTRIBUTES = {"holy", "dark", "heat", "wind", "water"}
ABILITY_KINDS = {"magic", "finisher", "barrier"}
SETS = ("goumaden", "maohfuin")      # 收錄產品的代號;顯示名稱與產品圖在前端
COLORS = ("red", "blue", "white")
MIN_DECK_SIZE = 40
MAX_COPIES = 4


class CardDataError(ValueError):
    """卡片或預組資料不合法。"""


@dataclass(frozen=True)
class Mana:
    red: int = 0
    blue: int = 0
    white: int = 0

    @property
    def total(self) -> int:
        return self.red + self.blue + self.white


@dataclass(frozen=True)
class Ability:
    kind: str
    name: str | None
    barrier_attribute: str | None
    cost: Mana


@dataclass(frozen=True)
class CardDef:
    id: str
    name_ja: str
    type: str
    attribute: str | None
    race: str | None
    cost: Mana
    attack: int | None
    hp: int | None
    score: int | None
    attack_mod: int | None
    hp_mod: int | None
    ability: Ability | None
    source_gain: Mana | None
    effect_ja: str
    verified: bool
    verified_basis: str | None = None   # image:讀不準的欄位由人對照卡圖確認;official:沒有讀不準的欄位,與官方卡表一致
    sets: tuple[str, ...] = ()          # 收錄產品的代號(SETS)


@dataclass(frozen=True)
class Deck:
    id: str
    name: str
    cards: tuple[tuple[str, int], ...]
    order: int = 0          # 預組在選單中的順序(由小到大);自訂牌組不用

    def card_ids(self) -> list[str]:
        """展開成逐張卡號的清單(依定義順序)。"""
        return [cid for cid, n in self.cards for _ in range(n)]


def _mana(raw: object, where: str) -> Mana:
    if not isinstance(raw, dict) or set(raw) != set(COLORS):
        raise CardDataError(f"{where}: 費用必須是 {{red, blue, white}}")
    for color in COLORS:
        if not isinstance(raw[color], int) or raw[color] < 0:
            raise CardDataError(f"{where}: {color} 必須是非負整數")
    return Mana(**raw)


def _card(raw: dict) -> CardDef:
    cid = raw.get("id", "?")
    t = raw.get("type")
    if t not in TYPES:
        raise CardDataError(f"{cid}: 不合法的類型 {t!r}")
    attr = raw.get("attribute")
    if attr is not None and attr not in ATTRIBUTES:
        raise CardDataError(f"{cid}: 不合法的屬性 {attr!r}")
    cost = _mana(raw.get("cost"), f"{cid}.cost")

    def need(field: str, present: bool) -> None:
        value = raw.get(field)
        if present and not isinstance(value, int):
            raise CardDataError(f"{cid}: {t} 卡必須有整數 {field}")
        if not present and value is not None:
            raise CardDataError(f"{cid}: {t} 卡的 {field} 必須是 null")

    for f in ("attack", "hp", "score"):
        need(f, t == "demon")
    if t != "equip":
        need("attack_mod", False)
        need("hp_mod", False)
    if t == "demon" and attr is None:
        raise CardDataError(f"{cid}: 仲魔必須有屬性")
    if t != "demon" and raw.get("race") is not None:
        raise CardDataError(f"{cid}: 只有仲魔有種族")
    if t in ("seal", "source") and cost.total:
        raise CardDataError(f"{cid}: {t} 卡沒有費用")

    ability = None
    if raw.get("ability") is not None:
        if t != "demon":
            raise CardDataError(f"{cid}: 只有仲魔有特殊能力")
        a = raw["ability"]
        if a.get("kind") not in ABILITY_KINDS:
            raise CardDataError(f"{cid}: 不合法的特殊能力 {a.get('kind')!r}")
        battr = a.get("barrier_attribute")
        if (a["kind"] == "barrier") != (battr in ATTRIBUTES):
            raise CardDataError(f"{cid}: 結界必須且只有結界有 barrier_attribute")
        ability = Ability(a["kind"], a.get("name"), battr, _mana(a.get("cost"), f"{cid}.ability.cost"))

    gain = None
    if t == "source":
        gain = _mana(raw.get("source_gain"), f"{cid}.source_gain")
        if not gain.total:
            raise CardDataError(f"{cid}: 魔源必須產生魔力")
    elif raw.get("source_gain") is not None:
        raise CardDataError(f"{cid}: 只有魔源有 source_gain")

    basis = raw.get("verified_basis")
    if basis not in (None, "image", "official"):
        raise CardDataError(f"{cid}: verified_basis 須為 image、official 或 null")
    if bool(raw["verified"]) != (basis is not None):
        raise CardDataError(f"{cid}: verified 為 true 時必須有 verified_basis,為 false 時必須是 null")

    sets = raw.get("sets")
    if not isinstance(sets, list) or not sets or len(set(sets)) != len(sets) or not set(sets) <= set(SETS):
        raise CardDataError(f"{cid}: sets 必須是不重複的產品代號清單,且至少一個")

    return CardDef(
        id=cid, name_ja=raw["name_ja"], type=t, attribute=attr,
        race=raw.get("race"), cost=cost, attack=raw.get("attack"), hp=raw.get("hp"),
        score=raw.get("score"), attack_mod=raw.get("attack_mod"), hp_mod=raw.get("hp_mod"),
        ability=ability, source_gain=gain, effect_ja=raw["effect_ja"],
        verified=bool(raw["verified"]), verified_basis=basis, sets=tuple(sets),
    )


def parse_cards(raw: list[dict]) -> dict[str, CardDef]:
    cards: dict[str, CardDef] = {}
    for item in raw:
        try:
            card = _card(item)
        except KeyError as exc:
            raise CardDataError(f"{item.get('id', '?')}: 缺少欄位 {exc}") from None
        if card.id in cards:
            raise CardDataError(f"{card.id}: 卡號重複")
        cards[card.id] = card
    return cards


@cache
def load_cards(path: Path = DATA_DIR / "cards.json") -> dict[str, CardDef]:
    return parse_cards(json.loads(path.read_text(encoding="utf-8")))


LANG_RE = re.compile(r"[a-z]{2}(?:-[A-Z]{2})?")


@cache
def load_card_text(lang: str, directory: Path = DATA_DIR) -> dict[str, dict]:
    """顯示用的卡片文字 `data/cards.<lang>.json`:卡號 → {name, effect, magic, race}。只供閱讀,實作以日文卡面為準。"""
    path = directory / f"cards.{lang}.json"
    if not LANG_RE.fullmatch(lang) or not path.is_file():
        raise CardDataError(f"沒有 {lang} 的卡片文字")
    return json.loads(path.read_text(encoding="utf-8"))


_PROBLEM_TEXT = {           # 伺服器端的說明(繁中):只在前端沒有翻譯時顯示
    "deck.unknown_card": "{card}: 不存在的卡",
    "deck.bad_count": "{card}: 張數必須是正整數",
    "deck.too_many_copies": "{name_ja}: {count} 張,同名卡最多 {max} 張",
    "deck.too_few": "共 {total} 張,至少要 {min} 張",
}


def problem_message(problem: dict) -> str:
    return _PROBLEM_TEXT[problem["key"]].format(**problem["params"])


def validate_deck(deck: Deck, cards: dict[str, CardDef]) -> list[dict]:
    """回傳違反構築規則的問題 [{key, params}](說明由前端依 key 組成);合法時為空清單。"""
    problems: list[dict] = []
    counts: Counter[str] = Counter()
    for cid, n in deck.cards:
        counts[cid] += n
    by_name: Counter[str] = Counter()
    for cid, n in counts.items():
        if cid not in cards:
            problems.append({"key": "deck.unknown_card", "params": {"card": cid}})
        elif n < 1:
            problems.append({"key": "deck.bad_count", "params": {"card": cid}})
        elif cards[cid].type != "source":
            by_name[cards[cid].name_ja] += n            # 同名卡(之後不同卡號的再版也算同一種)
    for name, n in by_name.items():
        if n > MAX_COPIES:
            problems.append({"key": "deck.too_many_copies", "params": {"name_ja": name, "count": n, "max": MAX_COPIES}})
    total = sum(n for n in counts.values() if n > 0)
    if total < MIN_DECK_SIZE:
        problems.append({"key": "deck.too_few", "params": {"total": total, "min": MIN_DECK_SIZE}})
    return problems


@cache
def load_decks(directory: Path = DATA_DIR / "decks") -> dict[str, Deck]:
    cards = load_cards()
    decks: dict[str, Deck] = {}
    raws = [json.loads(f.read_text(encoding="utf-8")) | {"_file": f} for f in sorted(directory.glob("*.json"))]
    for raw in sorted(raws, key=lambda r: (r["order"], r["_file"].name)):     # 依 order 排列,同序時依檔名
        file = raw["_file"]
        deck = Deck(raw["id"], raw["name"], tuple((c["id"], c["count"]) for c in raw["cards"]), raw["order"])
        problems = validate_deck(deck, cards)
        if problems:
            raise CardDataError(f"預組 {file.name} 不合法:" + ";".join(map(problem_message, problems)))
        decks[deck.id] = deck
    return decks
