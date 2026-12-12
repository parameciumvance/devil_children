## 1. 卡名與卡片文字

- [x] 1.1 先寫失敗測試:`en` 在語言清單;`names_en.json` 涵蓋全部卡號;`cards.en.json` 等於工具產生的結果;FD-001 的英文卡名、魔法名、種族、效果文;沒有假名或漢字
- [x] 1.2 `data/names_en.json`:205 張卡的英文名(依 design.md 的方針)
- [x] 1.3 `tools/translate_effects_en.py`:規則式翻譯 138 種效果文、魔法名與種族對照,沒譯到時報錯;產生 `data/cards.en.json`
- [x] 1.4 對照日文逐張看一輪英文效果文:可選效果(may)、由誰選(choose)、數字與屬性都和原文一致

## 2. 英文字典

- [x] 2.1 先寫失敗測試:沒有假名或漢字;指定的遊戲用語出現在對應的 key;玩家類參數後面沒有 `'s`
- [x] 2.2 `frontend/i18n/en.json`:500 條,依 design.md 的用語表與句型規則(過去式、引號、複數、標點)
- [x] 2.3 `languages.json` 加 English;`FALLBACK_LANG` 改成 `en`

## 3. 介面

- [x] 3.1 `magicName(def)`:選單、等待中的選擇、卡片詳細、行動記錄、動畫的魔法名都依目前語言顯示
- [x] 3.2 `style.css` 的英文字型

## 4. 驗證與文件

- [x] 4.1 `pytest` 全部通過(含慢測)
- [x] 4.2 瀏覽器檢查:
  - 語言偵測:偏好 `en-US` 與 `ko-KR` 時預設英文;`zh-TW`、`zh-CN`、`ja-JP` 不變
  - 英文畫面:首頁、本機對戰、NPC 房、線上房(行動記錄以 You 開頭)、構築頁、錯誤提示
  - 魔法名:英文是 Agilao,繁中是灼熱之炎
  - 英文字串較長:沒有溢出或換行壞版
  - 沒有頁面錯誤
- [x] 4.3 `todo.md`;`AGENTS.md` 的多語提醒加上英文(字典三種語言都要加,新卡要補英文卡名與規則)

## 5. 歸檔

- [x] 5.1 同步規格;更新 card-data、battle-ui 的 design.md 與 capability map
