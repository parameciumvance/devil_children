"""金手指:直接修改對局狀態(不經 submit),每次成功都在事件記錄留下 debug_edit。

不負責氣絕與勝利判定,所以得點限 0–19、傷害限 0 到 HP − 1。
set_dice 指定接下來幾次擲骰的點數(用完後恢復亂數)。
"""
from __future__ import annotations

from ..engine import Game
from ..engine.state import GAME_OVER, WIN_SCORE, CardInst
from .rooms import RoomError

OPS = ("add_to_hand", "add_mana", "set_score", "set_damage", "set_dice")


def _player(op: dict) -> int:
    p = op.get("player")
    if p not in (0, 1) or isinstance(p, bool):
        raise RoomError(422, "debug.bad_target", "player 須為 0 或 1", reason="player")
    return p


def _int(op: dict, key: str) -> int:
    v = op.get(key)
    if not isinstance(v, int) or isinstance(v, bool):
        raise RoomError(422, "debug.bad_value", f"{key} 須為整數", {"key": key}, reason="integer")
    return v


def _new_card(game: Game, player: int, card_id: object, *, source: bool) -> int:
    card = game.db.get(card_id) if isinstance(card_id, str) else None
    if card is None or (source and card.type != "source"):
        raise RoomError(422, "debug.bad_card", f"不能使用的卡:{card_id}", {"card": card_id})
    uid = max(game.cards) + 1
    game.cards[uid] = CardInst(uid, card_id, player)
    return uid


def apply(game: Game, op: dict) -> list[dict]:
    """套用一個金手指操作;不合法時拋 RoomError,狀態不變。"""
    if game.state.phase == GAME_OVER:
        raise RoomError(409, "game.over", "對局已結束")
    kind = op.get("op")
    if kind not in OPS:
        raise RoomError(422, "debug.bad_op", f"未知的金手指操作:{kind}", {"op": kind})
    players = game.state.players
    event: dict = {"type": "debug_edit", "op": kind}
    if kind in ("add_to_hand", "add_mana"):
        p = _player(op)
        uid = _new_card(game, p, op.get("card"), source=kind == "add_mana")
        (players[p].hand if kind == "add_to_hand" else players[p].mana_up).append(uid)
        event.update(player=p, card=uid, card_id=op["card"])
    elif kind == "set_score":
        p = _player(op)
        score = _int(op, "score")
        if not 0 <= score < WIN_SCORE:
            raise RoomError(422, "debug.bad_value", f"得點須在 0–{WIN_SCORE - 1}", {"max": WIN_SCORE - 1}, reason="score")
        players[p].score = score
        event.update(player=p, score=score)
    elif kind == "set_dice":
        values = op.get("values")
        if (not isinstance(values, list) or not values or len(values) > 20
                or any(not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 6 for v in values)):
            raise RoomError(422, "debug.bad_value", "values 須為 1–6 的整數清單(最多 20 個)", reason="dice")
        game.state.dice_queue = list(values)
        event.update(values=list(values))
    else:
        found = game.find_demon(op.get("demon")) if isinstance(op.get("demon"), int) else None
        if found is None:
            raise RoomError(422, "debug.bad_target", "場上沒有這隻仲魔", reason="demon")
        controller, demon = found
        damage = _int(op, "damage")
        if not 0 <= damage < game.hp_of(demon):
            raise RoomError(422, "debug.bad_value", f"傷害須在 0–{game.hp_of(demon) - 1}",
                            {"max": game.hp_of(demon) - 1}, reason="damage")
        demon.damage = damage
        event.update(player=controller, demon=demon.uid, damage=damage)
    game.log.append(event)
    return [event]
