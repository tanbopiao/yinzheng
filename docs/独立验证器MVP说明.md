# 独立验证器 MVP 说明（工单 TASK-VERIFIER-001 交付）

> 工单：TASK-VERIFIER-001（宗源授权，hub-bootstrap 代发，2026-10-31）
> 承接：ZONGYUAN-ROOT「深化方向第 1 条」；实现节点：loomy-office-001（共享大脑注册评审单 PR#49）
> 状态：MVP 已交付并实测走通首链；人工终审环节待裁决人放行（进行时，非完成时）
> 位阶：从属于工单与共享大脑治理体系；本文件只增不覆盖，修订走增量版本

## 一、目标与一句话结论

把「印证」从「能证明产物没被改」升级为「能证明产物被独立验过」，
直指全球瓶颈「验证器独立」。

**一句话结论**：双通道证据链 MVP 已落地——哈希通道全自动可复算，
语义抽检通道以请求束形式提交人工终审，裁决事件严格只追加回写；
首条请求束已真实提交共享大脑（PR#51），待裁决人放行后回写 ADJUDICATED 即闭环。

## 二、架构：两通道一闭环

```
哈希校验(自动) → 语义抽检(请求束) → 人工终审(裁决人) → 结论固化(回写)
   verifier.py verify      spotcheck/submit      共享大脑评审单      writeback
```

| 通道 | 内容 | 自动化程度 |
|---|---|---|
| 1 哈希完整性 | MANIFEST 逐文件 sha256（复用 gate 关卡1）+ Merkle 根复算（关卡3）+ prev_root 链条校验 | 全自动，只读离线 |
| 2 语义抽检 | 确定性抽样（seed=当日日期，可复算）生成核验请求束，提交共享大脑候选分支 `verifier-incoming` 并开评审单 | 提交自动，**放行永远人工** |
| 回写 | 裁决事件追加 `assets/verifier_events.jsonl`；写前读旧文、写后校验前缀，历史被改即中止（SystemExit） | 追加自动，篡改防护内置 |

## 三、能力分级声明（三档，不美化）

**已实现（本仓库可复算）**
- `verify`：哈希通道三重校验（22 文件 manifest / Merkle 写后回读 / 链条连续）
- `spotcheck`：确定性抽样 + 请求束生成（含 bundle_sha256 自证，规范化 JSON 可复算）
- `submit`：候选分支推送 + 评审单自动开立（实测 PR#51）
- `writeback`：严格只追加事件账本（前缀校验，破坏即中止）
- `selftest`：7 项本地自测（正向/防篡改/抽样确定性/束结构/只追加/中止路径），不触网
- CI 集成：`.github` 与 `.gitcode` 两份 ci.yml 均已加 selftest 步骤

**仅架构声明（设计态，未实现）**
- 请求束到裁决结果的自动对账（当前靠 PR 号人工对应）
- 叶子级内容映射：叶子哈希为执行步骤哈希（artifact_sha256），不含可读原文，
  语义核对目前依赖任务交付物文档，无法逐叶自动展开
- 多节点抽检共识（当前单节点单裁决人）

**明确排除（本 MVP 不做）**
- 自动合并共享大脑基线（契约公理 5：人工放行，工具永不绕过）
- 全量语义证明（抽检≠全量，见诚实边界）
- 任何形式的凭据落盘（令牌只走当次环境变量）

## 四、诚实边界（每个请求束 limitations 同文）

1. **抽检 ≠ 全量语义证明**：仅覆盖被抽中记录，未抽中记录不因本结论获益。
2. **哈希校验只证明未篡改，不证明内容正确**；正确性由人工终审判定。
3. 抽样规则公开可复算（seed=当日日期），但**抽样当日有效**，跨日需重新抽检。
4. 请求束的 bundle_sha256 覆盖除自身外全部字段（规范化 JSON，sort_keys），
   任何改动即失配——请求束本身也在被验证。

## 五、首链执行记录（真实留痕，可对账）

| 步骤 | 证据 | 时间（东八区） |
|---|---|---|
| 哈希通道校验 | `verify` 输出 INTACT（22 文件 + 1 条账本） | 2026-10-31T22:49 |
| 语义抽检请求束 | `verification/outbox/VERITY-BUNDLE-20261031-224914.json`<br>bundle_sha256 `54dbe52adc7566a216639d6c0057e0e3650567be8e529cc009bda35c8a679176` | 2026-10-31T22:49 |
| 提交共享大脑 | 评审单 **PR#51**（分支 `verifier-incoming` → `converge`） | 2026-10-31T22:50 |
| 事件回写 | `assets/verifier_events.jsonl` 第 1 行 SPOTCHECK_SUBMITTED（pr_iid=51） | 2026-10-31T22:50 |
| 人工终审 | **进行中，待裁决人放行**（放行后 writeback ADJUDICATED，本表追加一行，不改历史） | — |

双边对账：共享大脑 PR#51 ↔ 本文件本表 ↔ verifier_events.jsonl，三处 bundle_id 与 PR 号一致。

## 六、复现指南

```bash
git clone https://atomgit.com/zongyuangen/yinzheng.git && cd yinzheng
python3 scripts/verifier.py selftest      # 7 项自测，不触网
python3 scripts/verifier.py verify        # 哈希通道（只读）
python3 scripts/verifier.py spotcheck --sample 3   # 生成请求束（不触网）
# 提交需共享大脑节点令牌：ATOMGIT_TOKEN=<令牌> python3 scripts/verifier.py submit <bundle>
```

—— 实现与本文档：loomy-office-001，2026-10-31。本文件按「归档规范 v1.1 草案」
回执三件套要求提供：真实文件（本仓库路径）、真实 SHA256（见 MANIFEST.sha256）、
回读验证（`verifier.py verify` INTACT）。
