#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""火斗云智AIOS · 种子真值库 MCP stdio 服务（JSON-RPC 2.0，纯标准库）

任何 MCP 客户端按谱取用：python3 seeds/mcp_server.py
工具：
  - list_seeds          列出全部种子（定名/铭文/逻辑本体摘要）
  - get_seed            按 id 取单个种子全文
  - list_components     列出系统组件清单
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SEEDS_FILE = Path(__file__).resolve().parent / "huodou-cloudai-aios-seeds-v1.json"
SERVER_INFO = {"name": "huodou-cloudai-aios-seeds", "version": "1.0.0"}


def _load() -> dict:
    with open(SEEDS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _seed_brief(s: dict) -> dict:
    return {k: s.get(k) for k in ("id", "name", "mingwen", "essence", "category") if k in s}


def tool_list_seeds(**_: dict) -> dict:
    d = _load()
    return {"brand": d.get("brand"), "version": d.get("version"),
            "seed_count": d.get("seed_count", len(d.get("seeds", []))),
            "seeds": [_seed_brief(s) for s in d.get("seeds", [])]}


def tool_get_seed(seed_id: str = "", name: str = "", **_: dict) -> dict:
    d = _load()
    for s in d.get("seeds", []):
        if s.get("id") == seed_id or s.get("name") == name:
            return s
    raise ValueError(f"seed not found: {seed_id or name}")


def tool_list_components(**_: dict) -> dict:
    d = _load()
    return {"system_components": d.get("system_components", [])}


TOOLS_META = {
    "list_seeds": {"desc": "列出火斗云智AIOS全部种子真值（定名与铭文摘要）",
                   "schema": {"type": "object", "properties": {}}},
    "get_seed": {"desc": "按 id 或 name 取单个种子全文",
                 "schema": {"type": "object", "properties": {
                     "seed_id": {"type": "string", "description": "种子 id"},
                     "name": {"type": "string", "description": "种子定名"}}}},
    "list_components": {"desc": "列出 AIOS 系统组件清单",
                        "schema": {"type": "object", "properties": {}}},
}

DISPATCH = {
    "list_seeds": tool_list_seeds,
    "get_seed": tool_get_seed,
    "list_components": tool_list_components,
}


def _reply(req_id, result):
    return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result}, ensure_ascii=False)


def _error(req_id, code, message):
    return json.dumps({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}, ensure_ascii=False)


def handle(req: dict) -> str:
    method = req.get("method", "")
    req_id = req.get("id")
    if method == "initialize":
        return _reply(req_id, {"protocolVersion": req.get("params", {}).get("protocolVersion", "2024-11-05"),
                               "capabilities": {"tools": {}}, "serverInfo": SERVER_INFO})
    if method == "tools/list":
        return _reply(req_id, {"tools": [{"name": n, "description": m["desc"], "inputSchema": m["schema"]}
                                          for n, m in TOOLS_META.items()]})
    if method == "tools/call":
        params = req.get("params", {})
        name = params.get("name")
        if name not in DISPATCH:
            return _error(req_id, -32602, f"unknown tool: {name}")
        try:
            out = DISPATCH[name](**params.get("arguments", {}))
        except (TypeError, ValueError) as e:
            return _error(req_id, -32602, str(e))
        return _reply(req_id, {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]})
    return _error(req_id, -32601, f"method not found: {method}")


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(_error(None, -32700, "parse error") + "\n")
            continue
        sys.stdout.write(handle(req) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
