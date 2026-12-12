## Decisions

- 連結寫在 `index.html`,文字是專有名詞「GitHub」,各語言相同,不進字典。版本號由 `showVersion()` 填進旁邊的 `#home-version`,兩者互不影響。
- `target="_blank" rel="noopener"`:不離開目前的頁面。
- 只放在首頁:對戰畫面的頂列空間有限,對局中不需要。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 網頁顯示版本與倉庫連結 | Project Decision(使用者 2026-12-12) | — |
| 放在首頁的版本號旁,對戰畫面不放 | Inferred(agent 2026-12-12) | 頂列空間有限 |
