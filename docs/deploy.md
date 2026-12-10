# 部署参考

## 环境变量

| 变量 | 用途 | 默认 |
| --- | --- | --- |
| `YUANSHU_LLM_KEY` | 模型通道密钥 | 无（必填） |
| `OMNI_MEMORY_PATH` | 全域记忆落盘路径 | `/opt/yuanshu/data/omni_memory.json` |

模型通道在 `kernel/llm.py` 内置主流服务商预置表（DeepSeek、通义千问、Kimi、智谱 GLM、豆包等），模型名可在窗口里切换；也可在调用时传入自定义 `base_url` / `model` / `api_key` 覆盖。

内核激活：`/boot` 传入的 key 与身份配置中的激活指纹（SHA-256 前 16 位）比对，配置文件由部署方保管，仓库不含任何指纹与密钥。

密钥纪律：密钥只存外部凭据文件（建议 600 权限）或环境变量，不入仓库、不入日志、不回显。

## 端口登记

参考生产端口分配（须按新服务登记条款先登记再上线）：

| 服务 | 端口 |
| --- | --- |
| kernel | 9300 |
| bridge | 9301 |
| ops | 9302 |
| ath-gateway | 9303 |
| hub | 9310（仅本机） |
| hub-mcp | 9315 |

## systemd 单元示例

```ini
[Unit]
Description=Huodou CloudAI AIOS kernel
After=network.target

[Service]
EnvironmentFile=/etc/omega-brain/channels.env
ExecStart=/usr/bin/python3 /opt/yuanshu/service.py --port 9300
Restart=always
RestartSec=30

[Install]
WantedBy=multi-user.target
```

## 健康检查

- 每小时心跳与状态种子采集（只读，勿用 systemctl 判存亡，以进程探活为准）。
- 磁盘水位：超过 85% 冻结新增班次；内存 available<700MB 同理。
- 日志外送：定期推送内核日志尾与服务状态到监控通道。

## 进化纪律

部署后纳入全域进化循环：扫描 → 提案 → 评审裁决 → 执行 → 复盘回填；覆盖对账按 `meta-law/YUANFA.md` 第一章四类（对外窗口/模块/功能/共建项目）逐域核对，漏域即补。
