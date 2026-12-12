## ADDED Requirements

### Requirement: 服務資訊
`GET /api/meta` SHALL 回傳 `{"version": ...}`:值取環境變數 `DEVIL_VERSION`,沒有設定時是 `"dev"`。這個端點不需要任何身分,也用於容器的健康檢查。

#### Scenario: 未設定版本
- **WHEN** 沒有設定 `DEVIL_VERSION` 時呼叫 `GET /api/meta`
- **THEN** 回 200,`version` 是 `"dev"`

#### Scenario: 設定版本
- **WHEN** `DEVIL_VERSION=v0.1.0` 時呼叫 `GET /api/meta`
- **THEN** 回 200,`version` 是 `"v0.1.0"`
