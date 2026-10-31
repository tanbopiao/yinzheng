#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verifier.py — 独立验证器最小原型（工单 TASK-VERIFIER-001，MVP）

把「印证」从「能证明产物没被改」升级为「能证明产物被独立验过」：
  哈希校验(自动) → 语义抽检(请求束) → 人工终审(裁决人) → 结论固化(回写)

子命令:
  verify                    通道1：哈希完整性校验（复用 gate.py 关卡1/3 + 链条校验，只读离线）
  spotcheck [--sample N]    通道2：按确定性规则抽样账本记录，生成语义核验请求束
                            写入 verification/outbox/<bundle_id>.json（不触网）
  submit <bundle.json>      把请求束推 shared-brain 候选分支 verifier-incoming 并开评审单
                            （需 ATOMGIT_TOKEN 环境变量；只提交，不自动合并）
  writeback <result.json>   裁决事件回写 assets/verifier_events.jsonl（严格只追加）
  selftest                  本地自测（临时目录，全程不触网）

诚实边界（必读，亦写入每个请求束 limitations 字段）：
  1) 哈希校验只证明「自锁档起未被篡改」，不证明内容正确；
  2) 语义抽检 ≠ 全量语义证明，覆盖范围仅限被抽中记录；
  3) 叶子哈希为执行步骤哈希（artifact_sha256），不含可读原文，
     语义核对以任务交付物与文档为准；
  4) 本工具永不自动合并共享大脑基线，放行权在裁决人。
详见 docs/独立验证器MVP说明.md
"""
import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import gate                     # noqa: E402  复用现有门禁校验（关卡1/3）
import demo_closed_loop as dcl  # noqa: E402  复用 load_ledger / merkle_root

HUB = os.environ.get("SB_HUB", "https://atomgit.com/zongyuangen/shared-brain.git")
API = "https://atomgit.com/api/v5/repos/zongyuangen/shared-brain"
BRANCH = "verifier-incoming"
NODE = os.environ.get("NODE_ID", "loomy-office-001")
EVENTS = ROOT / "assets" / "verifier_events.jsonl"
OUTBOX = ROOT / "verification" / "outbox"

LIMITATIONS = [
    "抽检≠全量语义证明：仅覆盖被抽中记录，未抽中记录不因本结论获益",
    "哈希通道只证明未篡改，不证明内容正确；正确性由人工终审判定",
    "叶子哈希为执行步骤哈希（artifact_sha256），不含可读原文，语义核对以任务交付物与文档为准",
    "本工具不自动合并共享大脑基线；评审单合并权在裁决人",
]


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _hash_verdict() -> dict:
    """通道1：复用 gate 关卡1（MANIFEST 逐文件）与关卡3（Merkle 写后回读），
    外加 prev_root 链条连续性检查。离线只读。"""
    manifest_ok = gate.gate_sha256()
    merkle_ok = gate.gate_readback()
    led = dcl.load_ledger()
    broken = [led[i]["seq"] for i in range(1, len(led))
              if led[i].get("prev_root") != led[i - 1]["root_hash"]]
    intact = manifest_ok and merkle_ok and not broken
    return {"channel": "hash_integrity", "records": len(led),
            "manifest_ok": manifest_ok, "merkle_ok": merkle_ok,
            "chain_broken": broken,
            "conclusion": "INTACT" if intact else "SUSPECT",
            "note": "哈希校验只证明未篡改，不证明内容正确"}


def _pick(led: list, sample: int, seed: int) -> list:
    """确定性抽样：库不大于 sample 时全量；否则按 seed 抽取（可复算）。"""
    if len(led) <= sample:
        return list(led)
    idx = sorted(random.Random(seed).sample(range(len(led)), sample))
    return [led[i] for i in idx]


def build_bundle(led: list, sample: int, seed: int, verdict: dict) -> dict:
    picked = _pick(led, sample, seed)
    requests = []
    for r in picked:
        requests.append({
            "request_id": f"VERITY-{datetime.now().strftime('%Y%m%d')}-{r['seq']:04d}",
            "ledger_seq": r["seq"],
            "task_id": r.get("task_id"),
            "root_hash": r.get("root_hash"),
            "leaves_count": len(r.get("leaves", [])),
            "record_timestamp": r.get("timestamp"),
            "ask": "请人工核对该条记录对应的任务交付物真实存在、内容与其声明一致；"
                   "哈希通道结论（root_hash 可复算）见 hash_verdict，"
                   "语义正确性以裁决人复核为准",
            "status": "PENDING_HUMAN",
        })
    bundle = {
        "bundle_id": f"VERITY-BUNDLE-{datetime.now().strftime('%Y%m%d-%H%M%S')}",
        "created_at": _now(),
        "submitted_by": NODE,
        "sample_rule": f"确定性抽样 seed={seed}, sample={sample}, "
                       f"库内={len(led)}条, 抽中={len(picked)}条",
        "hash_verdict": verdict,
        "requests": requests,
        "limitations": LIMITATIONS,
    }
    canon = json.dumps({k: v for k, v in bundle.items() if k != "bundle_sha256"},
                       ensure_ascii=False, sort_keys=True).encode("utf-8")
    bundle["bundle_sha256"] = hashlib.sha256(canon).hexdigest()
    return bundle


def cmd_verify() -> int:
    v = _hash_verdict()
    print(json.dumps(v, ensure_ascii=False, indent=1))
    return 0 if v["conclusion"] == "INTACT" else 1


def cmd_spotcheck(sample: int) -> int:
    led = dcl.load_ledger()
    if not led:
        print("LEDGER_EMPTY")
        return 1
    seed = int(datetime.now().strftime("%Y%m%d"))
    bundle = build_bundle(led, sample, seed, _hash_verdict())
    OUTBOX.mkdir(parents=True, exist_ok=True)
    out = OUTBOX / f"{bundle['bundle_id']}.json"
    out.write_text(json.dumps(bundle, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print("BUNDLE_WRITTEN", out)
    print("BUNDLE_SHA256", bundle["bundle_sha256"])
    print("REQUESTS", len(bundle["requests"]), "PENDING_HUMAN")
    return 0


def _sh(*a):
    return subprocess.run(a, check=True, capture_output=True, text=True).stdout


def cmd_submit(bundle_path: str) -> int:
    tok = os.environ.get("ATOMGIT_TOKEN", "")
    if not tok:
        print("ENV_MISSING ATOMGIT_TOKEN")
        return 1
    bp = Path(bundle_path)
    bundle = json.loads(bp.read_text(encoding="utf-8"))
    url = HUB.replace("https://", f"https://zongyuangen:{tok}@")
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    with tempfile.TemporaryDirectory() as td:
        heads = subprocess.run(["git", "ls-remote", "--heads", url, BRANCH],
                               env=env, capture_output=True, text=True).stdout
        if BRANCH in heads:
            subprocess.run(["git", "clone", "-q", "--single-branch", "-b", BRANCH, url, td],
                           env=env, check=True)
        else:
            subprocess.run(["git", "init", "-q", td], check=True)
            subprocess.run(["bash", "-c",
                            f"cd '{td}' && git remote add origin '{url}' && "
                            f"git fetch -q origin converge && "
                            f"git checkout -q -b {BRANCH} FETCH_HEAD"], env=env, check=True)
        dest = Path(td) / "sandbox" / "verifier-requests" / bp.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(bp.read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.run(["bash", "-c",
                        f"cd '{td}' && git config user.name '{NODE}' && "
                        f"git config user.email '{NODE}@nodes.shared-brain'"], check=True)
        subprocess.run(["git", "add", "-A"], cwd=td, check=True)
        if subprocess.call(["git", "diff", "--cached", "--quiet"], cwd=td) == 0:
            print("NOTHING_NEW")
            return 0
        subprocess.run(["git", "commit", "-q", "-m",
                        f"verifier: 语义抽检请求束 {bundle['bundle_id']} ({NODE})"],
                       cwd=td, check=True)
        subprocess.run(["git", "push", "-q", "origin", f"HEAD:{BRANCH}"], cwd=td, check=True)
    body = (f"独立验证器语义抽检请求束（工单 TASK-VERIFIER-001，模式B，人工放行）。\n\n"
            f"- bundle_id: `{bundle['bundle_id']}`\n"
            f"- bundle_sha256: `{bundle['bundle_sha256']}`\n"
            f"- 抽样: {bundle['sample_rule']}\n"
            f"- 哈希通道结论: {bundle['hash_verdict']['conclusion']}\n\n"
            f"**诚实边界**：抽检≠全量语义证明；哈希校验只证明未篡改，不证明内容正确。\n"
            f"完整 limitations 见请求束文件。每条请求裁决后由 writeback 回写印证账本。\n\n"
            f"提交节点：{NODE}")
    req = urllib.request.Request(API + "/pulls", method="POST",
        data=json.dumps({"title": f"verifier: 语义抽检请求束 {bundle['bundle_id']}",
                         "head": BRANCH, "base": "converge", "body": body}).encode("utf-8"),
        headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    pr = json.loads(urllib.request.urlopen(req, timeout=25).read())
    print("PR_OPENED", pr.get("iid"))
    return 0


def _append_event(rec: dict, path: Path) -> dict:
    """严格只追加：写前读旧文、写后校验前缀未变，破坏即中止。"""
    before = path.read_text(encoding="utf-8") if path.exists() else ""
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    after = path.read_text(encoding="utf-8")
    if not after.startswith(before):
        raise SystemExit("ABORT: 只追加语义被破坏（历史行被改动），请人工介入")
    return rec


def cmd_writeback(event_file: str) -> int:
    e = json.loads(Path(event_file).read_text(encoding="utf-8"))
    rec = _append_event({
        "ts": _now(),
        "event": e.get("event"),
        "bundle_id": e.get("bundle_id"),
        "pr_iid": e.get("pr_iid"),
        "verdicts": e.get("verdicts", []),
        "note": e.get("note", ""),
        "by": NODE,
    }, EVENTS)
    lines = [l for l in EVENTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    print("EVENT_APPENDED", rec["event"], f"总行数={len(lines)}")
    return 0


def cmd_selftest() -> int:
    """本地自测：临时目录内验证全部机制，全程不触网。"""
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        # --- 通道1：哈希校验（正向 + 防篡改） ---
        saved_manifest, saved_root = gate.MANIFEST, gate.ROOT
        try:
            f1 = tmp / "a.txt"; f1.write_text("hello", encoding="utf-8")
            digest = hashlib.sha256(f1.read_bytes()).hexdigest()
            gate.ROOT = tmp
            gate.MANIFEST = tmp / "MANIFEST.sha256"
            gate.MANIFEST.write_text(f"{digest}  a.txt\n", encoding="utf-8")
            check("哈希通道正向（MANIFEST 对齐）", gate.gate_sha256() is True)
            f1.write_text("tampered", encoding="utf-8")
            print("  （下一行 FAIL 为防篡改测试的预期输出）")
            check("哈希通道防篡改（改动即 FAIL）", gate.gate_sha256() is False)
        finally:
            gate.MANIFEST, gate.ROOT = saved_manifest, saved_root
        # --- 通道2：抽样确定性与请求束结构 ---
        led = [{"seq": i + 1, "task_id": f"TC-{i}", "root_hash": f"h{i}",
                "leaves": [f"l{i}"], "timestamp": "2026-10-31T00:00:00+08:00",
                "prev_root": f"h{i-1}" if i else "GENESIS"} for i in range(5)]
        s1 = _pick(led, 3, 20261031)
        s2 = _pick(led, 3, 20261031)
        check("抽样确定性（同 seed 同结果）",
              [r["seq"] for r in s1] == [r["seq"] for r in s2])
        check("抽样数量正确", len(s1) == 3)
        b = build_bundle(led, 3, 20261031, {"channel": "hash_integrity",
                                            "conclusion": "INTACT"})
        canon = json.dumps({k: v for k, v in b.items() if k != "bundle_sha256"},
                           ensure_ascii=False, sort_keys=True).encode("utf-8")
        check("请求束 bundle_sha256 可复算",
              b["bundle_sha256"] == hashlib.sha256(canon).hexdigest())
        check("请求束结构完整（PENDING_HUMAN + limitations）",
              all(r["status"] == "PENDING_HUMAN" for r in b["requests"])
              and b["limitations"] == LIMITATIONS)
        # --- 回写：严格只追加 ---
        ev = tmp / "events.jsonl"
        _append_event({"event": "SPOTCHECK_SUBMITTED", "bundle_id": "B1",
                       "pr_iid": 1, "verdicts": [], "note": ""}, ev)
        first = ev.read_text(encoding="utf-8")
        _append_event({"event": "ADJUDICATED", "bundle_id": "B1", "pr_iid": 1,
                       "verdicts": [{"request_id": "V1", "verdict": "CONFIRMED"}],
                       "note": "裁决人放行"}, ev)
        lines = [l for l in ev.read_text(encoding="utf-8").splitlines() if l.strip()]
        check("回写只追加（2 次回写 2 行，历史行未变）",
              len(lines) == 2 and ev.read_text(encoding="utf-8").startswith(first))
        # 中止路径：回读发现前缀被改（历史被外部篡改）→ 必须 SystemExit
        class SneakyFile:
            def __init__(self, p):
                self.p = Path(p); self.n = 0
            def exists(self):
                return True  # 模拟已存在的事件文件，确保走到首次 read_text
            def read_text(self, encoding="utf-8"):
                self.n += 1
                return ('{"event":"HISTORY"}\n' if self.n == 1
                        else '{"event":"TAMPERED"}\n')
            def open(self, *a, **k):
                return self.p.open(*a, **k)
        try:
            _append_event({"event": "NEW"}, SneakyFile(tmp / "s.json"))
            check("回写中止路径（回读前缀不符→SystemExit）", False)
        except SystemExit:
            check("回写中止路径（回读前缀不符→SystemExit）", True)
    print("=" * 52)
    print("SELFTEST:", "✅ 全部通过" if ok else "❌ 存在失败项")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="独立验证器 MVP（TASK-VERIFIER-001）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify", help="通道1：哈希完整性校验（只读）")
    sp = sub.add_parser("spotcheck", help="通道2：生成语义抽检请求束")
    sp.add_argument("--sample", type=int, default=3, help="抽样条数（默认 3）")
    su = sub.add_parser("submit", help="提交请求束到共享大脑（开评审单，不自动合并）")
    su.add_argument("bundle", help="请求束 JSON 路径")
    wb = sub.add_parser("writeback", help="裁决事件回写（只追加）")
    wb.add_argument("event_file", help="事件 JSON 路径")
    sub.add_parser("selftest", help="本地自测（不触网）")
    a = ap.parse_args()
    if a.cmd == "verify":
        return cmd_verify()
    if a.cmd == "spotcheck":
        return cmd_spotcheck(a.sample)
    if a.cmd == "submit":
        return cmd_submit(a.bundle)
    if a.cmd == "writeback":
        return cmd_writeback(a.event_file)
    return cmd_selftest()


if __name__ == "__main__":
    sys.exit(main())
