"""教學對局:固定局面、每一步的鎖定、照劇本的對手,以及從頭玩到獲勝。"""
import copy

import pytest
from fastapi.testclient import TestClient

from devil import tutorial
from devil.api.app import app, store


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
        """照這一步的要求做,回傳回應。"""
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
        seen[play.step["id"]] = scores(play.state)
    assert list(seen) == [s.id for s in tutorial.STEPS[1:]]
    assert seen["turn_ends"] == [12, 18] and seen["barrier"] == [13, 18] and seen["flip"] == [15, 18]
    assert seen["place_last"] == [17, 18] and seen["finish"] == [19, 18] and seen["end"] == [20, 18]
    assert play.state["winner"] == 0
    assert play.post("tutorial/next").json()["code"] == "tutorial.locked"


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
