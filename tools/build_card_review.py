"""產生卡圖與轉錄資料並排的核對頁 build/card_review.html。

先跑 tools/sync_card_images.py 同步卡圖。未核對且有 review_notes 的卡排最前面。

    .venv/bin/python tools/build_card_review.py
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "card_review.html"

TYPE = {"demon": "仲魔", "spell": "降魔", "equip": "魔裝", "seal": "封魔", "source": "魔源"}
ATTR = {"holy": "聖", "dark": "闇", "heat": "熱", "wind": "風", "water": "水", None: "無"}
KIND = {"magic": "魔法", "finisher": "必殺", "barrier": "結界"}


def mana(m: dict | None) -> str:
    if not m:
        return "—"
    parts = [f"{label}{m[color]}" for color, label in (("white", "白"), ("red", "紅"), ("blue", "藍")) if m[color]]
    return " ".join(parts) or "0"


def signed(v: int | None) -> str:
    return "空白" if v is None else f"{v:+d}"


def row(c: dict) -> str:
    fields = [("類型", TYPE[c["type"]]), ("屬性", ATTR[c["attribute"]])]
    if c["type"] == "demon":
        fields += [("種族", c["race"]), ("費用", mana(c["cost"])),
                   ("攻擊力 / HP / 得點", f'{c["attack"]} / {c["hp"]} / {c["score"]}')]
    elif c["type"] in ("spell", "equip"):
        fields.append(("費用", mana(c["cost"])))
    if c["type"] == "equip":
        fields.append(("攻擊力 / HP 加減", f'{signed(c["attack_mod"])} / {signed(c["hp_mod"])}'))
    if c["ability"]:
        a = c["ability"]
        detail = KIND[a["kind"]] + (f'「{a["name"]}」' if a["name"] else "")
        if a["barrier_attribute"]:
            detail += ATTR[a["barrier_attribute"]]
        if a["kind"] == "magic":
            detail += f'(費用 {mana(a["cost"])})'
        fields.append(("特殊能力", detail))
    if c["source_gain"]:
        fields.append(("產生魔力", mana(c["source_gain"])))
    dl = "".join(f"<dt>{k}</dt><dd>{html.escape(str(v))}</dd>" for k, v in fields)
    notes = "".join(f"<li>{html.escape(n)}</li>" for n in c["review_notes"])
    status = "已核對" if c["verified"] else "未核對"
    return f"""<article class="{'flag' if c['review_notes'] and not c['verified'] else ''}">
<a href="../frontend/assets/cards/{c['id']}.webp" target="_blank"><img src="../frontend/assets/cards/{c['id']}.webp" alt="{c['id']}" loading="lazy"></a>
<div><h2>{c['id']} {html.escape(c['name_ja'])} <small>{html.escape(c['name_zh'])} · {status}</small></h2>
<dl>{dl}</dl><p class="effect">{html.escape(c['effect_ja']) or '(無效果文)'}</p>
{f'<ul class="notes">{notes}</ul>' if notes else ''}</div></article>"""


def main() -> None:
    cards = json.loads((ROOT / "data" / "cards.json").read_text(encoding="utf-8"))
    cards.sort(key=lambda c: (c["verified"], not c["review_notes"], c["id"]))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(f"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>卡片核對</title>
<style>
body{{font-family:system-ui,sans-serif;margin:0 auto;max-width:1100px;padding:16px;background:#f6f5f2;color:#222}}
article{{display:flex;gap:16px;background:#fff;border-radius:8px;padding:12px;margin:12px 0;border-left:6px solid #ccc}}
article.flag{{border-left-color:#d9822b}}
img{{width:260px;border-radius:6px}}h2{{margin:0 0 8px;font-size:1.1rem}}small{{color:#777;font-weight:normal}}
dl{{display:grid;grid-template-columns:max-content 1fr;gap:4px 12px;margin:0}}dt{{color:#666}}
.effect{{background:#f3f1ea;padding:8px;border-radius:4px}}.notes{{color:#a14d00}}
@media (max-width:640px){{article{{flex-direction:column}}img{{width:100%}}}}
</style>
<h1>卡片核對({len(cards)} 張)</h1>
<p>橘色邊框:轉錄時讀不準、要優先看的卡。費用圖示:白圈=白、紅色長方塊=紅、藍色水滴=藍。點卡圖看原尺寸。</p>
{''.join(row(c) for c in cards)}
</html>""", encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
