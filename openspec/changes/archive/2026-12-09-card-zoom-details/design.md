## Context

`zoomCard(cardId)` 是構築頁(`decks.js` 的「詳」、右鍵、清單卡名)與對戰畫面(右側面板的卡圖、疊放清單)共用的放大檢視,原本只放一張卡圖。卡片資料的排版寫在 `showDetail` 裡。

## Decisions

- 抽出 `cardInfo(def, extra)`:回傳 `head`(名稱、卡號、數值表)與 `body`(`extra`、中譯、原文、尚未支援的提示)。`showDetail` 把卡圖和 `head` 並排、疊放清單當 `extra`;`zoomCard` 把兩段都放進 `.zoom-info`。
- 版面:`.zoom-view` 是 flex,卡圖在左、資料(寬 340px、與卡圖同高、可捲)在右;820px 以下改直排。樣式以 `.card-info` 與 `#detail` 共用既有規則。
- 關閉:`#modal.zoom` 原本點任何地方都關;資料區 `stopPropagation`,其餘照舊。
- 放大檢視顯示的是那張卡自己的資料(以卡號查),不是場上仲魔的狀態;調和仲魔的疊放清單裡每張卡各自放大。

## 行為決定與理由

| 決定 | 狀態 | 理由 |
|---|---|---|
| 以放大檢視顯示效果文(三個方案中的 A) | Project Decision(使用者 2026-12-09) | 構築頁三個入口都通往它,觸控可用,對戰畫面一起受惠 |
| 點資料區不關閉 | Inferred(agent 2026-12-09) | 要能選取文字;觸控時在資料區捲動不該關掉 |
| 窄螢幕直排的分界 820px | Inferred | 卡圖約 440px 加資料 340px 與間距 |

## Risks / Trade-offs

- 封魔自動 pass 在對話框開著時暫停,行為不變(放大檢視仍是 `#modal`)。
- 沒有自動化的畫面測試;以 Playwright 腳本手動驗過(見 tasks)。
