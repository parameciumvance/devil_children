from conftest import BLUE, RED

from devil.api.views import filter_events, snapshot
from devil.engine import new_game
from devil.engine.state import TAPPED


def test_demon_stats_include_equip(board):
    board.mana(0, BLUE, BLUE, RED, RED)
    d = board.demon(0, "FD-053", damage=10, status=TAPPED)
    board.do(type="equip", card=board.hand(0, "FD-147"), target=d.uid)
    view = snapshot(board.g, "all")["players"][0]["battle"]
    assert view["attack"] == 30 and view["hp"] == 50 and view["score"] == 2
    assert [e["card"] for e in view["equips"]] == ["FD-147"]
    assert view["cards"] == ["FD-053"] and view["damage"] == 10 and view["status"] == TAPPED
    assert view["attribute"] == "water" and view["barrier"] is None


def test_barrier_in_view(board):
    board.demon(1, "FD-042")
    assert snapshot(board.g, 0)["players"][1]["battle"]["barrier"] == "heat"


def test_first_turn_legal_only_place_source(decks):
    for seed in range(50):
        g = new_game(decks, seed=seed,
                     first_player=0)
        if g.state.must_place_source:
            break
    snap = snapshot(g, "all")
    sources = [c["uid"] for c in snap["players"][0]["hand"] if g.db[c["card"]].type == "source"]
    assert [c["type"] for c in snap["legal"]] == ["place_source"] * len(sources)
    assert sorted(c["card"] for c in snap["legal"]) == sorted(sources)


def test_player_view_hides_opponent_hand_and_seal(board):
    seal = board.hand(1, "FD-158")
    board.p(1).seal = seal
    board.p(0).seal = board.new(0, "FD-159")
    board.hand(1, RED)
    snap = snapshot(board.g, 0)
    me, opp = snap["players"]
    assert opp["hand"] == {"count": len(board.p(1).hand)} and opp["seal"] == {"hidden": True}
    assert me["seal"]["card"] == "FD-159" and isinstance(me["hand"], list)
    assert "deck" not in opp and opp["deck_count"] == len(board.p(1).deck)


def test_all_view_shows_everything(board):
    board.p(1).seal = board.new(1, "FD-158")
    board.hand(1, RED)
    opp = snapshot(board.g, "all")["players"][1]
    assert opp["seal"]["card"] == "FD-158" and opp["hand"][0]["card"] == RED


def test_legal_only_for_awaited_viewer(board):
    assert snapshot(board.g, 1)["legal"] == []
    assert snapshot(board.g, 0)["legal"] and snapshot(board.g, "all")["legal"]


def test_card_drawn_filtered():
    events = [{"type": "card_drawn", "player": 1, "card": 42}, {"type": "card_drawn", "player": 0, "card": 7}]
    assert filter_events(events, 0) == [{"type": "card_drawn", "player": 1}, events[1]]
    assert filter_events(events, "all") == events


def test_game_over_no_legal(board):
    board.p(0).score = 19
    board.demon(0, "FD-027")
    board.do(type="attack")
    snap = snapshot(board.g, "all")
    assert snap["winner"] == 0 and snap["win_reason"] == "score" and snap["legal"] == [] and snap["awaited"] is None
