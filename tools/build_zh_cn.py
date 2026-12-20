"""由繁體中文產生簡體中文(card-data「各語言的卡片文字」、battle-ui「介面語言」)。

簡中檔全部由對應的繁中檔轉換,不手動編輯;改了繁中(含重跑 translate_effects.py)就重跑本工具:

- `frontend/i18n/zh-TW.json` → `frontend/i18n/zh-CN.json`
- `frontend/i18n/rules.zh-TW.json` → `frontend/i18n/rules.zh-CN.json`(規則頁)
- `frontend/i18n/releases.zh-TW.json` → `frontend/i18n/releases.zh-CN.json`(更新內容)
- `data/cards.zh-TW.json`    → `data/cards.zh-CN.json`

轉換用 OpenCC `tw2sp`(字形 + 大陸用語),再以 `TERMS` 保留遊戲術語、修正不適合的詞語轉換。
卡名(卡片文字的 `name`)是專有名詞,只用 `t2s` 轉字形,沿用台灣代理版譯名。日文(種族、魔法名)不受影響。

用法:.venv/bin/python tools/build_zh_cn.py(需要 dev 依賴 opencc-python-reimplemented)
"""

from __future__ import annotations

import json
from pathlib import Path

import opencc

ROOT = Path(__file__).resolve().parent.parent
FILES = {
    ROOT / "frontend/i18n/zh-TW.json": ROOT / "frontend/i18n/zh-CN.json",
    ROOT / "frontend/i18n/rules.zh-TW.json": ROOT / "frontend/i18n/rules.zh-CN.json",
    ROOT / "frontend/i18n/releases.zh-TW.json": ROOT / "frontend/i18n/releases.zh-CN.json",
    ROOT / "data/cards.zh-TW.json": ROOT / "data/cards.zh-CN.json",
}
NAME_KEYS = {"name"}         # 只轉字形的欄位(卡片文字的卡名)

# 繁中詞 → 簡中寫法:不套用 tw2sp 的詞語轉換,改用這裡的寫法
TERMS = {
    "宣告": "宣告",      # 遊戲術語(宣告攻擊),不轉為「声明」
    "複製": "复制",      # 大陸介面用「复制」,不轉為「拷贝」
    "文字": "文字",      # 「卡片文字」不轉為「文本」
    "牠": "它",          # 簡中不用「牠」(OpenCC 不轉),指仲魔時用「它」
    "逾時": "超时",      # 大陸慣用「超时」,tw2sp 只轉字形成「逾时」
    "自訂": "自定义",    # 大陸慣用「自定义」,tw2sp 只轉字形成「自订」
}
_PLACEHOLDER = 0xE000    # 私用區字元,OpenCC 不會動


def _converters():
    tw2sp = opencc.OpenCC("tw2sp")
    t2s = opencc.OpenCC("t2s")
    marks = {term: chr(_PLACEHOLDER + i) for i, term in enumerate(TERMS)}

    def phrase(text: str) -> str:
        for term, mark in marks.items():
            text = text.replace(term, mark)
        text = tw2sp.convert(text)
        for term, mark in marks.items():
            text = text.replace(mark, TERMS[term])
        return text
    return phrase, t2s.convert


def _walk(value, phrase, glyph, key=None):
    if isinstance(value, str):
        return glyph(value) if key in NAME_KEYS else phrase(value)
    if isinstance(value, dict):
        return {k: _walk(v, phrase, glyph, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_walk(v, phrase, glyph) for v in value]
    return value


def build() -> dict[Path, object]:
    """{輸出路徑: 轉換後的資料}。"""
    phrase, glyph = _converters()
    return {out: _walk(json.loads(src.read_text(encoding="utf-8")), phrase, glyph) for src, out in FILES.items()}


def main() -> None:
    for path, data in build().items():
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
