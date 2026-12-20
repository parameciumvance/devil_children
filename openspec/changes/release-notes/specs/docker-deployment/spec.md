## ADDED Requirements

### Requirement: 發布前檢查更新內容
推送 `v*` tag 時,CI SHALL 在建置映像檔之前確認更新內容(battle-ui「更新內容」)的最新一版等於該 tag。不相等時 MUST NOT 建置或推送映像檔,並 SHALL 在記錄中說明缺少的版本。

#### Scenario: 有寫更新內容
- **WHEN** 更新內容的最新一版是 v1.2.0,推送 tag `v1.2.0`,且測試通過
- **THEN** 檢查通過,照常建置並推送映像檔

#### Scenario: 忘了寫
- **WHEN** 更新內容的最新一版是 v1.2.0,推送 tag `v1.2.1`
- **THEN** 不建置映像檔,線上維持原版本,記錄指出缺少 v1.2.1

#### Scenario: tag 打成舊版號
- **WHEN** 更新內容的最新一版是 v1.2.0,推送 tag `v0.2.8`
- **THEN** 不建置映像檔,記錄指出最新一版是 v1.2.0
