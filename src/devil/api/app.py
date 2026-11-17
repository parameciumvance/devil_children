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

from ..cards import load_cards, load_decks
from ..engine.effects import is_implemented
from ..engine import IllegalCommand, new_game, submit
from . import debug
from .rooms import RoomError, RoomStore
from .views import filter_events, snapshot

FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend"

app = FastAPI(title="Devil Children TCG")
store = RoomStore()


@app.exception_handler(RoomError)
async def _room_error(_request, exc: RoomError):
    return JSONResponse({"code": exc.code, "message": str(exc)}, status_code=exc.status)


@app.exception_handler(IllegalCommand)
async def _illegal(_request, exc: IllegalCommand):
    return JSONResponse({"code": exc.code, "message": str(exc)}, status_code=400)


class CreateRoom(BaseModel):
    mode: str = "local"
    decks: list[str] = []
    seed: int | None = None
    first_player: int | None = None


class CommandBody(BaseModel):
    command: dict[str, Any]


def _payload(room, viewer, events) -> dict:
    return {"events": filter_events(events, viewer), "state": snapshot(room.game, viewer)}


@app.get("/api/decks")
def get_decks():
    return [{"id": d.id, "name": d.name, "count": len(d.card_ids())} for d in load_decks().values()]


@app.get("/api/cards")
def get_cards():
    return [dict(asdict(c), implemented=is_implemented(c)) for c in load_cards().values()]


@app.post("/api/rooms")
def create_room(body: CreateRoom):
    if body.mode != "local":
        raise RoomError(422, "room.mode_unsupported", f"尚未支援的模式:{body.mode}")
    if len(body.decks) != 2:
        raise RoomError(422, "deck.bad_request", "本機房須指定兩副預組")
    if body.first_player not in (None, 0, 1):
        raise RoomError(422, "room.bad_request", "first_player 須為 0 或 1")
    presets = load_decks()
    missing = [d for d in body.decks if d not in presets]
    if missing:
        raise RoomError(422, "deck.not_found", f"不存在的預組:{', '.join(missing)}")
    game = new_game(tuple(presets[d].card_ids() for d in body.decks), seed=body.seed,
                    first_player=body.first_player)
    room, tokens = store.create(body.mode, game)
    return {"code": room.code, "mode": room.mode, "player_tokens": tokens,
            **_payload(room, "all", game.log)}


@app.post("/api/rooms/{code}/commands")
async def post_command(code: str, body: CommandBody, x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    player = room.player_of(x_player_token)
    viewer = room.viewer_of(x_player_token)
    async with room.lock:
        command = dict(body.command, player=player)       # token 即身分
        events = submit(room.game, command)
    return {"actor": player, **_payload(room, viewer, events)}


@app.get("/api/rooms/{code}/state")
def get_state(code: str, x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    return snapshot(room.game, room.viewer_of(x_player_token))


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


if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
