import random

import pytest

from devil.engine import IllegalCommand, awaited_player, legal_commands, new_game, submit
from devil.engine.state import ASLEEP, READY, TAPPED

from conftest import RED, types


def test_opening(decks):
    g = new_game(decks, seed=3)
    for ps in g.state.players:
        assert len(ps.hand) == 7 and len(ps.deck) == 33 and ps.score == 0
    assert g.log[0]["type"] == "first_player_decided"
    assert g.state.turn == 1 and g.state.turn_player == g.state.first_player


def test_invalid_deck_rejected(decks):
    with pytest.raises(IllegalCommand) as exc:
        new_game((decks[0][:39], decks[1]))
    assert exc.value.code == "deck.invalid"


def test_not_your_turn(board):
    uid = board.hand(1, RED)
    board.reject("turn.not_yours", type="place_source", card=uid, player=1)


def test_turn_start_returns_mana_and_draws(board):
    p1 = board.p(1)
    down = board.mana(1, RED, RED, down=True)
    deck_top = p1.deck[0]
    events = board.do(type="end_turn")
    assert board.st.turn_player == 1 and board.st.turn == 4
    assert p1.mana_down == [] and set(down) <= set(p1.mana_up)
    assert p1.hand == [deck_top]
    assert "card_drawn" in types(events)


def test_tapped_recovers_and_sleep_takes_two_turns(board):
    tapped = board.demon(1, "FD-053", "battle", status=TAPPED)
    asleep = board.demon(1, "FD-061", "bench", status=ASLEEP)
    board.do(type="end_turn")                       # 玩家 1 的回合開始
    assert tapped.status == READY and asleep.status == TAPPED
    board.do(type="end_turn")                       # 玩家 0
    assert asleep.status == TAPPED                  # 對手的回合開始不影響
    board.do(type="end_turn")                       # 玩家 1
    assert asleep.status == READY


def test_deck_out_loses(board):
    board.p(1).deck.clear()
    events = board.do(type="end_turn")
    assert board.st.phase == "game_over"
    assert (board.st.winner, board.st.win_reason) == (0, "deck_out")
    assert events[-1] == {"type": "game_over", "winner": 0, "reason": "deck_out"}
    assert awaited_player(board.g) is None


def test_game_over_rejects_commands(board):
    board.p(1).deck.clear()
    board.do(type="end_turn")
    board.reject("game.over", type="end_turn", player=1)


def _first_turn_game(decks, *, with_source: bool):
    g = new_game(decks, seed=5, first_player=0)
    ps = g.state.players[0]
    pool = ps.hand + ps.deck
    sources = [u for u in pool if g.card(u).type == "source"]
    others = [u for u in pool if g.card(u).type != "source"]
    ps.hand = (sources[:1] + others[:6]) if with_source else others[:7]
    ps.deck = [u for u in pool if u not in ps.hand]
    return g


def test_first_player_first_turn_no_draw_and_source_first(decks):
    g = _first_turn_game(decks, with_source=True)
    from devil.engine.engine import _start_turn
    g.state.turn = 0
    _start_turn(g, [], 0)
    ps = g.state.players[0]
    assert len(ps.hand) == 7 and g.state.must_place_source
    demon = next((u for u in ps.hand if g.card(u).type == "demon"), None)
    with pytest.raises(IllegalCommand) as exc:
        submit(g, {"type": "end_turn", "player": 0})
    assert exc.value.code == "first_turn.source_first"
    if demon is not None:
        with pytest.raises(IllegalCommand) as exc:
            submit(g, {"type": "summon", "card": demon, "zone": "battle", "player": 0})
        assert exc.value.code == "first_turn.source_first"
    src = next(u for u in ps.hand if g.card(u).type == "source")
    submit(g, {"type": "place_source", "card": src, "player": 0})
    assert not g.state.must_place_source
    submit(g, {"type": "end_turn", "player": 0})
    assert len(g.state.players[1].hand) == 8       # 後攻方第 1 回合照常抽牌


def test_first_player_without_source_turn_ends(decks):
    g = _first_turn_game(decks, with_source=False)
    from devil.engine.engine import _run, _start_turn
    g.state.turn = 0
    batch: list[dict] = []
    _start_turn(g, batch, 0)
    _run(g, batch)
    assert "first_turn_no_source" in types(batch)
    assert g.state.turn_player == 1 and g.state.turn == 2
    assert len(g.state.players[0].hand) == 7


@pytest.mark.slow
def test_random_self_play_finishes(decks):
    casts = 0
    for seed in range(30):
        g = new_game(decks, seed=seed)
        r = random.Random(seed)
        for _ in range(3000):
            if g.state.phase == "game_over":
                break
            cmds = legal_commands(g)
            non_end = [c for c in cmds if c["type"] != "end_turn"]
            submit(g, r.choice(non_end if non_end and r.random() > 0.1 else cmds))
        assert g.state.phase == "game_over", seed
        assert g.state.win_reason in ("score", "deck_out")
        casts += sum(e["type"] == "spell_cast" for e in g.log)
    assert casts > 0                                         # 自我對戰確實用到降魔


MAGIC_DECK = (["FD-001", "FD-033", "FD-036", "FD-038", "FD-045", "FD-052", "FD-057", "FD-021"] * 3
              + ["FD-094", "FD-097", "FD-113", "FD-110", "FD-079", "FD-081"]
              + ["FD-162"] * 9 + ["FD-163"] * 5 + ["FD-161"])


@pytest.mark.slow
def test_random_self_play_with_magic(decks):
    used = 0
    for seed in range(20):
        g = new_game((MAGIC_DECK, decks[1]), seed=seed)
        r = random.Random(seed)
        for _ in range(3000):
            if g.state.phase == "game_over":
                break
            cmds = legal_commands(g)
            non_end = [c for c in cmds if c["type"] != "end_turn"]
            submit(g, r.choice(non_end if non_end and r.random() > 0.1 else cmds))
        assert g.state.phase == "game_over", seed
        used += sum(e["type"] == "magic_used" for e in g.log)
    assert used > 0


BATCH_A_DECK = (["FD-002", "FD-003", "FD-054", "FD-064", "FD-043", "FD-053"] * 3
                + ["FD-084", "FD-087", "FD-088", "FD-089", "FD-090", "FD-091", "FD-101", "FD-107", "FD-112",
                   "FD-117", "FD-118", "FD-119", "FD-120", "FD-126", "FD-130", "FD-131", "FD-132", "FD-133",
                   "FD-146", "FD-149"]
                + ["FD-162"] * 7 + ["FD-163"] * 7)


@pytest.mark.slow
def test_random_self_play_with_batch_a(decks):
    """新卡隨機混用仍能打完局,且每張降魔與ルシファー的魔法至少被用過一次。
    ゼブル召喚費用 10,隨機局到不了場上;它的魔法由 test_card_effects_batch_a 覆蓋。"""
    from devil.engine.effects import SPELLS
    used = set()
    for seed in range(200):
        g = new_game((BATCH_A_DECK, decks[1]), seed=seed)
        r = random.Random(seed)
        for _ in range(3000):
            if g.state.phase == "game_over":
                break
            cmds = legal_commands(g)
            non_end = [c for c in cmds if c["type"] != "end_turn"]
            submit(g, r.choice(non_end if non_end and r.random() > 0.1 else cmds))
        assert g.state.phase == "game_over", seed
        used |= {g.card(e["card"]).id for e in g.log if e["type"] == "spell_cast"}
        used |= {g.card(e["demon"]).id for e in g.log if e["type"] == "magic_used"}
    expected = {c for c in BATCH_A_DECK if c in SPELLS} | {"FD-002"}
    assert expected - used == set()


@pytest.mark.slow
def test_random_self_play_with_all_cards():
    """FD、FC 全部卡片隨機混用(含 pending 的選擇、封魔、必殺)都能打完局,且每種效果至少被用過一次。"""
    from devil.cards import load_cards
    from devil.engine.effects import EQUIP_FLAGS, EQUIP_MAGIC, FINISHERS, MAGIC, SEALS, SPELLS
    db = load_cards()
    pool = [c.id for c in db.values() if c.type != "source"]
    used = set()
    for seed in range(300):
        r = random.Random(seed)
        decks = tuple(r.sample(pool, 26) + ["FD-162"] * 8 + ["FD-163"] * 8
                      + r.choices(["FD-161", "SD-059", "SD-060", "SD-061"], k=2) for _ in range(2))
        g = new_game(decks, seed=seed)
        for _ in range(4000):
            if g.state.phase == "game_over":
                break
            cmds = legal_commands(g)
            assert cmds, (seed, g.state.pending)
            non_end = [c for c in cmds if c["type"] != "end_turn"]
            submit(g, r.choice(non_end if non_end and r.random() > 0.15 else cmds))
        assert g.state.phase == "game_over", seed
        assert g.state.stack == [] and g.state.pending is None
        for e in g.log:
            key = {"spell_cast": "card", "seal_flipped": "card", "demon_equipped": "card",
                   "magic_used": "demon", "finisher_used": "demon"}.get(e["type"])
            if key:
                used.add(g.card(e.get("equip", e[key])).id)        # 魔裝給的效果記在魔裝上
    expected = set(SPELLS) | set(MAGIC) | set(SEALS) | set(FINISHERS) | set(EQUIP_FLAGS) | set(EQUIP_MAGIC)
    # ゼブル費用 10,隨機局幾乎到不了場上;バステト、タタリモッケ、デーバオー的必殺要對上闇屬性仲魔(都由單元測試覆蓋)
    assert expected - used <= {"FD-003", "FD-077", "FC-024", "SC-013"}
