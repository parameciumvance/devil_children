import pytest
from fastapi.testclient import TestClient

from devil.api.app import app, store
from devil.engine.state import Demon


@pytest.fixture
def room():
    client = TestClient(app)
    data = client.post("/api/rooms", json={"mode": "local", "decks": ["starter", "theme-magic"],
                                           "seed": 0, "first_player": 0}).json()
    token = data["player_tokens"][0]

    def debug(**op):
        return client.post(f"/api/rooms/{data['code']}/debug", headers={"X-Player-Token": token}, json=op)

    def state():
        return client.get(f"/api/rooms/{data['code']}/state", headers={"X-Player-Token": token}).json()

    r = store.get(data["code"])
    r.debug, r.state = debug, state
    return r


def put_demon(room, player, card_id):
    g = room.game
    uid = max(g.cards) + 1
    from devil.engine.state import CardInst
    g.cards[uid] = CardInst(uid, card_id, player)
    d = Demon(uid=uid, stack=[uid])
    g.state.players[player].bench.append(d)
    return d


def assert_rejected(room, status, code, **op):
    before = room.state()
    r = room.debug(**op)
    assert r.status_code == status and r.json()["code"] == code
    assert room.state() == before


def test_add_to_hand(room):
    n = len(room.game.state.players[0].hand)
    r = room.debug(op="add_to_hand", player=0, card="FD-039")
    assert r.status_code == 200
    hand = r.json()["state"]["players"][0]["hand"]
    assert len(hand) == n + 1 and hand[-1]["card"] == "FD-039"
    assert hand[-1]["uid"] not in [c["uid"] for c in hand[:-1]]
    assert room.game.cards[hand[-1]["uid"]].owner == 0


def test_add_mana(room):
    r = room.debug(op="add_mana", player=1, card="FD-161")
    assert r.status_code == 200
    assert r.json()["state"]["players"][1]["mana_up"][-1]["card"] == "FD-161"


def test_add_mana_requires_source(room):
    assert_rejected(room, 422, "debug.bad_card", op="add_mana", player=0, card="FD-039")
    assert_rejected(room, 422, "debug.bad_card", op="add_to_hand", player=0, card="FD-999")


def test_set_score_and_damage(room):
    r = room.debug(op="set_score", player=1, score=15)
    assert r.json()["state"]["players"][1]["score"] == 15
    d = put_demon(room, 0, "FD-049")                       # HP 30
    r = room.debug(op="set_damage", demon=d.uid, damage=20)
    view = r.json()["state"]["players"][0]["bench"][0]
    assert view["damage"] == 20 and view["hp"] - view["damage"] == 10


def test_cannot_faint_or_win(room):
    d = put_demon(room, 0, "FD-049")
    assert_rejected(room, 422, "debug.bad_value", op="set_damage", demon=d.uid, damage=30)
    assert_rejected(room, 422, "debug.bad_value", op="set_damage", demon=d.uid, damage=-1)
    assert_rejected(room, 422, "debug.bad_value", op="set_score", player=0, score=20)
    assert_rejected(room, 422, "debug.bad_target", op="set_damage", demon=9999, damage=0)
    assert_rejected(room, 422, "debug.bad_target", op="set_score", player=2, score=1)
    assert_rejected(room, 422, "debug.bad_op", op="explode")


def test_debug_edit_logged(room):
    room.debug(op="set_score", player=0, score=5)
    events = room.game.log
    assert events[-1] == {"type": "debug_edit", "op": "set_score", "player": 0, "score": 5}


def test_game_over_rejected(room):
    room.game.state.phase = "game_over"
    assert_rejected(room, 409, "game.over", op="set_score", player=0, score=1)


def test_forbidden_outside_local(room):
    room.mode = "online"
    try:
        r = room.debug(op="set_score", player=0, score=1)
        assert r.status_code == 403 and r.json()["code"] == "debug.forbidden"
    finally:
        room.mode = "local"


def test_set_dice_controls_next_rolls(room):
    assert room.debug(op="set_dice", values=[3, 6]).status_code == 200
    assert room.game.state.dice_queue == [3, 6]
    batch = []
    assert room.game.roll(batch, 0, 1) == 3 and room.game.roll(batch, 0, 1) == 6
    assert room.game.log[-1] == {"type": "debug_edit", "op": "set_dice", "values": [3, 6]}
    for bad in ([], [0], [7], "3", [True], [1] * 21):
        res = room.debug(op="set_dice", values=bad)
        assert res.status_code == 422 and res.json()["code"] == "debug.bad_value"


def test_added_card_counts_in_deck_list(room):
    def entry(snap):
        return next((e for e in snap["players"][0]["deck_list"] if e["card"] == "FD-039"), {"total": 0, "left": 0})
    before = entry(room.state())
    snap = room.debug(op="add_to_hand", player=0, card="FD-039").json()["state"]
    after = entry(snap)
    assert after["total"] == before["total"] + 1 and after["left"] == before["left"]
