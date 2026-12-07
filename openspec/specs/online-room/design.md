# online-room Design

房號約戰、無帳號。做法參考 `gash_card_battle` 的 online-room,只取最小的一組功能(change `online-room`,2026-12-07 歸檔)。

## 結構

```
src/devil/api/rooms.py   Room(game 可為 None、decks、sockets、last_activity)、RoomStore.create_online / join / cleanup_idle
src/devil/api/app.py     POST /api/rooms(mode=online)、/join、/forfeit、/ws;_broadcast、_state、_payload
src/devil/engine         forfeit(game, player)
frontend/app.js          hostOnline / joinOnline / openOnline / connectOnline / handlePush / seatLayout
```

## 流程

```
建房者                         伺服器                          加入者
POST /rooms {online, [deck]} -> Room(game=None, tokens={t0:0})
  <- code, token, waiting
WS /ws?token=t0&since=0      -> welcome {state: waiting}
                                                      <- POST /join {deck}
                                new_game(decks),先攻隨機      -> token, seat 1, 開局事件
  <- update(開局事件, 玩家 0 視角)
                                                      <- WS /ws?token=t1&since=<seq>
POST /commands               -> submit -> _broadcast  -> update(actor, 事件, 玩家 1 視角)
  <- HTTP 回應(同一批事件)與 update;前端以 seq 去重
```

- 指令走 HTTP,推送連線只有下行;錯誤碼直接在 HTTP 回應。
- `seq` 是事件記錄的長度。視角過濾只遮欄位、不刪事件,所以序號對每位觀看者一致;前端記住已處理的 `seq`,重連時帶 `since`。
- 線上房的前端只從推送更新畫面(`QUEUE` 依序演出);送指令時推送連線斷著才改用 HTTP 回應。沒有事件的 `update`(連線狀態改變)只更新提示,不重置正在進行的選擇。
- 斷線由前端每 1.5 秒重連;關閉碼 4401(token 無效或房間不存在)時清掉儲存的對局並回首頁。
- 畫面依自己的座位擺放:`seatLayout()` 把下方的墊與手牌列的 id 設成自己的座位(見 battle-ui design)。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 這一版只做房號約戰、推送、重連、連線狀態、棄權、閒置回收;不做回合計時與逾時代打、對手沒有回應的判定、觀戰、暱稱、牌桌 | Inferred(agent 2026-11-26;使用者只說「做線上對戰」,範圍已告知) | 先做能對打的最小集合;其餘在參考專案都依賴計時器或額外畫面 |
| 線上房建房時沒有對局,第二位玩家加入時才 `new_game` | Inferred | 與參考專案相同;開局要雙方的牌組 |
| 先攻隨機,不能指定;沒有 seed | Inferred | 線上對戰不該由建房者指定先攻 |
| 推送連線只有下行,指令仍走 HTTP | Inferred | 與參考專案相同 |
| 連線狀態只是提示(`connected`),不影響對局 | Inferred | 沒有計時器,無從判定逾時;對手離開時只能自己投降或等 |
| 棄權:線上房與 NPC 房可以,本機房不行(409) | Inferred | 本機房一個人操作雙方;與參考專案相同 |
| 閒置 2 小時且沒有連線的房間在建立新房間時回收(各種模式) | Inferred | 與參考專案相同;原本房間永遠不刪 |
| 加入連結沒有密碼,先到先得;瀏覽器只記一局 | Inferred | 最小做法 |

## 已知限制

- 房間在單一行程的記憶體:伺服器重啟對局就消失,不能開多個 worker。
- 尚未部署;對外開放需要 HTTPS 與反向代理放行 WebSocket。
- NPC 仍在請求內同步計算(battle-api design),NPC 房不使用推送。

## 驗收方式

`tests/test_api_online.py`(建房 / 加入 / 錯誤、身分、推送的視角過濾、重連、連線狀態、棄權、回收)。瀏覽器以兩個獨立的 context 驗證過建房、用連結加入、輪流操作、重新整理接回、離開再返回、投降、第三人加入被拒(腳本不在 repo)。
