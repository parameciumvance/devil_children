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
    """場上的仲魔。`stack[0]` 是最先召喚的那張,uid 與它相同;調和疊上的卡依序接在後面。"""
    uid: int
    stack: list[int]
    damage: int = 0
    status: str = READY
    equips: list[int] = field(default_factory=list)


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
    pending: object | None = None       # 效果系統的中途決策(本版尚未使用)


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
        base = sum(self.card(u).attack for u in d.stack)
        mods = sum(self.card(u).attack_mod or 0 for u in d.equips)
        return max(0, base + mods)

    def hp_of(self, d: Demon) -> int:
        base = sum(self.card(u).hp for u in d.stack)
        return base + sum(self.card(u).hp_mod or 0 for u in d.equips)

    def score_of(self, d: Demon) -> int:
        return sum(self.card(u).score for u in d.stack)

    def attribute_of(self, d: Demon) -> str:
        return self.card(d.uid).attribute

    def barrier_of(self, d: Demon) -> str | None:
        ability = self.card(d.uid).ability
        return ability.barrier_attribute if ability and ability.kind == "barrier" else None

    def find_demon(self, uid: int) -> tuple[int, Demon] | None:
        """回傳 (控制者, 仲魔);uid 是場上仲魔的 uid。"""
        for p, ps in enumerate(self.state.players):
            for d in ps.demons():
                if d.uid == uid:
                    return p, d
        return None
