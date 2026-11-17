# battle-api Design

## 服務結構

```
src/devil/api/
  app.py     FastAPI:路由、錯誤轉換(RoomError / IllegalCommand -> {code, message})、靜態前端
  rooms.py   Room(code, mode, player_tokens, game, lock);RoomStore(記憶體 dict)
  views.py   snapshot(game, viewer)、filter_events(events, viewer):唯一的視角過濾點
  debug.py   金手指(見 local-test-mode design)
```

- 啟動:`.venv/bin/uvicorn devil.api.app:app --reload`。前端在 `/`,卡圖在 `/assets/cards/`(`frontend/` 以 StaticFiles 掛在 API 路由之後)。
- 房間只存在記憶體,服務重啟即消失;目前沒有閒置回收。
- 房號 6 碼大寫英數;token 為 `secrets.token_hex(12)`,本機房建房時一次發兩個。伺服器以 token 決定指令的 `player`,忽略指令自報的值。
- 同一房間的指令與金手指以 `Room.lock`(`asyncio.Lock`)序列化,為線上對戰預留。
- 事件記錄就是引擎的 `game.log`(開局事件、每次合法指令的事件、金手指的 `debug_edit`);`GET /events` 由它過濾,房間不另存。
- `GET /api/cards` 在卡片定義之外加上 `implemented`,由引擎的 `effects.is_implemented` 決定(見 card-effects design)。
- 錯誤回應一律是 `{code, message}`;`message` 是伺服器端的中文說明,前端直接顯示。

## 觀看者與資訊隱藏

- 觀看者由 token 決定:本機房一律 `all`;線上房(尚未實作)會是 `0` / `1`。`views.py` 已實作並測試 `0` / `1` 的過濾,線上對戰不必改寫。
- 對手的手牌與牌堆只給張數,對手的封魔只給 `{hidden: true}`,對手的 `card_drawn` 去掉 `card`;場上、魔力場、墓地、得點都是公開資訊。
- 引擎的 `seal_set` 事件本來就不含封魔卡號(只有 `sacrifice` / `replaced`;`replaced` 已進墓地,屬公開資訊)。之後新增事件時,含私有資訊的欄位要在 `filter_events` 處理;降魔相關事件(`spell_cast`、`damage_nullified`、`damage_removed`)都是公開資訊。

## 快照

```
{ viewer, turn, turn_player, first_player, phase, must_place_source,
  winner, win_reason, awaited,
  players: [{ hand: [{uid, card}] | {count}, deck_count, trash, mana_up, mana_down,
              battle: Demon | null, bench: [Demon],
              seal: {uid, card} | {hidden: true} | null, score }],
  legal: [command] }
Demon = {uid, cards: [卡號(底下在前)], equips: [{uid, card}], damage, status,
         attack, hp, score, attribute, barrier}
```

- 仲魔數值直接取引擎的 `attack_of` / `hp_of` / `score_of` / `barrier_of`,前端不自己計算。
- `legal` 是引擎 `legal_commands` 的結果,只給能代表 `awaited` 玩家的觀看者;付費欄位省略,由引擎自動挑選。前端可做的動作完全來自這裡,規則只有引擎一處。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 本機房雙方手牌與封魔全開(觀看者 `all`) | Project Decision(使用者 2026-11-17) | 同一個畫面操作雙方,隱藏沒有意義;沿用 gash 的本機房做法 |
| 付費一律由伺服器自動挑選,介面不提供指定魔源 | Project Decision(使用者 2026-11-17) | 先讓本機對戰可用;手動指定留待之後 |
