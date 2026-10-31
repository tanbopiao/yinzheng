#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
印证 · 交付确权在线服务 (app.py)
================================================
基于 FastAPI 的在线 Demo 服务，封装 Ω-Brain 六阶自治内核的轻闭环。

端点：
  GET  /                 → 网页任务入口（HTML）
  POST /task             → 提交任务，执行自治闭环，返回结果 JSON
  GET  /status           → 服务状态（对应云端 /api/status 本地版）
  GET  /ledger           → 查看 sha256 锁档账本（Merkle-DAG）
  GET  /reconcile        → 本地根哈希与云端真值端点对账
  GET  /health           → 健康检查（CI 门禁用）

TAT 部署就绪：见同目录 Procfile 与 run_server.sh。
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from typing import Optional
import subprocess
import sys
from pathlib import Path

# 复用轻闭环逻辑
sys.path.insert(0, str(Path(__file__).resolve().parent))
from demo_closed_loop import (  # noqa: E402
    run, perceive, plan, execute, verify, lock, reconcile,
    load_ledger, LEDGER_PATH, PUBLIC_ENDPOINT, META_CONSTITUTION,
    sha256_str, merkle_root, TASK_STATES,
)

app = FastAPI(
    title="印证 · 交付确权智能体",
    description="封装 Ω-Brain 六阶内核的自治 Agent 应用，现场证明 规划→执行→自验证→确权 完整闭环",
    version="1.0.0",
)


class TaskRequest(BaseModel):
    task: str = Field(..., min_length=2, max_length=500, description="用户任务描述")


@app.get("/health")
def health():
    """健康检查端点（CI 门禁与负载均衡探针用）"""
    return {"status": "ok", "service": "yinzheng", "version": "1.0.0"}


@app.get("/", response_class=HTMLResponse)
def index():
    """网页任务入口"""
    return HTML_PAGE


@app.post("/task")
def submit_task(req: TaskRequest):
    """提交任务，执行自治闭环"""
    if not req.task.strip():
        raise HTTPException(status_code=400, detail="任务描述不能为空")
    try:
        result = run(req.task.strip())
        return JSONResponse(result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"闭环执行失败: {e}")


@app.get("/status")
def status():
    """本地服务状态（对应云端 /api/status 本地版）"""
    ledger = load_ledger()
    chain_broken = sum(
        1 for i in range(1, len(ledger))
        if ledger[i]["prev_root"] != ledger[i - 1]["root_hash"]
    )
    return {
        "service": "yinzheng",
        "status": "ONLINE",
        "autonomy": "L2 (已实证) / L5 (参赛目标)",
        "ledger_entries": len(ledger),
        "chain_broken": chain_broken,
        "last_root": ledger[-1]["root_hash"] if ledger else None,
        "axioms": META_CONSTITUTION,
        "task_states": TASK_STATES,
        "ts": __import__("datetime").datetime.now(
            __import__("datetime").timezone(__import__("datetime").timedelta(hours=8))
        ).isoformat(),
    }


@app.get("/ledger")
def ledger():
    """查看 sha256 锁档账本"""
    return {"entries": load_ledger(), "path": str(LEDGER_PATH)}


@app.get("/reconcile")
def reconcile_endpoint():
    """本地根哈希与云端真值端点对账"""
    ledger = load_ledger()
    local_root = ledger[-1]["root_hash"] if ledger else None
    if not local_root:
        raise HTTPException(status_code=404, detail="账本为空，请先提交任务")
    return reconcile(local_root)


# ---------------------------------------------------------------------------
# 网页 UI（内联 HTML，零前端依赖）
# ---------------------------------------------------------------------------
HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>印证 · 交付确权智能体</title>
<style>
  body { font-family: -apple-system, "PingFang SC", sans-serif; margin: 0; background: #0f1115; color: #e0e0e0; }
  .wrap { max-width: 760px; margin: 0 auto; padding: 40px 20px; }
  h1 { color: #4fc3f7; font-size: 24px; }
  .sub { color: #888; font-size: 13px; margin-bottom: 30px; }
  .card { background: #1a1d24; border: 1px solid #2a2e38; border-radius: 10px; padding: 20px; margin-bottom: 20px; }
  input, button { font-size: 15px; padding: 10px 14px; border-radius: 6px; border: 1px solid #333; }
  input { width: 70%; background: #0f1115; color: #e0e0e0; }
  button { background: #1976d2; color: #fff; border: none; cursor: pointer; width: 24%; margin-left: 2%; }
  button:disabled { background: #333; cursor: wait; }
  .log { background: #0a0c10; border: 1px solid #222; border-radius: 6px; padding: 14px;
         font-family: "SF Mono", Consolas, monospace; font-size: 12px; color: #7ec699;
         white-space: pre-wrap; min-height: 180px; max-height: 420px; overflow-y: auto; }
  .row { display: flex; gap: 10px; }
  .badge { display: inline-block; background: #1e3a5f; color: #4fc3f7; padding: 2px 8px;
           border-radius: 4px; font-size: 11px; margin-right: 6px; }
  a { color: #4fc3f7; }
</style>
</head>
<body>
<div class="wrap">
  <h1>印证 · 交付确权智能体</h1>
  <div class="sub">封装 Ω-Brain 六阶内核 ｜ 规划 → 执行 → 自验证 → 确权 ｜ <a href="/status" target="_blank">/status</a> · <a href="/ledger" target="_blank">/ledger</a> · <a href="/reconcile" target="_blank">/reconcile</a></div>

  <div class="card">
    <div class="row">
      <input id="task" placeholder="输入任务，如：整理本周产出并确权归档" value="整理本周产出并确权归档">
      <button id="run" onclick="runTask()">执行闭环</button>
    </div>
  </div>

  <div class="card">
    <div style="margin-bottom:10px;">
      <span class="badge">感知</span><span class="badge">规划Ω¹</span><span class="badge">执行Ω²</span>
      <span class="badge">自验证Ω³</span><span class="badge">锁档Ω⁴~Ω⁶</span><span class="badge">对账</span>
    </div>
    <div class="log" id="log">等待任务下达...</div>
  </div>
</div>

<script>
const log = document.getElementById('log');
const btn = document.getElementById('run');
function append(s) { log.textContent += s + '\\n'; log.scrollTop = log.scrollHeight; }

async function runTask() {
  const task = document.getElementById('task').value;
  if (!task) return;
  btn.disabled = true;
  log.textContent = '';
  append('▶ 下达任务: ' + task);
  append('▶ 闭环执行中...\\n');
  try {
    const resp = await fetch('/task', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ task: task })
    });
    const data = await resp.json();
    if (!resp.ok) { append('✗ 失败: ' + (data.detail || resp.status)); return; }
    const t = data.task, v = data.verify, l = data.lock, r = data.reconcile;
    append('[感知] 意图=' + (t.title.includes('归档') ? '归档确权' : '通用任务') + '  公理=5条');
    append('[规划 Ω¹] 分解为 ' + t.plan.length + ' 步');
    append('[执行 Ω²] 完成 ' + t.execution.length + ' 个工具调用');
    append('[自验证 Ω³] 四态=' + v.state + '  算子校验=' + v.operator_check);
    append('[锁档 Ω⁴~Ω⁶] seq=' + l.seq + '  末根sha256=' + l.root_hash);
    append('             Merkle-DAG 链条断裂=' + l.chain_broken);
    append('[对账] 本地锁档 = 云端真值 ' + (r.reconciled ? '✅' : '⚠') +
           (r.reconciled ? ' (truth_count=' + r.cloud_truth_count + ')' : ' (端点不可达)'));
    append('\\n✓ 闭环完成，产出已哈希锁档、可公开复验');
  } catch (e) {
    append('✗ 请求异常: ' + e);
  } finally {
    btn.disabled = false;
  }
}
</script>
</body>
</html>
"""


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8766)
