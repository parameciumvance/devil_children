"""房間層:Room 包裹 Game;token 即身分。引擎對房間一無所知。"""
from __future__ import annotations

import asyncio
import secrets
import string
from dataclasses import dataclass, field

from ..engine import Game

ROOM_CODE_ALPHABET = string.ascii_uppercase + string.digits
ROOM_CODE_LEN = 6
MODES = ("local", "npc")


class RoomError(Exception):
    def __init__(self, status: int, code: str, message: str = ""):
        super().__init__(message or code)
        self.status = status
        self.code = code


@dataclass
class Room:
    code: str
    mode: str
    game: Game
    player_tokens: dict[str, int] = field(default_factory=dict)     # token → 玩家
    npc: int | None = None              # NPC 操作的玩家(npc 房)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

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
        if mode not in MODES:
            raise RoomError(422, "room.mode_unsupported", f"尚未支援的模式:{mode}")
        room = Room(code=self._new_code(), mode=mode, game=game, npc=npc)
        seats = [p for p in (0, 1) if p != npc]
        tokens = [secrets.token_hex(12) for _ in seats]
        for p, t in zip(seats, tokens):
            room.player_tokens[t] = p
        self.rooms[room.code] = room
        return room, tokens

    def get(self, code: str) -> Room:
        room = self.rooms.get(code.upper())
        if room is None:
            raise RoomError(404, "room.not_found", "房間不存在")
        return room
