## Why

網站是開源的非官方專案,但玩家在網站上找不到原始碼。使用者 2026-12-12 要求網頁顯示版本和倉庫連結;版本號首頁已經有,這次補上連結。

## What Changes

- 首頁的版本號旁加「GitHub」連結,連到公開倉庫 `https://github.com/parameciumvance/devil_children`,在新分頁開啟。
- 版本號取得失敗時,連結照常顯示。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `battle-ui`: 首頁的版本號旁多了倉庫連結。

## Impact

- `frontend/index.html`、`frontend/style.css`、`tests/test_i18n.py`。
