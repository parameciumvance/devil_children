"""房間層:Room 包裹 Game;token 即身分。引擎對房間一無所知。

線上房(online)建房時還沒有對局:第二位玩家加入後才開局(見 online-room spec)。"""
from __future__ import annotations

import asyncio
import secrets
import string
import time
from dataclasses import dataclass, field

from ..engine import Game, awaited_player

ROOM_CODE_ALPHABET = string.ascii_uppercase + string.digits
ROOM_CODE_LEN = 6
MODES = ("local", "npc", "online")
IDLE_SECONDS = 2 * 60 * 60          # 閒置回收:2 小時沒有任何請求或連線的房間
TIMER_CHOICES = (None, 30, 60, 120)  # 線上房的計時選項(秒);None 是不計時
TIMEOUT_STREAK = 2                  # 計時房:連續被逾時代打這麼多次視為沒有回應
ABSENT_SECONDS = 60                 # 不計時房:輪到的一方沒有連線這麼久視為沒有回應


def clock() -> float:
    """目前時刻(epoch 秒)。計時與沒有回應的判定都經過這裡,測試可以替換。"""
    return time.time()


class RoomError(Exception):
    def __init__(self, status: int, code: str, message: str = "", params: dict | None = None,
                 reason: str | None = None):
        super().__init__(message or code)
        self.status = status
        self.code = code
        self.params = params or {}
        self.reason = reason


@dataclass
class Room:
    code: str
    mode: str
    game: Game | None                   # 線上房在第二位玩家加入前是 None
    player_tokens: dict[str, int] = field(default_factory=dict)     # token → 玩家
    npc: int | None = None              # NPC 操作的玩家(npc 房)
    tutorial: int | None = None         # 教學房:目前在步驟表的第幾步(見 tutorial design)
    tutorial_hint: int = 0              # 教學的挑戰:已打開的提示層數
    challenge_start: tuple | None = None    # 教學的挑戰:開始時的 (GameState 複本, 亂數狀態),重來時換回
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    decks: list = field(default_factory=lambda: [None, None])       # 線上房:雙方的牌組(卡號清單),開局前暫存
    sockets: list = field(default_factory=list)                     # [(websocket, viewer)]
    last_activity: float = field(default_factory=time.time)
    timer_seconds: int | None = None    # 線上房的計時(每個被接受的指令之後重新計)
    deadline: float | None = None       # 逾時時刻;不計時、沒有人被等待時是 None
    timeout_streak: list = field(default_factory=lambda: [0, 0])    # 連續被逾時代打的次數(自己送指令歸零)
    streak_base: list = field(default_factory=lambda: [0, 0])       # 對手選「繼續等」時的次數,之後從這裡起算
    absent_since: list = field(default_factory=lambda: [None, None])    # 各座位從何時起沒有連線
    unresponsive: list = field(default_factory=lambda: [False, False])  # 各座位是否被判定沒有回應

    def reset_deadline(self) -> None:
        """重新計時:有計時、對局進行中且有人被等待時,期限是現在起 timer_seconds 秒。"""
        if self.timer_seconds and self.game is not None and awaited_player(self.game) is not None:
            self.deadline = clock() + self.timer_seconds
        else:
            self.deadline = None

    def responded(self, player: int) -> None:
        """player 自己送出了指令:清掉他的逾時次數與沒有回應的判定。"""
        self.timeout_streak[player] = self.streak_base[player] = 0
        self.unresponsive[player] = False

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
        """本機房發兩個 token(同一個畫面操作雙方);NPC 房與教學房只發真人那一個。"""
        if mode not in ("local", "npc", "tutorial"):
            raise RoomError(422, "room.mode_unsupported", f"尚未支援的模式:{mode}", {"mode": mode})
        self.cleanup_idle()
        room = Room(code=self._new_code(), mode=mode, game=game, npc=npc)
        seats = [p for p in (0, 1) if p != npc]
        tokens = [secrets.token_hex(12) for _ in seats]
        for p, t in zip(seats, tokens):
            room.player_tokens[t] = p
        self.rooms[room.code] = room
        return room, tokens

    def create_online(self, deck: list[str], timer_seconds: int | None = None) -> tuple[Room, str]:
        """線上房:建房者是玩家 0,只發他的 token;對局等第二位玩家加入才建立。"""
        if timer_seconds not in TIMER_CHOICES:
            raise RoomError(422, "room.bad_timer", "計時須為 30、60、120 秒或不計時")
        self.cleanup_idle()
        room = Room(code=self._new_code(), mode="online", game=None, timer_seconds=timer_seconds)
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
