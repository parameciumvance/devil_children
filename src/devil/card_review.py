"""卡片資料的核對:哪些卡要人看、看了之後怎麼標記(card-data spec「核對狀態」)。

只有規則,沒有畫面;畫面在 tools/card_review_server.py。

核對的依據(使用者 2026-12-08 決定):
- 仲魔與魔源沒有讀不準的欄位、且與官方卡表一致的,不用人看,`verified_basis` 為 official。
- 有讀不準的欄位(review_notes)的卡,由人對照卡圖逐張確認(detail)。
- 降魔、魔裝、封魔的屬性官方卡表沒有,由人看卡圖左下的圖示確認(icon)。
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CARDS_PATH = ROOT / "data" / "cards.json"
PROGRESS_PATH = ROOT / "data" / "card_review.json"

STAGES = ("detail", "icon")
ICON_TYPES = ("spell", "equip", "seal")
# 只記錄轉錄格式、不是讀不準的註記:不需要人看
FORMAT_NOTES = ("骰目分隔符號", "括號註記")


def real_notes(card: dict) -> list[str]:
    return [n for n in card.get("review_notes", []) if not n.startswith(FORMAT_NOTES)]


def flagged_fields(card: dict) -> list[str]:
    """review_notes 提到的欄位(註記以「欄位: 說明」開頭;「attack/hp」拆成兩個)。"""
    out: list[str] = []
    for note in real_notes(card):
        note = note.replace(":", ":")
        head = note.split(":", 1)[0] if ":" in note else ""
        for name in head.replace("、", "/").split("/"):
            name = name.strip()
            if name and name not in out:
                out.append(name)
    return out


def needs(card: dict) -> list[str]:
    """這張卡需要人做的核對。空清單表示不用人看。"""
    out = []
    if real_notes(card):
        out.append("detail")
    if card["type"] in ICON_TYPES:
        out.append("icon")
    return out


def empty_progress() -> dict:
    return {"detail": [], "icon": [], "issues": []}


def load_progress(path: Path = PROGRESS_PATH) -> dict:
    if not path.exists():
        return empty_progress()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {**empty_progress(), **data}


def save_progress(progress: dict, path: Path = PROGRESS_PATH) -> None:
    out = {"detail": sorted(progress["detail"]), "icon": sorted(progress["icon"]),
           "issues": sorted(progress["issues"], key=lambda i: (i["id"], i["stage"]))}
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def record(progress: dict, card_id: str, stage: str, ok: bool, note: str = "") -> None:
    """記下一次核對的結果。ok 為 True 是「正確」;False 且有 note 是「有問題」;False 且沒有 note 是取消先前的結果。
    同一張卡同一個階段只留最後一次的結果。"""
    if stage not in STAGES:
        raise ValueError(f"不存在的核對階段:{stage}")
    note = note.strip()
    if card_id in progress[stage]:
        progress[stage].remove(card_id)
    progress["issues"] = [i for i in progress["issues"] if (i["id"], i["stage"]) != (card_id, stage)]
    if ok:
        progress[stage].append(card_id)
    elif note:
        progress["issues"].append({"id": card_id, "stage": stage, "note": note})


def status(card: dict, progress: dict) -> tuple[bool, str | None]:
    """依核對進度得到 (verified, verified_basis)。"""
    if any(i["id"] == card["id"] for i in progress["issues"]):
        return False, None
    todo = needs(card)
    if not todo:
        return True, "official"
    if all(card["id"] in progress[stage] for stage in todo):
        return True, "image"
    return False, None


def apply(cards: list[dict], progress: dict) -> int:
    """把核對進度寫進每張卡的 verified / verified_basis;回傳有變動的張數。"""
    changed = 0
    for i, card in enumerate(cards):
        verified, basis = status(card, progress)
        if (card.get("verified"), card.get("verified_basis")) != (verified, basis) or "verified_basis" not in card:
            changed += 1
        out = {}
        for key, value in card.items():             # verified_basis 緊接在 verified 之後
            if key == "verified_basis":
                continue
            out[key] = verified if key == "verified" else value
            if key == "verified":
                out["verified_basis"] = basis
        cards[i] = out
    return changed


def load_cards_raw(path: Path = CARDS_PATH) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_cards_raw(cards: list[dict], path: Path = CARDS_PATH) -> None:
    path.write_text(json.dumps(cards, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def summary(cards: list[dict], progress: dict) -> dict:
    """各階段的進度,給核對頁顯示。"""
    out = {"total": len(cards), "issues": len(progress["issues"])}
    for stage in STAGES:
        ids = [c["id"] for c in cards if stage in needs(c)]
        out[stage] = {"total": len(ids), "done": sum(1 for i in ids if i in progress[stage])}
    states = [status(c, progress) for c in cards]
    out["verified"] = {"image": sum(1 for s in states if s[1] == "image"),
                       "official": sum(1 for s in states if s[1] == "official"),
                       "pending": sum(1 for s in states if not s[0])}
    return out
