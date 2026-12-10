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

- 觀看者由 token 決定:本機房一律 `all`;NPC 房與線上房是 `0` / `1`。線上房的建房、加入、推送連線(`_broadcast`)、棄權與 `seq` 見 online-room design;`_state` 在快照上加房間資訊(`mode`、`npc`、線上房的 `connected`、`timer_seconds`、`time_left`、`unresponsive`),線上房開局前只有 `{waiting: true}`。
- 對手的手牌與牌堆只給張數,對手的封魔只給 `{hidden: true}`,對手的 `card_drawn` 去掉 `card`;場上、魔力場、墓地、得點都是公開資訊。
- 引擎的 `seal_set` 事件本來就不含封魔卡號(只有 `sacrifice` / `replaced`;`replaced` 已進墓地,屬公開資訊)。之後新增事件時,含私有資訊的欄位要在 `filter_events` 處理;降魔相關事件(`spell_cast`、`damage_nullified`、`damage_removed`)都是公開資訊。

## 快照

```
{ viewer, turn, turn_player, first_player, phase, must_place_source,
  winner, win_reason, awaited, pending, lands,
  players: [{ hand: [{uid, card}] | {count}, deck_count, trash, mana_up, mana_down,
              battle: Demon | null, bench: [Demon],
              seal: {uid, card} | {hidden: true} | null, score,
              pool: {red, blue} }],
  legal: [command] }
Demon = {uid, cards: [卡號(底下在前)], equips: [{uid, card}], damage, status,
         attack, hp, score, attribute, barrier, owner, temp, finisher}
pending = null | {kind, player, ...}(被問的玩家與 all 看得到全部欄位)| {kind: "wait", player}(其他人)
```

- 指令以 token 決定身分:等待選擇時要用被問的玩家的 token 送 `choose`(本機房的前端依 `pending.player` 挑 token)。
- `hand_revealed` 的 `cards` 只給使用者(`to`)、被看的玩家與 `all`。
- 快照另附 `mode`(`local` / `npc`)與 `npc`(NPC 操作的玩家,沒有時為 null),由 `app.py` 的 `_payload` 與 `GET /state` 加上(引擎不知道房間)。
- 仲魔數值直接取引擎的 `attack_of` / `hp_of` / `score_of` / `barrier_of`,前端不自己計算。
- `pool` 是魔法得到、還沒用掉的魔力(引擎的魔力池),雙方都看得到;`legal` 已經把它算進付不付得起。
- `legal` 是引擎 `legal_commands` 的結果,只給能代表 `awaited` 玩家的觀看者;付費欄位省略,由引擎自動挑選。前端可做的動作完全來自這裡,規則只有引擎一處。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 快照的 `playing` 對雙方公開 | Project Decision(使用者 2026-11-24,隨 align-official-rulings) | 從手牌打出的卡是正面朝上宣告的;對手要知道是哪張卡才能決定要不要翻開封魔 |
| 本機房雙方手牌與封魔全開(觀看者 `all`) | Project Decision(使用者 2026-11-17) | 同一個畫面操作雙方,隱藏沒有意義;沿用 gash 的本機房做法 |
| 付費一律由伺服器自動挑選,介面不提供指定魔源 | Project Decision(使用者 2026-11-17) | 先讓本機對戰可用;手動指定留待之後 |
| 魔力池對雙方公開 | Inferred(agent 2026-12-09) | 魔法是公開使用的,得到多少魔力雙方都算得出來 |

## 牌組與 NPC 房

- 建房的 `decks` 每個元素由 `_deck_ids` 展開成卡號清單:字串是預組 id(`deck.not_found`);物件是自訂牌組 `{name?, cards: [{id, count}]}`,格式不對是 `deck.bad_request`,`validate_deck` 不通過是 `deck.invalid`(訊息以「;」連接每一條)。伺服器不儲存牌組。
- `validate_deck`(`cards.py`):卡號存在、張數是正整數、魔源以外同名卡(以 `name_ja` 累計)≤ 4、總數 ≥ 40。
- `mode: "npc"`:`RoomStore.create(mode, game, npc=1)` 只為真人(玩家 0)發 token,`Room.npc = 1`;觀看者是 token 對應的玩家(沿用原本為線上房寫好的過濾)。
- `_drive_npc(room)`:`awaited_player` 是 NPC 時呼叫 `devil.npc.choose_command` 並 `submit`,重複到輪到真人或對局結束(上限 300 個指令);在建房後、每個真人指令後(同一把鎖內)執行,事件接在回應後面。回應的 `steps` 每個指令一段 `{events, state}`(使用者 2026-11-22 回報:NPC 的多個行動原本要全部結束才一起更新畫面),前端逐段演出。NPC 的計算是同步的(實測一個回合 < 2 秒)。
- 金手指只在 `local` 房可用,NPC 房回 403。

| 決定 | 狀態 | 理由 |
|---|---|---|
| NPC 房固定真人是玩家 0、NPC 是玩家 1;先攻仍可指定或隨機 | Pending Confirmation(agent 2026-11-21) | 座位與先後手無關;見 `docs/pending-decisions.md` L 節 |
| NPC 在請求內同步計算 | Pending Confirmation(agent 2026-11-21) | 目前夠快;線上房已有 WebSocket,但 NPC 房仍用請求內同步計算,沒有改成背景執行 |
