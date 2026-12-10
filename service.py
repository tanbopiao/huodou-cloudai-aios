"""元枢内核 · 独立服务入口（载体：独立服务）
把内核以 HTTP API 形式常驻运行，任何宿主（微信 Bot、网页、其他智能体）都可作为窗口接入。

接口（JSON）：
    POST /boot    {"key": "..."}                     → 核验并启动会话，返回 token
    POST /submit  {"token": "...", "content": "..."} → 执行（落档+过滤+跨线闸）
    POST /outbound{"token": "...", "text": "..."}    → 外发检查
    POST /close   {"token": "..."}                   → 落档写回并结束会话

启动：python3 service.py [--port 8000] [--root 内核根目录]
"""
import argparse
import json
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from kernel.session import Session
from kernel.prompt_pack import build_system_prompt
from kernel.identity import IdentityError

# token → Session（进程内会话表；部署后可换 Redis）
_sessions: dict[str, Session] = {}
_lock = threading.Lock()
ROOT = os.path.dirname(os.path.abspath(__file__))

# ---- 中枢版本核对（2026-12-02 补）：带令牌查 hub /version，不可达时回退 None ----
def _fetch_central_version():
    """向中枢 hub 查询权威包版本；不可达、鉴权失败或返回异常时返回 None（保留 fail-safe 口径）。"""
    import urllib.request
    try:
        with open(os.path.join(ROOT, "hub", "hub_config.json"), "r", encoding="utf-8") as f:
            cfg = json.load(f)
        req = urllib.request.Request(
            "http://127.0.0.1:9310/version",
            headers={"Authorization": f"Bearer {cfg.get('token', '')}"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            return json.load(resp).get("package_version")
    except Exception:
        return None



class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # 静默访问日志
        pass

    def _json(self, code: int, data: dict):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        # 允许网页窗口（手机/桌面浏览器）跨域调用
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._json(204, {})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            if self.path == "/boot":
                self._boot(req)
            elif self.path in ("/submit", "/outbound", "/close", "/chat"):
                self._with_session(req, self.path)
            else:
                self._json(404, {"error": "unknown endpoint"})
        except IdentityError as e:
            self._json(403, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            self._json(500, {"error": f"{type(e).__name__}: {e}"})

    def _boot(self, req: dict):
        key = req.get("key")
        session = Session(ROOT, key=key)
        # 模型后端：窗口指定服务商+密钥（密钥只在内存）；否则环境变量；再否则回声后端
        if req.get("provider") and req.get("llm_key"):
            from kernel.llm import make_backend
            session.attach_llm(make_backend(req["provider"], req["llm_key"],
                                            model=req.get("model")))
        elif session.llm is None:
            base = os.environ.get("YUANSHU_LLM_BASE")
            model = os.environ.get("YUANSHU_LLM_MODEL")
            if base and model:
                from kernel.llm import OpenAICompatBackend
                backend = OpenAICompatBackend(base, model=model)
                bbase = os.environ.get("YUANSHU_LLM_BACKUP_BASE")
                bmodel = os.environ.get("YUANSHU_LLM_BACKUP_MODEL")
                if bbase and bmodel:
                    from kernel.llm import FallbackBackend
                    backend = FallbackBackend(backend, OpenAICompatBackend(
                        bbase, model=bmodel,
                        api_key=os.environ.get("YUANSHU_LLM_BACKUP_KEY")))
                tbase = os.environ.get("YUANSHU_LLM_TERTIARY_BASE")
                tmodel = os.environ.get("YUANSHU_LLM_TERTIARY_MODEL")
                if tbase and tmodel:
                    from kernel.llm import FallbackBackend
                    backend = FallbackBackend(backend, OpenAICompatBackend(
                        tbase, model=tmodel,
                        api_key=os.environ.get("YUANSHU_LLM_TERTIARY_KEY")))
                batch_base = os.environ.get("YUANSHU_LLM_BATCH_BASE")
                batch_model = os.environ.get("YUANSHU_LLM_BATCH_MODEL")
                if req.get("tier") == "batch" and batch_base and batch_model:
                    from kernel.llm import FallbackBackend
                    batch_backend = OpenAICompatBackend(
                        batch_base, model=batch_model,
                        api_key=os.environ.get("YUANSHU_LLM_BATCH_KEY"))
                    backend = FallbackBackend(batch_backend, backend)
                session.attach_llm(backend)
            else:
                from kernel.llm import EchoBackend
                session.attach_llm(EchoBackend())
        boot = session.bootstrap(central_version=_fetch_central_version())
        if boot["state"] != "ACTIVE":
            self._json(403, {"error": "未通过激活核验：只读会话，不得宣称身份、不得写回",
                             "state": boot["state"]})
            return
        token = secrets.token_hex(16)
        with _lock:
            _sessions[token] = session
        self._json(200, {
            "token": token,
            "identity": boot["identity"],
            "version": boot["version"],
            "ledger": boot["ledger"],
            "system_prompt": build_system_prompt(
            session.identity, boot["ledger"],
            memory_context=getattr(session, "memory_context", "")),
        })

    def _with_session(self, req: dict, path: str):
        token = req.get("token", "")
        with _lock:
            session = _sessions.get(token)
        if session is None:
            self._json(401, {"error": "会话不存在或已结束"})
            return
        if path == "/submit":
            self._json(200, session.submit(req.get("content", ""),
                                           kind=req.get("kind", "note")))
        elif path == "/chat":
            self._json(200, session.chat(req.get("content", "")))
        elif path == "/outbound":
            self._json(200, session.outbound(req.get("text", "")))
        elif path == "/close":
            result = session.close()
            with _lock:
                _sessions.pop(token, None)
            self._json(200, result)


def main():
    parser = argparse.ArgumentParser(description="元枢内核服务")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"元枢内核服务已启动: http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
