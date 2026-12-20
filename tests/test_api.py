import pytest
from fastapi.testclient import TestClient

from devil.api.app import app, store

DECKS = ["starter", "theme-magic"]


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
    r = client.post("/api/rooms", json={"mode": "local", "decks": ["starter", "nope"]})
    assert r.status_code == 422 and r.json()["code"] == "deck.not_found"
    assert len(store.rooms) == before


def test_deck_count_and_mode_rejected(client):
    r = client.post("/api/rooms", json={"mode": "local", "decks": ["starter"]})
    assert r.status_code == 422 and r.json()["code"] == "deck.bad_request"
    r = client.post("/api/rooms", json={"mode": "spectate", "decks": DECKS})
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
    listed = client.get("/api/decks").json()
    assert [d["id"] for d in listed] == ["starter", "theme-magic", "theme-sleep", "theme-oni", "theme-blade",
                                         "theme-fusion", "theme-giant"]                 # 入門組在前:首頁的預設
    decks = {d["id"]: d for d in listed}
    assert all(d["count"] == 40 for d in listed)
    cards = {c["id"]: c for c in client.get("/api/cards").json()}
    assert cards["FD-053"]["cost"] == {"red": 1, "blue": 0, "white": 1} and cards["FD-053"]["name_ja"] == "ミズチ"


def test_cards_implemented(client):
    cards = {c["id"]: c for c in client.get("/api/cards").json()}
    assert cards["FD-135"]["implemented"] is True                # アギ
    assert cards["FD-100"]["implemented"] is True                # タルカジャ:回合內的加減值
    assert cards["FD-053"]["implemented"] is True                # 香草仲魔
    assert cards["FD-042"]["implemented"] is True                # 結界仲魔
    assert cards["FD-162"]["implemented"] is True                # 魔源
    assert cards["FD-158"]["implemented"] is True                # 封魔
    assert len(cards) == 309 and all(c["implemented"] for c in cards.values())      # 收錄的卡全部已實作
    assert {i for i, c in cards.items() if c["targets_seal"]} == {"SD-038", "SD-039"}      # 點封魔區的降魔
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


def test_pending_choice_is_answered_with_awaited_players_token(client):
    """等待另一位玩家選擇時:快照帶 pending,要用被等待玩家的 token 送 choose。"""
    from devil.api.app import store
    from devil.engine.state import CardInst
    data = client.post("/api/rooms", json={"mode": "local", "decks": ["starter", "theme-magic"],
                                           "seed": 0, "first_player": 0}).json()
    g = store.get(data["code"]).game
    st = g.state
    st.must_place_source = False

    def add(player, card_id):
        uid = max(g.cards) + 1
        g.cards[uid] = CardInst(uid, card_id, player)
        return uid

    spell = add(0, "FD-115")                                            # マリンカリン(藍 1)
    st.players[0].hand.append(spell)
    st.players[0].mana_up.append(add(0, "FD-163"))
    url = f"/api/rooms/{data['code']}/commands"
    t0, t1 = data["player_tokens"]
    res = client.post(url, headers={"X-Player-Token": t0},
                      json={"command": {"type": "cast_spell", "card": spell, "target_player": 1}}).json()
    pending = res["state"]["pending"]
    assert (pending["kind"], pending["player"]) == ("cards", 1) and res["state"]["awaited"] == 1
    assert all(c["type"] == "choose" for c in res["state"]["legal"])
    bad = client.post(url, headers={"X-Player-Token": t0},
                      json={"command": {"type": "choose", "cards": [pending["candidates"][0]]}})
    assert bad.status_code == 400 and bad.json()["code"] == "turn.not_yours"
    ok = client.post(url, headers={"X-Player-Token": t1},
                     json={"command": {"type": "choose", "cards": [pending["candidates"][0]]}}).json()
    assert ok["state"]["pending"] is None and ok["state"]["awaited"] == 0


# ---------------------------------------------------------------- 自訂牌組與 NPC 房

CUSTOM = {"name": "測試牌組", "cards": [{"id": "FD-053", "count": 4}, {"id": "FD-050", "count": 4},
                                        {"id": "FD-043", "count": 4}, {"id": "FD-135", "count": 4},
                                        {"id": "FD-162", "count": 16}, {"id": "FD-163", "count": 8}]}


def test_decks_include_card_lists(client):
    deck = client.get("/api/decks").json()[0]
    assert sum(c["count"] for c in deck["cards"]) == deck["count"] and {"id", "count"} == set(deck["cards"][0])


def test_create_room_with_custom_deck(client):
    res = client.post("/api/rooms", json={"mode": "local", "decks": [CUSTOM, "starter"], "seed": 1})
    assert res.status_code == 200
    state = res.json()["state"]
    assert len(state["players"][0]["hand"]) + state["players"][0]["deck_count"] == 40
    ids = {c["card"] for c in state["players"][0]["hand"]}
    assert ids <= {"FD-053", "FD-050", "FD-043", "FD-135", "FD-162", "FD-163"}


@pytest.mark.parametrize("deck, code", [
    ({"cards": [{"id": "FD-053", "count": 5}, {"id": "FD-162", "count": 40}]}, "deck.invalid"),    # 同名 5 張
    ({"cards": [{"id": "FD-162", "count": 39}]}, "deck.invalid"),                                  # 不足 40 張
    ({"cards": [{"id": "XX-999", "count": 40}]}, "deck.invalid"),                                  # 不存在的卡
    ({"cards": [{"id": "FD-162", "count": 0}, {"id": "FD-163", "count": 40}]}, "deck.invalid"),    # 張數 0
    ({"cards": "FD-162"}, "deck.bad_request"),
    ({"cards": [{"id": "FD-162", "count": "40"}]}, "deck.bad_request"),
    (42, "deck.bad_request"),
    ("no-such-deck", "deck.not_found"),
])
def test_create_room_rejects_bad_deck(client, deck, code):
    res = client.post("/api/rooms", json={"mode": "local", "decks": [deck, "starter"]})
    assert res.status_code == 422 and res.json()["code"] == code


def _npc_room(client, **extra):
    return client.post("/api/rooms", json={"mode": "npc", "decks": ["starter", "theme-magic"],
                                           "seed": 3, **extra}).json()


def test_npc_room_hides_npc_hand_and_has_one_token(client):
    data = _npc_room(client, first_player=0)
    assert data["mode"] == "npc" and data["npc"] == 1 and len(data["player_tokens"]) == 1
    state = data["state"]
    assert state["viewer"] == 0 and state["mode"] == "npc" and state["npc"] == 1
    assert isinstance(state["players"][0]["hand"], list) and state["players"][1]["hand"] == {"count": 7}
    assert state["awaited"] == 0
    res = client.post(f"/api/rooms/{data['code']}/debug", headers={"X-Player-Token": data["player_tokens"][0]},
                      json={"op": "set_score", "player": 0, "score": 5})
    assert res.status_code == 403 and res.json()["code"] == "debug.forbidden"


def test_npc_plays_its_turn_in_the_same_response(client):
    data = _npc_room(client, first_player=0)
    url, headers = f"/api/rooms/{data['code']}/commands", {"X-Player-Token": data["player_tokens"][0]}
    state = data["state"]
    if state["must_place_source"]:
        cmd = next(c for c in state["legal"] if c["type"] == "place_source")
        state = client.post(url, headers=headers, json={"command": cmd}).json()["state"]
    res = client.post(url, headers=headers, json={"command": {"type": "end_turn"}}).json()
    turns = [e for e in res["events"] if e["type"] == "turn_started"]
    assert [e["player"] for e in turns] == [1, 0]               # NPC 的回合整個走完,又輪到真人
    assert res["state"]["awaited"] == 0 and res["state"]["turn_player"] == 0
    npc_draw = next(e for e in res["events"] if e["type"] == "card_drawn" and e["player"] == 1)
    assert "card" not in npc_draw                               # NPC 抽到的卡不公開
    assert any(e["type"] == "source_placed" and e["player"] == 1 for e in res["events"])
    # 每個行動一段:第一段是真人的指令,之後 NPC 每個指令一段,各附當下的快照
    steps = res["steps"]
    assert len(steps) >= 3 and [e for s in steps for e in s["events"]] == res["events"]
    assert steps[-1]["state"] == res["state"] and steps[0]["state"]["awaited"] == 1
    assert steps[0]["state"]["legal"] == [] and steps[1]["state"]["players"][1]["hand"]["count"] >= 7


def test_npc_moves_first_when_it_goes_first(client):
    data = _npc_room(client, first_player=1)
    assert data["state"]["awaited"] == 0 and data["state"]["turn"] >= 2
    assert data["steps"][0]["state"]["turn"] == 1 and data["steps"][-1]["state"] == data["state"]
    assert any(e["type"] == "turn_started" and e["player"] == 0 for e in data["events"])


def test_npc_room_plays_to_the_end(client):
    """真人這邊隨便出牌,整局能打完(NPC 的回應時機、必殺等都在伺服器內處理)。"""
    import random
    data = _npc_room(client)
    url, headers = f"/api/rooms/{data['code']}/commands", {"X-Player-Token": data["player_tokens"][0]}
    state, r = data["state"], random.Random(5)
    for _ in range(600):
        if state["phase"] == "game_over":
            break
        assert state["awaited"] == 0 and state["legal"]
        cmd = r.choice(state["legal"])
        res = client.post(url, headers=headers, json={"command": cmd})
        assert res.status_code == 200, res.text
        state = res.json()["state"]
    assert state["phase"] == "game_over"


def test_frontend_is_always_revalidated(client):
    """前端檔案帶 Cache-Control: no-cache,瀏覽器每次都重新驗證,不會用到改版前的 app.js。"""
    res = client.get("/app.js")
    assert res.status_code == 200 and res.headers["cache-control"] == "no-cache"
    again = client.get("/app.js", headers={"If-None-Match": res.headers["etag"]})
    assert again.status_code == 304


def test_invalid_deck_error_has_structured_params(client):
    deck = {"cards": [{"id": "FD-053", "count": 5}, {"id": "FD-162", "count": 40}]}
    body = client.post("/api/rooms", json={"mode": "local", "decks": ["starter", deck]}).json()
    assert body["code"] == "deck.invalid" and body["message"]
    assert body["params"] == {"player": 1, "problems": [
        {"key": "deck.too_many_copies", "params": {"name_ja": "ミズチ", "count": 5, "max": 4}}]}


def test_error_response_always_has_params(client):
    body = next(b for b in (create(client, seed=s) for s in range(50)) if b["state"]["pending"] is None)
    res = client.post(f"/api/rooms/{body['code']}/commands", json={"command": {"type": "no_such"}},
                      headers={"X-Player-Token": body["player_tokens"][body["state"]["awaited"]]})
    assert res.status_code == 400
    assert res.json()["code"] == "command.unknown" and res.json()["params"] == {"type": "no_such"}
    assert res.json()["reason"] is None
    res = client.get("/api/rooms/NOPE/state")
    assert res.status_code == 404 and res.json()["params"] == {}


def test_error_reason_tells_messages_of_same_code_apart(client):
    """同一個錯誤碼有幾種說明時,回應帶 reason(前端依 error.<code>.<reason> 查表)。"""
    body = create(client)
    other = 1 - body["state"]["awaited"]
    res = client.post(f"/api/rooms/{body['code']}/commands", json={"command": {"type": "end_turn"}},
                      headers={"X-Player-Token": body["player_tokens"][other]})
    assert res.status_code == 400
    assert res.json()["code"] == "turn.not_yours" and res.json()["reason"] in ("turn", "awaiting")
    res = client.post("/api/rooms", json={"mode": "local", "decks": ["starter"]})
    assert res.status_code == 422
    assert (res.json()["code"], res.json()["reason"]) == ("deck.bad_request", "two_decks")


def test_card_text_api(client):
    text = client.get("/api/card-text/zh-TW").json()
    assert text["FD-053"]["name"] == "水蛟龍" and len(text) == len(client.get("/api/cards").json())
    assert "name_zh" not in client.get("/api/cards").json()[0]
    res = client.get("/api/card-text/xx")
    assert res.status_code == 404 and res.json()["code"] == "lang.not_found" and res.json()["params"] == {"lang": "xx"}


def test_random_deck_same_seed(client):
    first = client.get("/api/random-deck?seed=7")
    assert first.status_code == 200
    body = first.json()
    assert body == client.get("/api/random-deck?seed=7").json()
    assert body["count"] == 40 and sum(c["count"] for c in body["cards"]) == 40
    assert [c["id"] for c in body["cards"]] == sorted(c["id"] for c in body["cards"])


def test_random_deck_without_seed_starts_room(client):
    deck = client.get("/api/random-deck").json()
    res = client.post("/api/rooms", json={"mode": "npc", "decks": [{"cards": deck["cards"]}, "starter"]})
    assert res.status_code == 200


def test_random_deck_bad_seed(client):
    assert client.get("/api/random-deck?seed=abc").status_code == 422
