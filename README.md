# 火斗云智AIOS（Huodou CloudAI AIOS）

智能体操作系统的总装仓库：把元枢内核、种子真值库、元法则与算子谱装进一个可独立部署的轻量单体。

- 主体：深圳市火斗技术服务有限公司
- 官网：huodouai.com
- 品牌：火斗云智AIOS / Huodou CloudAI AIOS
- 许可：MIT（见 [LICENSE](LICENSE)）

## 出处

火斗云智AIOS 是一套自研的智能体编排体系，核心为元枢内核（YUANSHU）五层编排：身份（identity）→ 纪律（discipline）→ 状态（session/storage）→ 记忆（omni_memory / writeback）→ 写回（archive/ledger）。本仓库是它的独立封装正本，从云端中枢提炼而来。

## 仓库结构

```
├── kernel/                  # 元枢内核五层编排模块（纯标准库）
│   ├── identity.py          # 身份层
│   ├── discipline.py        # 纪律层（敏感信息过滤等）
│   ├── session.py           # 会话编排
│   ├── session_memory.py    # 会话记忆（复用温故 wengu）
│   ├── omni_bridge.py       # 全域记忆桥
│   ├── omni_memory.py       # 全域记忆层
│   ├── prompt_pack.py       # 系统提示词组装
│   ├── llm.py               # 模型通道（密钥走环境变量 YUANSHU_LLM_KEY）
│   ├── storage.py           # 存储适配
│   ├── writeback.py         # 写回层
│   ├── archive.py           # 归档
│   └── ledger.py            # 账本
├── service.py               # 内核 HTTP 服务入口（/boot /submit /outbound /close）
├── seeds/                   # 种子真值库 v1（22 种子 + 8 系统组件）
│   ├── huodou-cloudai-aios-seeds-v1.json
│   └── mcp_server.py        # 种子库 MCP stdio 服务
├── meta-law/                # 元法则与治理文件
│   ├── YUANFA.md            # 全域进化元法则
│   ├── AUTONOMY.md          # 高阶自治分级
│   ├── ORG-CHARTER.md       # 智能体组织章程
│   └── TAIL-BADGE.md        # 话尾标识标准
├── operators/daotong-catalog.json  # 道统算子谱（29 算子登记）
└── docs/deploy.md           # 部署参考
```

## 用法

### 1. 内核服务

```bash
YUANSHU_LLM_KEY=<你的模型密钥> python3 service.py --port 9300
```

接口（JSON）：

- `POST /boot` `{"key": "..."}` → 核验并启动会话，返回 token
- `POST /submit` `{"token": "...", "content": "..."}` → 执行（落档+过滤+跨线闸）
- `POST /outbound` `{"token": "...", "text": "..."}` → 外发检查
- `POST /close` `{"token": "..."}` → 落档写回并结束会话

### 2. 种子库 MCP

任何 MCP 客户端按谱取用：

```bash
python3 seeds/mcp_server.py
```

提供 `list_seeds` / `get_seed` / `list_components` 三个工具，stdio JSON-RPC 2.0，无外部依赖。

### 3. 元法则

`meta-law/` 下的四份文件是体系治理正本：全域进化循环（扫描→提案→评审裁决→执行→复盘）、高阶自治分级（L0–L4）、组织章程与话尾标识标准。部署后按 YUANFA.md 第一章覆盖范围逐域对账。

## 部署要点

- 密钥全部走环境变量或外部凭据文件，仓库内无任何密钥（见 `docs/deploy.md`）。
- 模型通道：内置主流服务商预置表（DeepSeek、通义千问、Kimi、智谱 GLM、豆包等），可切换主备。
- 全域记忆落盘路径由 `OMNI_MEMORY_PATH` 控制，默认 `/opt/yuanshu/data/omni_memory.json`。
- 端口登记纪律：新服务/端口/对外入口须先登记，未登记监听口按无主门处理。

## 上游取舍

- 纯 Python 标准库，零第三方依赖；HTTP 服务用内建 `http.server`，MCP 用 stdio JSON-RPC 2.0。
- 会话记忆复用同源轻量算子「温故 wengu」（不复制代码，运行时按路径挂载）；深研 tanze、抓取 pialuo、治理绳墨 shengmo、合符 hefu 等算子作为外围组件独立发布，本仓库只装总装层。
- 模型能力不绑定单一厂商，经网关可切换主备通道。

## 致谢

感谢开源社区在轻量智能体协议（MCP、A2A）与模型开源生态上的持续贡献，本体系的算子谱与治理方法从中受益。


## Contact / 联系

- Email: [195162494@qq.com](mailto:195162494@qq.com)
- Website / 官网: [huodouai.com](https://www.huodouai.com)
