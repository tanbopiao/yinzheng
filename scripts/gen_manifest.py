#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成 MANIFEST.sha256（CI 门禁关卡 1 的基准）。
排除账本（运行时会变）与生成物，仅对源码/文档/配置做哈希。
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__", ".github", ".gitcode", "outputs", "verification"}
SKIP_FILES = {"MANIFEST.sha256", ".ms_upload_cache"}
# 运行时会变化的资产，不纳入 sha256 基准
SKIP_RUNTIME = {
    "assets/ledger.json",
    "assets/adaptive_ledger.json",
    "assets/agent_memory.json",
    "assets/verifier_events.jsonl",
}


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


lines = []
for p in sorted(ROOT.rglob("*")):
    if not p.is_file():
        continue
    rel = p.relative_to(ROOT)
    if any(part in SKIP_DIRS for part in rel.parts):
        continue
    if p.name in SKIP_FILES or rel.as_posix() in SKIP_RUNTIME:
        continue
    lines.append(f"{sha256_file(p)}  {rel.as_posix()}")

out = ROOT / "MANIFEST.sha256"
out.write_text("\n".join(lines) + "\n", "utf-8")
print(f"✓ 已生成 {out} （{len(lines)} 个文件）")
