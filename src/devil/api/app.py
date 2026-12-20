"""對戰服務:建房、指令、快照、事件、金手指,以及靜態前端。

啟動:.venv/bin/uvicorn devil.api.app:app --reload
"""
from __future__ import annotations

import copy

import asyncio
import logging
import mimetypes
import random
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..cards import CardDataError, Deck, load_card_text, load_cards, load_decks, problem_message, validate_deck
from ..engine.effects import SPELLS, is_implemented
from ..engine.effects.registry import SEALED_PLAYER
from ..engine import IllegalCommand, awaited_player, forfeit, legal_commands, new_game, submit
from .. import tutorial
from ..deckgen import generate_deck
from ..npc import choose_command
from . import debug, rooms
from .autoplay import default_command
from .rooms import ABSENT_SECONDS, TIMEOUT_STREAK, RoomError, RoomStore
from .views import filter_events, snapshot

FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend"
# python:3.12-slim 沒有 /etc/mime.types,不註冊的話卡圖會以 application/octet-stream 送出
mimetypes.add_type("image/webp", ".webp")

log = logging.getLogger(__name__)
TICK_SECONDS = 1.0          # 計時與沒有回應的檢查間隔


@asynccontextmanager
async def _lifespan(_app):
    task = asyncio.create_task(_tick_loop())
    yield
    task.cancel()


app = FastAPI(title="Devil Children Card Game Online", lifespan=_lifespan)
store = RoomStore()


@app.exception_handler(RoomError)
async def _room_error(_request, exc: RoomError):
    return JSONResponse({"code": exc.code, "reason": exc.reason, "message": str(exc), "params": exc.params}, status_code=exc.status)


@app.exception_handler(IllegalCommand)
async def _illegal(_request, exc: IllegalCommand):
    return JSONResponse({"code": exc.code, "reason": exc.reason, "message": str(exc), "params": exc.params}, status_code=400)


class CreateRoom(BaseModel):
    mode: str = "local"
    decks: list[Any] = []       # 每副是預組的 id,或自訂牌組 {name?, cards: [{id, count}]}
    seed: int | None = None
    first_player: int | None = None
    timer_seconds: int | None = None    # 線上房的計時(30 / 60 / 120;None 不計時),其他模式不採用


NPC_PLAYER = 1
NPC_STEP_LIMIT = 300        # 一次請求內 NPC 最多連續下幾個指令(保底,正常遠低於此)


def _deck_ids(spec: Any, player: int = 0) -> list[str]:
    """把建房請求中的一副牌組展開成卡號清單;不合法時拋 RoomError。"""
    if isinstance(spec, str):
        presets = load_decks()
        if spec not in presets:
            raise RoomError(422, "deck.not_found", f"不存在的預組:{spec}", {"deck": spec})
        return presets[spec].card_ids()
    cards = spec.get("cards") if isinstance(spec, dict) else None
    if not isinstance(cards, list) or not all(
            isinstance(c, dict) and isinstance(c.get("id"), str) and isinstance(c.get("count"), int)
            and not isinstance(c.get("count"), bool) for c in cards):
        raise RoomError(422, "deck.bad_request", "自訂牌組須為 {cards: [{id, count}]}", reason="custom_format")
    deck = Deck("custom", str(spec.get("name") or "自訂牌組"), tuple((c["id"], c["count"]) for c in cards))
    problems = validate_deck(deck, load_cards())
    if problems:
        raise RoomError(422, "deck.invalid", ";".join(map(problem_message, problems)),
                        {"player": player, "problems": problems})
    return deck.card_ids()


def _drive_npc(room, viewer, steps: list[dict]) -> list[dict]:
    """輪到 NPC 時讓它連續下指令,直到輪到真人或對局結束;回傳這段期間的事件。
    每個指令另外在 steps 加一段 {events, state}(當下的快照),讓畫面可以一個行動一個行動地演出。"""
    events: list[dict] = []
    if room.tutorial is not None:           # 教學房的對手照劇本行動
        for batch in tutorial.run_opponent(room.game, room.tutorial):
            steps.append(_payload(room, viewer, batch))
            events += batch
        return events
    for _ in range(NPC_STEP_LIMIT):
        if room.npc is None or awaited_player(room.game) != room.npc:
            break
        batch = submit(room.game, choose_command(room.game, room.npc))
        steps.append(_payload(room, viewer, batch))
        events += batch
    return events


class CommandBody(BaseModel):
    command: dict[str, Any]


def _state(room, viewer) -> dict:
    """viewer 視角的快照,加上房間資訊。線上房還沒開局時只有房間資訊(waiting)。"""
    info = {"mode": room.mode, "npc": room.npc}
    if room.tutorial is not None:
        info["tutorial"] = tutorial.view(room.game, room.tutorial, room.tutorial_hint)
    if room.mode == "online":
        info["connected"] = room.connected()
        info["timer_seconds"] = room.timer_seconds
        info["time_left"] = None if room.deadline is None else max(0.0, round(room.deadline - rooms.clock(), 1))
        info["unresponsive"] = list(room.unresponsive)
    if room.game is None:
        return dict(info, waiting=True, viewer=viewer)
    return dict(snapshot(room.game, viewer), **info)


def _seq(room) -> int:
    return len(room.game.log) if room.game else 0


def _payload(room, viewer, events) -> dict:
    return {"events": filter_events(events, viewer), "state": _state(room, viewer), "seq": _seq(room)}


def _game(room):
    if room.game is None:
        raise RoomError(409, "room.not_started", "對手還沒加入,對局尚未開始")
    return room.game


async def _broadcast(room, events: list[dict], actor: int | None = None, skip=None) -> None:
    """把一批事件與各自視角的快照推給房間的每條 WebSocket;actor 是送出指令的玩家(開局、連線變化為 None)。"""
    for entry in list(room.sockets):
        ws, viewer = entry
        if entry is skip:
            continue
        try:
            await ws.send_json({"type": "update", "actor": actor, **_payload(room, viewer, events)})
        except Exception:
            if entry in room.sockets:
                room.sockets.remove(entry)


@app.get("/api/meta")
def get_meta():
    """服務資訊;也是容器的健康檢查。版本號由映像檔建置時的 DEVIL_VERSION 帶入,本機開發是 dev。"""
    return {"version": os.environ.get("DEVIL_VERSION") or "dev"}


@app.get("/api/decks")
def get_decks():
    return [{"id": d.id, "name": d.name, "count": len(d.card_ids()),
             "cards": [{"id": cid, "count": n} for cid, n in d.cards]} for d in load_decks().values()]


@app.get("/api/random-deck")
def get_random_deck(seed: int | None = None):
    """隨機生成一副合法牌組(deck-builder「隨機生成牌組」);同一個 seed 得到同一副,不帶時每次不同。"""
    cards = generate_deck(random.Random(seed), load_cards())
    return {"count": sum(n for _, n in cards), "cards": [{"id": cid, "count": n} for cid, n in cards]}


@app.get("/api/card-text/{lang}")
def get_card_text(lang: str):
    """顯示用的卡片文字(卡名、效果譯文、魔法名、種族);只供閱讀,實作以日文卡面為準。"""
    try:
        return load_card_text(lang)
    except CardDataError:
        raise RoomError(404, "lang.not_found", f"沒有 {lang} 的卡片文字", {"lang": lang}) from None


@app.get("/api/cards")
def get_cards():
    # targets_seal:這張降魔的 target_player 指的是封魔區(畫面上要點封魔區,不是點魔力戰士)
    return [dict(asdict(c), implemented=is_implemented(c),
                 targets_seal=c.id in SPELLS and SPELLS[c.id].target is SEALED_PLAYER) for c in load_cards().values()]


@app.post("/api/rooms")
def create_room(body: CreateRoom):
    if body.mode == "tutorial":                             # 固定的局面:不看牌組、種子與先攻
        game = tutorial.new_tutorial()
        room, tokens = store.create(body.mode, game, tutorial.OPPONENT)
        room.tutorial = 0
        return {"code": room.code, "mode": room.mode, "player_tokens": tokens, "npc": room.npc,
                **_payload(room, tutorial.ME, game.log)}
    if body.mode not in ("local", "npc", "online"):
        raise RoomError(422, "room.mode_unsupported", f"尚未支援的模式:{body.mode}", {"mode": body.mode})
    if body.mode == "online":
        if len(body.decks) != 1:
            raise RoomError(422, "deck.bad_request", "線上房建房時須指定自己的一副牌組", reason="online_one")
        room, token = store.create_online(_deck_ids(body.decks[0]), body.timer_seconds)
        return {"code": room.code, "mode": room.mode, "player_tokens": [token], "seat": 0, "npc": None,
                "join_url": f"/?room={room.code}", **_payload(room, 0, [])}
    if len(body.decks) != 2:
        raise RoomError(422, "deck.bad_request", "須指定兩副牌組(玩家 1、玩家 2 / NPC)", reason="two_decks")
    if body.first_player not in (None, 0, 1):
        raise RoomError(422, "room.bad_request", "first_player 須為 0 或 1", reason="first_player")
    game = new_game(tuple(_deck_ids(d, i) for i, d in enumerate(body.decks)), seed=body.seed, first_player=body.first_player)
    npc = NPC_PLAYER if body.mode == "npc" else None
    room, tokens = store.create(body.mode, game, npc)
    viewer = room.viewer_of(tokens[0])
    steps = [_payload(room, viewer, game.log)]
    _drive_npc(room, viewer, steps)                        # NPC 先攻時先走完它的回合
    return {"code": room.code, "mode": room.mode, "player_tokens": tokens, "npc": npc, "steps": steps,
            **_payload(room, viewer, game.log)}


class JoinBody(BaseModel):
    deck: Any = None


@app.post("/api/rooms/{code}/join")
async def join_room(code: str, body: JoinBody):
    """以房號加入線上房;雙方到齊就開局(先攻隨機),並推送給已連線的建房者。"""
    room = store.get(code)
    if room.mode == "online" and len(room.player_tokens) < 2:
        deck = _deck_ids(body.deck, 1)                       # 牌組不合法時不佔座位
    else:
        deck = []
    async with room.lock:
        room, token = store.join(code, deck)
        room.game = new_game((room.decks[0], room.decks[1]), seal_ask_always=True)
        room.reset_deadline()
        await _broadcast(room, room.game.log)
    return {"code": room.code, "mode": room.mode, "player_tokens": [token], "seat": 1, "npc": None,
            **_payload(room, 1, room.game.log)}


@app.post("/api/rooms/{code}/commands")
async def post_command(code: str, body: CommandBody, x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    player = room.player_of(x_player_token)
    viewer = room.viewer_of(x_player_token)
    room.touch()
    async with room.lock:
        command = dict(body.command, player=player)       # token 即身分
        if room.tutorial is not None and not tutorial.accepts(room.game, room.tutorial, command):
            raise RoomError(409, "tutorial.locked", "教學的這一步要做指定的操作")
        events = submit(_game(room), command)
        retry = False
        if room.tutorial is not None:
            room.tutorial, retry = tutorial.after_command(room.game, room.tutorial)
        room.responded(player)
        room.reset_deadline()
        steps = [_payload(room, viewer, events)]
        await _broadcast(room, events, actor=player)
        if retry:                               # 挑戰的回合結束還沒贏:先演出這一手,再回到挑戰開始
            batch = _restart_challenge(room)
            steps.append(_payload(room, viewer, batch))
            await _broadcast(room, batch)
            events = events + batch
        else:
            events = events + _drive_npc(room, viewer, steps)
        _mark_challenge(room)
    return {"actor": player, "steps": steps, **_payload(room, viewer, events)}


def _mark_challenge(room) -> None:
    """教學進到挑戰、而且輪到玩家時,記下挑戰開始的局面(只記一次)。"""
    if (room.tutorial is not None and room.challenge_start is None and tutorial.STEPS[room.tutorial].free
            and awaited_player(room.game) == tutorial.ME):
        room.challenge_start = (copy.deepcopy(room.game.state), room.game.rng.getstate())


def _restart_challenge(room) -> list[dict]:
    """局面換回挑戰開始;事件記錄不倒退(序號只增不減),另外記一筆 tutorial_retry。"""
    game = room.game
    batch = [{"type": "tutorial_retry", "player": tutorial.ME, "score": game.state.players[tutorial.ME].score}]
    state, rng = room.challenge_start
    game.state = copy.deepcopy(state)
    game.rng.setstate(rng)
    game.log.extend(batch)
    return batch


def _challenge_room(room):
    if room.tutorial is None:
        raise RoomError(409, "tutorial.not_tutorial", "這個房間不是教學")
    if not tutorial.STEPS[room.tutorial].free or room.challenge_start is None:
        raise RoomError(409, "tutorial.not_challenge", "現在不是教學的挑戰")


@app.post("/api/rooms/{code}/tutorial/retry")
async def post_tutorial_retry(code: str, x_player_token: str | None = Header(default=None)):
    """教學的挑戰:回到這一回合開始。"""
    room = store.get(code)
    player = room.player_of(x_player_token)
    viewer = room.viewer_of(x_player_token)
    room.touch()
    async with room.lock:
        _challenge_room(room)
        events = _restart_challenge(room)
        await _broadcast(room, events, actor=player)
    return {"actor": player, **_payload(room, viewer, events)}


@app.post("/api/rooms/{code}/tutorial/hint")
async def post_tutorial_hint(code: str, x_player_token: str | None = Header(default=None)):
    """教學的挑戰:打開下一層提示。"""
    room = store.get(code)
    player = room.player_of(x_player_token)
    viewer = room.viewer_of(x_player_token)
    room.touch()
    async with room.lock:
        _challenge_room(room)
        room.tutorial_hint = min(tutorial.HINTS, room.tutorial_hint + 1)
    return {"actor": player, **_payload(room, viewer, [])}


@app.post("/api/rooms/{code}/tutorial/next")
async def post_tutorial_next(code: str, x_player_token: str | None = Header(default=None)):
    """教學的「下一步」:說明看完了,前進一步;輪到對手時讓它行動。"""
    room = store.get(code)
    player = room.player_of(x_player_token)
    viewer = room.viewer_of(x_player_token)
    room.touch()
    async with room.lock:
        if room.tutorial is None:
            raise RoomError(409, "tutorial.not_tutorial", "這個房間不是教學")
        step = tutorial.view(room.game, room.tutorial)
        s = tutorial.STEPS[room.tutorial]
        if step["final"] or s.action is not None or s.free:
            raise RoomError(409, "tutorial.locked", "教學的這一步要做指定的操作")
        room.tutorial += 1
        steps = [_payload(room, viewer, [])]
        events = _drive_npc(room, viewer, steps)
        _mark_challenge(room)
    return {"actor": player, "steps": steps, **_payload(room, viewer, events)}


@app.post("/api/rooms/{code}/forfeit")
async def post_forfeit(code: str, x_player_token: str | None = Header(default=None)):
    """棄權:不論輪到誰都可以,對手獲勝。本機房不提供。"""
    room = store.get(code)
    player = room.player_of(x_player_token)
    viewer = room.viewer_of(x_player_token)
    if room.mode in ("local", "tutorial"):
        raise RoomError(409, "room.forfeit_unsupported", "這個房間不能棄權")
    async with room.lock:
        events = forfeit(_game(room), player)
        _game_ended(room)
        await _broadcast(room, events, actor=player)
    return {"actor": player, **_payload(room, viewer, events)}


class AbsenceBody(BaseModel):
    action: str = ""            # end:結束對局(自己獲勝);wait:繼續等


@app.post("/api/rooms/{code}/absence")
async def post_absence(code: str, body: AbsenceBody, x_player_token: str | None = Header(default=None)):
    """對手被判定沒有回應時,由另一方決定:結束對局(自己獲勝,原因 absent)或繼續等(清除這次的判定)。"""
    room = store.get(code)
    player = room.player_of(x_player_token)
    viewer = room.viewer_of(x_player_token)
    if body.action not in ("end", "wait"):
        raise RoomError(422, "room.bad_request", "action 須為 end 或 wait", reason="absence_action")
    other = 1 - player
    async with room.lock:
        if room.mode != "online" or not room.unresponsive[other]:
            raise RoomError(409, "room.not_absent", "對手沒有被判定為沒有回應")
        if body.action == "end":
            events = forfeit(_game(room), other, reason="absent")
            _game_ended(room)
        else:
            events = []
            room.unresponsive[other] = False
            room.streak_base[other] = room.timeout_streak[other]
            if room.absent_since[other] is not None:
                room.absent_since[other] = rooms.clock()
        await _broadcast(room, events, actor=player if events else None)
    return {"actor": player, **_payload(room, viewer, events)}


def _game_ended(room) -> None:
    """對局結束後不再計時,也不再有沒有回應的判定。"""
    room.reset_deadline()
    room.unresponsive = [False, False]


# ---------------------------------------------------------------- 計時、逾時代打、沒有回應

def _autoplay(room, player: int) -> list[dict]:
    """替逾時的 player 送預設指令(經正常的提交路徑),事件前面加一筆 timed_out。
    預設指令被拒絕時依序改試其他合法指令;都不行就只留下 timed_out。"""
    game = room.game
    first = default_command(game)
    batch: list[dict] = []
    for command in [first] + [c for c in legal_commands(game) if c != first]:
        try:
            batch = submit(game, command)
            break
        except IllegalCommand:
            continue
    else:
        log.warning("room %s: 逾時代打找不到可以送出的指令", room.code)
    mark = {"type": "timed_out", "player": player}
    game.log.insert(len(game.log) - len(batch), mark)
    return [mark] + batch


async def _close_room(room) -> None:
    """刪除房間並以 4404 關閉仍連著的 WebSocket(雙方都沒有回應)。"""
    store.rooms.pop(room.code, None)
    sockets, room.sockets = list(room.sockets), []
    for ws, _viewer in sockets:
        try:
            await ws.close(code=4404)
        except Exception:
            pass


async def _tick_room(room, now: float) -> None:
    game = room.game
    if room.mode != "online" or game is None or awaited_player(game) is None:
        return
    events: list[dict] = []
    actor = None
    if room.deadline is not None and now >= room.deadline:
        actor = awaited_player(game)
        events = _autoplay(room, actor)
        room.timeout_streak[actor] += 1
        room.reset_deadline()
    connected = room.connected()
    for p in (0, 1):
        room.absent_since[p] = None if connected[p] else (room.absent_since[p] or now)
    awaited = awaited_player(game)
    if awaited is None:                                 # 代打的指令讓對局結束了
        flags, both = [False, False], False
    elif room.timer_seconds:
        flags = [room.timeout_streak[p] - room.streak_base[p] >= TIMEOUT_STREAK for p in (0, 1)]
        both = all(n >= TIMEOUT_STREAK for n in room.timeout_streak)
    else:
        gone = [since is not None and now - since >= ABSENT_SECONDS for since in room.absent_since]
        flags = [gone[p] and awaited == p for p in (0, 1)]
        both = all(now - (since if since is not None else now) >= ABSENT_SECONDS for since in room.absent_since)
    if both:
        await _close_room(room)
        return
    if events or flags != room.unresponsive:
        room.unresponsive = flags
        await _broadcast(room, events, actor=actor)


async def tick() -> None:
    """檢查每個房間一次:逾時代打、判定沒有回應、關閉雙方都沒有回應的房間。"""
    for room in list(store.rooms.values()):
        try:
            async with room.lock:
                await _tick_room(room, rooms.clock())
        except Exception:
            log.exception("room %s: 計時檢查失敗", room.code)


async def _tick_loop() -> None:
    while True:
        await asyncio.sleep(TICK_SECONDS)
        await tick()


@app.get("/api/rooms/{code}/state")
def get_state(code: str, x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    return _state(room, room.viewer_of(x_player_token))


@app.get("/api/rooms/{code}/events")
def get_events(code: str, since: int = 0, x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    viewer = room.viewer_of(x_player_token)
    return filter_events(room.game.log[max(since, 0):], viewer) if room.game else []


@app.websocket("/api/rooms/{code}/ws")
async def room_ws(ws: WebSocket, code: str, token: str = "", since: int = 0):
    """純下行的推送連線。連上時先送 welcome(視角快照,加上序號 since 之後的事件),之後每批事件送 update。"""
    try:
        room = store.get(code)
        viewer = room.viewer_of(token)
    except RoomError:
        await ws.close(code=4401)
        return
    await ws.accept()
    entry = (ws, viewer)
    before = room.connected()
    room.sockets.append(entry)
    room.touch()
    try:
        missed = room.game.log[max(since, 0):] if room.game else []
        await ws.send_json({"type": "welcome", **_payload(room, viewer, missed)})
        if room.connected() != before:
            await _broadcast(room, [], skip=entry)        # 對手看得到這一方連上了(自己的 welcome 已經有)
        while True:
            await ws.receive_text()                       # 收到的訊息一律忽略(保活)
    except WebSocketDisconnect:
        pass
    finally:
        was = room.connected()
        if entry in room.sockets:
            room.sockets.remove(entry)
        if room.connected() != was:
            await _broadcast(room, [])                    # 這一方的連線都斷了


@app.post("/api/rooms/{code}/debug")
async def post_debug(code: str, body: dict[str, Any], x_player_token: str | None = Header(default=None)):
    room = store.get(code)
    viewer = room.viewer_of(x_player_token)
    if room.mode != "local":
        raise RoomError(403, "debug.forbidden", "金手指只能在本機房使用")
    async with room.lock:
        events = debug.apply(room.game, body)
        await _broadcast(room, events)
    return _payload(room, viewer, events)


class _Frontend(StaticFiles):
    """靜態前端:一律要求瀏覽器重新驗證(ETag),改了 app.js 之後重新整理就拿到新版,不會用到舊的快取。"""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


if FRONTEND_DIR.is_dir():
    app.mount("/", _Frontend(directory=FRONTEND_DIR, html=True), name="frontend")
