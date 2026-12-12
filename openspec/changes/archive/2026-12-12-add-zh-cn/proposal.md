## Why

多語四個 change 的第二個(使用者 2026-12-09 決定支援繁中、簡中、日文、英文,2026-12-11 決定在部署之前做)。`i18n-foundation` 已把繁中全部搬進字典與 `data/cards.zh-TW.json`,加一個語言只要加字典檔、卡片文字檔與 `languages.json` 的一列。簡中照 gash_card_battle 的做法由繁中自動轉換,不另外翻譯。

## What Changes

- 新增 `tools/build_zh_cn.py`:以 OpenCC 把 `frontend/i18n/zh-TW.json` 轉成 `zh-CN.json`、`data/cards.zh-TW.json` 轉成 `cards.zh-CN.json`。簡中檔不手改,繁中改了就重跑。
- 遊戲術語只轉字形(仲魔、降魔、魔装、封魔、魔源、交战区、气绝、伤害标示、得点、调和……);介面用語套用大陸慣用詞(点击、保存、链接、在线……),少數不適合的詞以工具內的對照表保留或改寫(例:「宣告攻擊」不轉「声明」、「複製」不轉「拷贝」)。卡名只轉字形,沿用台灣代理版譯名。
- `languages.json` 加「简体中文」;瀏覽器偏好是簡中(`zh-CN`、`zh-SG`、`zh-Hans`…)時預設選它(`detectLang` 已支援)。
- 簡中時改用簡中字型。
- dev 依賴加 `opencc-python-reimplemented`。

## Capabilities

### New Capabilities

(無)

### Modified Capabilities

- `card-data`: 各語言的卡片文字多了 `zh-CN`,由繁中轉換產生。
- `battle-ui`: 介面語言多了簡體中文,依瀏覽器偏好自動選擇。

## Impact

- 新增:`tools/build_zh_cn.py`、`frontend/i18n/zh-CN.json`、`data/cards.zh-CN.json`。
- 修改:`frontend/i18n/languages.json`、`frontend/style.css`(簡中字型)、`pyproject.toml`(dev 依賴)、`tests/test_i18n.py`。
- 伺服器程式不變;錯誤的退路 `message` 仍是繁中(只在字典漏翻時出現)。
- 之後改繁中字典或卡片文字(含 `translate_effects.py` 重跑)都要接著重跑 `build_zh_cn.py`;由測試檢查簡中檔與轉換結果一致。
