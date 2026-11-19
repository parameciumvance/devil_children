"""規則引擎:開局、回合流程、行動與戰鬥。卡片效果由 effects 登記;未登記的效果尚未支援(見 game-engine design)。"""
from __future__ import annotations

import copy
import random
from collections import Counter

from ..cards import CardDef, Deck, Mana, load_cards, validate_deck
from .effects import ANY_DEMON, MAGIC, NONE, SELF, SPELLS
from .errors import IllegalCommand
from .payment import auto_payment, pay, resolve_payment
from .state import (
    ASLEEP, BENCH_LIMIT, FIELD_LIMIT, GAME_OVER, HAND_SIZE, MAIN, READY, STACK_LIMIT, TAPPED, WIN_SCORE,
    CardInst, Demon, Game, GameState, PlayerState,
)

UNSUPPORTED = {"fusion", "negotiate"}


# ---------------------------------------------------------------- 建立對局

def new_game(decks: tuple[list[str], list[str]], seed: int | None = None,
             db: dict[str, CardDef] | None = None, first_player: int | None = None) -> Game:
    """洗牌、各抽 7 張、決定先攻(未指定時以亂數代替猜拳),並開始先攻方的第 1 回合。
    開局產生的事件記在 `game.log`。"""
    db = db or load_cards()
    for p, ids in enumerate(decks):
        problems = validate_deck(Deck(f"p{p}", "", tuple(Counter(ids).items())), db)
        if problems:
            raise IllegalCommand("deck.invalid", f"玩家 {p}:" + ";".join(problems))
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
    game = Game(state=GameState(players=players), cards=cards, db=db, rng=rng)
    batch: list[dict] = []
    if first_player is None:
        first_player = rng.randint(0, 1)
        game.emit(batch, "first_player_decided", player=first_player, reason="random")
    else:
        game.emit(batch, "first_player_decided", player=first_player, reason="fixed")
    game.state.first_player = first_player
    _start_turn(game, batch, first_player)
    game.log.extend(batch)
    return game


def awaited_player(game: Game) -> int | None:
    st = game.state
    if st.phase == GAME_OVER:
        return None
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
    if player != st.turn_player:
        raise IllegalCommand("turn.not_yours", "不是你的回合")
    ctype = command.get("type")
    handler = ACTIONS.get(ctype)
    if handler is None:
        if ctype in UNSUPPORTED:
            raise IllegalCommand("effect.unsupported", "卡片效果尚未支援")
        raise IllegalCommand("command.unknown", f"未知的指令 {ctype!r}")
    if st.must_place_source and ctype != "place_source":
        raise IllegalCommand("first_turn.source_first", "先攻方第 1 回合要先放置魔源")
    handler(game, batch, player, command)


# ---------------------------------------------------------------- 回合流程

def _start_turn(game: Game, batch: list[dict], player: int) -> None:
    st = game.state
    ps = st.players[player]
    st.turn += 1
    st.turn_player = player
    st.phase = MAIN
    ps.source_placed = False
    game.emit(batch, "turn_started", turn=st.turn, player=player)

    if ps.mana_down:
        game.emit(batch, "mana_returned", player=player, sources=list(ps.mana_down))
        ps.mana_up += ps.mana_down
        ps.mana_down.clear()
    for d in ps.demons():
        if d.status == TAPPED:
            d.status = READY
            game.emit(batch, "demon_status", player=player, demon=d.uid, status=READY)
        elif d.status == ASLEEP:
            d.status = TAPPED
            game.emit(batch, "demon_status", player=player, demon=d.uid, status=TAPPED)

    first_turn = st.turn == 1
    if not first_turn:
        if not ps.deck:
            _game_over(game, batch, 1 - player, "deck_out")
            return
        uid = ps.deck.pop(0)
        ps.hand.append(uid)
        game.emit(batch, "card_drawn", player=player, card=uid)
    else:
        if any(game.card(u).type == "source" for u in ps.hand):
            st.must_place_source = True
        else:
            game.emit(batch, "first_turn_no_source", player=player)
            _end_turn(game, batch)


def _end_turn(game: Game, batch: list[dict]) -> None:
    st = game.state
    game.emit(batch, "turn_ended", turn=st.turn, player=st.turn_player)
    _start_turn(game, batch, 1 - st.turn_player)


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
    if ps.score >= WIN_SCORE and game.state.phase != GAME_OVER:
        _game_over(game, batch, player, "score")


# ---------------------------------------------------------------- 共用

def _from_hand(game: Game, player: int, uid, card_type: str) -> CardDef:
    if uid not in game.state.players[player].hand:
        raise IllegalCommand("card.not_in_hand", "手牌中沒有這張卡")
    card = game.card(uid)
    if card.type != card_type:
        raise IllegalCommand("card.wrong_type", f"這張卡不是{card_type}")
    return card


def _own_demon(game: Game, player: int, uid) -> Demon:
    found = game.find_demon(uid)
    if found is None or found[0] != player:
        raise IllegalCommand("target.invalid", "目標必須是自己場上的仲魔")
    return found[1]


def _faint(game: Game, batch: list[dict], controller: int, d: Demon, scorer: int | None) -> None:
    """仲魔氣絕:連同疊著的卡與魔裝送進各自所有者的墓地;scorer 得到它的得點。"""
    st = game.state
    ps = st.players[controller]
    score = game.score_of(d)
    if ps.battle is d:
        ps.battle = None
    else:
        ps.bench.remove(d)
    for u in d.stack + d.equips:
        st.players[game.owner(u)].trash.append(u)
    game.emit(batch, "demon_fainted", player=controller, demon=d.uid, cards=d.stack + d.equips)
    if scorer is not None:
        _gain_score(game, batch, scorer, score, d.uid)


def _check_faint(game: Game, batch: list[dict], d: Demon, cause: int) -> bool:
    """戰鬥以外的數值變化或效果傷害後檢查氣絕。得點給造成的玩家;讓自己的仲魔氣絕時無人得分(Project Decision)。"""
    found = game.find_demon(d.uid)
    if found is None or d.damage < game.hp_of(d):
        return False
    controller = found[0]
    _faint(game, batch, controller, d, cause if cause != controller else None)
    return True


# ---------------------------------------------------------------- 行動

def _place_source(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    _from_hand(game, player, uid, "source")
    if ps.source_placed:
        raise IllegalCommand("source.already_placed", "每回合只能放置一張魔源")
    ps.hand.remove(uid)
    ps.mana_up.append(uid)
    ps.source_placed = True
    game.state.must_place_source = False
    game.emit(batch, "source_placed", player=player, card=uid)


def _summon(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    card = _from_hand(game, player, uid, "demon")
    zone = cmd.get("zone")
    if zone not in ("battle", "bench"):
        raise IllegalCommand("summon.zone", "zone 必須是 battle 或 bench")
    if len(ps.demons()) >= FIELD_LIMIT:
        raise IllegalCommand("summon.field_full", "場上已有 3 隻仲魔")
    if (zone == "battle" and ps.battle) or (zone == "bench" and len(ps.bench) >= BENCH_LIMIT):
        raise IllegalCommand("summon.zone_occupied", "該區域已滿")
    pay(game, batch, player, resolve_payment(game, player, card.cost, cmd.get("payment")))
    ps.hand.remove(uid)
    demon = Demon(uid=uid, stack=[uid])
    if zone == "battle":
        ps.battle = demon
    else:
        ps.bench.append(demon)
    game.emit(batch, "demon_summoned", player=player, card=uid, zone=zone)


def _harmonize(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    card = _from_hand(game, player, uid, "demon")
    target = _own_demon(game, player, cmd.get("target"))
    if game.card(target.uid).name_ja != card.name_ja:
        raise IllegalCommand("harmonize.name", "只能疊在同名仲魔上")
    if len(target.stack) >= STACK_LIMIT:
        raise IllegalCommand("harmonize.full", "最多疊 3 張")
    cost = Mana(card.cost.red, card.cost.blue, card.cost.white + 1)
    pay(game, batch, player, resolve_payment(game, player, cost, cmd.get("payment")))
    ps.hand.remove(uid)
    target.stack.append(uid)
    game.emit(batch, "demon_harmonized", player=player, card=uid, demon=target.uid, count=len(target.stack))


def _equip(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    card = _from_hand(game, player, uid, "equip")
    found = game.find_demon(cmd.get("target"))
    if found is None:
        raise IllegalCommand("target.invalid", "目標必須是場上的仲魔")
    controller, target = found
    pay(game, batch, player, resolve_payment(game, player, card.cost, cmd.get("payment")))
    ps.hand.remove(uid)
    target.equips.append(uid)
    game.emit(batch, "demon_equipped", player=player, card=uid, demon=target.uid, controller=controller)
    _check_faint(game, batch, target, player)


def _set_seal(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    _from_hand(game, player, uid, "seal")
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


# ---------------------------------------------------------------- 效果(降魔與魔法共用)

def _effect_targets(game: Game, effect, source: Demon | None = None) -> list[int | None]:
    """效果的合法目標;NONE 時唯一的「目標」是 None。"""
    if effect.target == ANY_DEMON:
        return [d.uid for ps in game.state.players for d in ps.demons()]
    if effect.target == SELF:
        return [source.uid]
    assert effect.target == NONE
    return [None]


def _magic_blocked(game: Game, ctx: dict) -> str | None:
    """魔法的目標有同屬性結界時回傳結界屬性(整個魔法無效,Project Decision)。"""
    if ctx["source_kind"] != "magic" or ctx["target"] is None or ctx["attribute"] is None:
        return None
    barrier = game.barrier_of(game.find_demon(ctx["target"])[1])
    return barrier if barrier == ctx["attribute"] else None


def _check_effect(game: Game, effect, ctx: dict, source: Demon | None = None) -> None:
    if ctx["target"] not in _effect_targets(game, effect, source):
        raise IllegalCommand("target.invalid", "不是這個效果能指定的目標")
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


def _spell_ctx(game: Game, player: int, uid: int, target) -> dict:
    return {"player": player, "source": uid, "target": target, "source_kind": "spell",
            "attribute": game.card(uid).attribute}


def _magic_ctx(game: Game, player: int, d: Demon, target) -> dict:
    return {"player": player, "source": d.uid, "target": target, "source_kind": "magic",
            "attribute": game.attribute_of(d)}


def _cast_spell(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    uid = cmd.get("card")
    card = _from_hand(game, player, uid, "spell")
    effect = SPELLS.get(card.id)
    if effect is None:
        raise IllegalCommand("effect.unsupported", "這張降魔的效果尚未支援")
    ctx = _spell_ctx(game, player, uid, cmd.get("target"))
    _check_effect(game, effect, ctx)
    pay(game, batch, player, resolve_payment(game, player, card.cost, cmd.get("payment")))
    ps.hand.remove(uid)
    game.emit(batch, "spell_cast", player=player, card=uid, target=ctx["target"])
    for step in effect.steps:
        step.run(game, batch, ctx)
    game.state.players[game.owner(uid)].trash.append(uid)


def _use_magic(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    d = _own_demon(game, player, cmd.get("demon"))
    card = game.card(d.uid)
    ability = card.ability
    if ability is None or ability.kind != "magic":
        raise IllegalCommand("magic.none", "這隻仲魔沒有魔法")
    effect = MAGIC.get(card.id)
    if effect is None:
        raise IllegalCommand("effect.unsupported", "這個魔法的效果尚未支援")
    if d.status != READY:
        raise IllegalCommand("magic.not_ready", "橫置或沉睡的仲魔不能使用魔法")
    target = cmd.get("target")
    if effect.target == SELF and target is None:
        target = d.uid
    ctx = _magic_ctx(game, player, d, target)
    _check_effect(game, effect, ctx, d)
    pay(game, batch, player, resolve_payment(game, player, ability.cost, cmd.get("payment")))
    game.emit(batch, "magic_used", player=player, demon=d.uid, magic=ability.name, target=target)
    d.status = TAPPED
    game.emit(batch, "demon_status", player=player, demon=d.uid, status=TAPPED, by=d.uid)
    barrier = _magic_blocked(game, ctx)
    if barrier:
        game.emit(batch, "magic_nullified", demon=target, by=d.uid, barrier=barrier)
        return
    for step in effect.steps:
        step.run(game, batch, ctx)


def _swap(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    ps = game.state.players[player]
    target = _own_demon(game, player, cmd.get("target"))
    if target is ps.battle:
        if len(ps.bench) >= BENCH_LIMIT:
            raise IllegalCommand("swap.invalid", "備戰區已滿,請指定要換上來的備戰區仲魔")
        ps.battle = None
        ps.bench.append(target)
        game.emit(batch, "demon_moved", player=player, demon=target.uid, zone="bench")
        return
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
    _end_turn(game, batch)


# ---------------------------------------------------------------- 戰鬥

def _attack(game: Game, batch: list[dict], player: int, cmd: dict) -> None:
    st = game.state
    me, opp = st.players[player], st.players[1 - player]
    attacker = me.battle
    if attacker is None:
        raise IllegalCommand("attack.no_attacker", "交戰區沒有仲魔")
    if attacker.status != READY:
        raise IllegalCommand("attack.not_ready", "橫置或沉睡的仲魔不能攻擊")
    target = cmd.get("target")
    if opp.battle is not None:
        if target not in (None, opp.battle.uid):
            raise IllegalCommand("attack.target", "對手交戰區有仲魔時只能攻擊它")
        defender = opp.battle
    elif opp.bench:
        defender = next((d for d in opp.bench if d.uid == target), None)
        if defender is None:
            raise IllegalCommand("attack.target", "對手交戰區沒有仲魔,要指定一隻備戰區仲魔")
    else:
        defender = None
    game.emit(batch, "attack_declared", player=player, attacker=attacker.uid,
              target=defender.uid if defender else None)

    if defender is None:
        _gain_score(game, batch, player, game.score_of(attacker), attacker.uid)
    elif not _strike(game, batch, player, attacker, 1 - player, defender) and defender.status == READY:
        game.emit(batch, "counterattack", player=1 - player, attacker=defender.uid, target=attacker.uid)
        _strike(game, batch, 1 - player, defender, player, attacker)
    if st.phase != GAME_OVER:
        game.emit(batch, "battle_ended", player=player)
        _end_turn(game, batch)


def _strike(game: Game, batch: list[dict], striker_player: int, striker: Demon,
            target_player: int, target: Demon) -> bool:
    """striker 以攻擊力打 target;回傳 target 是否氣絕。"""
    if game.barrier_of(target) == game.attribute_of(striker):
        game.emit(batch, "attack_nullified", demon=target.uid, by=striker.uid, barrier=game.barrier_of(target))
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
    "equip": _equip,
    "set_seal": _set_seal,
    "cast_spell": _cast_spell,
    "use_magic": _use_magic,
    "swap": _swap,
    "attack": _attack,
    "end_turn": _end_turn_cmd,
}


# ---------------------------------------------------------------- 可行的指令(自我對戰 / NPC / UI 提示用)

def legal_commands(game: Game) -> list[dict]:
    """回合玩家目前可送出的指令(付費一律自動挑選)。"""
    st = game.state
    if st.phase == GAME_OVER:
        return []
    p = st.turn_player
    ps, opp = st.players[p], st.players[1 - p]
    out: list[dict] = []
    if not ps.source_placed:
        out += [{"type": "place_source", "card": u} for u in ps.hand if game.card(u).type == "source"]
    if st.must_place_source:
        return [dict(c, player=p) for c in out]
    for u in ps.hand:
        card = game.card(u)
        if card.type == "demon":
            if len(ps.demons()) < FIELD_LIMIT and auto_payment(game, p, card.cost) is not None:
                if ps.battle is None:
                    out.append({"type": "summon", "card": u, "zone": "battle"})
                if len(ps.bench) < BENCH_LIMIT:
                    out.append({"type": "summon", "card": u, "zone": "bench"})
            cost = Mana(card.cost.red, card.cost.blue, card.cost.white + 1)
            if auto_payment(game, p, cost) is not None:
                out += [{"type": "harmonize", "card": u, "target": d.uid} for d in ps.demons()
                        if game.card(d.uid).name_ja == card.name_ja and len(d.stack) < STACK_LIMIT]
        elif card.type == "equip" and auto_payment(game, p, card.cost) is not None:
            out += [{"type": "equip", "card": u, "target": d.uid} for d in ps.demons() + opp.demons()]
        elif card.type == "spell" and card.id in SPELLS and auto_payment(game, p, card.cost) is not None:
            effect = SPELLS[card.id]
            out += [_with_target({"type": "cast_spell", "card": u}, t) for t in _effect_targets(game, effect)
                    if _passes(game, effect, _spell_ctx(game, p, u, t))]
        elif card.type == "seal" and (ps.mana_up or ps.mana_down):
            out.append({"type": "set_seal", "card": u, "sacrifice": (ps.mana_down or ps.mana_up)[0]})
    for d in ps.demons():
        card = game.card(d.uid)
        effect = MAGIC.get(card.id)
        if effect is None or d.status != READY or auto_payment(game, p, card.ability.cost) is None:
            continue
        out += [_with_target({"type": "use_magic", "demon": d.uid}, t) for t in _effect_targets(game, effect, d)
                if _passes(game, effect, _magic_ctx(game, p, d, t), d)]
    for d in ps.bench:
        out.append({"type": "swap", "target": d.uid})
    if ps.battle and len(ps.bench) < BENCH_LIMIT:
        out.append({"type": "swap", "target": ps.battle.uid})
    if ps.battle and ps.battle.status == READY:
        if opp.battle or not opp.bench:
            out.append({"type": "attack"})
        else:
            out += [{"type": "attack", "target": d.uid} for d in opp.bench]
    out.append({"type": "end_turn"})
    return [dict(c, player=p) for c in out]



def _with_target(cmd: dict, target) -> dict:
    return dict(cmd, target=target) if target is not None else cmd
