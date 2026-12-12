## MODIFIED Requirements

### Requirement: 儲存在瀏覽器
牌組 SHALL 存在瀏覽器的 localStorage,可以存多副;伺服器 MUST NOT 儲存牌組。構築頁 SHALL 提供:儲存、另存新牌組、刪除、開啟已儲存的牌組、從預組複製一份來改。編輯到一半、不合法的牌組也可以儲存。有未儲存的變更時離開或切換 SHALL 先確認。

#### Scenario: 從預組複製
- **WHEN** 選「從預組複製:入門・熱之試煉」並儲存
- **THEN** 多了一副 40 張的牌組,原本的預組不變

#### Scenario: 重新整理後還在
- **WHEN** 儲存牌組後重新整理頁面
- **THEN** 構築頁與首頁的選單都還有這副牌組
