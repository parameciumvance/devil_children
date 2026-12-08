"""逾時代打:被等待的玩家超過期限沒有送指令時,房間層替他送的指令。

原則是「不替缺席的人做決定」:能不做就不做(結束回合、不翻封魔、不使用可選效果、保留手牌),
非選不可時才取引擎列出的第一個合法選項。"""
from __future__ import annotations

from ..engine import Game, legal_commands


def default_command(game: Game) -> dict | None:
    """目前被等待的玩家逾時時代送的指令;沒有人被等待時是 None。"""
    st = game.state
    options = legal_commands(game)
    if not options:
        return None
    pending = st.pending
    if pending is None:
        if st.must_place_source:                    # 第一回合手上有魔源:只能先放魔源
            return options[0]
        return {"type": "end_turn", "player": st.turn_player}
    if pending["kind"] == "option" and "keep" in pending["options"]:    # 開局的重抽:保留
        return {"type": "choose", "player": pending["player"], "option": "keep"}
    declines = [c for c in options if c.get("use") is False]            # 封魔不翻、可選效果不使用
    if declines:
        return declines[0]
    if pending["kind"] == "cards":                                      # 選卡:最少張數裡的第一種
        return min(options, key=lambda c: len(c["cards"]))
    return options[0]
