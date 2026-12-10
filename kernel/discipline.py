"""元枢内核 · 纪律层
无条件生效的不变规则。可程序化的做成自动过滤器：
- 敏感信息过滤：密钥、凭据、证件号不入档、不复述（宁漏不存）
- 英文外发检查：任何外发英文内容必须先附中文对照
- 跨线汇报闸：先查已决事项总台账，命中只记档不提醒
"""
import json
import os
import re

# 手机号 / 18 位证件号 / 银行卡（13-19 位数字）/ 常见凭据赋值
_PATTERNS = {
    "phone": re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
    "id_number": re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"),
    "bank_card": re.compile(r"(?<!\d)\d{13,19}(?!\d)"),
    "credential": re.compile(
        r"(?i)(password|passwd|token|api[_-]?key|secret|密钥|密码|验证码)\s*[:=]\s*\S+"),
}


def filter_sensitive(text: str) -> tuple[str, list[str]]:
    """过滤敏感信息，返回（净化文本, 命中类型列表）。宁可漏记也不入档。"""
    hits = []
    cleaned = text
    for name, pat in _PATTERNS.items():
        if pat.search(cleaned):
            hits.append(name)
            cleaned = pat.sub(f"[已过滤:{name}]", cleaned)
    return cleaned, hits


# 英文字符占比阈值：连续英文单词 ≥3 个视为外发英文
_ENGLISH = re.compile(r"[A-Za-z]+(?:[\s'-][A-Za-z]+){2,}")


def english_outbound_check(text: str) -> dict:
    """外发英文纪律：检出英文段落，要求附中文对照后才可外发。"""
    segments = _ENGLISH.findall(text)
    return {"has_english": bool(segments),
            "segments": segments[:5],
            "action": "attach_translation" if segments else "pass"}


class DecidedLedger:
    """已决事项总台账（跨线汇报前必查）。"""

    def __init__(self, path: str):
        self.path = path
        self._items = []
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self._items = json.load(f)

    def query(self, text: str) -> list[dict]:
        """命中已决事项：返回匹配条目（子串匹配，宁轻勿漏）。"""
        t = text.strip()
        if not t:
            return []
        return [it for it in self._items
                if it["content"] in t or t in it["content"]]

    def cross_line_report(self, text: str) -> dict:
        """跨线汇报闸：命中已决事项 → 只记档不提醒。"""
        hits = self.query(text)
        if hits:
            return {"action": "record_only", "hits": hits,
                    "note": "命中已决事项，只记档不提醒"}
        return {"action": "proceed", "hits": []}
