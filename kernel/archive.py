"""元枢内核 · 记忆层（三道闸归档）
1. 学到即落档：会话中产生决定、纪律、要求记住的事项，当场触发，不等会话结束
2. 落档即权威：落档后即为可查账的权威来源，后续以它为准
3. 不许只活在会话里：每条记录都持久化；归档宁轻勿漏，判断后置
"""
import json
import os
import time

from .discipline import filter_sensitive


class Archive:
    def __init__(self, path: str):
        self.path = path
        self._items = []
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self._items = json.load(f)

    def archive(self, content: str, kind: str = "note", *, source: str = "session") -> dict:
        """闸 1+3：学到即落档，先过敏感信息过滤，带时间戳持久化。"""
        cleaned, hits = filter_sensitive(content)
        entry = {
            "id": f"ARC-{len(self._items) + 1:04d}",
            "time": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
            "kind": kind,          # decision / discipline / user_request / note
            "source": source,
            "content": cleaned,
            "filtered": hits,
        }
        self._items.append(entry)
        self._flush()
        return entry

    def query(self, keyword: str) -> list[dict]:
        """闸 2：落档即权威——后续会话查这里，不凭记忆复述。"""
        return [it for it in self._items if keyword in it["content"]]

    def all(self) -> list[dict]:
        return list(self._items)

    def _flush(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._items, f, ensure_ascii=False, indent=2)
