"""教學對局:固定局面、每一步的鎖定、照劇本的對手,以及從頭玩到獲勝。"""
import copy
import random

import pytest
from fastapi.testclient import TestClient

from devil import tutorial
from devil.api.app import app, store
from devil.engine import Game, submit


@pytest.fixture
def client():
    return TestClient(app)


class Play:
    def __init__(self, client):
        self.client = client
        data = client.post("/api/rooms", json={"mode": "tutorial"}).json()
        self.code, self.token = data["code"], data["player_tokens"][0]
        self.state = data["state"]
        self.tokens = data["player_tokens"]

    @property
    def step(self):
        return self.state["tutorial"]

    def post(self, path, **body):
        return self.client.post(f"/api/rooms/{self.code}/{path}", headers={"X-Player-Token": self.token}, **body)

    def command(self, command):
        return self.post("commands", json={"command": {k: v for k, v in command.items() if k != "player"}})

    def advance(self):
        """照這一步的要求做,回傳回應;挑戰時送出求解的第一個指令。"""
        if self.step["free"]:
            res = self.command(tutorial.solve(store.get(self.code).game)[0])
        else:
            res = self.command(self.step["expect"][0]) if self.step["expect"] else self.post("tutorial/next")
        assert res.status_code == 200, (self.step, res.text)
        data = res.json()
        self.state = data["state"]
        return data

    def until(self, step_id):
        while self.step["id"] != step_id:
            self.advance()


def scores(state):
    return [p["score"] for p in state["players"]]


def test_setup_is_fixed(client):
    a, b = Play(client), Play(client)
    cards = lambda s: [c["card"] for c in s["players"][0]["hand"]]
    assert cards(a.state) == cards(b.state) == tutorial.HANDS[0]
    assert len(a.tokens) == 1 and scores(a.state) == [11, 18]
    assert a.state["turn_player"] == 0 and a.state["npc"] == 1 and a.state["mode"] == "tutorial"
    assert a.step["id"] == "intro" and a.step["step"] == 1 and a.step["total"] == len(tutorial.STEPS)


def test_play_through(client):
    """照著每一步做就會贏,途中的得點與劇本相同。"""
    play, seen = Play(client), {}
    while not play.step["final"]:
        play.advance()
        seen.setdefault(play.step["id"], scores(play.state))     # 挑戰會停留幾個指令:記進入時的得點
    assert list(seen) == [s.id for s in tutorial.STEPS[1:]]
    assert seen["turn_ends"] == [12, 18] and seen["barrier"] == [13, 18] and seen["flip"] == [15, 18]
    assert seen["challenge"] == [17, 18] and seen["end"] == [20, 18] and len(tutorial.STEPS) == 21
    assert play.state["winner"] == 0
    assert play.post("tutorial/next").json()["code"] == "tutorial.locked"


def test_play_through_with_explicit_payment(client):
    """前端一律帶 payment(快照 payments 的預設):教學照樣接受,而且走得完(change choose-payment)。"""
    play, paid = Play(client), 0
    while not play.step["final"]:
        if play.step["free"] or not play.step["expect"]:
            play.advance()
            continue
        want = play.step["expect"][0]
        i = next((i for i, c in enumerate(play.state["legal"]) if all(c.get(k) == v for k, v in want.items())), None)
        options = play.state["payments"][i] if i is not None else None
        if not options:                          # 不付費的步驟(含蓋封魔選送進墓地的魔源)照原本送
            play.advance()
            continue
        cmd, paid = dict(play.state["legal"][i], payment=options[0]), paid + 1
        res = play.command(cmd)
        assert res.status_code == 200, (play.step, res.text)
        play.state = res.json()["state"]
    assert paid > 0 and play.state["winner"] == 0


def test_opponent_waits_until_the_explanation_is_read(client):
    play = Play(client)
    play.until("turn_ends")
    assert play.state["turn_player"] == 1 and play.state["players"][1]["battle"] is None
    data = play.advance()
    kinds = [[e["type"] for e in s["events"]] for s in data["steps"]]
    assert kinds[0] == [] and any("counterattack" in k for k in kinds)
    assert data["steps"][1]["state"]["players"][1]["battle"] is None        # 每一段是那個行動之後的盤面
    assert play.state["turn_player"] == 0 and play.step["id"] == "counter"
    assert play.state["players"][0]["battle"]["damage"] == 10


def test_every_step_rejects_other_commands(client):
    """每一步只接受指定的指令:其他合法的指令都被拒絕,狀態與步驟不變。"""
    play = Play(client)
    while not play.step["final"]:
        if play.step["free"]:                   # 挑戰是自由操作(另外測)
            play.advance()
            continue
        game = store.get(play.code).game
        before = copy.deepcopy(game.state)
        for c in play.state["legal"]:
            if c in play.step["expect"]:
                continue
            res = play.command(c)
            assert res.status_code == 409 and res.json()["code"] == "tutorial.locked", (play.step["id"], c)
        if play.step["expect"]:
            assert play.post("tutorial/next").json()["code"] == "tutorial.locked"
        assert game.state == before and store.get(play.code).tutorial == play.step["step"] - 1
        play.advance()


def test_cost_step_shows_the_reason(client):
    play = Play(client)
    play.until("cost")
    assert [b["code"] for b in play.state["blocked"] if b.get("card") == play.step["look"]] == ["payment.insufficient"]


def test_blocked_step_forecasts_defeat(client):
    play = Play(client)
    play.until("blocked")
    assert play.state["players"][0]["battle"]["uid"] == play.step["look"]
    f = play.state["forecasts"][0]
    assert f["damage"] == [0, 0] and f["barrier"] == "heat" and f["own_faints"] == "yes" and f["lose"] == "yes"


def test_seal_step_only_accepts_a_red_source(client):
    """藍寶石留給灼熱之炎:放置封魔只接受送掉紅寶石。"""
    play = Play(client)
    play.until("seal")
    me = play.state["players"][0]
    blue = next(c["uid"] for c in me["mana_up"] + me["mana_down"] if c["card"] == tutorial.BLUE)
    assert play.command(dict(play.step["expect"][0], sacrifice=blue)).json()["code"] == "tutorial.locked"
    assert len(play.step["expect"]) == 2


def test_only_the_attack_asks_for_the_seal(client):
    play = Play(client)
    play.until("breakthrough")
    data = play.advance()
    assert all(s["state"]["pending"] is None for s in data["steps"][:-1])
    assert play.state["pending"]["kind"] == "seal" and play.state["pending"]["trigger"] == "attack"


def test_reload_keeps_the_step(client):
    play = Play(client)
    play.until("swap")
    state = client.get(f"/api/rooms/{play.code}/state", headers={"X-Player-Token": play.token}).json()
    assert state["tutorial"] == play.step


def test_other_rooms_are_not_tutorials(client):
    data = client.post("/api/rooms", json={"mode": "npc", "decks": ["starter", "starter"], "first_player": 0}).json()
    assert "tutorial" not in data["state"]
    res = client.post(f"/api/rooms/{data['code']}/tutorial/next", headers={"X-Player-Token": data["player_tokens"][0]})
    assert res.status_code == 409 and res.json()["code"] == "tutorial.not_tutorial"


def test_tutorial_has_no_cheats_or_forfeit(client):
    play = Play(client)
    assert play.post("forfeit").json()["code"] == "room.forfeit_unsupported"
    assert play.post("debug", json={"op": "set_score", "player": 0, "score": 19}).json()["code"] == "debug.forbidden"


# ---------------------------------------------------------------- 最後的挑戰

def fork(game: Game) -> Game:
    return Game(state=copy.deepcopy(game.state), cards=game.cards, db=game.db, rng=random.Random(0), log=[])


def challenge(client) -> "Play":
    play = Play(client)
    play.until("challenge")
    return play


def test_challenge_starts_on_the_last_turn(client):
    play = challenge(client)
    me = play.state["players"][0]
    assert scores(play.state) == [17, 18] and play.state["turn_player"] == 0
    assert sorted(c["card"] for c in me["hand"]) == sorted([tutorial.BLUE, tutorial.BLAST, tutorial.COIN])
    assert play.step["free"] is True and play.step["hint"] == 0 and play.step["hint_expect"] == []
    assert play.step["step"] == 20 and play.step["expect"] == []


def test_challenge_is_solvable_but_not_by_attacking_first(client):
    play = challenge(client)
    game = store.get(play.code).game
    line = tutorial.solve(game)
    assert [c["type"] for c in line if c["type"] != "swap"] == ["place_source", "cast_spell", "attack"]
    rushed = fork(game)
    submit(rushed, {"type": "attack", "target": rushed.state.players[1].bench[0].uid, "player": 0})
    assert tutorial.solve(rushed) is None
    coin = fork(game)
    submit(coin, {"type": "place_source", "card": next(u for u in coin.state.players[0].hand
                                                      if coin.cards[u].card_id == tutorial.COIN), "player": 0})
    assert tutorial.solve(coin) is None


def test_failed_challenge_restarts_the_turn(client):
    play = challenge(client)
    start = copy.deepcopy(store.get(play.code).game.state)
    target = play.state["players"][1]["bench"][0]["uid"]
    res = play.command({"type": "attack", "target": target})
    assert res.status_code == 200
    data = res.json()
    assert data["steps"][0]["state"]["players"][0]["score"] == 19          # 先看到攻擊的結果
    last = data["steps"][-1]
    assert [e for e in last["events"] if e["type"] == "tutorial_retry"] == [{"type": "tutorial_retry", "player": 0, "score": 19}]
    assert scores(last["state"]) == [17, 18] and last["state"]["turn_player"] == 0
    assert last["state"]["tutorial"]["id"] == "challenge"
    assert store.get(play.code).game.state == start
    assert data["seq"] == len(store.get(play.code).game.log)                # 事件記錄沒有倒退


def test_retry_button_restarts_the_turn(client):
    play = challenge(client)
    start = copy.deepcopy(store.get(play.code).game.state)
    blue = next(c for c in play.state["legal"] if c["type"] == "place_source")
    play.command(blue)
    assert store.get(play.code).game.state != start
    data = play.post("tutorial/retry").json()
    assert store.get(play.code).game.state == start
    assert any(e["type"] == "tutorial_retry" for e in data["events"])
    assert data["state"]["tutorial"]["id"] == "challenge"


def test_solving_the_challenge_ends_the_tutorial(client):
    play = challenge(client)
    for c in tutorial.solve(store.get(play.code).game):
        play.command(c)
    state = client.get(f"/api/rooms/{play.code}/state", headers={"X-Player-Token": play.token}).json()
    assert state["winner"] == 0 and state["tutorial"]["id"] == "end" and state["tutorial"]["final"]


def test_hints_open_one_layer_at_a_time(client):
    play = challenge(client)
    for level in (1, 2):
        data = play.post("tutorial/hint").json()
        assert data["state"]["tutorial"]["hint"] == level and data["state"]["tutorial"]["hint_expect"] == []
    data = play.post("tutorial/hint").json()
    step = data["state"]["tutorial"]
    card = lambda uid: store.get(play.code).game.cards[uid].card_id
    assert step["hint"] == 3 and len(step["hint_expect"]) == 1
    assert step["hint_expect"][0]["type"] == "place_source" and card(step["hint_expect"][0]["card"]) == tutorial.BLUE
    assert play.post("tutorial/hint").json()["state"]["tutorial"]["hint"] == 3        # 最多 3 層
    state = client.get(f"/api/rooms/{play.code}/state", headers={"X-Player-Token": play.token}).json()
    assert state["tutorial"]["hint"] == 3                                               # 重新整理保留
    coin = next(c for c in state["legal"] if c["type"] == "place_source" and card(c["card"]) == tutorial.COIN)
    data = play.command(coin).json()
    assert data["state"]["tutorial"]["hint_expect"] == []                               # 贏不了:建議重來
    data = play.post("tutorial/retry").json()
    assert data["state"]["tutorial"]["hint"] == 3 and len(data["state"]["tutorial"]["hint_expect"]) == 1


def test_challenge_endpoints_are_rejected_elsewhere(client):
    play = Play(client)
    for path in ("tutorial/hint", "tutorial/retry"):
        res = play.post(path)
        assert res.status_code == 409 and res.json()["code"] == "tutorial.not_challenge"
    assert store.get(play.code).tutorial_hint == 0
    play.until("challenge")
    assert play.post("tutorial/next").json()["code"] == "tutorial.locked"
    data = client.post("/api/rooms", json={"mode": "npc", "decks": ["starter", "starter"], "first_player": 0}).json()
    for path in ("tutorial/hint", "tutorial/retry"):
        res = client.post(f"/api/rooms/{data['code']}/{path}", headers={"X-Player-Token": data["player_tokens"][0]})
        assert res.status_code == 409 and res.json()["code"] == "tutorial.not_tutorial"
