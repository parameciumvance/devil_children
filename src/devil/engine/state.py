"""對局狀態。引擎狀態是全知的;對各玩家隱藏的資訊由 battle-api 視角化。"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from ..cards import CardDef

MAIN = "main"
GAME_OVER = "game_over"

READY = "ready"
TAPPED = "tapped"
ASLEEP = "asleep"

WIN_SCORE = 20
HAND_SIZE = 7
FIELD_LIMIT = 3
BENCH_LIMIT = 2
STACK_LIMIT = 3


@dataclass(frozen=True)
class CardInst:
    uid: int
    card_id: str
    owner: int


@dataclass
class Demon:
    """場上的仲魔。`stack[0]` 是最先召喚的那張,uid 與它相同;調和疊上的卡依序接在後面,`stack[-1]` 是最上面。"""
    uid: int
    stack: list[int]
    damage: int = 0
    status: str = READY
    equips: list[int] = field(default_factory=list)
    mods: list[dict] = field(default_factory=list)     # 暫時的變化:{attack, hp, guard, first_strike, until: turn | battle}
    temp: bool = False                                  # 以デビライザー應戰的仲魔:回合結束時送墓地


@dataclass
class PlayerState:
    deck: list[int] = field(default_factory=list)      # [0] 是最上面
    hand: list[int] = field(default_factory=list)
    trash: list[int] = field(default_factory=list)
    mana_up: list[int] = field(default_factory=list)
    mana_down: list[int] = field(default_factory=list)
    battle: Demon | None = None
    bench: list[Demon] = field(default_factory=list)
    seal: int | None = None
    score: int = 0
    source_placed: bool = False
    pool: dict = field(default_factory=lambda: {"red": 0, "blue": 0, "white": 0})    # 魔法或 draw_mana 得到、還沒用掉的魔力
    extra_sources: int = 0              # 這回合還能多放幾張マグネタイト或魔石(金のリンゴパイ)

    def demons(self) -> list[Demon]:
        return ([self.battle] if self.battle else []) + list(self.bench)


@dataclass
class GameState:
    players: list[PlayerState]
    first_player: int = 0
    turn: int = 0
    turn_player: int = 0
    phase: str = MAIN
    must_place_source: bool = False     # 先攻首回合:放置魔源之前不能做其他事
    winner: int | None = None
    win_reason: str | None = None
    stack: list[dict] = field(default_factory=list)    # 結算中的框架(最後一個是目前正在結算的)
    pending: dict | None = None         # 等待某位玩家回答的選擇(見 game-engine design)
    lands: list[str] = field(default_factory=list)     # 本回合生效的「ランド」屬性(可重複)
    dice_queue: list[int] = field(default_factory=list)    # 指定接下來的骰子點數(測試與金手指用)
    battle_snapshot: list | None = None     # 本回合的戰鬥開始結算前雙方的盤面(スモークボム回溯用)
    defer_win: bool = False             # 戰鬥到回合結束前的回應時機為止,得點達標先不判勝負
    departed: list[dict] = field(default_factory=list)     # 離場時有效果、還沒問控制者的仲魔(ガネーシャ)
    dice: dict | None = None            # 剛擲出、還在等回應的骰子:{player, by, value}(マモンの要求會改寫 value)
    seal_ask_always: bool = False       # 線上房:蓋著的卡在這個時機沒有合法用法也詢問(見 game-engine design)


@dataclass
class Game:
    state: GameState
    cards: dict[int, CardInst]
    db: dict[str, CardDef]
    rng: random.Random
    log: list[dict] = field(default_factory=list)

    def card(self, uid: int) -> CardDef:
        return self.db[self.cards[uid].card_id]

    def owner(self, uid: int) -> int:
        return self.cards[uid].owner

    def emit(self, batch: list[dict], type_: str, **data) -> None:
        batch.append({"type": type_, **data})

    # ------------------------------------------------------------ 仲魔的數值

    def attack_of(self, d: Demon) -> int:
        """攻擊力不會是負的:依魔裝、加減值的先後逐一加減,每一步最低 0(官方 Q&A)。"""
        value = self._worn_stats(d)[0]
        for m in d.mods:
            value = max(0, value + m.get("attack", 0))
        return value + 20 * self.state.lands.count(self.attribute_of(d))

    def hp_of(self, d: Demon) -> int:
        return self._worn_stats(d)[1] + sum(m.get("hp", 0) for m in d.mods)

    def _worn_stats(self, d: Demon) -> tuple[int, int]:
        """疊放的卡加上魔裝的 (攻擊力, HP)。裝著奇數張死者の天秤時互換;回合內的加減值、必殺、ランド在互換之後才加。"""
        from .effects.registry import SWAP_EQUIPS
        attack = sum(self.card(u).attack for u in d.stack)
        for u in d.equips:
            attack = max(0, attack + (self.card(u).attack_mod or 0))
        hp = sum(self.card(u).hp for u in d.stack) + sum(self.card(u).hp_mod or 0 for u in d.equips)
        if sum(self.cards[u].card_id in SWAP_EQUIPS for u in d.equips) % 2:
            return max(0, hp), attack
        return attack, hp

    def score_of(self, d: Demon) -> int:
        return sum(self.card(u).score for u in d.stack)

    def face(self, d: Demon) -> CardDef:
        """調和的仲魔的屬性、種族、召喚費用、特殊能力只看最上面(最後疊上)的那張(官方 FAQ,2003)。"""
        return self.card(d.stack[-1])

    def attribute_of(self, d: Demon) -> str:
        return self.face(d).attribute

    def barriers_of(self, d: Demon) -> frozenset[str]:
        """目前生效的結界屬性:自己的【結界】加上魔裝給的,扣掉被「ランド」無效的。"""
        from .effects.registry import EQUIP_BARRIERS
        ability = self.face(d).ability
        own = {ability.barrier_attribute} if ability is not None and ability.kind == "barrier" else set()
        worn = {EQUIP_BARRIERS.get(self.cards[u].card_id) for u in d.equips}
        return frozenset((own | worn) - {None} - set(self.state.lands))

    def guarded(self, d: Demon) -> bool:
        """這回合不受傷害(ホーリーバリア)。"""
        return any(m.get("guard") for m in d.mods)

    def damage_block(self, d: Demon, attribute: str | None, seal: bool = False) -> dict | None:
        """擋下這個傷害(包括「以傷害使氣絕」)的原因,沒有擋下時是 None。
        不是傷害的效果(送墓、沉睡、沒寫「ダメージ」的氣絕)不要用這個判斷。"""
        from .effects.registry import SEAL_PROOF
        if attribute in self.barriers_of(d):
            return {"barrier": attribute}
        if self.guarded(d):
            return {"reason": "guard"}
        if seal and self.face(d).id in SEAL_PROOF:
            return {"reason": "seal_proof"}
        return None

    def roll(self, batch: list[dict], player: int, by: int, **extra) -> int:
        """擲一顆骰子(1–6)並發出 dice_rolled。"""
        st = self.state
        value = st.dice_queue.pop(0) if st.dice_queue else self.rng.randint(1, 6)
        self.emit(batch, "dice_rolled", player=player, value=value, by=by, **extra)
        return value

    def find_demon(self, uid: int) -> tuple[int, Demon] | None:
        """回傳 (控制者, 仲魔);uid 是場上仲魔的 uid。"""
        for p, ps in enumerate(self.state.players):
            for d in ps.demons():
                if d.uid == uid:
                    return p, d
        return None
