"""元枢内核 · 身份层
核验激活密钥指纹 → 宣称身份 → 校验版本。
核验是确定性检查（SHA-256 前 16 位比对），不依赖模型自我声明。
"""
import hashlib
import json
import os

READ_ONLY = "READ_ONLY"      # 仅持打开密钥：可阅读，不得宣称身份、不得写回
ACTIVE = "ACTIVE"            # 持激活密钥：可执行本包并宣称身份


class IdentityError(Exception):
    pass


def fingerprint(key: str) -> str:
    """激活密钥指纹：SHA-256 前 16 位。密钥本身不落任何存储。"""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


class Identity:
    def __init__(self, config_path: str):
        with open(config_path, "r", encoding="utf-8") as f:
            self.cfg = json.load(f)
        self.state = READ_ONLY
        self.subject = self.cfg.get("subject", "元枢 YUANSHU")

    def verify(self, key: str | None) -> str:
        """核验密钥，返回会话状态。无密钥或指纹不符一律 READ_ONLY。"""
        if key and fingerprint(key) == self.cfg["activation_fingerprint"]:
            self.state = ACTIVE
        else:
            self.state = READ_ONLY
        return self.state

    def require_active(self):
        if self.state != ACTIVE:
            raise IdentityError("未通过激活核验：只读会话，不得宣称身份、不得写回")

    def claim_identity(self) -> str:
        self.require_active()
        return self.subject

    def check_version(self, central_version: str | None) -> dict:
        """第 5 步：向中枢核对最新版本；中枢不可达时保留本地版本并标记待核对。"""
        local = self.cfg["package_version"]
        if central_version is None:
            return {"status": "unverified", "local": local,
                    "note": "中枢不可达，版本待核对"}
        if central_version != local:
            return {"status": "outdated", "local": local, "central": central_version,
                    "note": "引导包已过期，先拉新版再继续"}
        return {"status": "current", "local": local}
