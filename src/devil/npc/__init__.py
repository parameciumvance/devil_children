"""NPC 對手:從合法指令中挑一個(見 npc-opponent design)。

做法是一步前瞻加投影:對每個合法指令在複本上試跑,把自己這回合「收尾」(攻擊或結束回合)、
對手最好的一次收尾、自己下一回合最好的一次攻擊都算進去,再以盤面評估比較。NPC 只使用自己看得到的資訊:
複本的牌堆重新洗過、骰子用另一個亂數,對手的手牌只看張數,對手蓋著的封魔當作不會翻開。
怎麼做都輸時不放棄:改看執行後的盤面評估,在會讓手牌減少的行動中挑比現在好的。
"""
from __future__ import annotations

import random

from ..engine import Game, awaited_player, legal_commands
from ..engine.payment import BLUE, HAND, RED, STONE, source_kind, where_paid
from .evaluate import DECK_LOW, WIN, evaluate
from .simulate import apply, clone

EPS = 0.01              # 非收尾的行動至少要比直接收尾好這麼多才做
DICE_SAMPLES = 3        # 會擲骰的指令取幾次平均
OPTION_CAP = 40         # 一次決策最多評估幾個非收尾的指令
NESTED_CAP = 8          # 複本中自己的選擇最多比較幾個選項
FOLLOW_CAP = 12         # 得到魔力之後,最多再試幾個接著做的行動
TERMINAL = ("attack", "end_turn")
NO_COST = ("place_source", "draw_mana", "rank_up", "swap")     # 不付費的行動:用不到魔力池
LATER = 0.9             # 推演中越晚分出的勝負打越多折:必輸時拖延(給對手失誤的機會),能贏時當場贏
HAND_PLAYS = ("place_source", "summon", "harmonize", "rank_up", "equip", "cast_spell", "set_seal")     # 會讓手牌減少的行動
USEFUL = 4.0            # 看到的牌堆最上面那張,有用程度(_usefulness)到這裡就算有用
# 不比較盤面、改用 _estimate 回答的選擇:複本的牌堆重新洗過,試跑看不出排法與捨留的差別;捨 1 換 1 的手牌張數也不變
ESTIMATED = ("reorder", "peek_trash", "salvage")


def choose_command(game: Game, me: int, rng: random.Random | None = None) -> dict:
    """回傳 NPC(玩家 me)現在要送出的指令;呼叫時必須輪到 me。"""
    assert awaited_player(game) == me
    rng = rng or random.Random()
    legal = legal_commands(game)
    if len(legal) == 1:
        return legal[0]
    if game.state.pending is not None:
        if game.state.pending.get("reason") == "mulligan":          # 起手沒有魔源:一律重抽
            return next(c for c in legal if c["option"] == "redraw")
        if game.state.pending.get("reason") in ESTIMATED:
            return _estimate(game, game.state.pending)
        return _pick(game, me, [(_value(game, me, c, rng), c) for c in legal], rng)[1]
    ends = [c for c in legal if c["type"] in TERMINAL]
    others = [c for c in _distinct(game, _without_idle_draws(game, me, legal)) if c["type"] not in TERMINAL][:OPTION_CAP]
    if not ends:                                    # 先攻首回合:只能放置魔源
        return _pick(game, me, [(_value(game, me, c, rng), c) for c in others], rng)[1]
    base, best_end = _pick(game, me, [(_value(game, me, c, rng), c) for c in ends], rng)
    if not others:
        return best_end
    value, best = _pick(game, me, [(_value(game, me, c, rng), c) for c in others], rng)
    if value > base + EPS:
        return best
    if base <= -WIN * LATER ** 2:                   # 怎麼做都輸(不論遠近):不放棄,照常出牌
        return _keep_playing(game, me, others, rng) or best_end
    return best_end


def _pick(game: Game, me: int, scored: list[tuple[float, dict]], rng: random.Random) -> tuple[float, dict]:
    """取推演值最大的 (值, 指令)。同分時不依清單順序:先比執行後立刻的盤面評估,
    再比偏好(結束回合優先於攻擊;放置魔源見 _source_preference)。"""
    top = max(round(v, 6) for v, _ in scored)
    tied = [(v, c) for v, c in scored if round(v, 6) == top]
    if len(tied) == 1:
        return tied[0]
    return max(tied, key=lambda t: (_immediate(game, me, t[1], rng), _preference(game, me, t[1])))


def _immediate(game: Game, me: int, cmd: dict, rng: random.Random) -> float:
    """執行 cmd、途中的選擇以預設答法答完之後的盤面評估(不推演之後的回合)。"""
    sim = clone(game, rng)
    apply(sim, cmd)
    _resolve(sim, me, depth=0)
    return round(evaluate(sim, me), 6)


def _preference(game: Game, me: int, cmd: dict) -> tuple:
    if cmd["type"] == "end_turn":
        return (1,)
    if cmd["type"] == "place_source":
        return (0,) + _source_preference(game, me, cmd["card"])
    return (0,)


def _source_preference(game: Game, me: int, uid: int) -> tuple:
    """放哪一張魔源:寶石優先於其他魔源(付完留在魔力場);寶石之間先放手牌缺得多的顏色,一樣時紅。
    缺 = 手牌中魔源以外的卡最大的該色費用 − 魔力場的該色寶石數。"""
    kind = source_kind(game.card(uid))
    if kind not in (RED, BLUE):                     # 天然石付完回手牌,比付完就沒了的水晶、金幣好
        return (0, 1 if kind == STONE else 0, 0)
    ps = game.state.players[me]
    costs = [game.card(u).cost for u in ps.hand if game.card(u).type != "source"]
    have = [source_kind(game.card(u)) for u in ps.mana_up + ps.mana_down]
    need = max((c.red if kind == RED else c.blue for c in costs), default=0)
    short = max(0, need - have.count(kind))
    return (1, short, 1 if kind == RED else 0)


def _keep_playing(game: Game, me: int, others: list[dict], rng: random.Random) -> dict | None:
    """必輸時(投影都是輸,比不出差別):不推演對手,只看執行後的盤面評估,
    在會讓手牌減少的行動中挑比現在好的。只限這些行動,手牌有限,所以不會空轉。"""
    now, best, best_value = evaluate(game, me), None, None
    for c in others:
        if c["type"] not in HAND_PLAYS:
            continue
        sim = clone(game, rng)
        apply(sim, c)
        _resolve(sim, me, depth=1)
        v = evaluate(sim, me)
        if best_value is None or v > best_value:
            best, best_value = c, v
    return best if best_value is not None and best_value > now + EPS else None


def _value(game: Game, me: int, cmd: dict, rng: random.Random) -> float:
    """在複本上執行 cmd 之後的投影值;會擲骰時取幾次平均(マモンの要求的重擲:1–6 各算一次)。"""
    total, runs = 0.0, 1
    pending = game.state.pending
    reroll = pending is not None and pending.get("trigger") == "dice" and cmd.get("use")
    i = 0
    while i < runs:
        sim = clone(game, rng)
        if reroll:
            runs = 6
            sim.state.dice_queue = [i + 1]
        events = apply(sim, cmd)
        events += _resolve(sim, me, depth=2)
        if i == 0 and not reroll and any(e["type"] == "dice_rolled" for e in events):
            runs = DICE_SAMPLES
        value = _project(sim, me)
        if _pool_total(sim, me) > _pool_total(game, me) or _returns(game, cmd) and _pool_total(sim, me):
            value = max(value, _follow_up(sim, me))
        total += value
        i += 1
    return total / runs


def _pool_total(game: Game, me: int) -> int:
    return sum(game.state.players[me].pool.values())


def _returns(game: Game, cmd: dict) -> bool:
    """cmd 是放置天然石(付完回手牌的魔源)。"""
    return cmd["type"] == "place_source" and where_paid(game.card(cmd["card"])) == HAND


def _distinct(game: Game, legal: list[dict]) -> list[dict]:
    """手牌中同卡號的卡做同一件事,結果相同,只留第一張。"""
    seen, out = set(), []
    for c in legal:
        key = tuple((k, game.cards[v].card_id if k == "card" else str(v)) for k, v in c.items())
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


def _without_idle_draws(game: Game, me: int, legal: list[dict]) -> list[dict]:
    """先取出天然石的魔力,只有這回合還能把它再放回去時才比付費時直接用它好;幾張天然石都一樣,只留一張。"""
    draws = [c for c in legal if c["type"] == "draw_mana"]
    keep = draws[:0 if game.state.players[me].source_placed else 1]
    return [c for c in legal if c["type"] != "draw_mana" or c in keep]


def _follow_up(sim: Game, me: int) -> float:
    """剛得到魔力(魔力池)時:魔力在回合結束就消失,收尾的投影看不到它的用處。
    再往下試一步「用掉這些魔力的行動」(最多 FOLLOW_CAP 個),取最好的投影值。
    只算有用到魔力的行動:不需要魔力的行動不用先使用魔法也能做,算進來會讓魔法搭便車。
    例外是把收回的天然石再放回去:再往下看一層,湊得出白 4 的行動(放魔源的次數有限,不會一直往下)。"""
    st = sim.state
    if st.phase == "game_over" or st.turn_player != me or st.pending is not None:
        return -WIN * 2
    best, tried = -WIN * 2, 0
    for c in _distinct(sim, legal_commands(sim)):
        if c["type"] in TERMINAL or c["type"] in NO_COST and not _returns(sim, c) or tried >= FOLLOW_CAP:
            continue
        tried += 1
        s = clone(sim, sim.rng)
        apply(s, c)
        if _returns(sim, c):
            best = max(best, _follow_up(s, me))
            continue
        if _pool_total(s, me) >= _pool_total(sim, me):
            continue
        _resolve(s, me, depth=1)
        best = max(best, _project(s, me))
    return best


def _project(sim: Game, me: int) -> float:
    """sim 沒有等待中的選擇。還在自己的回合時,補上最好的收尾;輪到對手時,算進對手最好的一次攻擊。"""
    st = sim.state
    if st.phase == "game_over":
        return evaluate(sim, me)
    if st.turn_player != me:
        return _after_reply(sim, me)
    ends = [c for c in legal_commands(sim) if c["type"] in TERMINAL]
    if not ends:
        return evaluate(sim, me)
    best = -WIN * 2
    for c in ends:
        s = clone(sim, sim.rng)
        apply(s, c)
        _resolve(s, me, depth=1)
        best = max(best, evaluate(s, me) if s.state.phase == "game_over" or s.state.turn_player == me
                   else _after_reply(s, me))
    return best


def _attack_lines(sim: Game, player: int, me: int):
    """player 這回合可能的收尾:不攻擊(結束回合),或以任一隻能攻擊的仲魔攻擊(備戰區的先換上來)。
    逐一產生收尾之後的複本。"""
    s = clone(sim, sim.rng)
    apply(s, {"type": "end_turn", "player": player})
    _resolve(s, me, depth=0)
    yield s
    for d in sim.state.players[player].demons():
        s = clone(sim, sim.rng)
        battle = s.state.players[player].battle
        if battle is None or battle.uid != d.uid:
            swap = {"type": "swap", "target": d.uid, "player": player}
            if swap not in legal_commands(s):
                continue
            apply(s, swap)
            _resolve(s, me, depth=0)
        for c in [c for c in legal_commands(s) if c["type"] == "attack"]:
            s2 = clone(s, s.rng)
            apply(s2, c)
            _resolve(s2, me, depth=0)
            yield s2


def _after_reply(sim: Game, me: int) -> float:
    """輪到對手且沒有等待中的選擇:對手挑對我最不利的收尾,之後我方再挑最好的一次攻擊(或不攻擊)。
    這時才分出的勝負依遠近打折(對手的收尾 × LATER,之後我方的攻擊 × LATER²)。"""
    opp = 1 - me
    st = sim.state
    if st.turn_player != opp or st.must_place_source or st.pending is not None:
        return evaluate(sim, me)
    worst = WIN * 2
    for s in _attack_lines(sim, opp, me):
        if s.state.phase == "game_over" or s.state.turn_player != me or s.state.must_place_source \
                or s.state.pending is not None:
            value = evaluate(s, me) * (LATER if s.state.phase == "game_over" else 1)
        else:
            value = max(evaluate(s2, me) * (LATER ** 2 if s2.state.phase == "game_over" else 1)
                        for s2 in _attack_lines(s, me, me))
        worst = min(worst, value)
    return worst


def _resolve(sim: Game, me: int, depth: int) -> list[dict]:
    """把複本中等待的選擇一路答完。自己的選擇(depth > 0 時)比較各選項的盤面評估;其餘用預設答法。"""
    events: list[dict] = []
    for _ in range(50):
        p = sim.state.pending
        if p is None or sim.state.phase == "game_over":
            break
        if p["player"] == me and p.get("reason") in ESTIMATED:
            events += apply(sim, _estimate(sim, p))
            continue
        options = legal_commands(sim)
        if p["player"] == me and p.get("reason") != "mill_more" and depth > 0 and len(options) > 1:
            best, best_value = None, None
            for c in options[:NESTED_CAP]:
                s = clone(sim, sim.rng)
                apply(s, c)
                _resolve(s, me, depth - 1)
                v = evaluate(s, me)
                if best_value is None or v > best_value:
                    best, best_value = c, v
            events += apply(sim, best)
        else:
            events += apply(sim, _default_answer(sim, p, options))
    return events


def _usefulness(game: Game, player: int, uid: int, me: int) -> float:
    """這張卡抽到 player 手上有多大用處(0–9 左右)。對手的手牌看不到,只看魔力場的張數。"""
    ps = game.state.players[player]
    have = len(ps.mana_up) + len(ps.mana_down)
    card = game.card(uid)
    if card.type == "source":                       # 魔源越少越缺
        held = sum(game.card(u).type == "source" for u in ps.hand) if player == me else 0
        return 8.0 - have - held
    cost = card.cost.total
    return 5.0 + cost / 10 if cost <= have + 1 else 5.0 - (cost - have - 1)


def _estimate(game: Game, p: dict) -> dict:
    """ESTIMATED 的選擇:重排時自己的牌堆把有用的放上面、對手的反過來;看到的 1 張留給自己有用的、捨掉對手有用的;
    ガネーシャ比手上最沒價值的卡值錢就捨那張收回來。"""
    me, answer = p["player"], {"type": "choose", "player": p["player"]}
    if p["reason"] == "salvage":
        cheapest = min(p["candidates"], key=lambda u: _worth(game, u))
        gain = game.owner(p["card"]) == me and _worth(game, cheapest) < _worth(game, p["card"])
        return dict(answer, cards=[cheapest] if gain else [])
    deck, mine = p["deck"], p["deck"] == me
    value = {u: _usefulness(game, deck, u, me) for u in p["cards"]}
    if p["reason"] == "reorder":
        return dict(answer, order=sorted(p["cards"], key=lambda u: value[u], reverse=mine))
    useful = value[p["cards"][0]] >= USEFUL
    low = len(game.state.players[deck].deck) <= DECK_LOW        # 牌堆快空了:自己的不捨,對手的照捨
    return dict(answer, option="keep" if (useful or low if mine else not (useful or low)) else "trash")


def _worth(game: Game, uid: int) -> int:
    """手牌的價值(選要捨的卡用)。"""
    card = game.card(uid)
    return 3 if card.type == "source" else 1 + card.cost.total


def _default_answer(sim: Game, p: dict, options: list[dict]) -> dict:
    """不比較時的答法:封魔不翻、對象消失時改選、數量取最大(追加捨牌堆不追加)、選卡取價值最低的最少張數。"""
    kind = p["kind"]
    base = {"type": "choose", "player": p["player"]}
    if kind == "seal":
        return dict(base, use=False)
    if kind == "retarget":                                          # 對象消失:改選第一個可以選的
        return next((c for c in options if c.get("use")), options[0])
    if kind == "count" and p.get("reason") in ("finisher_counters", "mill_damage"):
        return _best_for_chooser(sim, p, options)
    if kind == "count":
        return dict(base, count=0 if p.get("reason") == "mill_more" else p["max"])
    if kind == "cards" and p["reason"] in ("discard", "forced_discard"):
        return dict(base, cards=sorted(p["candidates"], key=lambda u: _worth(sim, u))[:p["min"]])
    return options[0]


def _best_for_chooser(sim: Game, p: dict, options: list[dict]) -> dict:
    """オニ放幾個傷害標示、ルシファーフロスト捨幾張牌堆:「取最大」會害到自己。改成逐一試跑,
    取被問的玩家自己評估最好的(戰鬥裡其餘的選擇用預設答法)。"""
    best, best_value = options[0], None
    for c in options:
        s = clone(sim, sim.rng)
        apply(s, c)
        _resolve(s, p["player"], depth=0)
        v = evaluate(s, p["player"])
        if best_value is None or v > best_value:
            best, best_value = c, v
    return best
