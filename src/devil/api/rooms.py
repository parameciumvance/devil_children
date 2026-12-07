"""房間層:Room 包裹 Game;token 即身分。引擎對房間一無所知。

線上房(online)建房時還沒有對局:第二位玩家加入後才開局(見 online-room spec)。"""
from __future__ import annotations

import asyncio
import secrets
import string
import time
from dataclasses import dataclass, field

from ..engine import Game

ROOM_CODE_ALPHABET = string.ascii_uppercase + string.digits
ROOM_CODE_LEN = 6
MODES = ("local", "npc", "online")
IDLE_SECONDS = 2 * 60 * 60          # 閒置回收:2 小時沒有任何請求或連線的房間


class RoomError(Exception):
    def __init__(self, status: int, code: str, message: str = ""):
        super().__init__(message or code)
        self.status = status
        self.code = code


@dataclass
class Room:
    code: str
    mode: str
    game: Game | None                   # 線上房在第二位玩家加入前是 None
    player_tokens: dict[str, int] = field(default_factory=dict)     # token → 玩家
    npc: int | None = None              # NPC 操作的玩家(npc 房)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    decks: list = field(default_factory=lambda: [None, None])       # 線上房:雙方的牌組(卡號清單),開局前暫存
    sockets: list = field(default_factory=list)                     # [(websocket, viewer)]
    last_activity: float = field(default_factory=time.time)

    def touch(self) -> None:
        self.last_activity = time.time()

    def connected(self) -> list[bool]:
        """各座位目前有沒有 WebSocket 連線。"""
        seats = {v for _ws, v in self.sockets}
        return [p in seats for p in (0, 1)]

    def viewer_of(self, token: str | None) -> int | str:
        """token 對應的觀看者;本機房一律為 "all",其他模式是該玩家。"""
        if token is None or token not in self.player_tokens:
            raise RoomError(403, "room.bad_token", "不是這個房間的 token")
        return "all" if self.mode == "local" else self.player_tokens[token]

    def player_of(self, token: str | None) -> int:
        self.viewer_of(token)
        return self.player_tokens[token]


class RoomStore:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}

    def _new_code(self) -> str:
        while True:
            code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(ROOM_CODE_LEN))
            if code not in self.rooms:
                return code

    def create(self, mode: str, game: Game, npc: int | None = None) -> tuple[Room, list[str]]:
        """本機房發兩個 token(同一個畫面操作雙方);NPC 房只發真人那一個。"""
        if mode not in ("local", "npc"):
            raise RoomError(422, "room.mode_unsupported", f"尚未支援的模式:{mode}")
        self.cleanup_idle()
        room = Room(code=self._new_code(), mode=mode, game=game, npc=npc)
        seats = [p for p in (0, 1) if p != npc]
        tokens = [secrets.token_hex(12) for _ in seats]
        for p, t in zip(seats, tokens):
            room.player_tokens[t] = p
        self.rooms[room.code] = room
        return room, tokens

    def create_online(self, deck: list[str]) -> tuple[Room, str]:
        """線上房:建房者是玩家 0,只發他的 token;對局等第二位玩家加入才建立。"""
        self.cleanup_idle()
        room = Room(code=self._new_code(), mode="online", game=None)
        token = secrets.token_hex(12)
        room.player_tokens[token] = 0
        room.decks[0] = deck
        self.rooms[room.code] = room
        return room, token

    def join(self, code: str, deck: list[str]) -> tuple[Room, str]:
        """以房號加入線上房,成為玩家 1。"""
        room = self.get(code)
        if room.mode != "online":
            raise RoomError(409, "room.not_joinable", "這個房間不能加入")
        if len(room.player_tokens) >= 2:
            raise RoomError(409, "room.full", "房間已滿")
        token = secrets.token_hex(12)
        room.player_tokens[token] = 1
        room.decks[1] = deck
        room.touch()
        return room, token

    def cleanup_idle(self) -> None:
        now = time.time()
        for code in [c for c, r in self.rooms.items() if now - r.last_activity > IDLE_SECONDS and not r.sockets]:
            del self.rooms[code]

    def get(self, code: str) -> Room:
        room = self.rooms.get(code.upper())
        if room is None:
            raise RoomError(404, "room.not_found", "房間不存在")
        return room
