"""元枢内核 · 写回协议
- 直连通路：能连中枢时，决定与纪律当场写回，一律带时间戳
- 带回通路：连不上时，整理成待写回清单，同时留本地副本（宁轻勿漏，防断档）
- 冲突以中枢为准
"""
import json
import os
import time


class Writeback:
    def __init__(self, central_dir: str, pending_path: str):
        self.central_dir = central_dir      # 中枢目录（部署后指向远端）
        self.pending_path = pending_path    # 待写回清单（含本地副本）

    def push(self, records: list[dict]) -> dict:
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S+08:00")
        payload = {"written_at": stamp, "records": records}
        try:
            os.makedirs(self.central_dir, exist_ok=True)
            target = os.path.join(self.central_dir, "writeback.jsonl")
            with open(target, "a", encoding="utf-8") as f:
                f.write(json.dumps(payload, ensure_ascii=False) + "\n")
            return {"status": "written", "at": stamp, "count": len(records)}
        except OSError:
            # 带回通路：待写回清单 + 本地副本
            pending = []
            if os.path.exists(self.pending_path):
                with open(self.pending_path, "r", encoding="utf-8") as f:
                    pending = json.load(f)
            pending.append(payload)
            os.makedirs(os.path.dirname(self.pending_path), exist_ok=True)
            with open(self.pending_path, "w", encoding="utf-8") as f:
                json.dump(pending, f, ensure_ascii=False, indent=2)
            return {"status": "pending", "at": stamp, "count": len(records),
                    "note": "中枢不可达，已入待写回清单并留本地副本"}

    def flush_pending(self) -> dict:
        """中枢恢复后，把待写回清单补写回中枢。"""
        if not os.path.exists(self.pending_path):
            return {"status": "nothing_pending"}
        with open(self.pending_path, "r", encoding="utf-8") as f:
            pending = json.load(f)
        if not pending:
            return {"status": "nothing_pending"}
        os.makedirs(self.central_dir, exist_ok=True)
        target = os.path.join(self.central_dir, "writeback.jsonl")
        with open(target, "a", encoding="utf-8") as f:
            for payload in pending:
                f.write(json.dumps(payload, ensure_ascii=False) + "\n")
        os.remove(self.pending_path)
        return {"status": "flushed", "count": len(pending)}
