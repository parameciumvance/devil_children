"""產生日文的卡片文字 data/cards.ja.json(card-data「各語言的卡片文字」)。

日文就是卡面原文,直接取自 data/cards.json 的權威資料,不另外翻譯、不手改;cards.json 改了就重跑:
卡號 → {name: name_ja, effect: effect_ja, magic: 魔法名(沒有魔法時 null), race: 種族}。

用法:.venv/bin/python tools/build_ja_card_text.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data/cards.json"
OUT = ROOT / "data/cards.ja.json"


def build() -> tuple[Path, dict]:
    cards = json.loads(SRC.read_text(encoding="utf-8"))
    out = {}
    for c in sorted(cards, key=lambda c: c["id"]):
        ability = c.get("ability") or {}
        out[c["id"]] = {
            "name": c["name_ja"],
            "effect": c.get("effect_ja") or "",
            "magic": ability.get("name") if ability.get("kind") == "magic" else None,
            "race": c.get("race"),
        }
    return OUT, out


def main() -> None:
    path, data = build()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
