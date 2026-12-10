#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""元枢内核 · 全域记忆桥（omni_memory）
长期事实层：跨节点 remember → recall 注入 → trace 溯源 → converge 归并 → export 导出。
纯标准库；直接装载同目录 omni_memory.py，不复制代码。
落册持久化：/opt/yuanshu/data/omni_memory.json，启动装册，每记一笔即落盘。
全域记忆不可用时静默降级，不影响内核任何既有功能。
"""
import json
import os
import sys

_KERNEL_DIR = os.path.dirname(os.path.abspath(__file__))
if _KERNEL_DIR not in sys.path:
    sys.path.insert(0, _KERNEL_DIR)

from omni_memory import OmniMemory  # noqa: E402

_STORE = os.environ.get("OMNI_MEMORY_PATH", "/opt/yuanshu/data/omni_memory.json")


class OmniBridge:
    """全域记忆桥：启动装册（recall_context）→ 每轮落笔（remember）→ 落盘持久化。"""

    def __init__(self, node="kernel", recall_limit=10):
        self.node = node
        self.recall_limit = recall_limit
        self.omni = OmniMemory()
        self._load()

    def _load(self):
        """启动装册：已有记忆册原样并入（哈希去重，链自动重建）。"""
        if not os.path.exists(_STORE):
            return 0
        try:
            with open(_STORE, encoding="utf-8") as f:
                entries = json.load(f)
            return self.omni.converge(entries) if entries else 0
        except Exception:
            return 0

    def _save(self):
        """落盘：全册导出写回；失败不阻断记忆（下次启动重试装册）。"""
        try:
            os.makedirs(os.path.dirname(_STORE), exist_ok=True)
            tmp = _STORE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.omni.export(), f, ensure_ascii=False)
            os.replace(tmp, _STORE)
        except Exception:
            pass

    def recall_context(self, limit=None):
        """会话启动注入：最近长期事实的紧凑索引（一行一条）。"""
        entries = self.omni.recall(limit=limit or self.recall_limit)
        return "\n".join("[全域] %s" % e["content"][:120] for e in entries)

    def remember(self, content, kind="fact", tags=()):
        """每轮长期事实落笔，落盘持久化；失败由调用方静默降级。"""
        h = self.omni.remember(self.node, content, kind=kind, tags=tags)
        self._save()
        return h

    def stats(self):
        return self.omni.stats()
