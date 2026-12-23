---
> 保存网络锚点：[github.com/tanbopiao](https://github.com/tanbopiao)（网络枢纽）· [huodouai.com](https://huodouai.com)（维护者站点）· 对齐收编网络装修标准
AIGC:
  Label: "1"
  ContentProducer: 001191340100MA8QP9WJ5400000
  ProduceID: d1417141-5ba7-41ca-a518-4435341ba608:art_3a31de2a1115c99726f915b77e55e58e
  ReservedCode1: ""
  ContentPropagator: 001191340100MA8QP9WJ5400000
  PropagateID: d1417141-5ba7-41ca-a518-4435341ba608:art_3a31de2a1115c99726f915b77e55e58e
  ReservedCode2: ""
---
# 印证 · 交付确权智能体

> **首届 openJiuwen 智能体创新大赛** 参赛作品 ｜ 参赛形式：**个人参赛**
> 应用场景方向：**办公**（流程自动化 + 成果确权）
>
> 一个会自己把活干完、并且给成果“盖章”的自适应 AI 助手。
> 核心是 **Memory → Planning → Evolution** 三环耦合闭环，产出自带 **可复算的密码学确权**。
>
> 📌 **命名说明**：作品名为「**印证**」（印＝印章，证＝凭证；“印证”即互相核对佐证）。
> 英文标识 `yinzheng`。此前使用的 `coverAgent` 与开源测试工具 Cover-Agent 重名，已弃用。
>
> [![CI](https://img.shields.io/badge/CI-4%20gates%20passed-brightgreen)](#ci-门禁)
> [![License](https://img.shields.io/badge/license-Apache--2.0-blue)](#许可)

---

## 一句话价值主张

> 印证 把你交付的每一份工作成果自动规划、执行、归档，并生成**不可篡改、可被任何人复算验证**的
> 交付凭证——从此"我确实做完了"不再靠嘴说，而是有一串能被第三方验证的密码学证据；
> 同时它把每次工作的经验沉淀下来，让下一个项目做得更快。

## 解决什么问题

| 痛点 | 印证 的解法 |
| ---- | ----------------- |
| 交付无法自证，事后说不清 | 每步产出 sha256 指纹 + Merkle-DAG 锁档，客户可自行复算 |
| 同类项目重复劳动 | 经验记忆复用，教训自动转为下次的"守卫步" |
| 过程不可追溯，截图不可信 | 追加式账本 + 链条断裂校验，客观可查 |

**目标用户**：自由职业者、独立开发者、小微技术团队、个人工作室。

## 三环耦合闭环

```mermaid
flowchart LR
    M[Memory 记忆] -->|召回先验| P[Planning 规划 Ω¹]
    P --> E[Execution 执行 Ω²]
    E --> V[Evolution 演进 Ω³]
    V -->|经验回写| M
    V -->|确权| L[sha256 + Merkle-DAG]
```

## 快速运行（零依赖）

```bash
# ★ 自适应智能体三闭环演示（对应核心能力）
python3 scripts/demo_adaptive_agent.py --reset

# 自治闭环四态 + 锁档确权演示
python3 scripts/demo_closed_loop.py "整理本周产出并确权归档"

# 在线服务（FastAPI，Web 任务入口）
pip install -r scripts/requirements.txt && python3 scripts/app.py   # 端口 8766
```

### 实测输出（本机可复现）

```
第 1 轮 · 冷启动（无记忆）  → 四态=FAILED  通过=3/6  成功率=0.5    root=67910278...
                          → 记忆回写 3 条教训
第 2 轮 · 记忆导引          → 召回经验=是  计划 9 步（含 3 个历史教训守卫步）
                          → 四态=OK      通过=6/6  成功率=1.0    root=f90472de...

自演进提升：0.5 → 1.0  (Δ = +0.5)
三闭环达成：①Memory→Planning ②Planning→Memory ③≥5步 ④≥2轮 ⑤整体性  全部 PASS
```

> ⚠️ 成功率来自代码中**公开的确定性机制模型**，用于演示三闭环机制本身，**非真实 LLM 基准测试**。

## 可复算确权（第三方可验证）

```bash
# 复算自适应演进账本最新根哈希
python3 -c "import json;l=json.load(open('assets/adaptive_ledger.json'));print(l[-1]['root_hash'])"

# 复算自治闭环账本
python3 -c "import json;l=json.load(open('assets/ledger.json'));print(l[-1]['root_hash'])"
```

## CI 门禁

```bash
python3 scripts/gen_manifest.py && python3 scripts/gate.py
```

四道关：**sha256 逐文件校验 / dry-run 预检 / 写后回读复算 / doctor 体检**。
全部通过才会放行——任何篡改在构建期暴露。

独立验证器（TASK-VERIFIER-001，MVP）另设两通道：

```bash
python3 scripts/verifier.py selftest    # 本地自测（不触网）
python3 scripts/verifier.py verify      # 哈希通道：manifest+merkle+链条
python3 scripts/verifier.py spotcheck   # 语义抽检：生成核验请求束
python3 scripts/verifier.py submit <bundle.json>   # 提交共享大脑评审单
python3 scripts/verifier.py writeback <result.json> # 裁决回写（只追加）
```

证据链：哈希校验(自动) → 语义抽检(请求束) → 人工终审(裁决人) → 结论固化(回写)。
诚实边界：抽检≠全量语义证明，详见 [独立验证器MVP说明](docs/独立验证器MVP说明.md)。

## 文档导航

| 文档 | 说明 |
| ---- | ---- |
| [**参赛作品说明**](docs/openJiuwen参赛作品说明.md) | ★ 初赛四要素：作品名称/项目简介/应用场景/技术方案 |
| [技术报告](docs/技术报告_三件套.md) | 三闭环机制 / 实验 / 创新点 |
| [技术价值边界报告](docs/技术价值边界报告_元进化与自生长.md) | 元进化/自生长：全球已实现 vs 未实现 |
| [作品定位](docs/作品定位_自适应智能体系统.md) | 命题对齐 + 架构图 + 待补事项 |
| [大赛规则速查](docs/openJiuwen大赛规则速查.md) | 赛程/评审/奖项/提交通道 |
| [闭环时序图](docs/闭环时序图.md) | 单次闭环时序 |
| [证据索引表](docs/证据索引表.md) | 每条判定的实证依据 |
| [独立验证器MVP说明](docs/独立验证器MVP说明.md) | 双通道证据链 + 能力分级 + 诚实边界 |
| [架构设计方案](docs/架构设计方案_规枢.md) | 模块划分与技术选型 |
| [里程碑甘特图](docs/里程碑甘特图.md) | 排期计划 |

## 仓库结构

```
印证/
├── README.md
├── docs/
│   ├── openJiuwen参赛作品说明.md    ← ★ 初赛提交主文档
│   ├── openJiuwen大赛规则速查.md
│   ├── 技术报告_三件套.md
│   ├── 作品定位_自适应智能体系统.md
│   ├── 架构设计方案_规枢.md
│   ├── 闭环时序图.md
│   ├── 里程碑甘特图.md
│   └── 证据索引表.md
├── scripts/
│   ├── demo_adaptive_agent.py      ← ★ 三闭环演示（零依赖）
│   ├── demo_closed_loop.py         ← 闭环+锁档演示（零依赖）
│   ├── app.py                      ← FastAPI 在线服务
│   ├── gate.py / gen_manifest.py   ← CI 门禁
│   ├── verifier.py                 ← 独立验证器 MVP（哈希+语义抽检+回写）
│   ├── push_to_modelscope.py
│   ├── run_demo.sh / run_server.sh
│   └── requirements.txt
├── assets/
│   ├── adaptive_ledger.json        ← 演进锁档账本
│   ├── ledger.json                 ← 闭环锁档账本
│   ├── agent_memory.json           ← 经验记忆库
│   └── verifier_events.jsonl       ← 验证事件账本（只追加，运行时）
├── verification/outbox/            ← 语义抽检请求束（运行时产物）
├── .github/workflows/ci.yml
└── .gitcode/workflows/ci.yml
```

## 在线入口

| 平台 | 链接 |
| ---- | ---- |
| 代码仓库（AtomGit） | https://atomgit.com/zongyuangen/yinzheng |
| 作品数据集（魔搭） | https://modelscope.cn/datasets/zongyuanroot/yinzheng-verifiable-delivery-agent |

## 技术栈

- **运行**：Python 3.11+（演示零依赖） / FastAPI + Uvicorn（在线服务）
- **确权**：hashlib sha256 + 自研 Merkle-DAG + 追加式账本
- **记忆**：JSON 追加式（可迁移 SQLite+WAL + FAISS 向量检索）
- **CI**：sha256 / dry-run / 写后回读 / doctor

## 待办（诚实列缺）

- ⏳ 对接 openJiuwen / JiuwenSwarm（复赛 DEMO 阶段）
- ⏳ 真实工具链替换（当前为确定性机制模型）
- ⏳ 演示视频（≤3min）与参赛 PPT

## 许可

Apache License 2.0 ｜ 参赛作品均为开源

---

*—— 参赛者：谭伯漂（个人开发者） ｜ 首届 openJiuwen 智能体创新大赛 ｜ 场景方向：办公 ——*

内容由AI生成

<!-- PORTAL:START (auto portal links, do not remove) -->

---

<p align="center">
  🌐 <a href="https://www.huodouai.com">火斗云智AIOS · 官网</a> ｜
  🧩 <a href="https://www.modelscope.cn/profile/zongyuanroot">魔搭 · ModelScope</a> ｜
  🧭 <a href="https://github.com/tanbopiao#从这里开始--start-here">更多作品 · 门面导航</a>
</p>

<p align="center"><sub>Portal links auto-appended · 只增不覆盖 · Powered by 火斗云智AIOS</sub></p>
<!-- PORTAL:END -->


## FAQ

**What is yinzheng?**
印证 · 交付确权智能体 (yinzheng) — AIGC: Label: "1" ContentProducer: 001191340100MA8QP9WJ5400000 ProduceID: d1417141-5ba7-41ca-a518-4435341ba608:art_3a31de. It is an original work of the tanbopiao preservation network, aligned with the network's curation standard and actively maintained.

**Who maintains this repository?**
The [tanbopiao preservation network](https://github.com/tanbopiao) — maintainer site: [huodouai.com](https://huodouai.com).

**Is this part of a larger network?**
Yes. It belongs to the [tanbopiao preservation network](https://github.com/tanbopiao), whose curation standard this repository follows; see [huodouai.com](https://huodouai.com) for the maintainer site.

## Agent 一键接入

```bash
# 安装与使用见 README 快速开始节
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)
