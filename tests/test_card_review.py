"""card-data「核對狀態」與核對工具(tools/card_review_server.py)。"""
import copy
import importlib.util
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from devil import card_review as review
from devil.cards import CardDataError, load_cards, parse_cards

ROOT = Path(__file__).resolve().parents[1]
RAW = review.load_cards_raw()
BY_ID = {c["id"]: c for c in RAW}


def pick(**want):
    """找一張符合條件的卡:type、noted(有沒有讀不準的欄位)。"""
    for c in RAW:
        if c["type"] == want["type"] and bool(review.real_notes(c)) == want["noted"]:
            return c
    raise AssertionError(want)


PLAIN_DEMON = pick(type="demon", noted=False)
NOTED_DEMON = pick(type="demon", noted=True)
PLAIN_SPELL = pick(type="spell", noted=False)
NOTED_SPELL = pick(type="spell", noted=True)


# ---------------------------------------------------------------- 規則

def test_needs_by_type_and_notes():
    assert review.needs(PLAIN_DEMON) == []
    assert review.needs(NOTED_DEMON) == ["detail"]
    assert review.needs(PLAIN_SPELL) == ["icon"]
    assert review.needs(NOTED_SPELL) == ["detail", "icon"]


def test_format_only_notes_need_no_review():
    card = dict(PLAIN_DEMON, review_notes=["骰目分隔符號卡面為逗號狀(1, 2, 3),轉錄為「、」"])
    assert review.real_notes(card) == [] and review.needs(card) == []


def test_flagged_fields_split_and_dedupe():
    card = dict(PLAIN_DEMON, review_notes=["attack/hp: 反光", "hp: 首位不確定", "cost:一顆被壓住", "沒有欄位的註記"])
    assert review.flagged_fields(card) == ["attack", "hp", "cost"]


def test_status_without_review():
    progress = review.empty_progress()
    assert review.status(PLAIN_DEMON, progress) == (True, "official")
    for card in (NOTED_DEMON, PLAIN_SPELL, NOTED_SPELL):
        assert review.status(card, progress) == (False, None)


def test_status_needs_every_stage():
    progress = review.empty_progress()
    review.record(progress, NOTED_SPELL["id"], "detail", True)
    assert review.status(NOTED_SPELL, progress) == (False, None)        # 圖示還沒看
    review.record(progress, NOTED_SPELL["id"], "icon", True)
    assert review.status(NOTED_SPELL, progress) == (True, "image")


def test_issue_keeps_card_unverified_and_replaces_ok():
    progress = review.empty_progress()
    cid = PLAIN_SPELL["id"]
    review.record(progress, cid, "icon", True)
    review.record(progress, cid, "icon", False, " 圖示是火焰 ")
    assert progress["icon"] == [] and progress["issues"] == [{"id": cid, "stage": "icon", "note": "圖示是火焰"}]
    assert review.status(PLAIN_SPELL, progress) == (False, None)
    review.record(progress, cid, "icon", True)                          # 改回正確:問題消失
    assert progress["issues"] == [] and review.status(PLAIN_SPELL, progress) == (True, "image")


def test_issue_on_card_without_needs_still_blocks():
    progress = review.empty_progress()
    progress["issues"].append({"id": PLAIN_DEMON["id"], "stage": "detail", "note": "x"})
    assert review.status(PLAIN_DEMON, progress) == (False, None)


def test_cancel_clears_result():
    progress = review.empty_progress()
    review.record(progress, NOTED_DEMON["id"], "detail", True)
    review.record(progress, NOTED_DEMON["id"], "detail", False)         # 沒有 note:取消
    assert progress == review.empty_progress()


def test_record_rejects_unknown_stage():
    with pytest.raises(ValueError):
        review.record(review.empty_progress(), "FD-001", "photo", True)


def test_apply_writes_fields_in_order_and_counts_changes():
    cards = [copy.deepcopy(PLAIN_DEMON), copy.deepcopy(NOTED_DEMON)]
    for c in cards:
        c["verified"] = False
        c.pop("verified_basis", None)
    progress = review.empty_progress()
    assert review.apply(cards, progress) == 2
    assert [(c["verified"], c["verified_basis"]) for c in cards] == [(True, "official"), (False, None)]
    keys = list(cards[0])
    assert keys.index("verified_basis") == keys.index("verified") + 1
    assert review.apply(cards, progress) == 0                           # 再套一次沒有變動
    review.record(progress, NOTED_DEMON["id"], "detail", True)
    assert review.apply(cards, progress) == 1 and cards[1]["verified_basis"] == "image"


def test_summary_counts():
    progress = review.empty_progress()
    s = review.summary(RAW, progress)
    assert s["total"] == len(RAW) and s["detail"]["done"] == 0 and s["icon"]["done"] == 0
    assert s["icon"]["total"] == sum(1 for c in RAW if c["type"] in ("spell", "equip", "seal"))
    assert s["verified"]["official"] == sum(1 for c in RAW if not review.needs(c))
    assert s["verified"]["image"] + s["verified"]["official"] + s["verified"]["pending"] == len(RAW)


# ---------------------------------------------------------------- 資料檔與載入

def test_cards_file_is_consistent_with_progress():
    """data/cards.json 的 verified / verified_basis 必須等於依 data/card_review.json 算出來的結果。"""
    progress = review.load_progress()
    for card in RAW:
        assert (card["verified"], card["verified_basis"]) == review.status(card, progress), card["id"]


def test_loader_exposes_basis():
    cards = load_cards()
    assert cards[PLAIN_DEMON["id"]].verified_basis == BY_ID[PLAIN_DEMON["id"]]["verified_basis"]


@pytest.mark.parametrize("verified, basis", [(True, None), (False, "image"), (True, "photo")])
def test_loader_rejects_inconsistent_basis(verified, basis):
    bad = dict(copy.deepcopy(PLAIN_DEMON), verified=verified, verified_basis=basis)
    with pytest.raises(CardDataError) as err:
        parse_cards([bad])
    assert PLAIN_DEMON["id"] in str(err.value)


# ---------------------------------------------------------------- 核對工具

def _server():
    spec = importlib.util.spec_from_file_location("card_review_server", ROOT / "tools" / "card_review_server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def tool(tmp_path):
    cards = copy.deepcopy(RAW)
    review.apply(cards, review.empty_progress())
    cards_path, progress_path = tmp_path / "cards.json", tmp_path / "card_review.json"
    review.save_cards_raw(cards, cards_path)
    client = TestClient(_server().create_app(cards_path, progress_path, tmp_path / "no-images"))
    client.cards_path, client.progress_path = cards_path, progress_path
    return client


def saved(client, card_id):
    return next(c for c in json.loads(client.cards_path.read_text(encoding="utf-8")) if c["id"] == card_id)


def test_tool_page_and_listing(tool):
    assert tool.get("/").status_code == 200 and "卡片核對" in tool.get("/").text
    data = tool.get("/api/review").json()
    card = next(c for c in data["cards"] if c["id"] == NOTED_SPELL["id"])
    assert card["needs"] == ["detail", "icon"] and card["done"] == {"detail": False, "icon": False}
    assert card["notes"] == review.real_notes(NOTED_SPELL) and card["issue"] == {}
    assert data["summary"]["verified"]["pending"] == sum(1 for c in RAW if review.needs(c))


def test_tool_confirm_writes_cards_file(tool):
    cid = NOTED_DEMON["id"]
    r = tool.post("/api/review", json={"id": cid, "stage": "detail", "ok": True})
    assert r.status_code == 200, r.text
    assert (saved(tool, cid)["verified"], saved(tool, cid)["verified_basis"]) == (True, "image")
    assert json.loads(tool.progress_path.read_text(encoding="utf-8"))["detail"] == [cid]
    assert r.json()["summary"]["detail"]["done"] == 1
    load_cards(tool.cards_path)                                         # 寫回的檔案仍然合法


def test_tool_issue_keeps_unverified_and_is_listed(tool):
    cid = NOTED_DEMON["id"]
    tool.post("/api/review", json={"id": cid, "stage": "detail", "ok": True})
    r = tool.post("/api/review", json={"id": cid, "stage": "detail", "ok": False, "note": "HP 是 30"})
    card = next(c for c in r.json()["cards"] if c["id"] == cid)
    assert card["issue"] == {"detail": "HP 是 30"} and card["done"] == {"detail": False}
    assert (saved(tool, cid)["verified"], saved(tool, cid)["verified_basis"]) == (False, None)
    assert saved(tool, cid)["hp"] == NOTED_DEMON["hp"]                  # 只記問題,不改資料
    r = tool.post("/api/review", json={"id": cid, "stage": "detail", "ok": False})      # 取消
    assert r.json()["summary"]["issues"] == 0


def test_tool_batch_skips_flagged(tool):
    spells = [c["id"] for c in RAW if c["type"] == "spell" and not review.real_notes(c)][:3]
    tool.post("/api/review", json={"id": spells[0], "stage": "icon", "ok": False, "note": "不一樣"})
    r = tool.post("/api/review/batch", json={"ids": spells, "stage": "icon"})
    assert r.status_code == 200, r.text
    assert saved(tool, spells[0])["verified"] is False
    assert [saved(tool, s)["verified_basis"] for s in spells[1:]] == ["image", "image"]
    assert r.json()["summary"]["issues"] == 1


def test_tool_rejects_bad_requests(tool):
    before = tool.cards_path.read_text(encoding="utf-8")
    assert tool.post("/api/review", json={"id": "FD-999", "stage": "detail", "ok": True}).status_code == 404
    r = tool.post("/api/review", json={"id": PLAIN_DEMON["id"], "stage": "detail", "ok": True})
    assert r.status_code == 422                                         # 這張卡不需要逐張核對
    assert tool.post("/api/review", json={"id": PLAIN_SPELL["id"], "stage": "photo", "ok": True}).status_code == 422
    assert tool.post("/api/review/batch", json={"ids": [PLAIN_SPELL["id"], "FD-999"], "stage": "icon"}).status_code == 404
    assert tool.cards_path.read_text(encoding="utf-8") == before and not tool.progress_path.exists()
