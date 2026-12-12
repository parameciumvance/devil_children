## ADDED Requirements

### Requirement: 對 NPC 的對戰
首頁 SHALL 能選擇模式:「對 NPC」或「本機雙方」,並依模式標示兩個牌組選單(你的牌組 / NPC 的牌組,或玩家 1 / 玩家 2 的牌組)。NPC 房的對戰畫面 SHALL 以「NPC」稱呼對手、NPC 的手牌顯示為卡背、不顯示金手指;真人只在輪到自己時能操作。NPC 的行動 SHALL 與一般事件一樣進行動記錄並演出。

#### Scenario: 開始對 NPC 的對戰
- **WHEN** 選「對 NPC」並按開始
- **THEN** 對戰畫面上方的墊標示「NPC」,它的手牌是卡背,沒有金手指按鈕

#### Scenario: NPC 的回合
- **WHEN** 真人結束回合
- **THEN** 行動記錄出現 NPC 的回合與它的行動,之後輪回真人
