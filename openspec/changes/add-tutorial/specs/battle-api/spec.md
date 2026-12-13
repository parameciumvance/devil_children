## ADDED Requirements

### Requirement: 教學房
`POST /api/rooms` 的 `mode` 為 `tutorial` 時 SHALL 建立教學房:不需要牌組,先攻固定為玩家,回傳玩家座位的 token。教學房的快照 MUST 附上 `tutorial`:步驟代號、目前第幾步與總步數、這一步接受的指令、要點來看的卡、是否為最後一步。提交這一步不接受的指令 MUST 以 409 `tutorial.locked` 拒絕且狀態不變。`POST /api/rooms/{code}/tutorial/next` SHALL 從說明的步驟前進一步並回傳 `steps`;目前的步驟要做指定操作時 MUST 以 `tutorial.locked` 拒絕,不是教學房時 MUST 以 `tutorial.not_tutorial` 拒絕。教學房 MUST 拒絕金手指與棄權。

#### Scenario: 不接受的指令
- **WHEN** 這一步要放魔源,提交 `end_turn`
- **THEN** 回應 409 `tutorial.locked`,對局與步驟不變

#### Scenario: 不是教學房
- **WHEN** 對 NPC 房呼叫 `tutorial/next`
- **THEN** 回應錯誤 `tutorial.not_tutorial`
