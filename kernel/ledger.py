"""元枢内核 · 状态层
中枢台账：当前优先级 / 进行中事项 / 待决事项。
活状态一律查中枢，不凭包内缓存作答；冲突以中枢为准。
"""
import json
import os

EMPTY = {"priorities": [], "in_progress": [], "pending": []}


class Ledger:
    def __init__(self, path: str):
        self.path = path
        self._data = dict(EMPTY)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self._data = {**EMPTY, **json.load(f)}

    def snapshot(self) -> dict:
        """每次会话开始调用：拉取活状态，不凭缓存作答。"""
        return {
            "priorities": list(self._data["priorities"]),
            "in_progress": list(self._data["in_progress"]),
            "pending": list(self._data["pending"]),
        }

    def update(self, section: str, items: list[str], *, actor: str = "system"):
        """写回中枢（带操作者，时间戳由调用方 writeback 层统一补）。"""
        if section not in EMPTY:
            raise ValueError(f"未知台账分区: {section}")
        self._data[section] = items
        self._flush()

    def _flush(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)
