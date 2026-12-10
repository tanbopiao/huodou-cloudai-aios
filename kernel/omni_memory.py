#!/usr/bin/env python3
"""元枢内核 · 全域记忆层
全域记忆：各节点记忆统一入册，链式可溯，跨节点可通。
四条契约：记必有账、忆必有序、通必归并、改必现形。
纯标准库，无第三方依赖。
"""
import hashlib
import json
import time

GENESIS = "0" * 64


def _canonical(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "entry_hash"}
    return json.dumps(body, sort_keys=True, ensure_ascii=False)


def _hash(entry: dict) -> str:
    return hashlib.sha256(_canonical(entry).encode("utf-8")).hexdigest()


class OmniMemory:
    """全域记忆：追加式链式记忆册，支持跨节点归并。"""

    def __init__(self, memory_id="omni"):
        self.memory_id = memory_id
        self._entries = []          # 时间序链式条目
        self._by_hash = {}          # entry_hash -> entry（归并去重锚）

    # ---------- 记 ----------
    def remember(self, node, content, *, kind="fact", tags=(), at=None):
        """记：一条记忆入册，链式挂钩，改必现形。"""
        entry = {"node": node, "kind": kind, "tags": sorted(tags),
                 "content": content, "at": int(at if at is not None else time.time())}
        entry["prev_hash"] = self._entries[-1]["entry_hash"] if self._entries else GENESIS
        entry["entry_hash"] = _hash(entry)
        self._entries.append(entry)
        self._by_hash[entry["entry_hash"]] = entry
        return entry["entry_hash"]

    # ---------- 忆 ----------
    def recall(self, *, keyword=None, tag=None, node=None, since=None, until=None, limit=0):
        """忆：按关键词/标签/节点/时段取记忆，时间序返回；查不到如实说空。"""
        hits = []
        for e in self._entries:
            if keyword and keyword not in e["content"]:
                continue
            if tag and tag not in e["tags"]:
                continue
            if node and e["node"] != node:
                continue
            if since is not None and e["at"] < since:
                continue
            if until is not None and e["at"] > until:
                continue
            hits.append(e)
        if limit and len(hits) > limit:
            hits = hits[-limit:]
        return [dict(e) for e in hits]

    # ---------- 溯 ----------
    def trace(self):
        """溯：逐笔重算链式哈希，一字被改必现形。"""
        prev = GENESIS
        for e in self._entries:
            if e["prev_hash"] != prev or _hash(e) != e["entry_hash"]:
                return False
            prev = e["entry_hash"]
        return True

    # ---------- 通 ----------
    def converge(self, other_entries):
        """通：他册条目并入本册——按条目哈希去重，时间序超集归并后重建链。"""
        seen = {e["entry_hash"] for e in self._entries}
        merged = list(self._entries)
        for e in other_entries:
            h = e.get("entry_hash") or _hash(e)
            if h not in seen:
                item = dict(e)
                item["entry_hash"] = h
                merged.append(item)
                seen.add(h)
        merged.sort(key=lambda e: (e["at"], e["entry_hash"]))
        self._entries = []
        self._by_hash = {}
        for e in merged:
            item = {k: v for k, v in e.items() if k not in ("prev_hash", "entry_hash")}
            item["prev_hash"] = self._entries[-1]["entry_hash"] if self._entries else GENESIS
            item["entry_hash"] = _hash(item)
            self._entries.append(item)
            self._by_hash[item["entry_hash"]] = item
        return len(self._entries)

    def export(self):
        """出册：交他节点归并用，原样条目流。"""
        return [dict(e) for e in self._entries]

    # ---------- 摘 ----------
    def digest(self):
        """摘：全册摘要，两册摘要一致即记忆相通。"""
        return hashlib.sha256(
            "|".join(e["entry_hash"] for e in self._entries).encode("utf-8")).hexdigest()

    def stats(self):
        """查册：总量、节点分布与链况。"""
        nodes = {}
        for e in self._entries:
            nodes[e["node"]] = nodes.get(e["node"], 0) + 1
        return {"memory_id": self.memory_id, "total": len(self._entries),
                "nodes": dict(sorted(nodes.items())), "chain_ok": self.trace()}
