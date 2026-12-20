"""NPC 試跑用的對局複本。"""
from __future__ import annotations

import copy
import random

from ..engine import Game
from ..engine import engine as _engine
from ..engine.state import Demon, GameState, PlayerState


def _demon(d: Demon) -> Demon:
    return Demon(uid=d.uid, stack=list(d.stack), damage=d.damage, status=d.status, equips=list(d.equips),
                 mods=[dict(m) for m in d.mods], temp=d.temp)


def _player(ps: PlayerState) -> PlayerState:
    return PlayerState(deck=list(ps.deck), hand=list(ps.hand), trash=list(ps.trash), mana_up=list(ps.mana_up),
                       mana_down=list(ps.mana_down), battle=_demon(ps.battle) if ps.battle else None,
                       bench=[_demon(d) for d in ps.bench], seal=ps.seal, score=ps.score,
                       source_placed=ps.source_placed, pool=dict(ps.pool), extra_sources=ps.extra_sources)


def clone(game: Game, rng: random.Random) -> Game:
    """複製對局供試跑:牌堆重新洗過(NPC 不知道順序)、骰子用另一個亂數、不保留指定的骰子點數。"""
    st = game.state
    new_rng = random.Random(rng.random())
    players = [_player(ps) for ps in st.players]
    # 戰鬥前的盤面(スモークボム會還原成它)也要複製,牌堆一樣重新洗過
    snapshot = [_player(ps) for ps in st.battle_snapshot] if st.battle_snapshot is not None else None
    for ps in players + (snapshot or []):
        new_rng.shuffle(ps.deck)
    state = GameState(players=players, first_player=st.first_player, turn=st.turn, turn_player=st.turn_player,
                      phase=st.phase, must_place_source=st.must_place_source, winner=st.winner,
                      win_reason=st.win_reason, stack=copy.deepcopy(st.stack), pending=copy.deepcopy(st.pending),
                      lands=list(st.lands), dice_queue=[], battle_snapshot=snapshot, defer_win=st.defer_win,
                      seal_ask_always=st.seal_ask_always, departed=[dict(x) for x in st.departed],
                      dice=dict(st.dice) if st.dice else None)
    return Game(state=state, cards=game.cards, db=game.db, rng=new_rng, log=[])


def apply(sim: Game, cmd: dict) -> list[dict]:
    """在複本上執行指令(不做失敗還原:複本用完就丟)。"""
    batch: list[dict] = []
    _engine._submit(sim, batch, cmd)
    return batch
