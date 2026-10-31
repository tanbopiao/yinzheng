#!/usr/bin/env bash
# 印证 在线服务启动脚本（TAT 部署就绪）
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}/.."

echo "▶ 启动 印证 在线服务（端口 8766）"
echo "  网页入口: http://0.0.0.0:8766/"
echo "  API 文档: http://0.0.0.0:8766/docs"
echo ""

# 安装依赖（若缺失）
python3 -c "import fastapi, uvicorn" 2>/dev/null || {
  echo "▶ 安装依赖..."
  pip install -q -r scripts/requirements.txt
}

exec python3 scripts/app.py
