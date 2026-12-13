## MODIFIED Requirements

### Requirement: 教學房
`POST /api/rooms` 的 `mode` 為 `tutorial` 時 SHALL 建立教學房:不需要牌組,先攻固定為玩家,回傳玩家座位的 token。教學房的快照 MUST 附上 `tutorial`:步驟代號、目前第幾步與總步數、這一步接受的指令、要點來看的卡、是否為最後一步、是否為自由操作的挑戰(`free`)、挑戰已打開的提示層數(`hint`)與第三層提示要點的指令(`hint_expect`,贏不了時為空)。提交這一步不接受的指令 MUST 以 409 `tutorial.locked` 拒絕且狀態不變;挑戰接受所有合法的指令,回合結束還沒獲勝時,回應的 `steps` MUST 先有回合結束的演出,再有回到挑戰開始的局面與 `tutorial_retry` 事件(`score`:回合結束時玩家的得點)。`POST /api/rooms/{code}/tutorial/next` SHALL 從說明的步驟前進一步並回傳 `steps`;目前的步驟要做指定操作或是挑戰時 MUST 以 `tutorial.locked` 拒絕,不是教學房時 MUST 以 `tutorial.not_tutorial` 拒絕。`POST /api/rooms/{code}/tutorial/retry` SHALL 把挑戰的局面回到開始並產生 `tutorial_retry` 事件;`POST /api/rooms/{code}/tutorial/hint` SHALL 打開下一層提示(最多 3 層)。這兩個端點在不是挑戰的步驟 MUST 以 409 `tutorial.not_challenge` 拒絕,不是教學房時 MUST 以 `tutorial.not_tutorial` 拒絕。教學房 MUST 拒絕金手指與棄權。

#### Scenario: 不接受的指令
- **WHEN** 這一步要放魔源,提交 `end_turn`
- **THEN** 回應 409 `tutorial.locked`,對局與步驟不變

#### Scenario: 不是教學房
- **WHEN** 對 NPC 房呼叫 `tutorial/next`
- **THEN** 回應錯誤 `tutorial.not_tutorial`

#### Scenario: 挑戰失敗
- **WHEN** 挑戰中提交 `attack`(還沒用アギラオ)
- **THEN** 回應的 `steps` 最後一段的快照回到挑戰開始,事件含 `tutorial_retry`(`score` 19),步驟仍是挑戰

#### Scenario: 不是挑戰時要提示
- **WHEN** 在第 1 步呼叫 `tutorial/hint`
- **THEN** 回應 409 `tutorial.not_challenge`,提示層數不變
