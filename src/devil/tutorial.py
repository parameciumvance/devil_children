"""教學對局:固定的局面、步驟表與照劇本行動的對手(見 tutorial design)。

步驟由伺服器保管:每一步只接受指定的指令,畫面依 `view()` 顯示說明與發光的目標。
"""
from __future__ import annotations

import copy
import random
from collections.abc import Iterator
from dataclasses import dataclass

from .cards import load_decks
from .engine import Game, awaited_player, legal_commands, new_game, submit

ME, OPPONENT = 0, 1
START_SCORES = (11, 18)
STEP_LIMIT = 50             # 一次放行內對手最多下幾個指令(保底)
HINTS = 3                   # 挑戰的提示層數;最後一層指出下一步

RED, BLUE, COIN = "FD-162", "FD-163", "FD-161"
SHOCK, COCKATRICE = "FD-072", "FD-048"                          # 玩家的仲魔:風 10/20、熱 20/20
SWORD, SEAL, BLAST = "FD-146", "FD-158", "FD-116"               # シュラの剣、氷の勾玉、アギラオ
YUKINKO, MAKARA, VETALA, VAMPIRE = "FD-061", "FD-042", "FD-050", "FD-075"     # 對手的仲魔

# 起手 7 張與之後依序抽到的牌;其餘的牌照洗好的順序排在後面
HANDS = ([RED, RED, BLUE, SHOCK, COCKATRICE, SWORD, SEAL], [RED, RED, RED, YUKINKO, MAKARA, VETALA, VAMPIRE])
DRAWS = ([BLUE, BLAST, COIN], [])


@dataclass(frozen=True)
class Step:
    """教學的一步。`action` 是這一步唯一接受的行動(None:說明,按「下一步」前進);`look` 是要玩家點來看的卡。
    `hold`:輪到對手也先不行動,等玩家看完說明。`free`:最後的挑戰,接受所有合法的指令。"""
    id: str
    action: tuple | None = None
    look: str | None = None
    hold: bool = False
    free: bool = False


STEPS = (
    Step("intro"),
    Step("place_first", ("place_source", RED)),
    Step("cost", look=COCKATRICE),
    Step("summon", ("summon", SHOCK, "battle")),
    Step("direct", ("attack",)),
    Step("turn_ends", hold=True),
    Step("counter"),
    Step("place_second", ("place_source", RED)),
    Step("bench", ("summon", COCKATRICE, "bench")),
    Step("swap", ("swap", COCKATRICE)),
    Step("forecast", ("attack",)),
    Step("barrier"),
    Step("place_blue", ("place_source", BLUE)),
    Step("blocked", look=COCKATRICE),
    Step("swap_back", ("swap", SHOCK)),
    Step("equip", ("equip", SWORD, SHOCK)),
    Step("seal", ("set_seal", SEAL, RED)),
    Step("breakthrough", ("attack",)),
    Step("flip", ("flip", VETALA)),
    Step("challenge", free=True),
    Step("end"),
)

SCRIPT = {                  # 對手每個回合依序要做的事:做過的不再合法,每次取第一個合法的
    2: (("place_source", RED), ("summon", YUKINKO, "battle"), ("attack",)),
    4: (("place_source", RED), ("summon", MAKARA, "battle"), ("end_turn",)),
    6: (("place_source", RED), ("summon", VAMPIRE, "bench"), ("summon", VETALA, "battle"), ("attack",)),
}


def new_tutorial() -> Game:
    """雙方用入門組;起手與前幾張抽牌換成劇本指定的,得點從 START_SCORES 開始。"""
    deck = load_decks()["starter"].card_ids()
    seed = 0
    while True:             # 起手沒有魔源會先問要不要重抽:換一個種子
        game = new_game((deck, deck), seed=seed, first_player=ME)
        if game.state.pending is None and game.state.must_place_source:
            break
        seed += 1
    for p, ps in enumerate(game.state.players):
        pool = ps.hand + ps.deck

        def take(card_id: str) -> int:
            uid = next(u for u in pool if game.cards[u].card_id == card_id)
            pool.remove(uid)
            return uid

        ps.hand = [take(c) for c in HANDS[p]]
        ps.deck = [take(c) for c in DRAWS[p]] + pool
        ps.score = START_SCORES[p]
    return game


def _matches(game: Game, action: tuple, cmd: dict) -> bool:
    kind, *args = action
    card = lambda uid: game.cards[uid].card_id if uid in game.cards else None
    if kind == "flip":
        return cmd.get("type") == "choose" and cmd.get("use") is True and card(cmd.get("target")) == args[0]
    if cmd.get("type") != kind:
        return False
    if kind == "swap":
        return card(cmd.get("target")) == args[0]
    if args and card(cmd.get("card")) != args[0]:
        return False
    if kind == "summon":
        return cmd.get("zone") == args[1]
    if kind in ("equip", "cast_spell"):
        return card(cmd.get("target")) == args[1]
    if kind == "set_seal":
        return card(cmd.get("sacrifice")) == args[1]
    return True


def _options(game: Game) -> list[dict]:
    """合法的指令;放置封魔展開成每張可以送進墓地的魔源(legal_commands 只列一種)。"""
    out = []
    for c in legal_commands(game):
        if c["type"] == "set_seal":
            ps = game.state.players[c["player"]]
            out += [dict(c, sacrifice=u) for u in ps.mana_up + ps.mana_down]
        else:
            out.append(c)
    return out


def accepts(game: Game, step: int, command: dict) -> bool:
    """這一步是否接受 command(合不合法仍由引擎判斷)。"""
    s = STEPS[step]
    return s.free or (s.action is not None and _matches(game, s.action, command))


def after_command(game: Game, step: int) -> tuple[int, bool]:
    """這一步接受的指令執行完之後:回傳 (下一步, 是否要回到挑戰開始)。
    一般的步驟前進一步;挑戰在玩家獲勝時前進,回合結束還沒贏時要重來,其他時候留在原地。"""
    if not STEPS[step].free:
        return step + 1, False
    st = game.state
    if st.phase == "game_over":
        return (step + 1, False) if st.winner == ME else (step, True)
    return step, st.turn_player != ME


def solve(game: Game) -> list[dict] | None:
    """從目前的局面找玩家這一回合最短的獲勝指令序列(不結束回合;廣度優先,盤面相同只看一次);贏不了時 None。
    最短:提示照著走不會先換位再換回來。"""
    if game.state.phase == "game_over":
        return [] if game.state.winner == ME else None
    seen, frontier = {repr(game.state)}, [(game, [])]
    while frontier:
        nxt = []
        for g, line in frontier:
            if awaited_player(g) != ME or g.state.turn_player != ME:
                continue
            for c in legal_commands(g):
                if c["type"] == "end_turn":
                    continue
                fork = Game(state=copy.deepcopy(g.state), cards=g.cards, db=g.db, rng=random.Random(0), log=[])
                submit(fork, c)
                st = fork.state
                if st.phase == "game_over":
                    if st.winner == ME:
                        return line + [c]
                    continue
                key = repr(st)
                if key not in seen:
                    seen.add(key)
                    nxt.append((fork, line + [c]))
        frontier = nxt
    return None


def view(game: Game, step: int, hint: int = 0) -> dict:
    """給畫面的步驟資訊:這一步接受的指令(完整列出)與要點來看的卡;挑戰另外有提示層數與第三層要點的指令。"""
    s = STEPS[step]
    expect = [c for c in _options(game) if _matches(game, s.action, c)] if s.action else []
    look = None
    if s.look:
        ps = game.state.players[ME]
        look = next((u for u in ps.hand + [d.uid for d in ps.demons()] if game.cards[u].card_id == s.look), None)
    hint_expect = []
    if s.free and hint >= HINTS:
        line = solve(game)
        hint_expect = line[:1] if line else []
    return {"id": s.id, "step": step + 1, "total": len(STEPS), "expect": expect, "look": look,
            "final": step == len(STEPS) - 1, "free": s.free, "hint": hint if s.free else 0, "hint_expect": hint_expect}


def run_opponent(game: Game, step: int) -> Iterator[list[dict]]:
    """讓對手照劇本行動到輪到玩家為止,每個行動執行完產生一次它的事件(呼叫端這時取快照)。
    封魔在攻擊之前也有時機可以翻開,教學一律替玩家略過,只留攻擊宣告時的那一次。"""
    if STEPS[step].hold:
        return
    for _ in range(STEP_LIMIT):
        if awaited_player(game) != OPPONENT or game.state.turn not in SCRIPT:     # 挑戰失敗後由房間重來
            break
        legal = legal_commands(game)
        command = next(c for a in SCRIPT[game.state.turn] for c in legal if _matches(game, a, c))
        batch = submit(game, command)
        while (p := game.state.pending) is not None and p["player"] == ME and p.get("trigger") != "attack":
            batch += submit(game, {"type": "choose", "player": ME, "use": False})
        yield batch
