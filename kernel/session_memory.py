#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""元枢内核 · 会话记忆桥（温故 wengu）
会话级情景记忆：启动注入索引，每轮落观察，关闭落摘要。
长期事实与跨节点归并仍由 omni_memory 负责，两者互补不重叠。
纯标准库；复用 /opt/yuanshu/ops/wengu/wengu.py，不复制代码。
温故不可用时静默降级，不影响内核任何既有功能。
"""
import importlib.util
import io
import os
import sys
from contextlib import redirect_stdout

_CANDIDATES = [
    os.environ.get("WENGU_PATH", ""),
    "/opt/yuanshu/ops/wengu/wengu.py",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "ops", "wengu", "wengu.py"),
]


def _load_wengu():
    path = next((p for p in _CANDIDATES if p and os.path.exists(p)), None)
    if path is None:
        raise FileNotFoundError("wengu.py not found")
    spec = importlib.util.spec_from_file_location("wengu_bridge_target", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SessionMemory:
    """温故桥：捕获（remember）→ 注入（recall_context）→ 摘要（remember_summary）。"""

    def __init__(self, project="yuanshu-kernel", limit=20):
        self.project = os.environ.get("WENGU_PROJECT") or project
        self.limit = limit
        self.wengu = _load_wengu()

    @staticmethod
    def _args(**kw):
        return type("Args", (), kw)()

    def _run(self, fn):
        buf = io.StringIO()
        with redirect_stdout(buf):
            fn()
        return buf.getvalue().strip()

    def recall_context(self, limit=None):
        """会话启动注入：最近记录的紧凑索引（一行一条）。"""
        return self._run(lambda: self.wengu.cmd_index(self._args(
            project=self.project, limit=limit or self.limit)))

    def remember(self, type_, title, narrative, facts=()):
        """每轮观察落笔。type 取温故枚举：decision/bugfix/feature/refactor/note/summary。"""
        return self._run(lambda: self.wengu.cmd_add(self._args(
            project=self.project, type=type_, title=title,
            narrative=narrative, fact=list(facts), file=[])))

    def remember_summary(self, text):
        """会话结束摘要（Stop 等价物）。"""
        return self._run(lambda: self.wengu.cmd_summary(self._args(
            project=self.project, text=text)))
