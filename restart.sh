#!/bin/bash
# 重启视频分发工具服务

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "正在重启服务..."
echo ""

# 停止服务
"$SCRIPT_DIR/stop.sh"

# 等待端口释放
sleep 2

# 启动服务
"$SCRIPT_DIR/start.sh"
