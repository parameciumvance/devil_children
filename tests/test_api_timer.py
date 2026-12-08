"""turn-timer-and-absence:線上房的計時、逾時代打、對手沒有回應的判定與處理。

時間用假的時鐘(rooms.clock),檢查由測試自己呼叫 tick,不靠真的等待。"""
import random

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from devil.api import app as app_module
from devil.api import rooms
from devil.api.app import app, store
from devil.api.autoplay import default_command
from devil.cards import load_decks
from devil.engine import awaited_player, legal_commands, new_game, submit

HEAT, WATER = "trial-heat", "trial-water-wind"
DECKS = tuple(load_decks()[d].card_ids() for d in (HEAT, WATER))


def _seed(want_mulligan: bool) -> int:
    """找一個開局有 / 沒有重抽選擇、且先攻手上有魔源的 seed(玩家 0 先攻)。"""
    for seed in range(200):
        game = new_game(DECKS, seed=seed, first_player=0)
        st = game.state
        has_source = any(game.card(u).type == "source" for u in st.players[0].hand)
        if (st.pending is not None) == want_mulligan and (want_mulligan or has_source):
            return seed
    raise AssertionError("找不到合適的 seed")


PLAIN_SEED, MULLIGAN_SEED = _seed(False), _seed(True)


class Env:
    def __init__(self, client, now):
        self.client, self._now = client, now

    def advance(self, seconds):
        """時間前進 seconds 秒,然後檢查一次。"""
        self._now[0] += seconds
        self.client.portal.call(app_module.tick)

    def host(self, timer=60):
        r = self.client.post("/api/rooms", json={"mode": "online", "decks": [HEAT], "timer_seconds": timer})
        assert r.status_code == 200, r.text
        return r.json()

    def started(self, timer=60):
        a = self.host(timer)
        r = self.client.post(f"/api/rooms/{a['code']}/join", json={"deck": WATER})
        assert r.status_code == 200, r.text
        self.code, self.tokens = a["code"], [a["player_tokens"][0], r.json()["player_tokens"][0]]
        self.seq = len(self.events())
        return r.json()

    def headers(self, player):
        return {"X-Player-Token": self.tokens[player]}

    def state(self, player=0):
        r = self.client.get(f"/api/rooms/{self.code}/state", headers=self.headers(player))
        assert r.status_code == 200, r.text
        return r.json()

    def events(self, since=0, player=0):
        return self.client.get(f"/api/rooms/{self.code}/events?since={since}", headers=self.headers(player)).json()

    def new_events(self):
        """上次呼叫之後新增的事件(玩家 0 的視角)。"""
        out = self.events(self.seq)
        self.seq += len(out)
        return out

    def command(self, seat, **cmd):
        return self.client.post(f"/api/rooms/{self.code}/commands", headers=self.headers(seat), json={"command": cmd})

    def absence(self, player, action):
        return self.client.post(f"/api/rooms/{self.code}/absence", headers=self.headers(player), json={"action": action})

    def ws(self, player, since=0):
        return self.client.websocket_connect(f"/api/rooms/{self.code}/ws?token={self.tokens[player]}&since={since}")


@pytest.fixture
def env(monkeypatch, request):
    seed = getattr(request, "param", PLAIN_SEED)
    now = [1000.0]
    monkeypatch.setattr(rooms, "clock", lambda: now[0])
    monkeypatch.setattr(app_module, "TICK_SECONDS", 3600)       # 背景迴圈不插手,檢查由測試呼叫
    monkeypatch.setattr(app_module, "new_game", lambda decks, **_kw: new_game(decks, seed=seed, first_player=0))
    with TestClient(app) as client:
        yield Env(client, now)


def types(events):
    return [e["type"] for e in events]


# ---------------------------------------------------------------- 建房與計時資訊

def test_timer_option_validated(env):
    r = env.client.post("/api/rooms", json={"mode": "online", "decks": [HEAT], "timer_seconds": 45})
    assert r.status_code == 422 and r.json()["code"] == "room.bad_timer"


def test_waiting_room_has_no_deadline(env):
    a = env.host(60)
    assert a["state"]["timer_seconds"] == 60 and a["state"]["time_left"] is None
    assert a["state"]["unresponsive"] == [False, False]


def test_deadline_starts_when_game_starts(env):
    b = env.started(30)
    assert b["state"]["timer_seconds"] == 30 and b["state"]["time_left"] == 30.0
    env.advance(12)
    assert env.state()["time_left"] == 18.0 and env.new_events() == []


def test_local_and_npc_rooms_have_no_timer(env):
    for mode in ("local", "npc"):
        r = env.client.post("/api/rooms", json={"mode": mode, "decks": [HEAT, WATER], "timer_seconds": 30}).json()
        assert "timer_seconds" not in r["state"] and "time_left" not in r["state"]
        assert store.get(r["code"]).deadline is None


# ---------------------------------------------------------------- 逾時代打

def test_timeout_places_source_then_ends_turn(env):
    """第一回合手上有魔源:只能先放魔源,逾時代打就放;下一次逾時才結束回合。"""
    env.started(60)
    env.advance(59)
    assert env.new_events() == []
    env.advance(1)
    first = env.new_events()
    assert types(first) == ["timed_out", "source_placed"] and first[0]["player"] == 0
    st = env.state()
    assert st["turn_player"] == 0 and st["winner"] is None and st["time_left"] == 60.0
    env.advance(60)
    second = env.new_events()
    assert types(second)[:3] == ["timed_out", "turn_ended", "turn_started"]
    assert env.state()["turn_player"] == 1


@pytest.mark.parametrize("env", [MULLIGAN_SEED], indirect=True)
def test_timeout_keeps_opening_hand(env):
    env.started(60)
    asked = env.state()["pending"]["player"]
    hand = [c["uid"] for c in env.state(asked)["players"][asked]["hand"]]
    env.advance(60)
    events = env.new_events()
    assert events[0] == {"type": "timed_out", "player": asked}
    assert "mulligan" not in types(events)                      # 沒有重抽
    assert [c["uid"] for c in env.state(asked)["players"][asked]["hand"]][:len(hand)] == hand


def test_command_restarts_the_clock(env):
    env.started(60)
    env.advance(50)
    source = next(c for c in env.state()["legal"] if c["type"] == "place_source")
    assert env.command(0, **source).status_code == 200
    env.new_events()
    assert env.state()["time_left"] == 60.0
    env.advance(50)                                             # 距離上一個指令 50 秒,還沒逾時
    assert env.new_events() == []
    env.advance(10)
    assert types(env.new_events())[0] == "timed_out"


def test_rejected_command_does_not_restart_the_clock(env):
    env.started(60)
    env.advance(50)
    r = env.command(0, type="end_turn")                         # 必須先放魔源
    assert r.status_code == 400
    assert env.state()["time_left"] == 10.0


def test_untimed_room_never_times_out(env):
    env.started(None)
    with env.ws(0), env.ws(1):
        env.advance(3600)
        st = env.state()
    assert env.new_events() == [] and st["time_left"] is None and st["unresponsive"] == [False, False]


def test_timeout_is_pushed_with_viewer_filter(env):
    env.started(60)
    with env.ws(0) as ws0:
        assert ws0.receive_json()["type"] == "welcome"
        env.advance(60)
        env.advance(60)                                         # 玩家 0 結束回合,玩家 1 抽牌
        first, second = ws0.receive_json(), ws0.receive_json()
    assert first["actor"] == 0 and types(first["events"]) == ["timed_out", "source_placed"]
    drawn = [e for e in second["events"] if e["type"] == "card_drawn"]
    assert drawn and all("card" not in e for e in drawn)        # 對手抽的牌看不到
    assert second["seq"] == len(env.events())


# ---------------------------------------------------------------- 計時房:連續逾時

def test_two_timeouts_in_a_row_mark_unresponsive(env):
    env.started(60)
    env.advance(60)
    assert env.state()["unresponsive"] == [False, False]
    env.advance(60)
    assert env.state()["unresponsive"] == [True, False]
    assert env.state()["winner"] is None                        # 逾時不判負


def test_own_command_clears_unresponsive(env):
    env.started(60)
    env.advance(60)
    env.advance(60)                                             # 玩家 0 被判定,輪到玩家 1
    env.advance(60)                                             # 玩家 1 結束回合(只逾時 1 次),輪回玩家 0
    assert env.state()["turn_player"] == 0
    assert env.command(0, type="end_turn").status_code == 200
    assert env.state()["unresponsive"][0] is False
    assert store.get(env.code).timeout_streak[0] == 0


def test_absence_requires_unresponsive_opponent(env):
    env.started(60)
    before = env.state()
    r = env.absence(1, "end")
    assert r.status_code == 409 and r.json()["code"] == "room.not_absent"
    assert env.absence(1, "wait").status_code == 409
    assert env.state() == before


def test_absence_bad_action(env):
    env.started(60)
    env.advance(60)
    env.advance(60)
    r = env.absence(1, "kick")
    assert r.status_code == 422 and r.json()["code"] == "room.bad_request"
    assert env.state()["unresponsive"] == [True, False]


def test_absent_player_cannot_end_for_themselves(env):
    env.started(60)
    env.advance(60)
    env.advance(60)
    r = env.absence(0, "end")                                   # 被判定的是玩家 0 自己
    assert r.status_code == 409 and r.json()["code"] == "room.not_absent"
    assert env.state()["winner"] is None


def test_absence_end_wins_the_game(env):
    env.started(60)
    env.advance(60)
    env.advance(60)
    env.new_events()
    r = env.absence(1, "end")
    assert r.status_code == 200, r.text
    assert r.json()["events"] == [{"type": "game_over", "winner": 1, "reason": "absent"}]
    st = env.state()
    assert st["winner"] == 1 and st["win_reason"] == "absent"
    assert st["unresponsive"] == [False, False] and st["time_left"] is None
    env.advance(600)                                            # 結束後不再代打
    assert types(env.new_events()) == ["game_over"]
    assert env.absence(1, "end").status_code == 409


def test_absence_wait_restarts_the_count(env):
    env.started(60)
    env.advance(60)
    env.advance(60)                                             # 玩家 0 連續 2 次 → 判定;輪到玩家 1
    assert env.absence(1, "wait").status_code == 200
    assert env.state()["unresponsive"] == [False, False]
    assert env.command(1, **next(c for c in env.state(1)["legal"] if c["type"] == "place_source")).status_code == 200
    assert env.command(1, type="end_turn").status_code == 200   # 回到玩家 0
    env.advance(60)
    assert env.state()["unresponsive"] == [False, False]        # 繼續等之後的第 1 次
    assert env.state()["turn_player"] == 1
    assert env.command(1, type="end_turn").status_code == 200
    env.advance(60)
    assert env.state()["unresponsive"] == [True, False]         # 第 2 次,再次判定


def test_both_timing_out_closes_the_room(env):
    env.started(60)
    with env.ws(0) as ws0:
        ws0.receive_json()
        for _ in range(5):                                      # 玩家 0、0、1、0、1:雙方都連續 2 次以上
            env.advance(60)
        with pytest.raises(WebSocketDisconnect) as closed:
            for _ in range(10):
                ws0.receive_json()
    assert closed.value.code == 4404
    assert env.client.get(f"/api/rooms/{env.code}/state", headers=env.headers(0)).status_code == 404


# ---------------------------------------------------------------- 不計時房:斷線

def test_untimed_awaited_player_offline_marks_unresponsive(env):
    env.started(None)
    with env.ws(1) as ws1:                                      # 輪到玩家 0,他沒有連線
        ws1.receive_json()
        env.advance(0)                                          # 從這一刻起算
        env.advance(59)
        assert env.state()["unresponsive"] == [False, False]
        env.advance(1)
        push = ws1.receive_json()
        assert push["events"] == [] and push["state"]["unresponsive"] == [True, False]
        assert env.new_events() == []                           # 不計時房不代打


def test_untimed_waiting_player_offline_is_not_marked(env):
    env.started(None)
    with env.ws(0):                                             # 輪到玩家 0,斷線的是玩家 1
        env.advance(0)
        env.advance(300)
        assert env.state()["unresponsive"] == [False, False]


def test_untimed_reconnect_clears_unresponsive(env):
    env.started(None)
    with env.ws(1):
        env.advance(0)
        env.advance(60)
        assert env.state()["unresponsive"] == [True, False]
        with env.ws(0):
            env.advance(1)
            assert env.state()["unresponsive"] == [False, False]
        env.advance(59)                                         # 再斷線:重新起算
        assert env.state()["unresponsive"] == [False, False]
        env.advance(60)
        assert env.state()["unresponsive"] == [True, False]


def test_untimed_wait_gives_another_minute(env):
    env.started(None)
    with env.ws(1):
        env.advance(0)
        env.advance(60)
        assert env.absence(1, "wait").status_code == 200
        env.advance(59)
        assert env.state()["unresponsive"] == [False, False]
        env.advance(1)
        assert env.state()["unresponsive"] == [True, False]
        r = env.absence(1, "end")
        assert r.status_code == 200 and r.json()["state"]["win_reason"] == "absent"


def test_untimed_both_offline_closes_the_room(env):
    env.started(None)
    env.advance(0)
    env.advance(59)
    assert env.state()["winner"] is None
    env.advance(1)
    assert env.client.get(f"/api/rooms/{env.code}/state", headers=env.headers(0)).status_code == 404


def test_absence_not_available_outside_online_rooms(env):
    r = env.client.post("/api/rooms", json={"mode": "local", "decks": [HEAT, WATER]}).json()
    out = env.client.post(f"/api/rooms/{r['code']}/absence", headers={"X-Player-Token": r["player_tokens"][0]},
                          json={"action": "end"})
    assert out.status_code == 409 and out.json()["code"] == "room.not_absent"


# ---------------------------------------------------------------- 代打的預設指令

@pytest.mark.parametrize("seed", range(12))
def test_default_command_is_always_accepted(seed):
    """隨機對局裡每個局面的預設指令都能被引擎接受;有「不使用」可選時一定選它,主要階段一律結束回合。"""
    rng = random.Random(seed)
    game = new_game(DECKS, seed=seed)
    seen = set()
    for _ in range(600):
        if awaited_player(game) is None:
            break
        options = legal_commands(game)
        cmd = default_command(game)
        pending = game.state.pending
        if pending is None:
            assert cmd["type"] == ("place_source" if game.state.must_place_source else "end_turn")
        else:
            seen.add(pending["kind"])
            assert cmd["type"] == "choose" and cmd["player"] == pending["player"]
            if any(c.get("use") is False for c in options):
                assert cmd.get("use") is False
            if pending["kind"] == "cards":
                assert len(cmd["cards"]) == min(len(c["cards"]) for c in options)
            if pending.get("reason") == "mulligan":
                assert cmd["option"] == "keep"
        submit(game, cmd if rng.random() < 0.3 else rng.choice(options))    # 多數時候隨機走,讓局面多樣
    assert default_command(game) is None or awaited_player(game) is not None


# 非選不可的選擇與封魔:用卡片效果測試的場面,確認預設指令選了什麼,而且引擎接受

from conftest import RED                                               # noqa: E402
from test_card_effects_choices import (DARKPALACE, KANAME, KUDA, MIZUCHI, SANDMAN, SEKIRYU,   # noqa: E402
                                       cast)
from test_engine_seals_finishers import GUARD                          # noqa: E402


def test_default_command_declines_seal(board):
    seal = board.seal(1, GUARD)
    board.demon(1, MIZUCHI)
    board.do(type="place_source", card=board.hand(0, RED))
    assert board.pending["kind"] == "seal"
    cmd = default_command(board.g)
    assert cmd == {"type": "choose", "player": 1, "use": False}
    board.do(**cmd)
    assert board.pending is None and board.p(1).seal == seal            # 封魔沒有翻開


def test_default_command_picks_fewest_cards(board):
    a, b, _c = board.hand(0, MIZUCHI), board.hand(0, KUDA), board.hand(0, RED)
    cast(board, DARKPALACE)                                             # 必須捨 2 張
    cmd = default_command(board.g)
    assert cmd == {"type": "choose", "player": 0, "cards": [a, b]}
    ev = board.do(**cmd)
    assert [e["cards"] for e in ev if e["type"] == "hand_discarded"] == [[a, b]]


def test_default_command_takes_first_count_and_target(board):
    d = board.demon(1, SEKIRYU, damage=40)
    board.dice(3)
    cast(board, KANAME, target=d.uid)                                   # 數量 1–3
    cmd = default_command(board.g)
    assert cmd == {"type": "choose", "player": 0, "count": 1}
    board.do(**cmd)
    assert board.st.pending is None or board.st.pending["kind"] != "count"


def test_default_command_takes_first_demon(board):
    board.demon(1, MIZUCHI, "bench")
    board.dice(1)
    board.mana(0, *([RED] * 6))
    me = board.demon(0, SANDMAN, "bench")
    board.do(type="use_magic", demon=me.uid)                            # 擲骰之後才選對象
    p = board.pending
    assert p["kind"] == "demon" and len(p["candidates"]) >= 2
    cmd = default_command(board.g)
    assert cmd == {"type": "choose", "player": 0, "target": p["candidates"][0]}
    board.do(**cmd)
    assert board.pending is None
