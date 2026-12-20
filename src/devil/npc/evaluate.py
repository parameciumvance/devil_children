"""盤面評估:從 me 的角度,數字越大越好。只用雙方都看得到的資訊(對手的手牌、雙方的牌堆只看張數)。"""
from __future__ import annotations

from ..engine import Demon, Game

WIN = 1_000_000.0
SCORE = 100.0           # 每 1 點得點
CARD = 4.0              # 每張手牌
SOURCE = 6.0            # 每張魔源(上 + 下魔力場)
SEAL = 3.0              # 蓋著的封魔
DECK_LOW = 10           # 牌堆少於這個張數時開始扣分
DECK = 2.0              # 每少 1 張
DECK_EMPTY = 60.0       # 牌堆是空的:下次抽牌就輸(遠小於 WIN:還來得及先贏)


def demon_value(game: Game, d: Demon, in_battle: bool) -> float:
    left = max(0, game.hp_of(d) - d.damage)
    value = 3.0 + 0.2 * game.attack_of(d) + 0.2 * left
    if d.status == "asleep":
        value -= 3.0
    elif d.status == "tapped":
        value -= 1.0
    if d.temp:
        value *= 0.2            # 回合結束就離場
    return value + (1.0 if in_battle else 0.0)


def deck_penalty(left: int) -> float:
    """牌堆剩 left 張的扣分:抽完就輸,越接近扣越多。"""
    return DECK * max(0, DECK_LOW - left) + (DECK_EMPTY if left == 0 else 0.0)


def _side(game: Game, p: int) -> float:
    ps = game.state.players[p]
    value = SCORE * ps.score + CARD * len(ps.hand) + SOURCE * (len(ps.mana_up) + len(ps.mana_down))
    value += SEAL if ps.seal is not None else 0.0
    value -= deck_penalty(len(ps.deck))
    if ps.battle:
        value += demon_value(game, ps.battle, True)
    return value + sum(demon_value(game, d, False) for d in ps.bench)


def evaluate(game: Game, me: int) -> float:
    st = game.state
    if st.phase == "game_over":
        return WIN if st.winner == me else -WIN
    return _side(game, me) - _side(game, 1 - me)
