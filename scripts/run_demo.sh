#!/usr/bin/env bash
# 印证 一键演示脚本
# 用法: ./run_demo.sh "整理本周产出并确权归档"
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TASK="${1:-整理本周产出并确权归档}"

echo "▶ 运行 yinzheng 自治闭环轻演示"
echo "  任务: ${TASK}"
echo "  解释器: $(python3 --version)"
echo ""

python3 "${SCRIPT_DIR}/demo_closed_loop.py" "${TASK}"

echo ""
echo "▶ 演示完成。账本已写入 assets/ledger.json"
echo "  可用以下命令复算根哈希验证:"
echo "  python3 -c \"import json,hashlib;l=json.load(open('${SCRIPT_DIR}/../assets/ledger.json'));print(l[-1]['root_hash'])\""
