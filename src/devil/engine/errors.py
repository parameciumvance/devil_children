"""引擎的錯誤型別。"""


class IllegalCommand(Exception):
    """非法指令。`code` 是穩定的錯誤碼,狀態在拋出時已還原。"""

    def __init__(self, code: str, message: str = "", params: dict | None = None, reason: str | None = None):
        super().__init__(f"{code}{': ' + message if message else ''}")
        self.code = code
        self.params = params or {}          # 讓前端組出說明的資料(介面語言的文字由前端依錯誤碼查表)
        self.reason = reason                # 同一個錯誤碼有幾種說明時,區分是哪一種(前端查 error.<code>.<reason>)
