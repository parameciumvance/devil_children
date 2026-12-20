"""規則引擎:開局、回合流程、行動與戰鬥。卡片效果由 effects 登記(見 game-engine design)。

結算以堆疊進行:每個行動把框架(dict)推上 `state.stack`,`_run` 反覆處理最上面的框架,
直到堆疊清空、對局結束,或某個框架需要玩家回答(`state.pending`)。玩家以 `choose` 指令回答後繼續。
"""
from __future__ import annotations

import copy
import random
from collections import Counter
from contextlib import contextmanager
from itertools import combinations, islice, permutations

from ..cards import CardDef, Deck, Mana, load_cards, problem_message, validate_deck
from .effects import (
    ENTER_DRAW, EQUIP_ATTRIBUTE, EQUIP_FLAGS, EQUIP_MAGIC, FINISHERS, MAGIC, RANK_UP, SALVAGE, SEALS, SPELLS, TURN_DRAW,
    TURN_START, equip_flag, fits_equip,
)
from .effects.nodes import PUSHED, WAIT, Draw
from .effects.registry import DICE, NO_TARGET, PLAYER, SELF
from .errors import IllegalCommand
from .payment import HAND, TRASH, after_pool, auto_payment, clear_pool, pay, payment_options, where_paid
from .state import (
    ASLEEP, BENCH_LIMIT, FIELD_LIMIT, GAME_OVER, HAND_SIZE, MAIN, READY, STACK_LIMIT, TAPPED, WIN_SCORE,
    CardInst, Demon, Game, GameState, PlayerState,
)

CHOICE_ENUM_LIMIT = 60     # legal_commands 列舉「選卡」組合的上限(完整的選法以 pending 的 candidates / min / max 為準)


# ---------------------------------------------------------------- 建立對局

def new_game(decks: tuple[list[str], list[str]], seed: int | None = None,
             db: dict[str, CardDef] | None = None, first_player: int | None = None,
             seal_ask_always: bool = False) -> Game:
    """洗牌、各抽 7 張、決定先攻(未指定時以亂數代替猜拳),並開始先攻方的第 1 回合。
    `seal_ask_always`:蓋著的卡在回應時機沒有合法用法時也詢問(線上房用,對手看不出能不能翻)。
    開局產生的事件記在 `game.log`。"""
    db = db or load_cards()
    for p, ids in enumerate(decks):
        problems = validate_deck(Deck(f"p{p}", "", tuple(Counter(ids).items())), db)
        if problems:
            raise IllegalCommand("deck.invalid", f"玩家 {p}:" + ";".join(map(problem_message, problems)),
                                 {"player": p, "problems": problems})
    rng = random.Random(seed)
    cards: dict[int, CardInst] = {}
    players = [PlayerState(), PlayerState()]
    for p, ids in enumerate(decks):
        for cid in ids:
            uid = len(cards) + 1
            cards[uid] = CardInst(uid, cid, p)
            players[p].deck.append(uid)
        rng.shuffle(players[p].deck)
        players[p].hand = players[p].deck[:HAND_SIZE]
        del players[p].deck[:HAND_SIZE]
    game = Game(state=GameState(players=players, seal_ask_always=seal_ask_always), cards=cards, db=db, rng=rng)
    batch: list[dict] = []
    if first_player is None:
        first_player = rng.randint(0, 1)
        game.emit(batch, "first_player_decided", player=first_player, reason="random")
    else:
        game.emit(batch, "first_player_decided", player=first_player, reason="fixed")
    st = game.state
    st.first_player = st.turn_player = first_player
    # 起手 7 張沒有魔源的玩家可以把手牌洗回牌堆重抽一次(官方 Q&A);先攻方先決定
    queue = [p for p in (first_player, 1 - first_player)
             if not any(game.card(u).type == "source" for u in players[p].hand)]
    st.stack.append({"kind": "mulligan", "queue": queue})
    _run(game, batch)
    game.log.extend(batch)
    return game


def _f_mulligan(game: Game, batch: list[dict], f: dict) -> None:
    st = game.state
    if "answer" in f:
        p = f["asked"]
        if f.pop("answer") == "redraw":
            ps = st.players[p]
            ps.deck += ps.hand
            game.rng.shuffle(ps.deck)
            ps.hand = ps.deck[:HAND_SIZE]
            del ps.deck[:HAND_SIZE]
            game.emit(batch, "mulligan", player=p)
    if not f["queue"]:
        _pop(game, f)
        _start_turn(game, batch, st.first_player)
        return
    p = f["asked"] = f["queue"].pop(0)
    st.pending = {"kind": "option", "player": p, "options": ["redraw", "keep"], "reason": "mulligan"}


def awaited_player(game: Game) -> int | None:
    st = game.state
    if st.phase == GAME_OVER:
        return None
    if st.pending is not None:
        return st.pending["player"]
    return st.turn_player


# ---------------------------------------------------------------- 指令

def submit(game: Game, command: dict) -> list[dict]:
    """執行一個指令並回傳事件;非法指令拋 IllegalCommand,狀態還原成送出前。"""
    saved_state, saved_rng = copy.deepcopy(game.state), game.rng.getstate()
    batch: list[dict] = []
    try:
        _submit(game, batch, command)
    except IllegalCommand:
        game.state = saved_state
        game.rng.setstate(saved_rng)
        raise
    game.log.extend(batch)
    return batch


def _submit(game: Game, batch: list[dict], command: dict) -> None:
    st = game.state
    if st.phase == GAME_OVER:
        raise IllegalCommand("game.over", "對局已結束")
    player = command.get("player")
    if player not in (0, 1):
        raise IllegalCommand("command.player", "指令須帶 player 欄位(0 / 1)")
    ctype = command.get("type")
    if st.pending is not None:
        if player != st.pending["player"]:
            raise IllegalCommand("turn.not_yours", "現在等待另一位玩家的選擇", reason="awaiting")
        if ctype != "choose":
            raise IllegalCommand("pending.required", "要先完成目前的選擇")
        _choose(game, command)
    else:
        if player != st.turn_player:
            raise IllegalCommand("turn.not_yours", "不是你的回合", reason="turn")
        if ctype == "choose":
            raise IllegalCommand("pending.none", "目前沒有等待中的選擇")
        handler = ACTIONS.get(ctype)
        if handler is None:
            raise IllegalCommand("command.unknown", f"未知的指令 {ctype!r}", {"type": ctype})
        if st.must_place_source and ctype != "place_source":
            raise IllegalCommand("first_turn.source_first", "先攻方第 1 回合要先放置魔源")
        handler(game, batch, player, command)
    _run(game, batch)


def _run(game: Game, batch: list[dict]) -> None:
    st = game.state
    while (st.stack or st.departed) and st.pending is None and st.phase != GAME_OVER:
        if st.departed and not (st.stack and st.stack[-1]["kind"] == "salvage"):    # 做完目前這一步之後、下一步之前
            st.stack.append({"kind": "salvage", **st.departed.pop(0)})
        frame = st.stack[-1]
        FRAMES[frame["kind"]](game, batch, frame)
    if st.phase == GAME_OVER:
        st.stack.clear()
        st.departed.clear()
        st.pending = None


def _pop(game: Game, frame: dict) -> None:
    game.state.stack.remove(frame)


# ---------------------------------------------------------------- 中途的選擇

def _choose(game: Game, cmd: dict) -> None:
    """驗證對 pending 的回答,交給最上面的框架:有 key 的寫進框架的 ctx[key],否則寫進框架的 answer。"""
    st = game.state
    p = st.pending
    kind = p["kind"]
    bad = IllegalCommand("choice.invalid", "不是可以選的選項", reason="option")
    if kind == "cards":
        value = cmd.get("cards")
        if (not isinstance(value, list) or len(set(value)) != len(value)
                or not p["min"] <= len(value) <= p["max"] or any(u not in p["candidates"] for u in value)):
            raise bad
        if "combos" in p and sorted(value) not in [sorted(c) for c in p["combos"]]:
            raise bad               # 只有列出的組合可以選(合體的素材)
        value = list(value)
    elif kind == "count":
        value = cmd.get("count")
        if not isinstance(value, int) or isinstance(value, bool) or not p["min"] <= value <= p["max"]:
            raise bad
    elif kind == "demon":
        value = cmd.get("target")
        if value not in p["candidates"]:
            raise bad
    elif kind in ("zone", "option"):
        value = cmd.get(kind)
        if value not in p["options"]:
            raise bad
    elif kind == "order":
        value = cmd.get("order")
        if (not isinstance(value, list) or len(value) != len(p["cards"])
                or any(u not in value for u in p["cards"])):
            raise bad
        value = list(value)
    elif kind == "player":
        value = cmd.get("target_player")
        if value not in p["candidates"]:
            raise bad
    else:       # seal(翻開封魔)/ retarget(對象消失後改選對象或放棄)
        if cmd.get("use") is True:
            sel = {f: cmd[f] for f in TARGET_FIELDS if cmd.get(f) is not None}
            if sel not in p["selections"]:
                raise bad
            value = {"use": True, **sel}
        elif cmd.get("use") is False:
            value = {"use": False}
        else:
            raise bad
    st.pending = None
    top = st.stack[-1]
    if p.get("key") is not None:
        top["ctx"][p["key"]] = value
    else:
        top["answer"] = value


def _pending_commands(game: Game) -> list[dict]:
    p = game.state.pending
    kind = p["kind"]
    if kind == "cards" and "combos" in p:
        out = [{"cards": list(c)} for c in p["combos"]]
    elif kind == "cards":
        combos = (list(c) for k in range(p["min"], p["max"] + 1) for c in combinations(p["candidates"], k))
        out = [{"cards": c} for c in islice(combos, CHOICE_ENUM_LIMIT)]
    elif kind == "count":
        out = [{"count": n} for n in range(p["min"], p["max"] + 1)]
    elif kind == "demon":
        out = [{"target": u} for u in p["candidates"]]
    elif kind in ("zone", "option"):
        out = [{kind: o} for o in p["options"]]
    elif kind == "order":
        out = [{"order": list(o)} for o in permutations(p["cards"])]
    elif kind == "player":
        out = [{"target_player": t} for t in p["candidates"]]
    else:
        out = [{"use": False}] + [dict(sel, use=True) for sel in p["selections"]]
    return [dict(c, type="choose", player=p["player"]) for c in out]


# ---------------------------------------------------------------- 回合流程

def _start_turn(game: Game, batch: list[dict], player: int) -> None:
    st = game.state
    ps = st.players[player]
    st.turn += 1
    st.turn_player = player
    st.phase = MAIN
    ps.source_placed = False
    st.battle_snapshot, st.defer_win = None, False
    game.emit(batch, "turn_started", turn=st.turn, player=player)

    if ps.mana_down:
        game.emit(batch, "mana_returned", player=player, sources=list(ps.mana_down))
        ps.mana_up += ps.mana_down
        ps.mana_down.clear()
    for d in ps.demons():
        if d.status == TAPPED and equip_flag(game, d, "no_untap") is None:
            d.status = READY
            game.emit(batch, "demon_status", player=player, demon=d.uid, status=READY)
        elif d.status == ASLEEP:
            d.status = TAPPED
            game.emit(batch, "demon_status", player=player, demon=d.uid, status=TAPPED)
    todo = [d.uid for d in ps.demons() if game.face(d).id in TURN_START]
    if todo:        # 回合開始時的效果可能要問控制者(セイレーン),用框架逐一結算,結算完才抽牌
        st.stack.append({"kind": "turn_start", "player": player, "todo": todo, "ctx": {}})
    else:
        _begin_main(game, batch, player)


def _f_turn_start(game: Game, batch: list[dict], f: dict) -> None:
    player = f["player"]
    while f["todo"]:
        found = game.find_demon(f["todo"][0])
        effect = TURN_START.get(game.face(found[1]).id) if found is not None and found[0] == player else None
        if effect is not None:
            pending = effect(game, batch, player, found[1], f["ctx"])
            if pending is not None:
                game.state.pending = pending
                return
        f["todo"].pop(0)
        f["ctx"] = {}
        if game.state.departed:
            return
    _pop(game, f)
    _begin_main(game, batch, player)


def _begin_main(game: Game, batch: list[dict], player: int) -> None:
    """回合開始的效果結算完之後:抽牌(第 1 回合不抽,改成先放魔源)。
    規則的 1 張抽不到就判負;場上的仲魔讓人多抽的部分抽到牌堆空為止。"""
    st = game.state
    ps = st.players[player]
    first_turn = st.turn == 1
    if not first_turn:
        if not ps.deck:
            _game_over(game, batch, 1 - player, "deck_out")
            return
        uid = ps.deck.pop(0)
        ps.hand.append(uid)
        game.emit(batch, "card_drawn", player=player, card=uid)
        more = sum(TURN_DRAW.get(game.face(d).id, 0) for side in st.players for d in side.demons())
        Draw(more).run(game, batch, {"player": player})
    else:
        if any(game.card(u).type == "source" for u in ps.hand):
            st.must_place_source = True
        else:
            game.emit(batch, "first_turn_no_source", player=player)
            _end_turn(game, batch)


def _end_turn(game: Game, batch: list[dict]) -> None:
    st = game.state
    game.emit(batch, "turn_ended", turn=st.turn, player=st.turn_player)
    _expire_turn_effects(game, batch)
    st.stack.append({"kind": "next_turn"})      # 因回合結束而離場的仲魔先問完,才開始對手的回合


def _f_next_turn(game: Game, batch: list[dict], f: dict) -> None:
    _pop(game, f)
    _start_turn(game, batch, 1 - game.state.turn_player)


def _expire_turn_effects(game: Game, batch: list[dict]) -> None:
    """回合結束:本回合的降魔、魔法、封魔效果消失;因此氣絕的仲魔不給得點;デビライザー叫出的仲魔送墓地。"""
    st = game.state
    for p in (st.turn_player, 1 - st.turn_player):
        clear_pool(game, batch, p, "turn_end")      # 魔法產生的魔力不能留到之後的回合(官方 Q&A)
        st.players[p].extra_sources = 0
    expired = bool(st.lands)
    st.lands.clear()
    for p in (st.turn_player, 1 - st.turn_player):
        for d in list(st.players[p].demons()):
            if d.mods:
                d.mods.clear()
                expired = True
    if expired:
        game.emit(batch, "effects_expired")
    for p in (st.turn_player, 1 - st.turn_player):
        for d in list(st.players[p].demons()):
            if d.temp:
                _remove_demon(game, batch, p, d, "temp")
            elif d.damage >= game.hp_of(d):
                _faint(game, batch, p, d, None)


def forfeit(game: Game, player: int, reason: str = "forfeit") -> list[dict]:
    """player 棄權:對手獲勝,原因 forfeit。不論輪到誰、有沒有等待中的選擇都可以;對局已結束時拋 IllegalCommand。
    房間層判定 player 沒有回應、由對手結束對局時也走這裡,原因 absent。"""
    st = game.state
    if st.phase == GAME_OVER:
        raise IllegalCommand("game.over", "對局已結束")
    batch: list[dict] = []
    st.pending = None
    st.stack.clear()
    _game_over(game, batch, 1 - player, reason)
    game.log.extend(batch)
    return batch


def _game_over(game: Game, batch: list[dict], winner: int, reason: str) -> None:
    st = game.state
    st.phase = GAME_OVER
    st.winner = winner
    st.win_reason = reason
    game.emit(batch, "game_over", winner=winner, reason=reason)


def _gain_score(game: Game, batch: list[dict], player: int, amount: int, source: int) -> None:
    ps = game.state.players[player]
    ps.score += amount
    game.emit(batch, "score_gained", player=player, amount=amount, total=ps.score, demon=source)
    _check_win(game, batch)


def _check_win(game: Game, batch: list[dict]) -> None:
    """得點達標就結束;戰鬥到回合結束前的回應時機為止先不判(スモークボム可以把得點取消)。回合玩家優先。"""
    st = game.state
    if st.defer_win or st.phase == GAME_OVER:
        return
    for p in (st.turn_player, 1 - st.turn_player):
        if st.players[p].score >= WIN_SCORE:
            _game_over(game, batch, p, "score")
            return


# ---------------------------------------------------------------- 共用

def _from_hand(game: Game, player: int, uid, card_type: str) -> CardDef:
    if uid not in game.state.players[player].hand:
        raise IllegalCommand("card.not_in_hand", "手牌中沒有這張卡")
    card = game.card(uid)
    if card.type != card_type:
        raise IllegalCommand("card.wrong_type", f"這張卡不是{card_type}", {"expected": card_type})
    return card


def _own_demon(game: Game, player: int, uid) -> Demon:
    found = game.find_demon(uid)
    if found is None or found[0] != player:
        raise IllegalCommand("target.invalid", "目標必須是自己場上的仲魔", reason="own_demon")
    return found[1]


def _leave(game: Game, controller: int, d: Demon) -> None:
    """仲魔離場:疊著的卡與魔裝送進各自所有者的墓地。"""
    st = game.state
    ps = st.players[controller]
    if ps.battle is d:
        ps.battle = None
    else:
        ps.bench.remove(d)
    for u in d.stack + d.equips:
        st.players[game.owner(u)].trash.append(u)
    if game.face(d).id in SALVAGE:
        st.departed.append({"player": controller, "card": d.stack[-1]})


def _f_salvage(game: Game, batch: list[dict], f: dict) -> None:
    """ガネーシャ離場之後:控制者可以捨 1 張手牌,把牠(調和的只有最上面那張)從墓地收回所有者的手牌。"""
    from .effects.nodes import _discard
    st = game.state
    player, uid = f["player"], f["card"]
    if "answer" in f:
        _pop(game, f)
        if f["answer"]:
            owner = game.owner(uid)
            _discard(game, batch, player, f["answer"])
            st.players[owner].trash.remove(uid)
            st.players[owner].hand.append(uid)
            game.emit(batch, "demon_salvaged", player=player, card=uid, owner=owner)
        return
    hand = st.players[player].hand
    # 戰鬥中得點已經達標:這一場的勝負只有スモークボム能改,那時連這次離場一起取消,不用問
    decided = any(ps.score >= WIN_SCORE for ps in st.players)
    if decided or not hand or uid not in st.players[game.owner(uid)].trash:
        _pop(game, f)
        return
    st.pending = {"kind": "cards", "player": player, "reason": "salvage", "zone": "hand", "candidates": list(hand),
                  "min": 0, "max": 1, "card": uid}


def _faint(game: Game, batch: list[dict], controller: int, d: Demon, scorer: int | None) -> None:
    """仲魔氣絕:連同疊著的卡與魔裝送進各自所有者的墓地;scorer 得到它的得點。"""
    score = game.score_of(d)
    _leave(game, controller, d)
    game.emit(batch, "demon_fainted", player=controller, demon=d.uid, cards=d.stack + d.equips)
    if scorer is not None:
        _gain_score(game, batch, scorer, score, d.uid)


def _remove_demon(game: Game, batch: list[dict], controller: int, d: Demon, reason: str) -> None:
    """仲魔不經氣絕直接送墓地(合體的素材、封魔、ネクロマ被取下、デビライザー的回合結束),沒有人得點。"""
    _leave(game, controller, d)
    game.emit(batch, "demon_trashed", player=controller, demon=d.uid, cards=d.stack + d.equips, reason=reason)


def _check_faint(game: Game, batch: list[dict], d: Demon, cause: int) -> bool:
    """戰鬥以外的數值變化或效果傷害後檢查氣絕。得點給造成的玩家;讓自己的仲魔氣絕時無人得分(Project Decision)。"""
    found = game.find_demon(d.uid)
    if found is None or d.damage < game.hp_of(d):
        return False
    controller = found[0]
    _faint(game, batch, controller, d, cause if cause != controller else None)
    return True


# ---------------------------------------------------------------- 封魔的回應時機

def _window(game: Game, trigger: str, info: dict, players: list[int] | None = None) -> None:
    """開一個封魔的回應時機:問非回合玩家要不要翻開封魔(封魔只能在對手的回合翻開,官方 Q&A)。"""
    st = game.state
    queue = [1 - st.turn_player] if players is None else list(players)
    st.stack.append({"kind": "window", "trigger": trigger, "info": info, "queue": queue})


def open_dice(game: Game, batch: list[dict], player: int, by: int) -> None:
    """擲骰並開回應時機(マモンの要求);時機結束後由擲骰的一方讀 state.dice 的點數並清掉。"""
    game.state.dice = {"player": player, "by": by, "value": game.roll(batch, player, by)}
    _window(game, DICE, dict(game.state.dice))


def _seal_ctx(game: Game, player: int, uid: int, sel: dict, frame: dict) -> dict:
    ctx = _base_ctx(player, uid, sel, "seal", game.card(uid).attribute, ("seal", game.cards[uid].card_id))
    ctx["trigger"] = dict(frame["info"], kind=frame["trigger"])
    return ctx


def _seal_selections(game: Game, player: int, frame: dict) -> list[dict]:
    st = game.state
    ps = st.players[player]
    if ps.seal is None:
        return []
    effect = SEALS.get(game.cards[ps.seal].card_id)
    if effect is None or frame["trigger"] not in effect.triggers:
        return []
    return [sel for sel in _selections(game, effect, player)
            if _passes(game, effect, _seal_ctx(game, player, ps.seal, sel, frame))]


def _f_window(game: Game, batch: list[dict], f: dict) -> None:
    st = game.state
    if "answer" in f:
        ans, p = f.pop("answer"), f["asked"]
        ps = st.players[p]
        if ans["use"]:
            uid = ps.seal
            sel = {k: v for k, v in ans.items() if k != "use"}
            ps.seal = None
            st.players[game.owner(uid)].trash.append(uid)
            game.emit(batch, "seal_flipped", player=p, card=uid, trigger=f["trigger"], **sel)
            st.stack.append({"kind": "seal", "table": "seal", "card_id": game.cards[uid].card_id, "uid": uid,
                             "player": p, "index": 0, "ctx": _seal_ctx(game, p, uid, sel, f)})
        return
    if not f["queue"]:
        _pop(game, f)
        return
    p = f["asked"] = f["queue"].pop(0)
    sels = _seal_selections(game, p, f)
    if sels or (st.seal_ask_always and st.players[p].seal is not None):     # 沒有合法用法時只能回答不翻開
        st.pending = {"kind": "seal", "player": p, "seal": st.players[p].seal, "trigger": f["trigger"],
                      "selections": sels, "info": dict(f["info"])}


def _f_seal(game: Game, batch: list[dict], f: dict) -> None:
    if _run_steps(game, batch, f):
        _pop(game, f)


# ---------------------------------------------------------------- 行動

def _place_source(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    _from_hand(game, player, uid, "source")
    if _extra_source(game, ps, uid):
        ps.extra_sources -= 1           # 多放的次數只能放寶石,先用掉它,一般的 1 張留給其他魔源
    elif ps.source_placed:
        raise IllegalCommand("source.already_placed", "每回合只能放置一張魔源")
    else:
        ps.source_placed = True
    ps.hand.remove(uid)
    ps.mana_up.append(uid)
    game.state.must_place_source = False
    game.emit(batch, "source_placed", player=player, card=uid)
    _window(game, "source", {"card": uid})


def _extra_source(game: Game, ps: PlayerState, uid: int) -> bool:
    """這張魔源能不能用金のリンゴパイ多出來的次數放(只有マグネタイト、魔石)。"""
    return ps.extra_sources > 0 and game.card(uid).name_ja in ("マグネタイト", "魔石")


def _draw_mana(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    """天然石:先收回手牌、把魔力記進魔力池,不必等到付費時(官方 Q&A:收回後可以再放、再收回)。"""
    ps = game.state.players[player]
    uid = cmd.get("source")
    if uid not in ps.mana_up:
        raise IllegalCommand("payment.invalid", "只能用自己上魔力場的魔源,且不可重複")
    if where_paid(game.card(uid)) != HAND:
        raise IllegalCommand("source.no_draw", "這張魔源不能先取出魔力")
    ps.mana_up.remove(uid)
    game.state.players[game.owner(uid)].hand.append(uid)
    amount = game.card(uid).source_gain.white
    ps.pool["white"] += amount
    game.emit(batch, "mana_gained", player=player, color="white", amount=amount, by=uid, **ps.pool)


def _zone_free(ps: PlayerState, zone: str) -> bool:
    if len(ps.demons()) >= FIELD_LIMIT:
        return False
    return ps.battle is None if zone == "battle" else len(ps.bench) < BENCH_LIMIT


def _check_zone(ps: PlayerState, zone) -> None:
    if zone not in ("battle", "bench"):
        raise IllegalCommand("summon.zone", "zone 必須是 battle 或 bench")
    if len(ps.demons()) >= FIELD_LIMIT:
        raise IllegalCommand("summon.field_full", "場上已有 3 隻仲魔")
    if not _zone_free(ps, zone):
        raise IllegalCommand("summon.zone_occupied", "該區域已滿")


def _put(ps: PlayerState, demon: Demon, zone: str) -> None:
    if zone == "battle":
        ps.battle = demon
    else:
        ps.bench.append(demon)


def _play(game: Game, batch: list[dict], player: int, action: str, uid: int, trigger: str, **data) -> None:
    """從手牌使用仲魔或魔裝:費用付完、卡離開手牌之後先開封魔的回應時機,回應結束才出場
    (封魔是在卡片出場之前結算,官方 Q&A)。這段期間那張卡不在任何區域,由框架帶著。"""
    game.state.players[player].hand.remove(uid)
    game.emit(batch, "card_played", player=player, card=uid, action=action,
              **{k: v for k, v in data.items() if v is not None})
    game.state.stack.append({"kind": "play", "action": action, "player": player, "uid": uid, "trigger": trigger,
                             "stage": 0, "trashed": False, **data})


def _summon(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    card = _from_hand(game, player, uid, "demon")
    zone = cmd.get("zone")
    _check_zone(ps, zone)
    pay(game, batch, player, card.cost, cmd.get("payment"))
    _play(game, batch, player, "summon", uid, "summon", zone=zone)


def _harmonize(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    uid = cmd.get("card")
    card = _from_hand(game, player, uid, "demon")
    target = _own_demon(game, player, cmd.get("target"))
    if game.card(target.uid).name_ja != card.name_ja:
        raise IllegalCommand("harmonize.name", "只能疊在同名仲魔上")
    if len(target.stack) >= STACK_LIMIT:
        raise IllegalCommand("harmonize.full", "最多疊 3 張")
    pay(game, batch, player, harmonize_cost(card), cmd.get("payment"))
    _play(game, batch, player, "harmonize", uid, "summon", target=target.uid)


def _rank_up(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    """【ランクアップ】:不用費用,時機與召喚相同(官方 Q&A)。"""
    uid = cmd.get("card")
    card = _from_hand(game, player, uid, "demon")
    name = RANK_UP.get(card.id)
    if name is None:
        raise IllegalCommand("rank_up.none", "這張卡沒有升階")
    target = _own_demon(game, player, cmd.get("target"))
    if game.face(target).name_ja != name:
        raise IllegalCommand("rank_up.name", f"只能由{name}升階", {"name": name})
    _play(game, batch, player, "rank_up", uid, "summon", target=target.uid)


def harmonize_cost(card) -> Mana:
    """調和的費用:卡的費用加白 1。"""
    return Mana(card.cost.red, card.cost.blue, card.cost.white + 1)


def _necroma_targets(game: Game, player: int) -> list[int]:
    return [u for u in game.state.players[player].trash if game.card(u).type == "demon"]


def _equip(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    card = _from_hand(game, player, uid, "equip")
    target, zone = cmd.get("target"), cmd.get("zone")
    if EQUIP_FLAGS.get(card.id) == "necroma":
        # ネクロマ:裝在自己墓地的一隻仲魔上,把牠放到場上(target 是墓地中的卡,zone 是要放的區域)
        if target not in _necroma_targets(game, player):
            raise IllegalCommand("target.invalid", "目標必須是自己墓地中的仲魔", reason="own_trash_demon")
        _check_zone(ps, zone)
        action = "necroma"
    else:
        if zone is not None:
            raise IllegalCommand("target.invalid", "這張魔裝不能指定區域", reason="no_zone")
        found = game.find_demon(target)
        if found is None:
            raise IllegalCommand("target.invalid", "目標必須是場上的仲魔", reason="field_demon")
        if not fits_equip(game, card.id, found[1]):
            raise IllegalCommand("equip.attribute", "這張魔裝只能裝在指定屬性的仲魔上",
                                 {"attribute": EQUIP_ATTRIBUTE[card.id]})
        action = "equip"
    pay(game, batch, player, card.cost, cmd.get("payment"))
    _play(game, batch, player, action, uid, "equip", target=target, zone=zone)


def _discard_played(game: Game, batch: list[dict], f: dict) -> None:
    owner = game.owner(f["uid"])
    game.state.players[owner].trash.append(f["uid"])
    game.emit(batch, "card_trashed", card=f["uid"], owner=owner, player=f["player"], zone="play")


def _f_play(game: Game, batch: list[dict], f: dict) -> None:
    st = game.state
    player, uid, action = f["player"], f["uid"], f["action"]
    ps = st.players[player]
    if f["stage"] == 0:
        f["stage"] = 1
        _window(game, f["trigger"], {"card": uid, "action": action})
        return
    if f["trashed"]:                    # 魔除けのお札:沒有出場就進了墓地
        _pop(game, f)
        return

    if action == "summon" or (action == "harmonize" and "answer" in f):
        zone = f.pop("answer") if action == "harmonize" else f["zone"]
        _pop(game, f)
        if zone == "trash" or not _zone_free(ps, zone):
            _discard_played(game, batch, f)
            return
        _put(ps, Demon(uid=uid, stack=[uid]), zone)
        game.emit(batch, "demon_summoned", player=player, card=uid, zone=zone)
        _enter_draw(game, batch, player, uid)
    elif action == "rank_up":
        found = game.find_demon(f["target"])
        if found is None or found[0] != player:     # 原本的仲魔在回應中離場:不能升階,也不能改成召喚(官方 Q&A)
            _pop(game, f)
            _discard_played(game, batch, f)
            return
        old = found[1]
        if "answer" not in f:
            zones = (["battle"] if ps.battle in (None, old) else []) + (
                ["bench"] if sum(d is not old for d in ps.bench) < BENCH_LIMIT else [])
            if len(zones) > 1:
                st.pending = {"kind": "zone", "player": player, "options": zones, "reason": "rank_up", "card": uid}
                return
            f["answer"] = zones[0]
        _pop(game, f)
        _remove_demon(game, batch, player, old, "rank_up")
        _put(ps, Demon(uid=uid, stack=[uid]), f["answer"])
        game.emit(batch, "demon_summoned", player=player, card=uid, zone=f["answer"])
        Draw(1).run(game, batch, {"player": player})
    elif action == "harmonize":
        found = game.find_demon(f["target"])
        if found is not None and found[0] == player and len(found[1].stack) < STACK_LIMIT:
            _pop(game, f)
            found[1].stack.append(uid)
            game.emit(batch, "demon_harmonized", player=player, card=uid, demon=f["target"],
                      count=len(found[1].stack))
            _enter_draw(game, batch, player, uid)
            return
        # 場上那隻在回應中離場:手牌那張可以改成召喚,或送進墓地(官方 Q&A)
        zones = [z for z in ("battle", "bench") if _zone_free(ps, z)]
        st.pending = {"kind": "zone", "player": player, "options": zones + ["trash"], "reason": "harmonize_lost",
                      "card": uid}
    elif action == "necroma":
        _pop(game, f)
        if f["target"] not in ps.trash or not _zone_free(ps, f["zone"]):
            _discard_played(game, batch, f)
            return
        ps.trash.remove(f["target"])
        demon = Demon(uid=f["target"], stack=[f["target"]], equips=[uid])
        _put(ps, demon, f["zone"])
        game.emit(batch, "demon_summoned", player=player, card=f["target"], zone=f["zone"], by=uid,
                  from_zone="trash")
        game.emit(batch, "demon_equipped", player=player, card=uid, demon=demon.uid, controller=player)
        _check_faint(game, batch, demon, player)
    else:                               # equip
        if "answer" in f:
            ans = f.pop("answer")
            if not ans["use"]:
                _pop(game, f)
                _discard_played(game, batch, f)
                return
            f["target"] = ans["target"]
        found = game.find_demon(f["target"])
        if found is None:
            # 要裝的仲魔在回應中離場:可以改裝到別的仲魔,或放棄(官方 Q&A)
            others = [{"target": d.uid} for p in (player, 1 - player) for d in st.players[p].demons()
                      if fits_equip(game, game.cards[uid].card_id, d)]
            if not others:
                _pop(game, f)
                _discard_played(game, batch, f)
                return
            st.pending = {"kind": "retarget", "player": player, "source": uid, "selections": others,
                          "reason": "equip_lost"}
            return
        _pop(game, f)
        controller, target = found
        target.equips.append(uid)
        game.emit(batch, "demon_equipped", player=player, card=uid, demon=target.uid, controller=controller)
        _check_faint(game, batch, target, player)


def _enter_draw(game: Game, batch: list[dict], player: int, uid: int) -> None:
    """以召喚或調和出場時的抽牌(ラセツ等);合體、ネクロマ等其他方式不抽(官方 Q&A)。"""
    Draw(ENTER_DRAW.get(game.cards[uid].card_id, 0)).run(game, batch, {"player": player})


def _set_seal(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    # 不是封魔的卡也可以蓋在封魔區(不能當封魔翻開,官方 Q&A)
    if uid not in ps.hand:
        raise IllegalCommand("card.not_in_hand", "手牌中沒有這張卡")
    sac = cmd.get("sacrifice")
    if sac in ps.mana_up:
        ps.mana_up.remove(sac)
    elif sac in ps.mana_down:
        ps.mana_down.remove(sac)
    else:
        raise IllegalCommand("seal.sacrifice", "要從自己的上或下魔力場選一張魔源送進墓地")
    game.state.players[game.owner(sac)].trash.append(sac)
    ps.hand.remove(uid)
    old = ps.seal
    if old is not None:
        game.state.players[game.owner(old)].trash.append(old)
    ps.seal = uid
    game.emit(batch, "seal_set", player=player, sacrifice=sac, replaced=old)
    clear_pool(game, batch, player, "cost")     # 蓋封魔是需要費用的行動;魔法產生的魔力不能拿來付(官方 Q&A)
    _window(game, "set_seal", {})


# ---------------------------------------------------------------- 效果(降魔、魔法、封魔共用)

TARGET_FIELDS = ("target", "target_player", "attack_target")
TABLES = {"spell": SPELLS, "magic": MAGIC, "seal": SEALS, "equip_magic": EQUIP_MAGIC}


def _selections(game: Game, effect, player: int, source: Demon | None = None) -> list[dict]:
    """效果的每個可能選擇(目標欄位的組合,未經 check);沒有目標時唯一的選擇是 {}。"""
    spec = effect.target
    cands = spec.candidates(game, player, source)
    if spec.kind == NO_TARGET or effect.late_target:
        sels = [{}]                     # 先擲骰的效果:對象在擲骰之後才選
    elif spec.kind == PLAYER:
        sels = [{"target_player": t} for t in cands]
    else:
        sels = [{"target": t} for t in cands]
    attack = next((s for s in effect.steps if getattr(s, "uses_attack_target", False)), None)
    if attack is None:
        return sels
    out = []
    for sel in sels:
        ctx = {"player": player, "target": sel.get("target")}
        out += [dict(sel, attack_target=a) if a is not None else sel for a in attack.attack_options(game, ctx)]
    return out


def _magic_blocked(game: Game, ctx: dict) -> str | None:
    """魔法的目標仲魔有同屬性結界時回傳結界屬性(整個魔法無效,Project Decision)。"""
    if ctx["source_kind"] != "magic" or ctx["target"] is None or ctx["attribute"] is None:
        return None
    found = game.find_demon(ctx["target"])
    if found is None:
        return None
    return ctx["attribute"] if ctx["attribute"] in game.barriers_of(found[1]) else None


def _check_effect(game: Game, effect, ctx: dict, source: Demon | None = None) -> None:
    spec = effect.target
    cands = spec.candidates(game, ctx["player"], source)
    if spec.empty_no_effect and not cands:
        raise IllegalCommand("spell.no_effect", "沒有可以作用的對象", reason="no_target")
    field = {NO_TARGET: None, PLAYER: "target_player"}.get(spec.kind, "target")
    if effect.late_target and not ctx.get("late_done"):
        field = None                    # 使用時不指定對象;有沒有可以選的對象由擲骰的節點檢查
    for f in ("target", "target_player"):
        value = ctx[f]
        if f == field:
            if value not in cands:
                raise IllegalCommand("target.invalid", "不是這個效果能指定的目標", reason="not_allowed")
        elif value is not None:
            raise IllegalCommand("target.invalid", "這個效果不能指定這種目標", reason="wrong_kind")
    if ctx["attack_target"] is not None and not any(getattr(s, "uses_attack_target", False) for s in effect.steps):
        raise IllegalCommand("target.invalid", "這個效果不會發動攻擊", reason="no_attack")
    if _magic_blocked(game, ctx):
        return                  # 會被結界擋下:使用合法,不看效果本身能不能作用
    for step in effect.steps:
        step.check(game, ctx)


def _passes(game: Game, effect, ctx: dict, source: Demon | None = None) -> bool:
    try:
        _check_effect(game, effect, ctx, source)
    except IllegalCommand:
        return False
    return True


def _base_ctx(player: int, source: int, sel: dict, kind: str, attribute, effect: tuple) -> dict:
    ctx = {"player": player, "source": source, "source_kind": kind, "attribute": attribute,
           "effect": list(effect)}
    for f in TARGET_FIELDS:
        ctx[f] = sel.get(f)
    return ctx


def _spell_ctx(game: Game, player: int, uid: int, sel: dict) -> dict:
    return _base_ctx(player, uid, sel, "spell", game.card(uid).attribute, ("spell", game.cards[uid].card_id))


def _magic_ctx(game: Game, player: int, d: Demon, sel: dict) -> dict:
    return _base_ctx(player, d.uid, sel, "magic", game.attribute_of(d), ("magic", game.face(d).id))


def _equip_magic_ctx(game: Game, player: int, equip: int, sel: dict) -> dict:
    """魔裝給的「把魔裝的仲魔橫置來使用」的效果:當作魔法(官方 FAQ,2003),屬性只看效果文寫的傷害屬性。"""
    return _base_ctx(player, equip, sel, "magic", None, ("equip_magic", game.cards[equip].card_id))


def _targets_of(ctx: dict) -> dict:
    return {f: ctx[f] for f in TARGET_FIELDS if ctx[f] is not None}


def _run_steps(game: Game, batch: list[dict], f: dict) -> bool:
    """從 f["index"] 接著結算效果;回傳是否全部結算完。中途需要玩家選擇時設 pending 並回傳 False。
    結算時已經不能作用(對象在回應中離場等)就在那一步中止(effect_fizzled)。"""
    steps = TABLES[f["table"]][f["card_id"]].steps
    ctx = f["ctx"]
    while f["index"] < len(steps):
        try:
            result = steps[f["index"]].run(game, batch, ctx)
        except IllegalCommand as exc:
            if exc.code == "choice.invalid":
                raise
            game.emit(batch, "effect_fizzled", source=ctx["source"])
            f["index"] = len(steps)
            return True
        if isinstance(result, dict):
            game.state.pending = result
            return False
        if result == WAIT:                              # 擲骰後的回應時機:問完再重跑這一步
            return False
        f["index"] += 1
        if result == PUSHED or game.state.departed:     # 有仲魔離場要問:問完再做下一步
            return False
    return True


def _retarget(game: Game, batch: list[dict], f: dict, source: Demon | None = None) -> bool:
    """回應時機過後確認效果還能作用。回傳 True = 可以結算;False = 不結算或正在等使用者改選。
    指定的對象已經消失(離場)時,使用者可以改選別的對象或放棄;對象還在就不能改(官方 Q&A)。"""
    effect = TABLES[f["table"]][f["card_id"]]
    ctx = f["ctx"]
    if "answer" in f:
        ans = f.pop("answer")
        if not ans["use"]:
            game.emit(batch, "effect_fizzled", source=ctx["source"])
            return False
        for field in TARGET_FIELDS:
            ctx[field] = ans.get(field)
        game.emit(batch, "effect_retargeted", player=f["player"], source=ctx["source"], **_targets_of(ctx))
        return True
    if _passes(game, effect, ctx, source):
        return True
    spec = effect.target
    field = {NO_TARGET: None, PLAYER: "target_player"}.get(spec.kind, "target")
    gone = (field is not None and not effect.late_target
            and ctx[field] not in spec.candidates(game, ctx["player"], source))
    others = [sel for sel in _selections(game, effect, ctx["player"], source)
              if _passes(game, effect, dict(ctx, **{k: sel.get(k) for k in TARGET_FIELDS}), source)] if gone else []
    if not others:
        game.emit(batch, "effect_fizzled", source=ctx["source"])
        return False
    game.state.pending = {"kind": "retarget", "player": f["player"], "source": ctx["source"],
                          "selections": others, "reason": "target_lost"}
    f["stage"] = 1                      # 回答之後回到這一步
    return False


def _pay_then_check(game: Game, batch: list[dict], player: int, effect, ctx: dict, cost: Mana, payment) -> None:
    """先確認效果能用再付費。只有「付費送進墓地或收回手牌的魔源」能讓效果變得可用時(キャッシュバンク,官方 Q&A)
    才先付費再確認;仍然不能用的話由 submit 把狀態還原。"""
    try:
        _check_effect(game, effect, ctx)
    except IllegalCommand as exc:
        if exc.code != "spell.no_effect":
            raise
        pay(game, batch, player, cost, payment)
        _check_effect(game, effect, ctx)
        return
    pay(game, batch, player, cost, payment)


@contextmanager
def _as_paid(game: Game, player: int, option: list[int]):
    """暫時當作已經付掉 option:送進墓地的、收回手牌的魔源先放過去。回傳有沒有這種魔源。"""
    ps = game.state.players[player]
    moved = {place: [u for u in option if where_paid(game.card(u)) == place] for place in (TRASH, HAND)}
    ps.trash += moved[TRASH]
    ps.hand += moved[HAND]
    try:
        yield bool(moved[TRASH] or moved[HAND])
    finally:
        del ps.trash[len(ps.trash) - len(moved[TRASH]):]
        del ps.hand[len(ps.hand) - len(moved[HAND]):]


def _cast_payment(game: Game, player: int, effect, ctx: dict, cost: Mana) -> tuple[bool, list[int] | None]:
    """legal_commands 用:(能不能用, 要指定的 payment)。效果現在就能用時不指定;
    否則看付費送進墓地或收回手牌的魔源能不能讓它變得能用(見 _pay_then_check),依支付方式的順序取第一種,
    是自動挑選的那一種時也不指定。"""
    if _passes(game, effect, ctx):
        return True, None
    for i, option in enumerate(payment_options(game, player, cost)):
        with _as_paid(game, player, option) as moved:
            if moved and _passes(game, effect, ctx):
                return True, (None if i == 0 else option)
    return False, None


def _command_cost(game: Game, cmd: dict) -> Mana | None:
    """合法指令要付的費用;不付費的指令是 None。"""
    kind = cmd["type"]
    if kind in ("summon", "equip", "cast_spell"):
        return game.card(cmd["card"]).cost
    if kind == "harmonize":
        return harmonize_cost(game.card(cmd["card"]))
    if kind == "use_magic" and cmd.get("equip") is None:
        return game.face(game.find_demon(cmd["demon"])[1]).ability.cost
    return None


def payment_choices(game: Game, cmd: dict) -> list[list[int]] | None:
    """合法指令 cmd 的支付方式(快照的 payments 用):第一種是送出時預設的付法。
    不付費、或費用全由魔力池支付時是 None。指令帶 payment 時(付費的魔源讓降魔可用)只列能讓它合法的方式。"""
    cost = _command_cost(game, cmd)
    player = cmd.get("player", game.state.turn_player)
    if cost is None or after_pool(game, player, cost).total == 0:
        return None
    options = payment_options(game, player, cost)
    if "payment" not in cmd:
        return options
    effect = SPELLS[game.cards[cmd["card"]].card_id]
    ctx = _spell_ctx(game, player, cmd["card"], {f: cmd.get(f) for f in TARGET_FIELDS})
    out = []
    for option in options:
        with _as_paid(game, player, option) as moved:
            if moved and _passes(game, effect, ctx):
                out.append(option)
    return out


def _cast_commands(game: Game, player: int, uid: int, effect, cost: Mana) -> list[dict]:
    out = []
    for sel in _selections(game, effect, player):
        ok, payment = _cast_payment(game, player, effect, _spell_ctx(game, player, uid, sel), cost)
        if ok:
            out.append(dict({"type": "cast_spell", "card": uid}, **sel, **({"payment": payment} if payment else {})))
    return out


def _cast_spell(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    card = _from_hand(game, player, uid, "spell")
    effect = SPELLS.get(card.id)
    if effect is None:
        raise IllegalCommand("effect.unsupported", "這張降魔的效果尚未支援", reason="spell")
    ctx = _spell_ctx(game, player, uid, cmd)
    _pay_then_check(game, batch, player, effect, ctx, card.cost, cmd.get("payment"))
    ps.hand.remove(uid)
    game.emit(batch, "spell_cast", player=player, card=uid, target=ctx["target"],
              **{k: v for k, v in _targets_of(ctx).items() if k != "target"})
    game.state.stack.append({"kind": "spell", "table": "spell", "card_id": card.id, "uid": uid, "player": player,
                             "index": 0, "ctx": ctx, "stage": 0, "nullified": False, "trashed": False})


def _f_spell(game: Game, batch: list[dict], f: dict) -> None:
    st = game.state
    uid = f["uid"]

    def trash() -> None:
        if not f["trashed"]:
            st.players[game.owner(uid)].trash.append(uid)
            f["trashed"] = True

    if f["stage"] == 0:
        f["stage"] = 1
        if not SPELLS[f["card_id"]].no_response:
            _window(game, "spell", {"card": uid, "action": "spell"})
    elif f["stage"] == 1:
        f["stage"] = 2
        effect = SPELLS[f["card_id"]]
        # 發動攻擊的降魔先進墓地再戰鬥(Project Decision,使用者 2026-11-20);其他降魔在效果結算後進墓地
        if any(getattr(step, "uses_attack_target", False) for step in effect.steps):
            trash()
        if f["nullified"]:
            f["index"] = len(effect.steps)
        elif not _retarget(game, batch, f):
            if game.state.pending is None:
                f["index"] = len(effect.steps)
    elif _run_steps(game, batch, f):
        trash()
        _pop(game, f)
        if f["ctx"].get("attacked"):
            st.stack.append({"kind": "attack_end", "player": f["player"]})


def _use_magic(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    d = _own_demon(game, player, cmd.get("demon"))
    equip = cmd.get("equip")
    sel = {f: cmd.get(f) for f in TARGET_FIELDS}
    if equip is not None:               # 魔裝給的效果(マジックの御香):由魔裝的仲魔的控制者使用,沒有費用
        card_id = game.cards[equip].card_id if equip in d.equips else None
        effect = EQUIP_MAGIC.get(card_id)
        if effect is None:
            raise IllegalCommand("magic.none", "這隻仲魔沒有裝著可以這樣使用的魔裝", reason="equip")
        table, name, cost = "equip_magic", game.card(equip).name_ja, Mana()
        ctx = _equip_magic_ctx(game, player, equip, sel)
    else:
        card = game.face(d)
        ability = card.ability
        if ability is None or ability.kind != "magic":
            raise IllegalCommand("magic.none", "這隻仲魔沒有魔法", reason="magic")
        effect = MAGIC.get(card.id)
        if effect is None:
            raise IllegalCommand("effect.unsupported", "這個魔法的效果尚未支援", reason="magic")
        table, card_id, name, cost = "magic", card.id, ability.name, ability.cost
    if d.status != READY:
        raise IllegalCommand("magic.not_ready", "橫置或沉睡的仲魔不能使用魔法")
    if equip is None:
        if effect.target is SELF and sel["target"] is None:
            sel["target"] = d.uid
        ctx = _magic_ctx(game, player, d, sel)
    _check_effect(game, effect, ctx, d)
    pay(game, batch, player, cost, cmd.get("payment"))
    game.emit(batch, "magic_used", player=player, demon=d.uid, magic=name, target=ctx["target"],
              **({"equip": equip} if equip is not None else {}),
              **{k: v for k, v in _targets_of(ctx).items() if k != "target"})
    d.status = TAPPED
    game.emit(batch, "demon_status", player=player, demon=d.uid, status=TAPPED, by=d.uid)
    game.state.stack.append({"kind": "magic", "table": table, "card_id": card_id, "demon": d.uid, "equip": equip,
                             "player": player, "index": 0, "ctx": ctx, "stage": 0})


def _f_magic(game: Game, batch: list[dict], f: dict) -> None:
    ctx = f["ctx"]
    if f["stage"] == 0:
        f["stage"] = 1
        _window(game, "magic", {"demon": f["demon"]})
    elif f["stage"] == 1:
        f["stage"] = 2
        steps = TABLES[f["table"]][f["card_id"]].steps
        found = game.find_demon(f["demon"])
        barrier = _magic_blocked(game, ctx)
        if found is not None and f.get("equip") is not None and f["equip"] not in found[1].equips:
            found = None                # 魔裝在回應中離開了仲魔:它的效果不結算(Inferred)
        if found is None:               # 使用魔法的仲魔在回應中離場:魔法不結算(Inferred)
            game.emit(batch, "effect_fizzled", source=ctx["source"])
            f["index"] = len(steps)
        elif barrier:
            game.emit(batch, "magic_nullified", demon=ctx["target"], by=f["demon"], barrier=barrier)
            f["index"] = len(steps)
        elif not _retarget(game, batch, f, found[1]):
            if game.state.pending is None:
                f["index"] = len(steps)
    elif _run_steps(game, batch, f):
        _pop(game, f)
        if ctx.get("attacked"):
            game.state.stack.append({"kind": "attack_end", "player": f["player"]})


def _swap(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    target = _own_demon(game, player, cmd.get("target"))
    if target is ps.battle:
        if len(ps.bench) >= BENCH_LIMIT:
            raise IllegalCommand("swap.invalid", "備戰區已滿,請指定要換上來的備戰區仲魔")
        ps.battle = None
        ps.bench.append(target)
        game.emit(batch, "demon_moved", player=player, demon=target.uid, zone="bench")
    else:
        i = ps.bench.index(target)
        old = ps.battle
        ps.battle = target
        if old is None:
            del ps.bench[i]
        else:
            ps.bench[i] = old
        game.emit(batch, "demon_moved", player=player, demon=target.uid, zone="battle",
                  swapped=old.uid if old else None)


def _end_turn_cmd(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    game.state.stack.append({"kind": "end_turn"})
    _window(game, "end_turn", {})


def _f_end_turn(game: Game, batch: list[dict], f: dict) -> None:
    _pop(game, f)
    _end_turn(game, batch)


# ---------------------------------------------------------------- 戰鬥

def _choose_defender(opp: PlayerState, target) -> Demon | None:
    """一般攻擊規則的攻擊對象:對手交戰區優先;空著時要指定一隻備戰區仲魔;都沒有時直接攻擊(None)。"""
    if opp.battle is not None:
        if target not in (None, opp.battle.uid):
            raise IllegalCommand("attack.target", "對手交戰區有仲魔時只能攻擊它", reason="battle_first")
        return opp.battle
    if opp.bench:
        defender = next((d for d in opp.bench if d.uid == target), None)
        if defender is None:
            raise IllegalCommand("attack.target", "對手交戰區沒有仲魔,要指定一隻備戰區仲魔", reason="need_bench")
        return defender
    if target is not None:
        raise IllegalCommand("attack.target", "對手場上沒有仲魔", reason="no_demon")
    return None


def _attack(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    st = game.state
    me, opp = st.players[player], st.players[1 - player]
    attacker = me.battle
    if attacker is None:
        raise IllegalCommand("attack.no_attacker", "交戰區沒有仲魔")
    if attacker.status != READY:
        raise IllegalCommand("attack.not_ready", "橫置或沉睡的仲魔不能攻擊")
    if equip_flag(game, attacker, "no_attack") is not None:
        raise IllegalCommand("attack.forbidden", "這隻仲魔的魔裝使牠不能攻擊")
    defender = _choose_defender(opp, cmd.get("target"))
    st.stack.append({"kind": "attack_end", "player": player})
    push_battle(game, player, attacker, defender)


def push_battle(game: Game, player: int, attacker: Demon, defender: Demon | None) -> None:
    """把一場戰鬥推上結算堆疊(一般攻擊與以效果發動的攻擊共用);不含回合結束。"""
    game.state.stack.append({"kind": "battle", "player": player, "attacker": attacker.uid,
                             "defender": defender.uid if defender else None, "direct": defender is None,
                             "stage": 0, "smoke": False, "no_counter": False})


def _f_attack_end(game: Game, batch: list[dict], f: dict) -> None:
    """戰鬥之後、進入回合結束之前:再開一次封魔的回應時機(官方 Q&A),然後才判定得點的勝負並結束回合。"""
    st = game.state
    if "stage" not in f:
        f["stage"] = 1
        game.emit(batch, "battle_ended", player=f["player"])
        _window(game, "end_turn", {"after_battle": True})
        return
    _pop(game, f)
    st.defer_win = False
    _check_win(game, batch)
    if st.phase != GAME_OVER:
        _end_turn(game, batch)


def _undo_battle(game: Game, player: int, seal_uid: int) -> None:
    """スモークボム:把雙方的盤面還原成這場戰鬥結算之前(傷害、氣絕、得點、必殺都當作沒發生)。
    戰鬥開始結算之後只有戰鬥本身和這張封魔動過盤面,所以還原之後只要再把封魔放回墓地。"""
    st = game.state
    st.players = copy.deepcopy(st.battle_snapshot)
    ps = st.players[player]
    if ps.seal == seal_uid:
        ps.seal = None
        st.players[game.owner(seal_uid)].trash.append(seal_uid)


def _use_finisher(game: Game, batch: list[dict], f: dict, player: int, me: Demon, other: Demon | None,
                  role: str) -> bool:
    """me 的【必殺】在條件成立時自動生效(不詢問控制者)。回傳 False = 擲出骰子、開了回應時機,問完要再呼叫一次。
    要由控制者決定次數的必殺(オニ)先由 _f_battle 問過,答案在 f["answer"];選 0 次就是不使用。"""
    fin = FINISHERS.get(game.face(me).id)
    if f.pop("rolling", False):
        f["roll"], game.state.dice = game.state.dice["value"], None
        fin.apply(game, batch, player, me, other, f)
        return True
    if fin is not None and fin.usable(game, me, other, role):
        if hasattr(fin, "prompt") and not f.get("answer"):
            f.pop("answer", None)
            return True
        game.emit(batch, "finisher_used", player=player, demon=me.uid)
        if getattr(fin, "rolls", False):
            f["rolling"] = True
            open_dice(game, batch, player, me.uid)
            return False
        fin.apply(game, batch, player, me, other, f)
    return True


def _strikes_first(game: Game, attacker: Demon, defender: Demon | None) -> bool:
    """被攻擊的仲魔能不能先制反擊:正位、有這個必殺或被クイックバスター指定,而且攻擊方沒有「反撃されない」(官方 Q&A)。"""
    if defender is None or defender.status != READY:
        return False
    fin = FINISHERS.get(game.face(attacker).id)
    if getattr(fin, "no_counter", False):
        return False
    return (getattr(FINISHERS.get(game.face(defender).id), "first_strike", False)
            or any(m.get("first_strike") for m in defender.mods))


def _f_battle(game: Game, batch: list[dict], f: dict) -> None:
    """戰鬥。f["stage"] 依序是:
    0 宣告,開封魔的回應(attack)→ open 決定順序 →(first 先制反擊,開回應 counter)→ attack 攻擊方的必殺與攻擊,
    開回應(counter)→ counter 反擊。必殺的擲骰會停在該階段(f["rolling"]),回應結束後接著做。"""
    st = game.state
    p = f["player"]
    if f["stage"] == 0:
        f["stage"] = "open"
        game.emit(batch, "attack_declared", player=p, attacker=f["attacker"], target=f["defender"])
        _window(game, "attack", {"attacker": f["attacker"], "defender": f["defender"]})
        return

    def finish() -> None:
        for uid in (f["attacker"], f["defender"]):
            found = game.find_demon(uid) if uid is not None else None
            if found is not None:
                found[1].mods[:] = [m for m in found[1].mods if m["until"] != "battle"]
        _pop(game, f)

    def begin() -> None:                # 盤面從這裡開始會因戰鬥改變:存下來給スモークボム回溯
        if not f.get("begun"):
            f["begun"] = True
            st.battle_snapshot, st.defer_win = copy.deepcopy(st.players), True

    def respond(stage: str) -> None:    # 反擊 / 攻擊之前可以翻開封魔(官方 Q&A)
        f["stage"] = stage
        _window(game, "counter", {"attacker": f["attacker"], "defender": f["defender"]})

    found_a = game.find_demon(f["attacker"])
    found_d = game.find_demon(f["defender"]) if f["defender"] is not None else None
    # 攻擊方或原本的攻擊對象在回應中離場:這場戰鬥(或反擊)不再進行,沒有傷害也沒有得點(Inferred)
    if f["smoke"] or found_a is None or (found_d is None and not (f["direct"] and f["defender"] is None)):
        if not f["smoke"] and f["stage"] == "open":
            game.emit(batch, "battle_cancelled")
        finish()
        return
    attacker = found_a[1]
    defender = found_d[1] if found_d else None

    if f["stage"] == "open":
        if attacker.status == READY:
            f["stage"] = "first" if _strikes_first(game, attacker, defender) else "attack"
            return
        # 攻擊方在回應中變成橫置或沉睡:攻擊不進行(沒有必殺、傷害、直接攻擊的得點),但被攻擊的仲魔照樣反擊(官方 Q&A)
        begin()
        game.emit(batch, "attack_stopped", player=p, demon=attacker.uid, status=attacker.status)
        if defender is None or defender.status != READY:
            finish()
        else:
            respond("counter")
        return

    if f["stage"] == "attack":
        if attacker.status != READY:    # 先制反擊之後的回應讓攻擊方不能攻擊了
            game.emit(batch, "attack_stopped", player=p, demon=attacker.uid, status=attacker.status)
            finish()
            return
        fin = FINISHERS.get(game.face(attacker).id)
        if (fin is not None and hasattr(fin, "prompt") and "answer" not in f
                and fin.usable(game, attacker, defender, "attack")):
            st.pending = fin.prompt(game, p, attacker)
            return
        begin()
        if not _use_finisher(game, batch, f, p, attacker, defender, "attack"):
            return
        if game.find_demon(f["attacker"]) is None:      # 必殺讓攻擊方自己氣絕(オニ):不攻擊(官方 Q&A)
            finish()
        elif defender is None:
            _gain_score(game, batch, p, game.score_of(attacker), attacker.uid)
            finish()
        elif (_strike(game, batch, p, attacker, 1 - p, defender) or f["no_counter"] or f.get("countered")
                or defender.status != READY):
            finish()
        else:
            respond("counter")
        return

    # first(先制反擊)或 counter(反擊)
    first = f["stage"] == "first"
    if defender.status != READY:        # 回應之後被攻擊的仲魔不能反擊了
        finish()
        return
    begin()
    if not f.get("rolling"):
        game.emit(batch, "counterattack", player=1 - p, attacker=defender.uid, target=attacker.uid,
                  **({"first": True} if first else {}))
    if not _use_finisher(game, batch, f, 1 - p, defender, attacker, "first" if first else "counter"):
        return
    fainted = _strike(game, batch, 1 - p, defender, p, attacker)
    if fainted or not first:
        finish()
        return
    f["countered"] = True
    respond("attack")


def _strike(game: Game, batch: list[dict], striker_player: int, striker: Demon,
            target_player: int, target: Demon) -> bool:
    """striker 以攻擊力打 target;回傳 target 是否氣絕。"""
    if game.attribute_of(striker) in game.barriers_of(target):
        game.emit(batch, "attack_nullified", demon=target.uid, by=striker.uid, barrier=game.attribute_of(striker))
        return False
    blocked = game.damage_block(target, game.attribute_of(striker))
    if blocked is not None:             # ホーリーバリア
        game.emit(batch, "damage_nullified", demon=target.uid, by=striker.uid, **blocked)
        return False
    amount = game.attack_of(striker)
    target.damage += amount
    game.emit(batch, "damage_dealt", player=target_player, demon=target.uid, amount=amount,
              total=target.damage, by=striker.uid, attribute=game.attribute_of(striker))
    if target.damage >= game.hp_of(target):
        _faint(game, batch, target_player, target, striker_player)
        return True
    return False


ACTIONS = {
    "place_source": _place_source,
    "summon": _summon,
    "harmonize": _harmonize,
    "rank_up": _rank_up,
    "draw_mana": _draw_mana,
    "equip": _equip,
    "set_seal": _set_seal,
    "cast_spell": _cast_spell,
    "use_magic": _use_magic,
    "swap": _swap,
    "attack": _attack,
    "end_turn": _end_turn_cmd,
}

FRAMES = {
    "mulligan": _f_mulligan,
    "window": _f_window,
    "seal": _f_seal,
    "play": _f_play,
    "spell": _f_spell,
    "magic": _f_magic,
    "end_turn": _f_end_turn,
    "battle": _f_battle,
    "attack_end": _f_attack_end,
    "turn_start": _f_turn_start,
    "next_turn": _f_next_turn,
    "salvage": _f_salvage,
}


# ---------------------------------------------------------------- 可行的指令(自我對戰 / NPC / UI 提示用)

def legal_commands(game: Game) -> list[dict]:
    """目前被等待的玩家可送出的指令(付費一律自動挑選)。
    等待選擇(pending)時列出 choose 指令;「選卡」的組合太多時只列前 CHOICE_ENUM_LIMIT 種。"""
    st = game.state
    if st.phase == GAME_OVER:
        return []
    if st.pending is not None:
        return _pending_commands(game)
    p = st.turn_player
    ps, opp = st.players[p], st.players[1 - p]
    out: list[dict] = []
    out += [{"type": "place_source", "card": u} for u in ps.hand
            if game.card(u).type == "source" and (not ps.source_placed or _extra_source(game, ps, u))]
    if st.must_place_source:
        return [dict(c, player=p) for c in out]
    zones = ([] if ps.battle else ["battle"]) + (["bench"] if len(ps.bench) < BENCH_LIMIT else [])
    if len(ps.demons()) >= FIELD_LIMIT:
        zones = []
    for u in ps.hand:
        card = game.card(u)
        if card.type == "demon":
            if auto_payment(game, p, card.cost) is not None:
                out += [{"type": "summon", "card": u, "zone": z} for z in zones]
            if auto_payment(game, p, harmonize_cost(card)) is not None:
                out += [{"type": "harmonize", "card": u, "target": d.uid} for d in ps.demons()
                        if game.card(d.uid).name_ja == card.name_ja and len(d.stack) < STACK_LIMIT]
            if card.id in RANK_UP:
                out += [{"type": "rank_up", "card": u, "target": d.uid} for d in ps.demons()
                        if game.face(d).name_ja == RANK_UP[card.id]]
        elif card.type == "equip" and auto_payment(game, p, card.cost) is not None:
            if EQUIP_FLAGS.get(card.id) == "necroma":
                out += [{"type": "equip", "card": u, "target": t, "zone": z}
                        for t in _necroma_targets(game, p) for z in zones]
            else:
                out += [{"type": "equip", "card": u, "target": d.uid} for d in ps.demons() + opp.demons()
                        if fits_equip(game, card.id, d)]
        elif card.type == "spell" and card.id in SPELLS and auto_payment(game, p, card.cost) is not None:
            out += _cast_commands(game, p, u, SPELLS[card.id], card.cost)
        elif card.type == "seal" and (ps.mana_up or ps.mana_down):
            # 不是封魔的卡也可以蓋(set_seal 接受任何手牌),但只把封魔列進可行的指令
            out.append({"type": "set_seal", "card": u, "sacrifice": (ps.mana_down or ps.mana_up)[0]})
    out += [{"type": "draw_mana", "source": u} for u in ps.mana_up if where_paid(game.card(u)) == HAND]
    for d in ps.demons():
        card = game.face(d)
        effect = MAGIC.get(card.id)
        if effect is None or d.status != READY or auto_payment(game, p, card.ability.cost) is None:
            continue
        out += [dict({"type": "use_magic", "demon": d.uid}, **sel) for sel in _selections(game, effect, p, d)
                if _passes(game, effect, _magic_ctx(game, p, d, sel), d)]
    for d in ps.demons():
        for u in d.equips if d.status == READY else []:
            effect = EQUIP_MAGIC.get(game.cards[u].card_id)
            if effect is not None:
                out += [dict({"type": "use_magic", "demon": d.uid, "equip": u}, **sel)
                        for sel in _selections(game, effect, p, d)
                        if _passes(game, effect, _equip_magic_ctx(game, p, u, sel), d)]
    for d in ps.bench:
        out.append({"type": "swap", "target": d.uid})
    if ps.battle and len(ps.bench) < BENCH_LIMIT:
        out.append({"type": "swap", "target": ps.battle.uid})
    if ps.battle and ps.battle.status == READY and equip_flag(game, ps.battle, "no_attack") is None:
        if opp.battle or not opp.bench:
            out.append({"type": "attack"})
        else:
            out += [{"type": "attack", "target": d.uid} for d in opp.bench]
    out.append({"type": "end_turn"})
    return [dict(c, player=p) for c in out]
