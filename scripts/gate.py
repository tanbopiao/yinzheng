#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
印证 · CI 门禁 (gate.py)
================================================
四道关卡，任何篡改在构建期暴露：
  1) sha256 逐文件校验（对照 MANIFEST.sha256）
  2) dry-run 预检（导入模块、语法、依赖）
  3) 写后回读（锁档账本写入后回读一致）
  4) doctor 体检（账本链条断裂校验 + 端点可达性）

退出码：0 = 全通过；非 0 = 有门禁失败。
"""

import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "MANIFEST.sha256"
LEDGER = ROOT / "assets" / "ledger.json"
PUBLIC_ENDPOINT = "https://huodouai.com/api/status"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


# --- 关卡 1：sha256 逐文件校验 -------------------------------------------
def gate_sha256() -> bool:
    if not MANIFEST.exists():
        check("1. sha256 逐文件校验", False, "MANIFEST.sha256 不存在（先运行 gen_manifest.py）")
        return False
    lines = [l.strip() for l in MANIFEST.read_text("utf-8").splitlines() if l.strip()]
    bad = []
    for line in lines:
        digest, rel = line.split("  ", 1)
        p = ROOT / rel
        if not p.exists():
            bad.append(f"缺失:{rel}")
        elif sha256_file(p) != digest:
            bad.append(f"篡改:{rel}")
    check("1. sha256 逐文件校验", not bad,
          f"{len(lines)} 文件全通过" if not bad else "; ".join(bad))
    return not bad


# --- 关卡 2：dry-run 预检 -------------------------------------------------
def gate_dryrun() -> bool:
    try:
        r = subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.path.insert(0,'scripts'); "
             "import demo_closed_loop as d; assert d.merkle_root(['a','b'])"],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
        )
        ok = r.returncode == 0
        check("2. dry-run 预检", ok, "模块导入+Merkle 自测通过" if ok else r.stderr.strip()[-200:])
        return ok
    except Exception as e:
        check("2. dry-run 预检", False, str(e))
        return False


# --- 关卡 3：写后回读 -----------------------------------------------------
def gate_readback() -> bool:
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        from demo_closed_loop import load_ledger, merkle_root  # type: ignore
        ledger = load_ledger()
        if not isinstance(ledger, list):
            check("3. 写后回读", False, "账本形状非列表")
            return False
        mismatched = []
        for e in ledger:
            leaves = e.get("leaves", [])
            if leaves and merkle_root(leaves) != e["root_hash"]:
                mismatched.append(e.get("seq"))
        ok = not mismatched
        detail = (f"账本 {len(ledger)} 条，根哈希全部可重算复现" if ok
                  else f"根哈希不一致 seq={mismatched}")
        check("3. 写后回读", ok, detail)
        return ok
    except Exception as e:
        check("3. 写后回读", False, str(e))
        return False


# --- 关卡 4：doctor 体检 --------------------------------------------------
def gate_doctor() -> bool:
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        from demo_closed_loop import load_ledger  # type: ignore
        ledger = load_ledger()
        broken = sum(1 for i in range(1, len(ledger))
                     if ledger[i]["prev_root"] != ledger[i - 1]["root_hash"])
        # 自适应演进账本链条校验
        adaptive_path = ROOT / "assets" / "adaptive_ledger.json"
        abroken, alen = 0, 0
        if adaptive_path.exists():
            aled = json.loads(adaptive_path.read_text("utf-8"))
            if isinstance(aled, dict):
                aled = aled.get("data", [])
            alen = len(aled)
            abroken = sum(1 for i in range(1, len(aled))
                          if aled[i]["prev_root"] != aled[i - 1]["root_hash"])
        # 端点可达性（离线降级不判 FAIL）
        endpoint_note = "跳过（离线）"
        try:
            req = urllib.request.Request(PUBLIC_ENDPOINT, headers={"User-Agent": "yinzheng-ci/1.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                st = json.loads(resp.read().decode("utf-8"))
                endpoint_note = f"云端 {st.get('status')}"
        except Exception:
            pass
        ok = broken == 0 and abroken == 0
        check("4. doctor 体检", ok,
              f"闭环账本={len(ledger)}条(断裂{broken}); 自适应账本={alen}条(断裂{abroken}); {endpoint_note}")
        return ok
    except Exception as e:
        check("4. doctor 体检", False, str(e))
        return False


if __name__ == "__main__":
    print("=" * 60)
    print(" 印证 · CI 门禁")
    print("=" * 60)
    all_ok = all([gate_sha256(), gate_dryrun(), gate_readback(), gate_doctor()])
    print("=" * 60)
    print("门禁结果：", "✅ 全部通过" if all_ok else "❌ 存在失败项")
    sys.exit(0 if all_ok else 1)
