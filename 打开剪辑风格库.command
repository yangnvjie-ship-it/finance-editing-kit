#!/bin/zsh
# 双击即可随时启动并打开「剪辑风格库工作台」（支持上传、编辑、移入 _回收站 与一键还原）

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVER_SCRIPT="${ROOT_DIR}/风格库/server.py"
PORT=8791
URL="http://127.0.0.1:${PORT}/%E9%A3%8E%E6%A0%BC%E5%BA%93/index.html"
HEALTH_URL="http://127.0.0.1:${PORT}/api/health"

# 检查是否已运行新版风格库管理服务；若端口上是旧版静态 http.server，则自动切换升级
if ! curl -sf "${HEALTH_URL}" 2>/dev/null | grep -q "style-hub-api"; then
  OLD_PIDS=$(lsof -tiTCP:${PORT} -sTCP:LISTEN 2>/dev/null)
  if [ -n "${OLD_PIDS}" ]; then
    echo "检测到端口 ${PORT} 上运行着旧版静态服务，正在无缝升级为支持上传/删除的管理服务..."
    kill ${OLD_PIDS} 2>/dev/null || true
    sleep 0.5
  fi
  nohup python3 "${SERVER_SCRIPT}" --host 127.0.0.1 --port ${PORT} --root "${ROOT_DIR}" >/tmp/jianji_style_hub_${PORT}.log 2>&1 &
  sleep 0.7
fi

open "${URL}"
echo "剪辑风格库工作台已打开：${URL}"
