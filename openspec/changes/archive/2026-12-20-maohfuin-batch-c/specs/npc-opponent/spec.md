## ADDED Requirements

### Requirement: 真王封印第三批的機制
NPC 決定攻擊時 SHALL 計入對手場上看得到的先制反擊。NPC 蓋著マモンの要求時 SHALL 比較剛擲出的點數與重擲的平均結果再決定。NPC MUST NOT 依對手蓋著的是哪張卡決定要不要使用魔力探知機或デビゲノム。

#### Scenario: 不白白送掉攻擊方
- **WHEN** NPC 的仲魔攻擊會先被ガルム打倒,而且沒有其他好處
- **THEN** NPC 不攻擊

#### Scenario: 重擲對手的成功
- **WHEN** 對手的ラグナロク擲出 1,NPC 蓋著マモンの要求
- **THEN** NPC 翻開マモンの要求
