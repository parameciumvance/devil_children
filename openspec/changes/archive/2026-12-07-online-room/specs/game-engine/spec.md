## ADDED Requirements

### Requirement: 棄權
引擎 SHALL 提供棄權:指定的玩家棄權時對局立即結束,對手獲勝,原因 `forfeit`,產生 `game_over` 事件;等待中的選擇與尚未結算的效果 MUST 一併清除。棄權不是回合中的指令,不論輪到誰、有沒有等待中的選擇都可以。對局已結束時 MUST 以 `game.over` 拒絕。

#### Scenario: 對手的回合棄權
- **WHEN** 不是回合玩家的一方棄權
- **THEN** 對局結束,回合玩家獲勝,原因為 `forfeit`

#### Scenario: 選擇進行中棄權
- **WHEN** 有等待中的選擇時,其中一方棄權
- **THEN** 對局結束,不再有等待中的選擇,也沒有合法指令

#### Scenario: 已結束的對局
- **WHEN** 對局結束後再棄權
- **THEN** 以 `game.over` 拒絕
