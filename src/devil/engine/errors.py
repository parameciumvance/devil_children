"""引擎的錯誤型別。"""


class IllegalCommand(Exception):
    """非法指令。`code` 是穩定的錯誤碼,狀態在拋出時已還原。"""

    def __init__(self, code: str, message: str = ""):
        super().__init__(f"{code}{': ' + message if message else ''}")
        self.code = code
