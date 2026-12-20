# battle-api Design

## 服務結構

```
src/devil/api/
  app.py     FastAPI:路由、錯誤轉換(RoomError / IllegalCommand -> {code, reason, message, params})、靜態前端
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
- 錯誤回應一律是 `{code, reason, message, params}`(change `i18n-foundation`)。前端依序查字典的 `error.<code>.<reason>`、`error.<code>`,以 `params` 代換,都沒有時才顯示 `message`(伺服器端的繁中說明)。
    - 同一個錯誤碼底下有幾種說明的(`spell.no_effect`、`target.invalid`、`attack.target` 等 12 個),每一處都帶 `reason`;錯誤碼本身不變。新增錯誤時:同碼已有別的說明就要給 `reason`,說明有動態內容就放進 `params`;`tests/test_i18n.py` 以 AST 列舉檢查每個 `error.<code>[.<reason>]` 都有繁中翻譯。
    - `deck.invalid` 的 `params` 是 `{player, problems}`(見 card-data design)。
- `GET /api/card-text/{lang}` 回 `data/cards.<lang>.json`,沒有該語言時 404 `lang.not_found`。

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
              pool: {red, blue, white} }],
  legal: [command] }
Demon = {uid, cards: [卡號(底下在前)], equips: [{uid, card}], damage, status,
         attack, hp, score, attribute, barrier, owner, temp, guard, finisher}
pending = null | {kind, player, ...}(被問的玩家與 all 看得到全部欄位)| {kind: "wait", player}(其他人)
```

- 指令以 token 決定身分:等待選擇時要用被問的玩家的 token 送 `choose`(本機房的前端依 `pending.player` 挑 token)。
- `hand_revealed` 的 `cards` 只給使用者(`to`)、被看的玩家與 `all`。
- 手牌與牌堆的卡不在快照裡,畫面查不到 uid 是哪張卡,所以 `hand_revealed`、`deck_peeked`、`deck_revealed` 與 `order`、SC-022 的 `pending` 都附 `card_ids`(change `maohfuin-batch-b`;之前線上與 NPC 房看對手手牌時記錄只顯示編號)。過濾與 `cards` 相同;`deck_peeked` 只給 `to`,牌堆的主人也看不到內容。
- 快照另有 `extra_sources`(這回合還能多放的魔源張數)。
- 仲魔的 `guard`(這回合不受傷害)是公開資訊;`GET /api/cards` 的 `targets_seal` 標示 `target_player` 指的是封魔區的降魔(SD-038、SD-039),前端據此改成點封魔區(change `maohfuin-batch-c`)。
- 快照另附 `mode`(`local` / `npc`)與 `npc`(NPC 操作的玩家,沒有時為 null),由 `app.py` 的 `_payload` 與 `GET /state` 加上(引擎不知道房間)。
- 仲魔數值直接取引擎的 `attack_of` / `hp_of` / `score_of` / `barriers_of`,前端不自己計算。結界是 `barriers`(排序過的屬性清單,沒有時是空的)。
- `pool` 是魔法得到、還沒用掉的魔力(引擎的魔力池),雙方都看得到;`legal` 已經把它算進付不付得起。
- `legal` 是引擎 `legal_commands` 的結果,只給能代表 `awaited` 玩家的觀看者;付費欄位省略,由引擎自動挑選。前端可做的動作完全來自這裡,規則只有引擎一處。
- `blocked`(不能做的動作與原因)與 `forecasts`(每個攻擊的預測)是引擎 `hints.py` 的結果,和 `legal` 給同樣的觀看者(見 game-engine design)。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 快照的 `playing` 對雙方公開 | Project Decision(使用者 2026-11-24,隨 align-official-rulings) | 從手牌打出的卡是正面朝上宣告的;對手要知道是哪張卡才能決定要不要翻開封魔 |
| 本機房雙方手牌與封魔全開(觀看者 `all`) | Project Decision(使用者 2026-11-17) | 同一個畫面操作雙方,隱藏沒有意義;沿用 gash 的本機房做法 |
| 付費一律由伺服器自動挑選,介面不提供指定魔源 | Project Decision(使用者 2026-11-17) | 先讓本機對戰可用;手動指定留待之後 |
| 魔力池對雙方公開 | Inferred(agent 2026-12-09) | 魔法是公開使用的,得到多少魔力雙方都算得出來 |
| 同一個錯誤碼的不同說明以 `reason` 區分,錯誤碼不變 | Inferred(agent 2026-12-11) | 只用錯誤碼查表會讓說明變籠統;改錯誤碼會牽動大量以錯誤碼比對的測試 |
| 伺服器 `message` 保留繁中,當作沒有翻譯時的退路 | Inferred(agent 2026-12-11) | 漏翻時至少看得懂;API 使用者(測試、除錯)也看得懂 |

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

## 服務資訊(change `docker-deployment`)

- `GET /api/meta` 回 `{"version": <環境變數 DEVIL_VERSION,沒有或空字串時 "dev">}`;映像檔建置時由 CI 以 tag 名稱帶入。同時是容器的健康檢查,不另設健康檢查端點(照 gash)。
- 伺服器啟動時註冊 `.webp` 的 MIME 類型:python:3.12-slim 沒有 `/etc/mime.types`,不註冊的話卡圖以 `application/octet-stream` 送出。

| 決定 | 狀態 | 理由 |
|---|---|---|
| `/api/meta` 兼作健康檢查 | Inferred(agent 2026-12-12,照 gash) | 端點已經存在、不碰房間狀態,不需要另一個 |
| 伺服器自己註冊 `.webp` 的 MIME 類型 | Inferred(agent 2026-12-12) | 本機建置映像檔時發現卡圖的 Content-Type 錯誤 |

## 教學房(change `add-tutorial`)

- `Room.tutorial` 是目前的步驟(從 0 起);`None` 表示不是教學房。`post_command` 先以 `tutorial.accepts()` 檢查再交給引擎,成功後前進一步;`_drive_npc` 對教學房改走 `tutorial.run_opponent()`。步驟表與局面見 tutorial design。
- 教學的「下一步」是獨立的端點,不是引擎的指令。
- 教學的挑戰(change `tutorial-challenge`):`post_command` 以 `tutorial.after_command()` 決定步驟與是否重來;重來時多一段 `steps`(`_restart_challenge` 換回 `Room.challenge_start`,不動事件記錄)。`tutorial/retry` 與 `tutorial/hint` 是獨立端點,只在挑戰中可用(`tutorial.not_challenge`)。進入挑戰時(`_mark_challenge`,在指令與「下一步」之後檢查)記下開始的局面。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 教學不能棄權,離開就好 | Inferred(agent) | 教學沒有勝負要記 |

## 快照的牌組資訊(change `view-deck-list`)

- `views._deck_list()`:`total` 依 `game.cards` 中所有者為該玩家的卡計數,`left` 依 `PlayerState.deck` 的卡號計數,依卡號排序輸出。不另外存開局的牌組表,引擎與 NPC 的模擬不用改。觀看者看不到該玩家的私密資訊時為 null,和手牌同一個判斷(`_sees_private`)。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 對戰中可以查看自己的牌組表與牌堆剩餘張數,不含對手 | Project Decision(使用者 2026-12-13) | 剩餘張數本來就能從牌組表推算;對手的牌組在實體對戰看不到 |
| 由伺服器算、放在快照 | Inferred(agent 2026-12-13) | NPC 的隨機牌組、教學、線上重連時前端沒有牌組表 |
| 金手指加入的卡算在 `total` 裡 | Inferred(agent 2026-12-13,使用者同意照此實作) | `total − left` 永遠等於牌堆外的張數;金手指只在本機房 |

## 快照的支付方式(change `choose-payment`)

- `payments` 與 `legal` 同長度,每個元素是 `engine.payment_choices(game, cmd)`:要付費的指令是 uid 陣列的清單(第一種是預設),不付費或費用全由魔力池支付時是 `null`。費用由 `_command_cost` 依指令種類取(召喚、魔裝、降魔是卡的費用;調和是 `harmonize_cost`;魔法是能力的費用;魔裝給的效果沒有費用),與引擎付費用的是同一套。
- 指令本身帶 `payment`(キャッシュバンク要靠付費的金幣才能用時,`legal_commands` 會帶)時,只列用到金幣、能讓效果可用的方式。
- 不把選項塞進指令:前端把指令原樣送回,多的欄位會送到引擎。

| 決定 | 狀態 | 理由 |
|---|---|---|
| 支付方式由伺服器算、以平行陣列附在快照 | Inferred(agent 2026-12-13,使用者核准提案) | 前端不重做規則(調和加白 1、魔力池);以費用為鍵的話前端還要自己算費用 |

## 隨機生成牌組(change `random-deck`)

- `GET /api/random-deck?seed=<int>` → `{count, cards: [{id, count}]}`,依卡號排序;生成在 `src/devil/deckgen.py` 的 `generate_deck(rng, cards)`(見 deck-builder design)。不帶 `seed` 時用 `random.Random(None)`(系統亂數);`seed` 不是整數時是 FastAPI 的 422。
- 生成的牌組不保存、不另設名稱;前端以自訂牌組 `{name, cards}` 建房,伺服器照一般自訂牌組檢查。
