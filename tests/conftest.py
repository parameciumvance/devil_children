"""引擎測試的盤面工具:從空場開始,把指定的卡直接放進指定區域。"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from devil.cards import load_decks
from devil.engine import Demon, Game, IllegalCommand, new_game, submit
from devil.engine.state import CardInst

# 測試固定用的兩副牌組(以前的入門組),不隨正式的預組調整而變
TEST_DECKS = load_decks(Path(__file__).parent / "decks")
RED, BLUE, COIN = "FD-162", "FD-163", "FD-161"


class Board:
    def __init__(self, game: Game):
        self.g = game

    @property
    def st(self):
        return self.g.state

    def p(self, i: int):
        return self.g.state.players[i]

    def new(self, player: int, card_id: str) -> int:
        uid = max(self.g.cards) + 1
        self.g.cards[uid] = CardInst(uid, card_id, player)
        return uid

    def hand(self, player: int, card_id: str) -> int:
        uid = self.new(player, card_id)
        self.p(player).hand.append(uid)
        return uid

    def mana(self, player: int, *card_ids: str, down: bool = False) -> list[int]:
        uids = [self.new(player, c) for c in card_ids]
        (self.p(player).mana_down if down else self.p(player).mana_up).extend(uids)
        return uids

    def demon(self, player: int, card_id: str, zone: str = "battle", *, extra: int = 0, **kw) -> Demon:
        uid = self.new(player, card_id)
        d = Demon(uid=uid, stack=[uid] + [self.new(player, card_id) for _ in range(extra)], **kw)
        if zone == "battle":
            self.p(player).battle = d
        else:
            self.p(player).bench.append(d)
        return d

    def d(self, uid: int) -> Demon:
        """場上 uid 的仲魔(指令被拒絕後狀態會還原成複本,先前拿到的物件要重新取)。"""
        return self.g.find_demon(uid)[1]

    def trash(self, player: int, card_id: str) -> int:
        uid = self.new(player, card_id)
        self.p(player).trash.append(uid)
        return uid

    def seal(self, player: int, card_id: str) -> int:
        uid = self.new(player, card_id)
        self.p(player).seal = uid
        return uid

    def dice(self, *values: int) -> None:
        """指定接下來的擲骰點數。"""
        self.st.dice_queue.extend(values)

    @property
    def pending(self):
        return self.st.pending

    def choose(self, **fields) -> list[dict]:
        """由被等待的玩家回答目前的選擇。"""
        return submit(self.g, {"type": "choose", "player": self.st.pending["player"], **fields})

    def do(self, **cmd) -> list[dict]:
        cmd.setdefault("player", self.st.turn_player)
        return submit(self.g, cmd)

    def late(self, **cmd) -> list[dict]:
        """先擲骰的效果:使用時不指定對象,擲骰之後(需要選的時候)才以 target / target_player 回答。"""
        from devil.engine.effects import MAGIC, SPELLS
        table, uid = (SPELLS, cmd["card"]) if cmd["type"] == "cast_spell" else (MAGIC, cmd["demon"])
        if not table[self.g.cards[uid].card_id].late_target:
            return self.do(**cmd)
        picks = {k: cmd.pop(k) for k in ("target", "target_player") if k in cmd}
        events = self.do(**cmd)
        if self.pending is not None and self.pending.get("reason") == "effect_target":
            events = events + self.choose(**picks)
        return events

    def reject(self, code: str, **cmd) -> None:
        before = copy.deepcopy(self.g.state)
        with pytest.raises(IllegalCommand) as exc:
            self.do(**cmd)
        assert exc.value.code == code
        assert self.g.state == before


def types(events: list[dict]) -> list[str]:
    return [e["type"] for e in events]


@pytest.fixture
def decks():
    d = TEST_DECKS
    return d["trial-heat"].card_ids(), d["trial-water-wind"].card_ids()


@pytest.fixture
def board(decks) -> Board:
    """玩家 0 的第 3 回合,雙方手牌、魔力場、場面都清空,牌堆保留。"""
    g = new_game(decks, seed=1, first_player=0)
    st = g.state
    st.turn, st.turn_player, st.must_place_source = 3, 0, False
    for ps in st.players:
        ps.hand.clear()
        ps.mana_up.clear()
        ps.mana_down.clear()
        ps.source_placed = False
    return Board(g)
