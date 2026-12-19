"""視角過濾的唯一位置:送出伺服器的快照與事件都經過這裡。

viewer:0 / 1(玩家視角)或 "all"(全知,本機房)。
"""
from __future__ import annotations

from collections import Counter

from ..engine import Demon, Game, awaited_player, blocked_actions, forecast_attacks, legal_commands, payment_choices
from ..engine.effects import FINISHERS

Viewer = int | str


def _sees_private(viewer: Viewer, player: int) -> bool:
    return viewer == "all" or viewer == player


def _card(game: Game, uid: int) -> dict:
    return {"uid": uid, "card": game.cards[uid].card_id}


def _demon(game: Game, d: Demon) -> dict:
    return {
        "uid": d.uid,
        "cards": [game.cards[u].card_id for u in d.stack],
        "equips": [_card(game, u) for u in d.equips],
        "damage": d.damage,
        "status": d.status,
        "attack": game.attack_of(d),
        "hp": game.hp_of(d),
        "score": game.score_of(d),
        "attribute": game.attribute_of(d),
        "barriers": sorted(game.barriers_of(d)),
        "owner": game.owner(d.uid),
        "temp": d.temp,
        "guard": game.guarded(d),       # 這回合不受傷害(ホーリーバリア)
        "finisher": game.face(d).id in FINISHERS,
    }


def _deck_list(game: Game, p: int) -> list[dict]:
    """牌組表:該玩家擁有的每種卡(含金手指加入的)與還在牌堆的張數;依卡號排序,不透露牌堆的順序。"""
    total = Counter(c.card_id for c in game.cards.values() if c.owner == p)
    left = Counter(game.cards[u].card_id for u in game.state.players[p].deck)
    return [{"card": cid, "total": n, "left": left[cid]} for cid, n in sorted(total.items())]


def _player(game: Game, p: int, viewer: Viewer) -> dict:
    ps = game.state.players[p]
    private = _sees_private(viewer, p)
    if ps.seal is None:
        seal = None
    elif private:
        seal = _card(game, ps.seal)
    else:
        seal = {"hidden": True}
    return {
        "hand": [_card(game, u) for u in ps.hand] if private else {"count": len(ps.hand)},
        "deck_count": len(ps.deck),
        "deck_list": _deck_list(game, p) if private else None,
        "trash": [_card(game, u) for u in ps.trash],
        "mana_up": [_card(game, u) for u in ps.mana_up],
        "mana_down": [_card(game, u) for u in ps.mana_down],
        "pool": dict(ps.pool),          # 魔法或 draw_mana 得到、還沒用掉的魔力
        "extra_sources": ps.extra_sources,      # 這回合還能多放幾張マグネタイト或魔石
        "battle": _demon(game, ps.battle) if ps.battle else None,
        "bench": [_demon(game, d) for d in ps.bench],
        "seal": seal,
        "score": ps.score,
    }


def _pending(game: Game, viewer: Viewer) -> dict | None:
    """等待中的選擇:被等待的玩家看得到完整內容(候選、上下限、封魔的選項),其他人只知道在等誰。"""
    p = game.state.pending
    if p is None:
        return None
    if _sees_private(viewer, p["player"]):
        return dict(p)
    return {"kind": "wait", "player": p["player"]}


def snapshot(game: Game, viewer: Viewer) -> dict:
    st = game.state
    awaited = awaited_player(game)
    legal = legal_commands(game) if awaited is not None and _sees_private(viewer, awaited) else []
    return {
        "viewer": viewer,
        "turn": st.turn,
        "turn_player": st.turn_player,
        "first_player": st.first_player,
        "phase": st.phase,
        "must_place_source": st.must_place_source,
        "winner": st.winner,
        "win_reason": st.win_reason,
        "awaited": awaited,
        "pending": _pending(game, viewer),
        "lands": list(st.lands),
        # 已經從手牌打出、還在等封魔回應的卡(正面朝上,雙方都看得到)
        "playing": [dict(_card(game, f["uid"]), player=f["player"], action=f.get("action", "spell"))
                    for f in st.stack if f["kind"] in ("play", "spell") and not f.get("trashed")],
        "players": [_player(game, p, viewer) for p in (0, 1)],
        "legal": legal,
        # 與 legal 一一對應的支付方式(第一種是預設);不付費的指令是 null
        "payments": [payment_choices(game, c) for c in legal],
        # 操作提示,和 legal 給同樣的觀看者;沒有 legal 時就是空的
        "blocked": blocked_actions(game, legal) if legal else [],
        "forecasts": forecast_attacks(game, legal),
    }


def filter_events(events: list[dict], viewer: Viewer) -> list[dict]:
    out = []
    for e in events:
        if e["type"] == "card_drawn" and not _sees_private(viewer, e["player"]):
            e = {k: v for k, v in e.items() if k != "card"}
        elif e["type"] == "hand_revealed" and viewer not in ("all", e["player"], e["to"]):
            e = {k: v for k, v in e.items() if k not in ("cards", "card_ids")}
        elif e["type"] == "deck_peeked" and not _sees_private(viewer, e["to"]):     # 牌堆的主人也看不到
            e = {k: v for k, v in e.items() if k not in ("cards", "card_ids")}
        out.append(e)
    return out
