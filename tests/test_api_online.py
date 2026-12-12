"""online-room:房號約戰、token 身分、WebSocket 推送、重連、棄權。"""
import pytest
from fastapi.testclient import TestClient

from devil.api.app import app, store

HEAT, WATER = "trial-heat", "trial-water-wind"


@pytest.fixture
def client():
    return TestClient(app)


def headers(token):
    return {"X-Player-Token": token}


def host(client, deck=HEAT):
    r = client.post("/api/rooms", json={"mode": "online", "decks": [deck]})
    assert r.status_code == 200, r.text
    return r.json()


def join(client, code, deck=WATER):
    return client.post(f"/api/rooms/{code}/join", json={"deck": deck})


def started(client):
    """雙方到齊的線上房:回傳 (房號, [玩家 0 的 token, 玩家 1 的 token], 加入者拿到的回應)。"""
    a = host(client)
    r = join(client, a["code"])
    assert r.status_code == 200, r.text
    b = r.json()
    return a["code"], [a["player_tokens"][0], b["player_tokens"][0]], b


def full_log(client, code, token):
    return client.get(f"/api/rooms/{code}/events", headers=headers(token)).json()


def state(client, code, token):
    r = client.get(f"/api/rooms/{code}/state", headers=headers(token))
    assert r.status_code == 200, r.text
    return r.json()


def answer_pending(client, code, tokens):
    """把開局的重抽選擇答完(保留手牌),回傳玩家 0 視角的快照。"""
    for _ in range(4):
        st = state(client, code, tokens[0])
        if st["pending"] is None:
            return st
        p = st["pending"]["player"]
        r = client.post(f"/api/rooms/{code}/commands", headers=headers(tokens[p]),
                        json={"command": {"type": "choose", "option": "keep"}})
        assert r.status_code == 200, r.text
    raise AssertionError("開局的選擇沒有結束")


# ---------------------------------------------------------------- 建房與加入

def test_host_waits_for_opponent(client):
    a = host(client)
    assert a["mode"] == "online" and a["seat"] == 0 and len(a["player_tokens"]) == 1
    assert a["join_url"] == f"/?room={a['code']}"
    assert a["state"]["waiting"] is True and "players" not in a["state"]
    assert a["events"] == [] and a["seq"] == 0
    st = state(client, a["code"], a["player_tokens"][0])
    assert st["waiting"] is True and st["mode"] == "online"


def test_command_before_opponent_joins_is_rejected(client):
    a = host(client)
    r = client.post(f"/api/rooms/{a['code']}/commands", headers=headers(a["player_tokens"][0]),
                    json={"command": {"type": "end_turn"}})
    assert r.status_code == 409 and r.json()["code"] == "room.not_started"
    r = client.post(f"/api/rooms/{a['code']}/forfeit", headers=headers(a["player_tokens"][0]))
    assert r.status_code == 409 and r.json()["code"] == "room.not_started"
    assert state(client, a["code"], a["player_tokens"][0])["waiting"] is True


def test_join_starts_game_with_own_views(client):
    code, tokens, b = started(client)
    assert b["seat"] == 1 and b["mode"] == "online" and tokens[0] != tokens[1]
    assert "first_player_decided" in [e["type"] for e in b["events"]]
    for me in (0, 1):
        st = state(client, code, tokens[me])
        assert st["viewer"] == me and "waiting" not in st
        assert isinstance(st["players"][me]["hand"], list) and len(st["players"][me]["hand"]) == 7
        assert st["players"][1 - me]["hand"] == {"count": 7}


def test_each_player_uses_own_deck(client):
    code, tokens, _ = started(client)
    cards = {c["id"]: c for c in client.get("/api/cards").json()}
    decks = {d["id"]: {c["id"] for c in d["cards"]} for d in client.get("/api/decks").json()}
    for me, deck in ((0, HEAT), (1, WATER)):
        hand = state(client, code, tokens[me])["players"][me]["hand"]
        assert all(c["card"] in decks[deck] and c["card"] in cards for c in hand)


def test_join_errors(client):
    r = join(client, "ZZZZZ0")
    assert r.status_code == 404 and r.json()["code"] == "room.not_found"
    a = host(client)
    r = join(client, a["code"], deck="nope")
    assert r.status_code == 422 and r.json()["code"] == "deck.not_found"
    assert state(client, a["code"], a["player_tokens"][0])["waiting"] is True      # 不合法的牌組不佔座位
    assert join(client, a["code"].lower()).status_code == 200                        # 房號不分大小寫
    r = join(client, a["code"])
    assert r.status_code == 409 and r.json()["code"] == "room.full"
    local = client.post("/api/rooms", json={"mode": "local", "decks": [HEAT, WATER]}).json()
    r = join(client, local["code"])
    assert r.status_code == 409 and r.json()["code"] == "room.not_joinable"


def test_online_room_needs_exactly_one_deck(client):
    before = len(store.rooms)
    r = client.post("/api/rooms", json={"mode": "online", "decks": [HEAT, WATER]})
    assert r.status_code == 422 and r.json()["code"] == "deck.bad_request"
    r = client.post("/api/rooms", json={"mode": "online", "decks": ["nope"]})
    assert r.status_code == 422 and r.json()["code"] == "deck.not_found"
    assert len(store.rooms) == before


# ---------------------------------------------------------------- 身分

def test_token_is_identity(client):
    code, tokens, _ = started(client)
    st = answer_pending(client, code, tokens)
    waiting = 1 - st["awaited"]
    r = client.post(f"/api/rooms/{code}/commands", headers=headers(tokens[waiting]),
                    json={"command": {"type": "end_turn", "player": st["awaited"]}})      # 自報的 player 被忽略
    assert r.status_code == 400 and r.json()["code"] == "turn.not_yours"
    r = client.post(f"/api/rooms/{code}/commands", headers=headers("bogus"), json={"command": {"type": "end_turn"}})
    assert r.status_code == 403 and r.json()["code"] == "room.bad_token"
    assert state(client, code, tokens[0]) == st


def test_debug_forbidden_online(client):
    code, tokens, _ = started(client)
    r = client.post(f"/api/rooms/{code}/debug", headers=headers(tokens[0]), json={"op": "set_score", "player": 0, "score": 19})
    assert r.status_code == 403 and r.json()["code"] == "debug.forbidden"


# ---------------------------------------------------------------- WebSocket

def test_ws_rejects_bad_token(client):
    a = host(client)
    with pytest.raises(Exception):
        with client.websocket_connect(f"/api/rooms/{a['code']}/ws?token=bogus") as ws:
            ws.receive_json()


def test_host_ws_gets_game_start(client):
    a = host(client)
    with client.websocket_connect(f"/api/rooms/{a['code']}/ws?token={a['player_tokens'][0]}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "welcome" and hello["state"]["waiting"] is True and hello["seq"] == 0
        assert hello["state"]["connected"] == [True, False]
        assert join(client, a["code"]).status_code == 200
        start = ws.receive_json()
        assert start["type"] == "update" and start["actor"] is None
        assert "first_player_decided" in [e["type"] for e in start["events"]]
        assert start["state"]["viewer"] == 0 and start["state"]["players"][1]["hand"] == {"count": 7}
        assert start["seq"] == len(start["events"])


def test_ws_pushes_commands_filtered_per_viewer(client):
    code, tokens, _ = started(client)
    st = answer_pending(client, code, tokens)
    me = st["awaited"]
    other = 1 - me
    with client.websocket_connect(f"/api/rooms/{code}/ws?token={tokens[other]}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "welcome" and hello["events"] == full_log(client, code, tokens[other])
        mine = state(client, code, tokens[me])
        cmd = next(c for c in mine["legal"] if c["type"] in ("place_source", "end_turn"))
        r = client.post(f"/api/rooms/{code}/commands", headers=headers(tokens[me]), json={"command": cmd})
        assert r.status_code == 200, r.text
        push = ws.receive_json()
        assert push["type"] == "update" and push["actor"] == me
        assert [e["type"] for e in push["events"]] == [e["type"] for e in r.json()["events"]]
        assert push["seq"] == r.json()["seq"]
        assert push["state"]["viewer"] == other and isinstance(push["state"]["players"][other]["hand"], list)
        assert isinstance(push["state"]["players"][me]["hand"], dict)                # 對手的手牌只有張數
        assert all("card" not in e for e in push["events"] if e["type"] == "card_drawn" and e["player"] == me)


def test_reconnect_replays_missed_events(client):
    code, tokens, b = started(client)
    seen = b["seq"]
    st = answer_pending(client, code, tokens)
    me = st["awaited"]
    cmd = next(c for c in st["legal"] if c["type"] in ("place_source", "end_turn")) if me == 0 else \
        next(c for c in state(client, code, tokens[1])["legal"] if c["type"] in ("place_source", "end_turn"))
    assert client.post(f"/api/rooms/{code}/commands", headers=headers(tokens[me]), json={"command": cmd}).status_code == 200
    full = client.get(f"/api/rooms/{code}/events", headers=headers(tokens[1])).json()
    with client.websocket_connect(f"/api/rooms/{code}/ws?token={tokens[1]}&since={seen}") as ws:
        hello = ws.receive_json()
    assert hello["type"] == "welcome" and hello["seq"] == len(full)
    assert hello["events"] == full[seen:] and len(hello["events"]) > 0
    assert hello["state"] == dict(state(client, code, tokens[1]), connected=hello["state"]["connected"])
    assert client.get(f"/api/rooms/{code}/events?since={seen}", headers=headers(tokens[1])).json() == full[seen:]


def test_presence_is_pushed(client):
    code, tokens, _ = started(client)
    with client.websocket_connect(f"/api/rooms/{code}/ws?token={tokens[0]}") as a:
        assert a.receive_json()["state"]["connected"] == [True, False]
        with client.websocket_connect(f"/api/rooms/{code}/ws?token={tokens[1]}") as b:
            assert b.receive_json()["state"]["connected"] == [True, True]
            note = a.receive_json()
            assert note["type"] == "update" and note["events"] == [] and note["state"]["connected"] == [True, True]
        gone = a.receive_json()
        assert gone["events"] == [] and gone["state"]["connected"] == [True, False]


# ---------------------------------------------------------------- 棄權

def test_forfeit_on_opponents_turn(client):
    code, tokens, _ = started(client)
    st = answer_pending(client, code, tokens)
    loser = 1 - st["awaited"]                                                          # 不是輪到自己也能棄權
    with client.websocket_connect(f"/api/rooms/{code}/ws?token={tokens[1 - loser]}") as ws:
        ws.receive_json()
        r = client.post(f"/api/rooms/{code}/forfeit", headers=headers(tokens[loser]))
        assert r.status_code == 200, r.text
        assert r.json()["events"] == [{"type": "game_over", "winner": 1 - loser, "reason": "forfeit"}]
        push = ws.receive_json()
        assert push["actor"] == loser and push["state"]["winner"] == 1 - loser
    after = state(client, code, tokens[0])
    assert after["phase"] == "game_over" and after["win_reason"] == "forfeit" and after["awaited"] is None
    assert after["pending"] is None and after["legal"] == []
    r = client.post(f"/api/rooms/{code}/forfeit", headers=headers(tokens[loser]))
    assert r.status_code == 400 and r.json()["code"] == "game.over"


def test_forfeit_during_pending_choice(client):
    code, tokens, _ = started(client)
    for _ in range(60):                                                                # 找一局開局就有重抽選擇的
        if state(client, code, tokens[0])["pending"] is not None:
            break
        code, tokens, _ = started(client)
    else:
        pytest.skip("沒有抽到需要重抽選擇的開局")
    r = client.post(f"/api/rooms/{code}/forfeit", headers=headers(tokens[0]))
    assert r.status_code == 200
    st = state(client, code, tokens[1])
    assert st["winner"] == 1 and st["pending"] is None


def test_local_room_cannot_forfeit(client):
    local = client.post("/api/rooms", json={"mode": "local", "decks": [HEAT, WATER], "seed": 1}).json()
    before = state(client, local["code"], local["player_tokens"][0])
    r = client.post(f"/api/rooms/{local['code']}/forfeit", headers=headers(local["player_tokens"][0]))
    assert r.status_code == 409 and r.json()["code"] == "room.forfeit_unsupported"
    assert state(client, local["code"], local["player_tokens"][0]) == before


def test_npc_room_can_forfeit(client):
    npc = client.post("/api/rooms", json={"mode": "npc", "decks": [HEAT, WATER], "seed": 1}).json()
    r = client.post(f"/api/rooms/{npc['code']}/forfeit", headers=headers(npc["player_tokens"][0]))
    assert r.status_code == 200 and r.json()["state"]["winner"] == 1 and r.json()["state"]["win_reason"] == "forfeit"


# ---------------------------------------------------------------- 回收

def test_idle_rooms_are_collected(client):
    a = host(client)
    store.rooms[a["code"]].last_activity -= 3 * 60 * 60
    b = host(client)
    assert a["code"] not in store.rooms and b["code"] in store.rooms


# ---------------------------------------------------------------- 封魔的詢問(seal-auto-pass)

def test_only_online_rooms_ask_when_seal_has_no_use(client):
    """線上房每個時機都問蓋著封魔的玩家(可以虛張聲勢);本機房與 NPC 房只在能用時問。"""
    code, _, _ = started(client)
    assert store.get(code).game.state.seal_ask_always is True
    local = client.post("/api/rooms", json={"mode": "local", "decks": [HEAT, WATER]}).json()
    assert store.get(local["code"]).game.state.seal_ask_always is False
    npc = client.post("/api/rooms", json={"mode": "npc", "decks": [HEAT, WATER]}).json()
    assert store.get(npc["code"]).game.state.seal_ask_always is False


def test_unusable_seal_prompt_is_private_and_declinable(client):
    from devil.engine.state import CardInst
    code, tokens, _ = started(client)
    st0 = answer_pending(client, code, tokens)
    game = store.get(code).game
    turn = st0["turn_player"]
    other = 1 - turn
    uid = max(game.cards) + 1
    game.cards[uid] = CardInst(uid, "FD-159", other)                     # 蓋一張這個時機用不到的封魔
    game.state.players[other].seal = uid
    source = next(c["card"] for c in state(client, code, tokens[turn])["legal"] if c["type"] == "place_source")
    r = client.post(f"/api/rooms/{code}/commands", headers=headers(tokens[turn]),
                    json={"command": {"type": "place_source", "card": source}})
    assert r.status_code == 200, r.text
    mine, theirs = state(client, code, tokens[other]), state(client, code, tokens[turn])
    assert mine["pending"]["kind"] == "seal" and mine["pending"]["selections"] == []
    assert mine["legal"] == [{"type": "choose", "use": False, "player": other}]
    assert theirs["pending"] == {"kind": "wait", "player": other} and theirs["legal"] == []
    r = client.post(f"/api/rooms/{code}/commands", headers=headers(tokens[other]),
                    json={"command": {"type": "choose", "use": True}})
    assert r.status_code == 400 and r.json()["code"] == "choice.invalid", r.text
    r = client.post(f"/api/rooms/{code}/commands", headers=headers(tokens[other]),
                    json={"command": {"type": "choose", "use": False}})
    assert r.status_code == 200, r.text
    assert state(client, code, tokens[turn])["pending"] is None
