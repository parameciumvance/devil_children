"""對戰服務:建房、指令、快照、事件、金手指,以及靜態前端。

啟動:.venv/bin/uvicorn devil.api.app:app --reload
"""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..cards import Deck, load_cards, load_decks, validate_deck
from ..engine.effects import is_implemented
from ..engine import IllegalCommand, awaited_player, new_game, submit
from ..npc import choose_command
from . import debug
from .rooms import RoomError, RoomStore
from .views import filter_events, snapshot

FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend"

app = FastAPI(title="Devil Children Card Game Online")
store = RoomStore()


@app.exception_handler(RoomError)
async def _room_error(_request, exc: RoomError):
    return JSONResponse({"code": exc.code, "message": str(exc)}, status_code=exc.status)


@app.exception_handler(IllegalCommand)
async def _illegal(_request, exc: IllegalCommand):
    return JSONResponse({"code": exc.code, "message": str(exc)}, status_code=400)


class CreateRoom(BaseModel):
    mode: str = "local"
    decks: list[Any] = []       # 每副是預組的 id,或自訂牌組 {name?, cards: [{id, count}]}
    seed: int | None = None
    first_player: int | None = None


NPC_PLAYER = 1
NPC_STEP_LIMIT = 300        # 一次請求內 NPC 最多連續下幾個指令(保底,正常遠低於此)


def _deck_ids(spec: Any) -> list[str]:
    """把建房請求中的一副牌組展開成卡號清單;不合法時拋 RoomError。"""
    if isinstance(spec, str):
        presets = load_decks()
        if spec not in presets:
            raise RoomError(422, "deck.not_found", f"不存在的預組:{spec}")
        return presets[spec].card_ids()
    cards = spec.get("cards") if isinstance(spec, dict) else None
    if not isinstance(cards, list) or not all(
            isinstance(c, dict) and isinstance(c.get("id"), str) and isinstance(c.get("count"), int)
            and not isinstance(c.get("count"), bool) for c in cards):
        raise RoomError(422, "deck.bad_request", "自訂牌組須為 {cards: [{id, count}]}")
    deck = Deck("custom", str(spec.get("name") or "自訂牌組"), tuple((c["id"], c["count"]) for c in cards))
    problems = validate_deck(deck, load_cards())
    if problems:
        raise RoomError(422, "deck.invalid", ";".join(problems))
    return deck.card_ids()


def _drive_npc(room, viewer, steps: list[dict]) -> list[dict]:
    """輪到 NPC 時讓它連續下指令,直到輪到真人或對局結束;回傳這段期間的事件。
    每個指令另外在 steps 加一段 {events, state}(當下的快照),讓畫面可以一個行動一個行動地演出。"""
    events: list[dict] = []
    for _ in range(NPC_STEP_LIMIT):
        if room.npc is None or awaited_player(room.game) != room.npc:
            break
        batch = submit(room.game, choose_command(room.game, room.npc))
        steps.append(_payload(room, viewer, batch))
        events += batch
    return events


class CommandBody(BaseModel):
    command: dict[str, Any]


def _payload(room, viewer, events) -> dict:
    state = dict(snapshot(room.game, viewer), mode=room.mode, npc=room.npc)
    return {"events": filter_events(events, viewer), "state": state}


@app.get("/api/decks")
def get_decks():
    return [{"id": d.id, "name": d.name, "count": len(d.card_ids()),
             "cards": [{"id": cid, "count": n} for cid, n in d.cards]} for d in load_decks().values()]


@app.get("/api/cards")
def get_cards():
    return [dict(asdict(c), implemented=is_implemented(c)) for c in load_cards().values()]


@app.post("/api/rooms")
def create_room(body: CreateRoom):
    if body.mode not in ("local", "npc"):
        raise RoomError(422, "room.mode_unsupported", f"尚未支援的模式:{body.mode}")
    if len(body.decks) != 2:
        raise RoomError(422, "deck.bad_request", "須指定兩副牌組(玩家 1、玩家 2 / NPC)")
    if body.first_player not in (None, 0, 1):
        raise RoomError(422, "room.bad_request", "first_player 須為 0 或 1")
    game = new_game(tuple(_deck_ids(d) for d in body.decks), seed=body.seed, first_player=body.first_player)
    npc = NPC_PLAYER if body.mode == "npc" else None
    room, tokens = store.create(body.mode, game, npc)
    viewer = room.viewer_of(tokens[0])
    steps = [_payload(room, viewer, game.log)]
    _drive_npc(room, viewer, steps)                        # NPC 先攻時先走完它的回合
    return {"code": room.code, "mode": room.mode, "player_tokens": tokens, "npc": npc, "steps": steps,
            **_payload(room, viewer, game.log)}


@app.post("/api/rooms/{code}/commands")
async def post_command(code: str, body: CommandBody, x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    player = room.player_of(x_player_token)
    viewer = room.viewer_of(x_player_token)
    async with room.lock:
        command = dict(body.command, player=player)       # token 即身分
        events = submit(room.game, command)
        steps = [_payload(room, viewer, events)]
        events = events + _drive_npc(room, viewer, steps)
    return {"actor": player, "steps": steps, **_payload(room, viewer, events)}


@app.get("/api/rooms/{code}/state")
def get_state(code: str, x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    return dict(snapshot(room.game, room.viewer_of(x_player_token)), mode=room.mode, npc=room.npc)


@app.get("/api/rooms/{code}/events")
def get_events(code: str, x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    return filter_events(room.game.log, room.viewer_of(x_player_token))


@app.post("/api/rooms/{code}/debug")
async def post_debug(code: str, body: dict[str, Any], x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    viewer = room.viewer_of(x_player_token)
    if room.mode != "local":
        raise RoomError(403, "debug.forbidden", "金手指只能在本機房使用")
    async with room.lock:
        events = debug.apply(room.game, body)
    return _payload(room, viewer, events)


class _Frontend(StaticFiles):
    """靜態前端:一律要求瀏覽器重新驗證(ETag),改了 app.js 之後重新整理就拿到新版,不會用到舊的快取。"""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


if FRONTEND_DIR.is_dir():
    app.mount("/", _Frontend(directory=FRONTEND_DIR, html=True), name="frontend")
