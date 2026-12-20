"""發布前檢查更新內容(docker-deployment「發布前檢查更新內容」):最新一版必須等於要發布的 tag。

要求「最新一版 = tag」而不是「有這一版」,tag 打成舊版號時也會擋下。只用標準函式庫,CI 不必安裝相依套件。

用法:python tools/release_notes.py check v1.2.0
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "frontend/i18n/releases.zh-TW.json"


def check(tag: str, releases: list[dict]) -> str | None:
    """沒問題時回傳 None,否則回傳說明。"""
    versions = [r["version"] for r in releases]
    if versions and versions[0] == tag:
        return None
    if tag in versions:
        return f"{tag} 不是最新一版(最新一版是 {versions[0]}):新版本要寫在 releases 的最前面"
    latest = f"(最新一版是 {versions[0]})" if versions else ""
    return f"更新內容缺少 {tag}{latest}:請在 frontend/i18n/releases.<lang>.json 的最前面加入"


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] != "check":
        print(__doc__, file=sys.stderr)
        return 2
    error = check(argv[2], json.loads(SOURCE.read_text(encoding="utf-8"))["releases"])
    if error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    print(f"{argv[2]}:更新內容已就緒")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
