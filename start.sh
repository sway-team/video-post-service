#!/bin/bash
# 启动视频分发工具服务

APP_DIR="/workspace/projects"
LOG_DIR="/app/work/logs/bypass"
LOG_FILE="$LOG_DIR/app.log"
PID_FILE="$APP_DIR/.app.pid"
PORT=5078

# 创建日志目录
mkdir -p "$LOG_DIR"

# 检查服务是否已运行
if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null 2>&1; then
        echo "服务已在运行中 (PID: $PID)"
        echo "如需重启，请先运行 ./stop.sh"
        exit 1
    else
        rm -f "$PID_FILE"
    fi
fi

# 检查端口是否被占用
if ss -tuln 2>/dev/null | grep -q ":$PORT "; then
    echo "端口 $PORT 已被占用"
    echo "请先停止占用端口的进程"
    exit 1
fi

# 启动服务
cd "$APP_DIR"
echo "正在启动服务..."
nohup python app.py > "$LOG_FILE" 2>&1 &
PID=$!

# 等待服务启动
sleep 3

# 检查服务是否启动成功
if ps -p "$PID" > /dev/null 2>&1; then
    echo "$PID" > "$PID_FILE"
    echo "服务启动成功!"
    echo "  PID: $PID"
    echo "  端口: $PORT"
    echo "  日志: $LOG_FILE"
    echo ""
    echo "访问地址: http://localhost:$PORT"
else
    echo "服务启动失败，请查看日志: $LOG_FILE"
    exit 1
fi
