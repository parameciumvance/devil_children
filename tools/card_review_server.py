"""卡片資料核對工具:只在本機跑的小網頁,按「正確」/「有問題」直接寫回 data/。

    .venv/bin/python tools/card_review_server.py          # 開 http://127.0.0.1:8770

先跑 tools/sync_card_images.py 同步卡圖。核對的結果記在 data/card_review.json,
每次操作後依它更新 data/cards.json 的 verified / verified_basis(規則見 src/devil/card_review.py)。
不是對戰網站的一部分,不部署。
"""
from __future__ import annotations

import json

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from devil import card_review as review  # noqa: E402
from devil.cards import parse_cards  # noqa: E402

PAGE = Path(__file__).with_name("card_review.html")
IMAGES = ROOT / "frontend" / "assets" / "cards"


class Result(BaseModel):
    id: str
    stage: str
    ok: bool
    note: str = ""


class Batch(BaseModel):
    ids: list[str]
    stage: str


def create_app(cards_path: Path = review.CARDS_PATH, progress_path: Path = review.PROGRESS_PATH,
               images: Path = IMAGES) -> FastAPI:
    app = FastAPI(title="卡片核對")

    def load() -> tuple[list[dict], dict]:
        return review.load_cards_raw(cards_path), review.load_progress(progress_path)

    def save(cards: list[dict], progress: dict) -> None:
        review.apply(cards, progress)
        parse_cards(cards)                          # 寫回前先確認資料仍然合法
        review.save_progress(progress, progress_path)
        review.save_cards_raw(cards, cards_path)

    zh_names = {cid: t["name"] for cid, t in json.loads(
        (cards_path.parent / "cards.zh-TW.json").read_text(encoding="utf-8")).items()} \
        if (cards_path.parent / "cards.zh-TW.json").is_file() else {}

    def view(cards: list[dict], progress: dict) -> dict:
        issues = {(i["id"], i["stage"]): i["note"] for i in progress["issues"]}
        out = []
        for c in cards:
            todo = review.needs(c)
            out.append({**c, "name_zh": zh_names.get(c["id"], ""), "needs": todo, "flagged": review.flagged_fields(c), "notes": review.real_notes(c),
                        "done": {s: c["id"] in progress[s] for s in todo},
                        "issue": {s: issues[(c["id"], s)] for s in review.STAGES if (c["id"], s) in issues}})
        return {"cards": out, "summary": review.summary(cards, progress)}

    def check(cards: list[dict], card_id: str, stage: str) -> None:
        card = next((c for c in cards if c["id"] == card_id), None)
        if card is None:
            raise HTTPException(404, f"不存在的卡號:{card_id}")
        if stage not in review.needs(card):
            raise HTTPException(422, f"{card_id} 不需要這個階段的核對:{stage}")

    @app.get("/", response_class=HTMLResponse)
    def page():
        return PAGE.read_text(encoding="utf-8")

    @app.get("/api/review")
    def get_review():
        cards, progress = load()
        return view(cards, progress)

    @app.post("/api/review")
    def post_result(body: Result):
        cards, progress = load()
        check(cards, body.id, body.stage)
        review.record(progress, body.id, body.stage, body.ok, body.note)
        save(cards, progress)
        return view(cards, progress)

    @app.post("/api/review/batch")
    def post_batch(body: Batch):
        """一次把多張標成正確(屬性圖示的「這一組都正確」);已標成有問題的不動。"""
        cards, progress = load()
        for card_id in body.ids:
            check(cards, card_id, body.stage)
        flagged = {(i["id"], i["stage"]) for i in progress["issues"]}
        for card_id in body.ids:
            if (card_id, body.stage) not in flagged:
                review.record(progress, card_id, body.stage, True)
        save(cards, progress)
        return view(cards, progress)

    if images.is_dir():
        app.mount("/img", StaticFiles(directory=images), name="img")
    return app


def main() -> None:
    import uvicorn
    cards, progress = review.load_cards_raw(), review.load_progress()
    if review.apply(cards, progress):               # 例如新增了 verified_basis 欄位
        parse_cards(cards)
        review.save_cards_raw(cards)
    print("卡片核對:http://127.0.0.1:8770", flush=True)
    uvicorn.run(create_app(), host="127.0.0.1", port=8770, log_level="warning")


if __name__ == "__main__":
    main()
