## ADDED Requirements

### Requirement: 首頁的版本號
首頁 SHALL 以小字顯示伺服器回報的版本號(`GET /api/meta` 的 `version`),讓玩家與開發者看得出目前的版本;取得失敗時 MUST NOT 影響首頁其他功能,版本號留空。

#### Scenario: 顯示版本號
- **WHEN** 伺服器的版本是 `v0.1.0`,開啟首頁
- **THEN** 首頁顯示「v0.1.0」

#### Scenario: 取得失敗
- **WHEN** `GET /api/meta` 失敗
- **THEN** 首頁照常可以開局,版本號的位置是空的
