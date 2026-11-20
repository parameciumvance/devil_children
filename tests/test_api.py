import pytest
from fastapi.testclient import TestClient

from devil.api.app import app, store

DECKS = ["trial-heat", "trial-water-wind"]


@pytest.fixture
def client():
    return TestClient(app)


def create(client, **kw):
    body = {"mode": "local", "decks": DECKS, **kw}
    r = client.post("/api/rooms", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def headers(token):
    return {"X-Player-Token": token}


def room_with_source_first(client):
    """先攻首回合、先攻方手牌有魔源的房間。"""
    for seed in range(50):
        data = create(client, seed=seed, first_player=0)
        if data["state"]["must_place_source"]:
            return data
    raise AssertionError("找不到合適的 seed")


def test_create_local_room(client):
    data = create(client, seed=1)
    assert len(data["code"]) == 6 and all(ch.isdigit() or "A" <= ch <= "Z" for ch in data["code"])
    t0, t1 = data["player_tokens"]
    assert t0 != t1
    assert "first_player_decided" in [e["type"] for e in data["events"]]
    st = data["state"]
    assert st["viewer"] == "all"
    assert all(isinstance(p["hand"], list) and all("card" in c for c in p["hand"]) for p in st["players"])


def test_same_seed_same_opening(client):
    a = create(client, seed=7, first_player=1)
    b = create(client, seed=7, first_player=1)
    assert a["state"] == b["state"] and a["events"] == b["events"]


def test_unknown_deck_rejected(client):
    before = len(store.rooms)
    r = client.post("/api/rooms", json={"mode": "local", "decks": ["trial-heat", "nope"]})
    assert r.status_code == 422 and r.json()["code"] == "deck.not_found"
    assert len(store.rooms) == before


def test_deck_count_and_mode_rejected(client):
    r = client.post("/api/rooms", json={"mode": "local", "decks": ["trial-heat"]})
    assert r.status_code == 422 and r.json()["code"] == "deck.bad_request"
    r = client.post("/api/rooms", json={"mode": "online", "decks": DECKS})
    assert r.status_code == 422 and r.json()["code"] == "room.mode_unsupported"


def test_legal_command(client):
    data = room_with_source_first(client)
    st = data["state"]
    assert {c["type"] for c in st["legal"]} == {"place_source"}
    sources = [c["uid"] for c in st["players"][0]["hand"] if c["card"] in ("FD-161", "FD-162", "FD-163")]
    assert sorted(c["card"] for c in st["legal"]) == sorted(sources)
    r = client.post(f"/api/rooms/{data['code']}/commands", headers=headers(data["player_tokens"][0]),
                    json={"command": {"type": "place_source", "card": sources[0]}})
    assert r.status_code == 200
    body = r.json()
    assert body["actor"] == 0 and "source_placed" in [e["type"] for e in body["events"]]
    assert sources[0] in [c["uid"] for c in body["state"]["players"][0]["mana_up"]]


def test_illegal_command_keeps_state(client):
    data = create(client, seed=3, first_player=0)
    code, (t0, t1) = data["code"], data["player_tokens"]
    before = client.get(f"/api/rooms/{code}/state", headers=headers(t0)).json()
    r = client.post(f"/api/rooms/{code}/commands", headers=headers(t1), json={"command": {"type": "end_turn"}})
    assert r.status_code == 400 and r.json()["code"] == "turn.not_yours"
    assert client.get(f"/api/rooms/{code}/state", headers=headers(t0)).json() == before


def test_self_reported_player_ignored(client):
    data = create(client, seed=3, first_player=0)
    r = client.post(f"/api/rooms/{data['code']}/commands", headers=headers(data["player_tokens"][1]),
                    json={"command": {"type": "end_turn", "player": 0}})
    assert r.status_code == 400 and r.json()["code"] == "turn.not_yours"


def test_bad_token_and_room(client):
    a, b = create(client, seed=1), create(client, seed=2)
    url = f"/api/rooms/{a['code']}/commands"
    for h in ({}, headers(b["player_tokens"][0])):
        r = client.post(url, headers=h, json={"command": {"type": "end_turn"}})
        assert r.status_code == 403 and r.json()["code"] == "room.bad_token"
    r = client.get(f"/api/rooms/{a['code']}/state")
    assert r.status_code == 403 and r.json()["code"] == "room.bad_token"
    r = client.get("/api/rooms/ZZZZZZ/state", headers=headers(a["player_tokens"][0]))
    assert r.status_code == 404 and r.json()["code"] == "room.not_found"


def test_events_log(client):
    data = room_with_source_first(client)
    code, t0 = data["code"], data["player_tokens"][0]
    source = data["state"]["legal"][0]["card"]
    client.post(f"/api/rooms/{code}/commands", headers=headers(t0),
                json={"command": {"type": "place_source", "card": source}})
    r2 = client.post(f"/api/rooms/{code}/commands", headers=headers(t0), json={"command": {"type": "end_turn"}})
    log = client.get(f"/api/rooms/{code}/events", headers=headers(t0)).json()
    expected = data["events"] + [{"type": "source_placed", "player": 0, "card": source}] + r2.json()["events"]
    assert log == expected


def test_decks_and_cards(client):
    decks = {d["id"]: d for d in client.get("/api/decks").json()}
    assert decks["trial-heat"]["count"] == 40 and decks["trial-water-wind"]["count"] == 40
    cards = {c["id"]: c for c in client.get("/api/cards").json()}
    assert cards["FD-053"]["cost"] == {"red": 1, "blue": 0, "white": 1} and cards["FD-053"]["name_ja"] == "ミズチ"


def test_cards_implemented(client):
    cards = {c["id"]: c for c in client.get("/api/cards").json()}
    assert cards["FD-135"]["implemented"] is True                # アギ
    assert cards["FD-100"]["implemented"] is False               # タルカジャ:尚未登記
    assert cards["FD-053"]["implemented"] is True                # 香草仲魔
    assert cards["FD-042"]["implemented"] is True                # 結界仲魔
    assert cards["FD-162"]["implemented"] is True                # 魔源
    assert cards["FD-158"]["implemented"] is False               # 封魔:發動尚未實作
    assert cards["FD-001"]["implemented"] is True                # クール:魔法已實作
    assert cards["FD-002"]["implemented"] is True                # ルシファー:目標是魔力戰士的魔法
    assert cards["FD-120"]["implemented"] is True                # カオスブレイク


def test_cards_implemented_magic_unregistered(client, monkeypatch):
    from devil.engine.effects import MAGIC
    monkeypatch.delitem(MAGIC, "FD-001")
    cards = {c["id"]: c for c in client.get("/api/cards").json()}
    assert cards["FD-001"]["implemented"] is False


def test_index_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
