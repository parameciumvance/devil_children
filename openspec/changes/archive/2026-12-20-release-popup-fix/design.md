## Context

`release-notes` 的 D4 以「有沒有其他 `dc-` 紀錄」分辨新訪客,但 `dc-local-room` 在離開對局時刪除,多數玩家不會留下紀錄。

## Goals / Non-Goals

**Goals:** 每個玩家都看得到新系列上線的公告。**Non-Goals:** 分辨新訪客。

## Decisions

- **D1** 沒有確認紀錄(或紀錄看不懂)時,跳出和最新一版次版號相同的所有版本。只跳最新一版的話,修正版會蓋掉系列上線的公告;全部都跳則太長。
- **D2** 只有按「確認」才寫入紀錄,名稱由 `dc-release-seen` 改為 `dc-release-confirmed`。舊紀錄無法分辨是誤記還是真的確認過,一律不採用。

## Risks / Trade-offs

- 新訪客第一次進站會先看到公告 → 按一次「確認」就不再出現。
