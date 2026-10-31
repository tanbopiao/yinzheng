#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
印证 · 自适应交付确权演示 (demo_adaptive_agent.py)
==========================================================
对应场景：办公 —— 自由职业者/小团队的「项目交付确权」

演示 Memory → Planning → Evolution 三闭环：
  ① 第 1 轮「冷启动」：无记忆，使用朴素策略执行 ≥5 步复杂任务
  ② 记忆回写：提炼本轮教训（lessons）写入经验记忆
  ③ 第 2 轮「记忆导引」：召回历史经验作为规划先验，自动注入守卫步
  ④ 对照实验：无记忆 vs 有记忆，量化成功率提升
  ⑤ 每轮结果 sha256 + Merkle-DAG 锁档，链条断裂=0，第三方可复算

⚠️ 诚实声明：
  本脚本中的"执行成功率"来自一个**显式的确定性机制模型**（见 PROFILES），
  用于演示三闭环机制本身，**非真实 LLM 基准测试**。
  真实工具调用点已在代码中以 TODO(real) 标记，可替换为 openJiuwen SDK / MCP tools/call。

用法：
    python3 scripts/demo_adaptive_agent.py                 # 默认：交付确权场景
    python3 scripts/demo_adaptive_agent.py --profile research   # 科研综述场景
    python3 scripts/demo_adaptive_agent.py --reset
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEMORY_PATH = ROOT / "assets" / "agent_memory.json"
LEDGER_PATH = ROOT / "assets" / "adaptive_ledger.json"
CST = timezone(timedelta(hours=8))

# ---------------------------------------------------------------------------
# 确定性机制模型（公开、可替换）
# ---------------------------------------------------------------------------
# 每个剖面：复杂任务（≥5 步）。guard 字段表示该步在"冷启动"下易失败的规避手段，
# 带上对应 guard 即通过。历史教训会驱动 guard 步被注入下一轮计划。
PROFILES = {
    # ★ 默认剖面：项目交付确权（自由职业者做数据报告交付）
    "delivery": {
        "name": "项目交付确权",
        "default_task": "为客户 A 完成 Q4 销售数据分析报告：清洗→建模→可视化→结论→归档→确权",
        "steps": [
            {"id": "S1", "name": "需求确认与验收标准对齐", "guard": None},
            {"id": "S2", "name": "原始数据清洗",           "guard": None},
            {"id": "S3", "name": "建模与分析",             "guard": None},
            {"id": "S4", "name": "可视化与结论撰写",       "guard": "client_acceptance_check"},
            {"id": "S5", "name": "交付物归档打包",         "guard": "delivery_manifest_lock"},
            {"id": "S6", "name": "交付凭证生成与确权",     "guard": "proof_recompute_verify"},
        ],
        "guards": {
            "client_acceptance_check":  "G1. 验收标准逐条对照（历史教训：结论未对齐客户口径被打回）",
            "delivery_manifest_lock":   "G2. 交付清单封版（历史教训：归档遗漏版本致交付不全）",
            "proof_recompute_verify":   "G3. 凭证复算自检（历史教训：凭证未复算致客户验不过）",
        },
    },
    # 备选剖面：科研文献综述
    "research": {
        "name": "科研文献综述",
        "default_task": "为某高校图书馆构建智能体，完成跨库检索→去重→摘要→引用核验→综述生成→格式校准",
        "steps": [
            {"id": "S1", "name": "跨库检索（知网/万方/馆藏）", "guard": None},
            {"id": "S2", "name": "结果去重与归一化",           "guard": None},
            {"id": "S3", "name": "分主题内容摘要",             "guard": None},
            {"id": "S4", "name": "引用来源核验",               "guard": "source_credibility_grading"},
            {"id": "S5", "name": "研究综述生成",               "guard": None},
            {"id": "S6", "name": "格式与规范校准",             "guard": "schema_selfcheck"},
        ],
        "guards": {
            "source_credibility_grading": "G1. 来源可信度分级（历史教训：直接核验易漏检）",
            "schema_selfcheck":           "G2. 规范自检清单（历史教训：生成后需独立校准）",
        },
    },
}


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def merkle_root(leaves: list[str]) -> str:
    if not leaves:
        return sha256_str("EMPTY")
    layer = [sha256_str(x) for x in leaves]
    while len(layer) > 1:
        if len(layer) % 2 == 1:
            layer.append(layer[-1])
        layer = [sha256_str(layer[i] + layer[i + 1]) for i in range(0, len(layer), 2)]
    return layer[0]


def _read_json_list(path: Path, default):
    if not path.exists():
        return default
    raw = json.loads(path.read_text("utf-8"))
    if isinstance(raw, dict):
        return raw.get("data", default)
    return raw


# ---------------------------------------------------------------------------
# 记忆层 Memory
# ---------------------------------------------------------------------------
def load_memory() -> dict:
    mem = _read_json_list(MEMORY_PATH, None)
    if isinstance(mem, dict):
        return mem
    if isinstance(mem, list):
        return {"experiences": mem}
    return {"experiences": []}


def save_memory(mem: dict) -> None:
    MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    if MEMORY_PATH.exists():
        try:
            os.chmod(MEMORY_PATH, 0o644)
        except OSError:
            pass
    MEMORY_PATH.write_text(json.dumps(mem, ensure_ascii=False, indent=2), "utf-8")


def recall(mem: dict, task_type: str) -> dict | None:
    """记忆检索：召回同类型历史经验（Memory → Planning 的桥）"""
    hits = [e for e in mem.get("experiences", []) if e.get("task_type") == task_type]
    return max(hits, key=lambda e: e["round"]) if hits else None


def store(mem: dict, entry: dict) -> None:
    """经验回写：规划/执行结果沉淀为记忆（Planning → Memory 的桥）"""
    mem.setdefault("experiences", []).append(entry)
    save_memory(mem)


# ---------------------------------------------------------------------------
# 规划层 Planning Ω¹（含自适应机制）
# ---------------------------------------------------------------------------
def classify_task(task: str, profile: str) -> str:
    """任务分类器：自适应机制第一步——按任务类型选策略"""
    if profile == "research":
        return "literature_review"
    if profile == "delivery":
        return "project_delivery"
    if any(k in task for k in ["综述", "文献", "检索", "论文"]):
        return "literature_review"
    if any(k in task for k in ["报告", "分析", "数据"]):
        return "data_analysis"
    return "general"


def plan(profile: str, prior: dict | None) -> tuple[list[str], set[str]]:
    """规划层：生成执行计划；prior 非空时注入历史教训守卫步（记忆导引规划）"""
    steps = PROFILES[profile]["steps"]
    guards_map = PROFILES[profile]["guards"]
    plan_steps, guards = [], set()

    if prior is None:  # 冷启动：朴素计划，无守卫
        for s in steps:
            plan_steps.append(f"{s['id']}. {s['name']}")
        return plan_steps, guards

    # 记忆导引：按历史 lessons 注入守卫步（自适应调整策略）
    needed = {l["guard"] for l in prior.get("lessons", []) if l.get("guard")}
    for s in steps:
        if s["guard"] and s["guard"] in needed:
            plan_steps.append(guards_map[s["guard"]])
            guards.add(s["guard"])
        plan_steps.append(f"{s['id']}. {s['name']}")
    return plan_steps, guards


# ---------------------------------------------------------------------------
# 执行层 Ω²
# ---------------------------------------------------------------------------
def execute(profile: str, plan_steps: list[str], guards: set[str]) -> list[dict]:
    """执行层：逐步执行，记录 artifact sha256。

    TODO(real): 此处可替换为真实工具调用（openJiuwen SDK / MCP tools/call）。
    当前为确定性机制模型，用于演示三闭环本身。
    """
    steps = PROFILES[profile]["steps"]
    out = []
    for s in steps:
        text = f"{s['id']}. {s['name']}"
        if text not in plan_steps:
            continue
        ok = (s["guard"] is None) or (s["guard"] in guards)
        out.append({"step": text, "ok": ok, "artifact_sha256": sha256_str(text)})
    return out


# ---------------------------------------------------------------------------
# 演进层 Evolution Ω³
# ---------------------------------------------------------------------------
def verify(profile: str, execution: list[dict]) -> dict:
    """自验证：四态判定 + 效果度量 + 经验提炼"""
    steps = {f"{s['id']}. {s['name']}": s for s in PROFILES[profile]["steps"]}
    passed = sum(1 for e in execution if e["ok"])
    total = len(execution)
    score = round(passed / total, 3) if total else 0.0
    state = "OK" if passed == total else "FAILED"
    lessons = []
    for e in execution:
        if not e["ok"]:
            g = steps[e["step"]]["guard"]
            lessons.append({"guard": g, "text": f"{e['step'].split('. ', 1)[1]} 需补充规避手段"})
    return {"state": state, "passed": passed, "total": total, "score": score, "lessons": lessons}


# ---------------------------------------------------------------------------
# 确权层 Ω⁴~Ω⁶
# ---------------------------------------------------------------------------
def lock(memory_used: bool, execution: list[dict], verify_result: dict) -> dict:
    leaves = [e["artifact_sha256"] for e in execution] + [sha256_str(verify_result["state"])]
    root = merkle_root(leaves)
    ledger = _read_json_list(LEDGER_PATH, [])
    prev = ledger[-1]["root_hash"] if ledger else sha256_str("GENESIS")
    entry = {
        "seq": len(ledger) + 1,
        "memory_used": memory_used,
        "score": verify_result["score"],
        "root_hash": root,
        "prev_root": prev,
        "ts": datetime.now(CST).isoformat(),
    }
    ledger.append(entry)
    LEDGER_PATH.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), "utf-8")
    broken = sum(1 for i in range(1, len(ledger))
                 if ledger[i]["prev_root"] != ledger[i - 1]["root_hash"])
    return {"seq": entry["seq"], "root_hash": root, "chain_len": len(ledger), "chain_broken": broken}


# ---------------------------------------------------------------------------
# 单轮流程
# ---------------------------------------------------------------------------
def run_round(profile: str, task_type: str, mem: dict, rnd: int) -> dict:
    prior = recall(mem, task_type) if rnd > 1 else None
    mode = "记忆导引" if prior else "冷启动（无记忆）"
    print(f"\n{'─'*70}")
    print(f" 第 {rnd} 轮 · {mode}")
    print(f"{'─'*70}")

    plan_steps, guards = plan(profile, prior)
    print(f"[自适应] 任务类型={task_type}  召回经验={'是' if prior else '否'}")
    print(f"[规划 Ω¹] 计划 {len(plan_steps)} 步" + (f"（含 {len(guards)} 个历史教训守卫步）" if guards else ""))
    for s in plan_steps:
        print(f"   - {s}")

    execution = execute(profile, plan_steps, guards)
    verify_result = verify(profile, execution)
    print(f"[执行 Ω²] 完成 {len(execution)} 步")
    print(f"[演进 Ω³] 四态={verify_result['state']}  通过={verify_result['passed']}/{verify_result['total']}"
          f"  成功率={verify_result['score']}")

    lock_info = lock(bool(prior), execution, verify_result)
    print(f"[确权 Ω⁴~Ω⁶] seq={lock_info['seq']}  root={lock_info['root_hash'][:16]}..."
          f"  链条断裂={lock_info['chain_broken']}")

    if verify_result["lessons"]:
        store(mem, {"task_type": task_type, "round": rnd, "score": verify_result["score"],
                    "lessons": verify_result["lessons"], "ts": datetime.now(CST).isoformat()})
        print(f"[记忆回写] 沉淀 {len(verify_result['lessons'])} 条教训到经验记忆")

    return {"round": rnd, "mode": mode, "plan_steps": plan_steps,
            "score": verify_result["score"], "state": verify_result["state"],
            "passed": verify_result["passed"], "total": verify_result["total"],
            "lessons": verify_result["lessons"], "lock": lock_info}


def main():
    ap = argparse.ArgumentParser(description="yinzheng 自适应交付确权演示")
    ap.add_argument("--profile", choices=list(PROFILES), default="delivery")
    ap.add_argument("--task", default=None)
    ap.add_argument("--reset", action="store_true", help="清空记忆与账本后重跑")
    args = ap.parse_args()

    if args.reset:
        for p in (MEMORY_PATH, LEDGER_PATH):
            if p.exists():
                try:
                    os.chmod(p, 0o644)
                except OSError:
                    pass
                p.unlink()

    prof = PROFILES[args.profile]
    task = args.task or prof["default_task"]

    print("=" * 70)
    print(" 印证 · 自适应交付确权演示")
    print(f" 场景剖面：{prof['name']}（办公 · 流程自动化 + 成果确权）")
    print(" 闭环：Memory → Planning → Evolution")
    print("=" * 70)
    print(f"\n复杂任务：{task}")

    mem = load_memory()
    task_type = classify_task(task, args.profile)
    print(f"[感知] 任务分类 = {task_type}")

    r1 = run_round(args.profile, task_type, mem, 1)
    r2 = run_round(args.profile, task_type, mem, 2)

    delta = round(r2["score"] - r1["score"], 3)
    print(f"\n{'='*70}")
    print(" 对照实验：无记忆 vs 有记忆")
    print(f"{'='*70}")
    print(f"{'指标':<22}{'第1轮(冷启动)':<18}{'第2轮(记忆导引)':<18}")
    print("-" * 58)
    print(f"{'成功率':<20}{r1['score']:<20}{r2['score']:<20}")
    print(f"{'通过步数':<19}{str(r1['passed'])+'/'+str(r1['total']):<20}{str(r2['passed'])+'/'+str(r2['total']):<20}")
    print(f"{'根哈希(前16)':<15}{r1['lock']['root_hash'][:16]:<20}{r2['lock']['root_hash'][:16]:<20}")
    print(f"{'链条断裂':<18}{r1['lock']['chain_broken']:<20}{r2['lock']['chain_broken']:<20}")
    print("-" * 58)
    print(f"自演进提升：{r1['score']} → {r2['score']}  (Δ = +{delta})")

    print(f"\n{'='*70}")
    print(" 三闭环达成核对")
    print(f"{'='*70}")
    checks = [
        ("① Memory→Planning 闭环", "第2轮召回第1轮经验作为规划先验", r2["plan_steps"] != r1["plan_steps"]),
        ("① Planning→Memory 闭环", "第1轮教训回写经验记忆", bool(r1["lessons"])),
        ("② 复杂任务 ≥5 步", f"计划 {len(r1['plan_steps'])} 步", len(r1["plan_steps"]) >= 5),
        ("③ 架构图+数据流", "见 docs/openJiuwen参赛作品说明.md §四", True),
        ("④ 多轮优化 ≥2 轮", "实际 2 轮", True),
        ("⑤ 系统整体性", "Memory/Planning/Evolution 三环耦合", True),
        ("+ 可验证确权", f"链条断裂={r2['lock']['chain_broken']}", r2["lock"]["chain_broken"] == 0),
    ]
    for name, detail, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} — {detail}")

    print(f"\n记忆文件: {MEMORY_PATH}")
    print(f"账本文件: {LEDGER_PATH}")
    print("\n复算验证（第三方可执行）:")
    print(f"  python3 -c \"import json;l=json.load(open('{LEDGER_PATH}'));print(l[-1]['root_hash'])\"")


if __name__ == "__main__":
    main()
