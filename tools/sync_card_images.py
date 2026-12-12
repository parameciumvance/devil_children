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


def sync_card_back(source: Path) -> None:
    """卡背:使用者從 megatenwiki 手動下載的 DCCG_Card_Back_Card.png(該網站有 Cloudflare 驗證,工具無法下載),
    放在卡圖資料夾的 cards/ 底下或直接放在 frontend/assets/cards/,轉存為 back.webp。"""
    found = sorted(DEST.glob("*Card_Back*.png")) + sorted((source / "cards").rglob("*Card_Back*"))
    if not found:
        print("找不到卡背圖(DCCG_Card_Back_Card.png);前端會改用花紋")
        return
    from PIL import Image
    Image.open(found[0]).save(DEST / "back.webp", "WEBP", lossless=True)       # 保留透明圓角
    print(f"已同步卡背:{found[0].name}")


def make_emblem() -> None:
    """從卡背裁出中央的五芒星圓徽(圓形去背):emblem.png(首頁圖)與 icon.png(網頁圖示)。"""
    back = DEST / "back.webp"
    if not back.exists():
        return
    from PIL import Image, ImageDraw
    im = Image.open(back).convert("RGBA")
    w, h = im.size
    r = round(w * 0.47)                                 # 圓徽在卡背正中央,半徑約為卡寬的 0.456
    box = im.crop((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r)).resize((512, 512), Image.LANCZOS)
    mask = Image.new("L", (1024, 1024), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 1023, 1023), fill=255)
    box.putalpha(mask.resize((512, 512), Image.LANCZOS))
    box.resize((256, 256), Image.LANCZOS).save(DEST / "emblem.png")
    box.resize((64, 64), Image.LANCZOS).save(DEST / "icon.png")
    print("已產生首頁圖與網頁圖示(emblem.png、icon.png)")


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
    sync_card_back(args.root)
    make_emblem()
    if missing:
        print("找不到卡圖:", ", ".join(missing))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
