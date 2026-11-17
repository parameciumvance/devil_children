"""把 cards.json 收錄的卡圖從卡圖資料夾複製到 frontend/assets/cards/<卡號>.webp。

卡圖資料夾是 download_cards.py 下載的結果(含 download_manifest.csv);同卡號有多張異圖時,
取 manifest 中第一筆已下載的。

    .venv/bin/python tools/sync_card_images.py [--root <DevilChildrenTCG 資料夾>]
"""
from __future__ import annotations

import argparse
import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from devil.cards import load_cards  # noqa: E402

DEFAULT_SOURCE = Path("/mnt/c/Users/user/Desktop/GoogleDrive/娛 GAME/DevilChildrenTCG")
DEST = ROOT / "frontend" / "assets" / "cards"


def pick_images(source: Path) -> dict[str, Path]:
    picked: dict[str, Path] = {}
    with (source / "download_manifest.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["status"] == "saved" and row["card_id"] not in picked:
                picked[row["card_id"]] = source / row["local_file"]
    return picked


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=DEFAULT_SOURCE)
    args = parser.parse_args()
    images = pick_images(args.root)
    DEST.mkdir(parents=True, exist_ok=True)
    missing = []
    for cid in load_cards():
        src = images.get(cid)
        if src is None or not src.exists():
            missing.append(cid)
            continue
        if src.suffix != ".webp":
            raise SystemExit(f"{cid}: 卡圖不是 webp({src.name}),需要先轉檔")
        shutil.copyfile(src, DEST / f"{cid}.webp")
    print(f"已同步 {len(load_cards()) - len(missing)} 張到 {DEST}")
    if missing:
        print("找不到卡圖:", ", ".join(missing))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
