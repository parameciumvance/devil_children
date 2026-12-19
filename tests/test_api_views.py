from conftest import BLUE, COIN, RED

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
    assert view["attribute"] == "water" and view["barriers"] == []


def test_barrier_in_view(board):
    board.demon(1, "FD-042")
    assert snapshot(board.g, 0)["players"][1]["battle"]["barriers"] == ["heat"]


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


# ---- 牌組資訊(view-deck-list)

def _entry(snap_player, card_id):
    return next(e for e in snap_player["deck_list"] if e["card"] == card_id)


def test_deck_list_after_opening(decks):
    from collections import Counter
    g = new_game(decks, seed=1, first_player=0)
    me = snapshot(g, 0)["players"][0]
    want = Counter(decks[0])
    assert {e["card"]: e["total"] for e in me["deck_list"]} == dict(want)
    assert sum(e["total"] for e in me["deck_list"]) == len(decks[0])
    assert sum(e["left"] for e in me["deck_list"]) == me["deck_count"]
    assert [e["card"] for e in me["deck_list"]] == sorted(want)
    in_deck = Counter(g.cards[u].card_id for u in g.state.players[0].deck)
    assert {e["card"]: e["left"] for e in me["deck_list"]} == {c: in_deck[c] for c in want}


def test_deck_list_left_follows_draw_and_summon(decks):
    from collections import Counter
    from devil.engine.state import Demon
    g = new_game(decks, seed=1, first_player=0)
    ps = g.state.players[0]
    counts = Counter(decks[0])
    # 找一種牌組中有 3 張以上的仲魔,把它們整理成 1 張在手牌、2 張在牌堆
    cid = next(c for c, n in counts.items() if n >= 3 and g.db[c].type == "demon")
    uids = [u for u in g.cards if g.cards[u].owner == 0 and g.cards[u].card_id == cid]
    for u in uids:
        for zone in (ps.deck, ps.hand):
            if u in zone:
                zone.remove(u)
    ps.hand.append(uids[0])
    ps.deck[:0] = uids[1:3]
    for u in uids[3:]:
        ps.trash.append(u)
    e = _entry(snapshot(g, 0)["players"][0], cid)
    assert (e["total"], e["left"]) == (counts[cid], 2)
    ps.hand.remove(uids[0])
    ps.bench.append(Demon(uid=uids[0], stack=[uids[0]]))
    assert _entry(snapshot(g, 0)["players"][0], cid)["left"] == 2
    ps.hand.append(ps.deck.pop(0))
    assert _entry(snapshot(g, 0)["players"][0], cid)["left"] == 1


def test_deck_list_hidden_from_opponent(decks):
    g = new_game(decks, seed=1, first_player=0)
    assert snapshot(g, 0)["players"][1]["deck_list"] is None
    assert snapshot(g, 1)["players"][0]["deck_list"] is None
    both = snapshot(g, "all")["players"]
    assert both[0]["deck_list"] and both[1]["deck_list"]


# ---- 快照的支付方式(change choose-payment)

def test_payments_parallel_to_legal(board):
    r1, r2, b = board.mana(0, RED, RED, BLUE)
    uid = board.hand(0, "FD-053")                    # ミズチ 白 1 + 紅 1
    snap = snapshot(board.g, 0)
    assert len(snap["payments"]) == len(snap["legal"])
    pays = {c["zone"]: p for c, p in zip(snap["legal"], snap["payments"]) if c["type"] == "summon"}
    assert pays == {"battle": [[r1, r2], [r1, b]], "bench": [[r1, r2], [r1, b]]}
    end = snap["legal"].index({"type": "end_turn", "player": 0})
    assert snap["payments"][end] is None


def test_payments_hidden_from_opponent(board):
    board.mana(0, RED, RED)
    board.hand(0, "FD-053")
    assert snapshot(board.g, 1)["payments"] == []


def test_payments_null_when_pool_pays(board):
    board.mana(0, RED)
    board.p(0).pool.update(red=1, blue=1)
    uid = board.hand(0, "FD-053")
    snap = snapshot(board.g, 0)
    assert [p for c, p in zip(snap["legal"], snap["payments"]) if c.get("card") == uid] == [None, None]


def test_payments_follow_command_payment(board):
    s1, s2, coin = board.mana(0, BLUE, BLUE, COIN)
    board.hand(0, "FD-103")                          # キャッシュバンク 藍 1 + 白 1,墓地沒有魔源
    snap = snapshot(board.g, 0)
    i = next(i for i, c in enumerate(snap["legal"]) if c["type"] == "cast_spell")
    assert snap["legal"][i]["payment"] == [s1, coin] and snap["payments"][i] == [[s1, coin]]
