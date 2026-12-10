"""元枢内核 · 模型接口层
给内核接上「会说话的大脑」。所有后端实现同一契约：
    chat(system_prompt, messages) -> str

- EchoBackend：回声后端（测试用，无网络，确定性输出）
- OpenAICompatBackend：兼容 OpenAI 接口规范的服务（OpenAI / DeepSeek / 通义 / Kimo 等均可）

密钥纪律：api_key 只在内存中使用，可从环境变量 YUANSHU_LLM_KEY 读取，
绝不写入任何文件、归档或日志。
"""
import json
import os
import urllib.request


class LLMError(Exception):
    pass


# 主流模型服务商预置表：base_url + 默认模型（模型名可在窗口里改）
PRESETS = {
    "deepseek": {"label": "DeepSeek", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
    "qwen": {"label": "通义千问", "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-plus"},
    "kimi": {"label": "Kimi", "base_url": "https://api.moonshot.cn/v1", "model": "moonshot-v1-8k"},
    "zhipu": {"label": "智谱 GLM", "base_url": "https://open.bigmodel.cn/api/paas/v4", "model": "glm-4"},
    "doubao": {"label": "豆包（火山方舟）", "base_url": "https://ark.cn-beijing.volces.com/api/v3", "model": "doubao-pro-32k"},
    "openai": {"label": "OpenAI", "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
}


def make_backend(provider: str, api_key: str, model: str | None = None) -> "OpenAICompatBackend":
    """按服务商预置表创建后端；model 缺省用预置默认值。密钥只在内存中传递。"""
    preset = PRESETS.get(provider)
    if not preset:
        raise LLMError(f"未知服务商：{provider}（可选：{'、'.join(PRESETS)}）")
    return OpenAICompatBackend(preset["base_url"], model=model or preset["model"], api_key=api_key)


class EchoBackend:
    """测试后端：回声最后一条用户输入。"""

    def __init__(self, marker: str = "【回声】"):
        self.marker = marker

    def chat(self, system_prompt: str, messages: list[dict]) -> str:
        last_user = next((m["content"] for m in reversed(messages)
                          if m["role"] == "user"), "")
        return f"{self.marker}{last_user}"


class OpenAICompatBackend:
    def __init__(self, base_url: str, model: str, api_key: str | None = None, timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key or os.environ.get("YUANSHU_LLM_KEY")
        self.timeout = timeout

    def chat(self, system_prompt: str, messages: list[dict]) -> str:
        if not self.api_key:
            raise LLMError("未提供模型密钥：请设置环境变量 YUANSHU_LLM_KEY 或在初始化时传入（不落盘）")
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
        }
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
        )
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", f"Bearer {self.api_key}")
        req.add_header("User-Agent", "yuanshu-kernel/0.1")  # 奇绩接口(CF 1010)拦截 Python-urllib UA，2026-12-07
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            raise LLMError(f"模型调用失败：{type(e).__name__}: {e}") from e
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as e:
            raise LLMError(f"模型返回格式异常：{e}") from e


class FallbackBackend:
    """主通道失败（LLMError）时自动切换备用通道。"""

    def __init__(self, primary, backup):
        self.primary = primary
        self.backup = backup

    def chat(self, system_prompt, messages):
        try:
            return self.primary.chat(system_prompt, messages)
        except LLMError:
            return self.backup.chat(system_prompt, messages)
