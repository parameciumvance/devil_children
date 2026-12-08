## 1. 引擎

- [x] 1.1 先寫失敗測試:不翻開之後照樣詢問(`skip_turn` 沒有作用)、`seal_ask_always` 下不能用也詢問且只能不翻開、戰鬥三個時機、蓋著非封魔、封魔區沒有卡、`new_game` 參數與 NPC 複本
- [x] 1.2 `GameState.seal_ask_always`、`new_game(seal_ask_always=)`;`_f_window` 的詢問條件;移除 `seal_skip_turn` 與 `skip_turn`
- [x] 1.3 線上房開局時開啟;API 測試(只有線上房開啟、對手只看到 `wait`、`use: true` 回 400 `choice.invalid`)

## 2. 畫面

- [x] 2.1 封魔面板:不能翻開時只有「不翻開」與倒數;拿掉「本回合不再詢問」
- [x] 2.2 頂列的開關(線上房才顯示,預設開,記在 `localStorage` 的 `dc-seal-auto-pass`)
- [x] 2.3 倒數 3 秒自動回答、對話框或選單開著時暫停、不重複送出、離開對局時取消
- [x] 2.4 修正:沒有事件但等待的人改變的推送要更新畫面

## 3. 驗證

- [x] 3.1 `pytest`:435 通過
- [x] 3.2 兩個瀏覽器的線上房:倒數後自動 pass、關掉開關後等玩家按、放大檢視時暫停再重新倒數、結束回合的時機、能翻開時不倒數;沒有頁面錯誤

## 4. 文件

- [x] 4.1 `docs/pending-decisions.md`:I2、I3 改寫;六項標為使用者確認維持;修正 H8 在 M 節的列法
- [x] 4.2 歸檔時同步規格,更新 game-engine、battle-ui、online-room 的 design.md 與 capability map
