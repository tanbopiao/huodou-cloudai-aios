"""元枢内核 · 会话生命周期编排
核验 → 校版本 → 查中枢 → 执行（守纪律）→ 落档写回
"""
import json
import os

from .identity import Identity, READ_ONLY, ACTIVE, IdentityError
from .discipline import DecidedLedger, english_outbound_check, filter_sensitive
from .ledger import Ledger
from .archive import Archive
from .writeback import Writeback

try:
    from .session_memory import SessionMemory
except Exception:  # 温故缺失时静默降级
    SessionMemory = None


try:
    from .omni_bridge import OmniBridge
except Exception:  # 全域记忆缺失时静默降级
    OmniBridge = None


class Session:
    """一次会话 = 一条固定生命周期。未通过核验的会话只能阅读。"""

    def __init__(self, root: str, key: str | None = None):
        self.root = root
        self.identity = Identity(os.path.join(root, "config.json"))
        self.ledger = Ledger(os.path.join(root, "central", "ledger.json"))
        self.ledger_decided = DecidedLedger(os.path.join(root, "central", "decided.json"))
        self.archive = Archive(os.path.join(root, "central", "archive.json"))
        self.writeback = Writeback(os.path.join(root, "central"),
                                   os.path.join(root, "local", "pending_writeback.json"))
        # 第 0 步：核验
        self.state = self.identity.verify(key)
        self.identity_snapshot = None
        self._pending_records: list[dict] = []
        self.llm = None                 # 模型后端，attach_llm 后启用
        # 会话记忆（温故）：不可用时静默降级
        self.memory = None
        self.memory_context = ""
        if SessionMemory is not None:
            try:
                self.memory = SessionMemory()
                self.memory_context = self.memory.recall_context()
            except Exception:
                self.memory = None
        # 全域记忆（omni）：长期事实层，不可用时静默降级
        self.omni = None
        if OmniBridge is not None:
            try:
                self.omni = OmniBridge()
                omni_context = self.omni.recall_context()
                if omni_context:
                    self.memory_context = (self.memory_context + "\n" + omni_context).strip()
            except Exception:
                self.omni = None
        self.history: list[dict] = []   # 会话内对话历史（内存）

    def attach_llm(self, backend):
        """接入模型后端（kernel.llm.EchoBackend / OpenAICompatBackend 等）。"""
        self.llm = backend

    def chat(self, content: str) -> dict:
        """完整对话：纪律闸 → 落档 → 模型生成 → 外发检查 → 回复落档。"""
        submit_result = self.submit(content, kind="note")
        self.history.append({"role": "user", "content": content})
        reply = None
        outbound = None
        if self.llm is not None:
            from .prompt_pack import build_system_prompt
            system_prompt = build_system_prompt(
                self.identity, self.ledger.snapshot(),
                memory_context=self.memory_context)
            reply = self.llm.chat(system_prompt, self.history)
            # 外发纪律：模型回复也过外发检查
            outbound = self.outbound(reply)
            self.history.append({"role": "assistant", "content": reply})
            # 会话记忆（温故）：每轮落一笔，失败不阻断对话
            if self.memory is not None:
                try:
                    self.memory.remember(
                        "note", content[:30],
                        "用户：%s\n内核：%s" % (content[:200], reply[:400]))
                except Exception:
                    pass
            # 全域记忆（omni）：长期事实落笔，失败不阻断对话
            if self.omni is not None:
                try:
                    self.omni.remember(
                        "用户：%s\n内核：%s" % (content[:200], reply[:400]),
                        kind="fact", tags=("chat",))
                except Exception:
                    pass
            # 学到即落档：模型回复同样入档
            entry = self.archive.archive(reply, kind="reply", source="llm")
            self._pending_records.append({"archive_id": entry["id"], "kind": "reply"})
        return {**submit_result, "reply": reply, "outbound": outbound}

    # ── 生命周期 ──────────────────────────────────────────────
    def bootstrap(self, central_version: str | None = None) -> dict:
        """核验 → 校版本 → 查中枢。"""
        version = self.identity.check_version(central_version)
        if self.state == ACTIVE:
            self.identity_snapshot = self.identity.claim_identity()
        return {
            "state": self.state,
            "identity": self.identity_snapshot,
            "version": version,
            "ledger": self.ledger.snapshot() if self.state == ACTIVE else None,
        }

    def submit(self, content: str, kind: str = "note") -> dict:
        """执行：守纪律 → 落档 → 写回。只读会话拒绝执行。"""
        if self.state != ACTIVE:
            raise IdentityError("只读会话：不得宣称身份、不得写回")
        # 纪律层：敏感信息过滤
        cleaned, hits = filter_sensitive(content)
        # 跨线汇报闸
        gate = self.ledger_decided.cross_line_report(cleaned)
        # 记忆层：学到即落档
        entry = self.archive.archive(cleaned, kind=kind)
        self._pending_records.append({"archive_id": entry["id"], "kind": kind})
        return {"entry": entry, "filtered": hits, "cross_line_gate": gate}

    def outbound(self, text: str) -> dict:
        """外发检查：英文外发先给中文对照。"""
        check = english_outbound_check(text)
        if check["has_english"]:
            check["blocked"] = True
            check["note"] = "外发内容含英文，先附中文对照再发"
        return check

    def close(self) -> dict:
        """落档写回：带时间戳写回中枢；连不上则入待写回清单。"""
        # 会话记忆（温故）：会话结束落摘要，失败不阻断关闭
        if self.memory is not None and self.history:
            try:
                last_user = next((h["content"] for h in reversed(self.history)
                                  if h["role"] == "user"), "")
                self.memory.remember_summary(
                    "会话摘要：%d 轮对话；末轮用户：%s"
                    % (len([h for h in self.history if h["role"] == "user"]),
                       last_user[:150]))
            except Exception:
                pass
        if not self._pending_records:
            return {"status": "nothing_to_write"}
        result = self.writeback.push(self._pending_records)
        self._pending_records = []
        return result
