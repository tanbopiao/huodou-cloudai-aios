"""元枢内核 · 中枢存储接口
FileBackend：本地文件（当前测试期形态，直接复用 Ledger/Archive/Writeback）。
CloudBackend：云端 HTTP 中枢（部署后形态），约定四个接口：
    GET  {base}/ledger            → 台账快照
    PUT  {base}/ledger            → 写回台账
    POST {base}/archive           → 追加归档
    POST {base}/writeback         → 追加写回记录
载体可换，中枢不能散：所有读写只走同一后端。
"""
import json
import urllib.request


class FileBackend:
    """本地文件后端：指向内核根目录即可。"""

    def __init__(self, root: str):
        self.root = root

    def snapshot(self) -> dict:
        from .ledger import Ledger
        return Ledger(f"{self.root}/central/ledger.json").snapshot()


class CloudBackend:
    def __init__(self, base_url: str, token: str | None = None, timeout: int = 5):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _call(self, method: str, path: str, payload: dict | None = None) -> dict:
        url = f"{self.base_url}{path}"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json; charset=utf-8")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def get_ledger(self) -> dict:
        return self._call("GET", "/ledger")

    def put_ledger(self, snapshot: dict) -> dict:
        return self._call("PUT", "/ledger", snapshot)

    def append_archive(self, entry: dict) -> dict:
        return self._call("POST", "/archive", entry)

    def push_writeback(self, payload: dict) -> dict:
        return self._call("POST", "/writeback", payload)
