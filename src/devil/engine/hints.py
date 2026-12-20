"""給畫面用的操作提示:不能做的動作與原因、攻擊的預測(見 game-engine design)。都不改動對局。"""
from __future__ import annotations

import copy
import random
from dataclasses import replace

from ..cards import Mana
from . import engine as _e
from .effects import EQUIP_ATTRIBUTE, EQUIP_FLAGS, EQUIP_MAGIC, FINISHERS, MAGIC, RANK_UP, SPELLS, equip_flag
from .errors import IllegalCommand
from .payment import auto_payment
from .state import FIELD_LIMIT, GAME_OVER, READY, STACK_LIMIT, WIN_SCORE, Game

NO_MANA = ("payment.insufficient", None, {})


# ---------------------------------------------------------------- 不能做的動作

def blocked_actions(game: Game, legal: list[dict] | None = None) -> list[dict]:
    """回合玩家現在不能做的動作與原因;`legal` 是已經算好的 legal_commands(省得再算一次)。"""
    st = game.state
    if st.phase == GAME_OVER or st.pending is not None:
        return []
    legal = _e.legal_commands(game) if legal is None else legal
    allowed = {(c["type"], c.get("card", c.get("demon")), c.get("equip")) for c in legal}
    can_attack = any(c["type"] == "attack" for c in legal)
    p = st.turn_player
    ps = st.players[p]
    out: list[dict] = []

    def add(action: str, field: str, uid: int, why: tuple, equip: int | None = None) -> None:
        if (action, uid, equip) in allowed:
            return
        code, reason, params = why
        item = {"action": action, field: uid, "code": code, "reason": reason, "params": params}
        out.append(item if equip is None else dict(item, equip=equip))

    for u in ps.hand:
        card = game.card(u)
        action = {"source": "place_source", "demon": "summon", "equip": "equip",
                  "spell": "cast_spell", "seal": "set_seal"}[card.type]
        if st.must_place_source:
            add(action, "card", u, ("first_turn.source_first", None, {}))
            continue
        if card.type == "source":
            add(action, "card", u, ("source.already_placed", None, {}))
        elif card.type == "seal":
            add(action, "card", u, ("spell.no_effect", "no_source", {}))
        else:
            paid = auto_payment(game, p, card.cost) is not None
            add(action, "card", u, _card_reason(game, p, u) if paid else NO_MANA)
        if card.id in RANK_UP:
            add("rank_up", "card", u, ("rank_up.name", None, {"name": RANK_UP[card.id]}))
        if card.type == "demon":
            same = [d for d in ps.demons() if game.card(d.uid).name_ja == card.name_ja]
            if same:
                cost = _e.harmonize_cost(card)
                full = all(len(d.stack) >= STACK_LIMIT for d in same)
                short = auto_payment(game, p, cost) is None
                add("harmonize", "card", u, NO_MANA if short or not full else ("harmonize.full", None, {}))
    if st.must_place_source:
        return out
    for d in ps.demons():
        card = game.face(d)
        effect = MAGIC.get(card.id)
        if effect is not None:
            if d.status != READY:
                why = ("magic.not_ready", None, {})
            elif auto_payment(game, p, card.ability.cost) is None:
                why = NO_MANA
            else:
                why = _effect_reason(game, p, effect, lambda sel: _e._magic_ctx(game, p, d, sel), d)
            add("use_magic", "demon", d.uid, why)
        for u in d.equips:
            effect = EQUIP_MAGIC.get(game.cards[u].card_id)
            if effect is not None:
                why = (("magic.not_ready", None, {}) if d.status != READY else
                       _effect_reason(game, p, effect, lambda sel: _e._equip_magic_ctx(game, p, u, sel), d))
                add("use_magic", "demon", d.uid, why, equip=u)
    if ps.battle and not can_attack:
        forbidden = ps.battle.status == READY and equip_flag(game, ps.battle, "no_attack") is not None
        add("attack", "demon", ps.battle.uid, ("attack.forbidden" if forbidden else "attack.not_ready", None, {}))
    return out


def _card_reason(game: Game, p: int, uid: int) -> tuple:
    """付得起費用的仲魔、魔裝、降魔不能用的原因。"""
    ps, card = game.state.players[p], game.card(uid)
    full = len(ps.demons()) >= FIELD_LIMIT
    if card.type == "demon":
        return ("summon.field_full", None, {})
    if card.type == "equip":
        if EQUIP_FLAGS.get(card.id) != "necroma":
            if card.id in EQUIP_ATTRIBUTE and any(side.demons() for side in game.state.players):      # 沒有符合屬性的
                return ("equip.attribute", None, {"attribute": EQUIP_ATTRIBUTE[card.id]})
            return ("spell.no_effect", "no_demon", {})
        return ("summon.field_full", None, {}) if full else ("spell.no_effect", "no_demon_in_trash", {})
    if card.id not in SPELLS:
        return ("effect.unsupported", "spell", {})
    return _effect_reason(game, p, SPELLS[card.id], lambda sel: _e._spell_ctx(game, p, uid, sel))


def _effect_reason(game: Game, p: int, effect, make_ctx, source=None) -> tuple:
    """每個可能的對象都不行時的原因;原因不只一種就說沒有可以作用的對象。"""
    reasons = []
    for sel in _e._selections(game, effect, p, source):
        try:
            _e._check_effect(game, effect, make_ctx(sel), source)
        except IllegalCommand as exc:
            why = (exc.code, exc.reason, exc.params)
            if why not in reasons:
                reasons.append(why)
    return reasons[0] if len(reasons) == 1 else ("spell.no_effect", "no_target", {})


# ---------------------------------------------------------------- 攻擊的預測

def forecast_attacks(game: Game, legal: list[dict] | None = None) -> list[dict]:
    """每個合法的攻擊指令的戰鬥結果;只用公開資訊(當作沒有人翻開封魔),擲骰時涵蓋所有點數。"""
    legal = _e.legal_commands(game) if legal is None else legal
    return [_forecast(game, c.get("target")) for c in legal if c["type"] == "attack"]


def _forecast(game: Game, target: int | None) -> dict:
    p = game.state.turn_player
    me, opp = game.state.players[p], game.state.players[1 - p]
    defender = _e._choose_defender(opp, target)
    fin = FINISHERS.get(game.face(me.battle).id)
    runs = _outcomes(game, target)
    return {
        "target": target,
        "defender": defender.uid if defender else None,
        "damage": _span(runs, "damage"),
        "barrier": runs[0]["barrier"],
        "faints": _odds(runs, "faints"),
        "gain": _span(runs, "gain"),
        "counter": _odds(runs, "counter"),
        "counter_damage": _span(runs, "counter_damage"),
        "counter_barrier": next((r["counter_barrier"] for r in runs if r["counter_barrier"]), None),
        "own_faints": _odds(runs, "own_faints"),
        "loss": _span(runs, "loss"),
        "win": _odds(runs, "win"),
        "lose": _odds(runs, "lose"),
        "dice": len(runs) > 1,
        "choice": hasattr(fin, "prompt") and fin.usable(game, me.battle, defender, "attack"),
        "seal": opp.seal is not None,
    }


def _span(runs: list[dict], key: str) -> list[int]:
    return [min(r[key] for r in runs), max(r[key] for r in runs)]


def _odds(runs: list[dict], key: str) -> str:
    hits = sum(bool(r[key]) for r in runs)
    return "no" if not hits else "yes" if hits == len(runs) else "maybe"


def _outcomes(game: Game, target: int | None, dice: tuple = ()) -> list[dict]:
    """以 dice 為前幾次擲骰的點數跑一次;還有沒指定的擲骰就把下一次的六種點數分開跑。"""
    result, rolled = _run_battle(game, target, dice)
    if rolled <= len(dice):
        return [result]
    return [r for v in range(1, 7) for r in _outcomes(game, target, (*dice, v))]


def _run_battle(game: Game, target: int | None, dice: tuple) -> tuple[dict, int]:
    """在複本上只跑戰鬥(不含回合結束),回傳結果與擲骰的次數。"""
    st = game.state
    p = st.turn_player
    players = copy.deepcopy(st.players)
    for ps in players:
        ps.seal = None
    sim = Game(state=replace(st, players=players, stack=[], pending=None, lands=list(st.lands),
                             dice_queue=list(dice), battle_snapshot=None, departed=[], dice=None),
               cards=game.cards, db=game.db, rng=random.Random(0))
    attacker = players[p].battle
    defender = _e._choose_defender(players[1 - p], target)
    _e.push_battle(sim, p, attacker, defender)
    batch: list[dict] = []
    _e._run(sim, batch)
    while (ask := sim.state.pending) is not None:       # 必殺的次數(オニ)、離場時的收回(ガネーシャ):以不使用計算
        _e._submit(sim, batch, {"type": "choose", "player": ask["player"],
                                **({"count": 0} if ask["kind"] == "count" else {"cards": []})})

    foe = defender.uid if defender else None
    dealt = {attacker.uid: 0, foe: 0}
    blocked, fainted = {}, set()
    for e in batch:
        if e["type"] == "damage_dealt":
            dealt[e["demon"]] += e["amount"]
        elif e["type"] == "attack_nullified":
            blocked[e["demon"]] = e["barrier"]
        elif e["type"] == "demon_fainted":
            fainted.add(e["demon"])
    gain, loss = (players[i].score - st.players[i].score for i in (p, 1 - p))
    win = players[p].score >= WIN_SCORE         # 同時達標時回合玩家優先
    return {
        "damage": dealt[foe], "barrier": blocked.get(foe), "faints": foe in fainted, "gain": gain,
        "counter": any(e["type"] == "counterattack" for e in batch),
        "counter_damage": dealt[attacker.uid], "counter_barrier": blocked.get(attacker.uid),
        "own_faints": attacker.uid in fainted, "loss": loss,
        "win": win, "lose": not win and players[1 - p].score >= WIN_SCORE,
    }, sum(e["type"] == "dice_rolled" for e in batch)
