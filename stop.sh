#!/bin/bash
# 停止视频分发工具服务

APP_DIR="/workspace/projects"
PID_FILE="$APP_DIR/.app.pid"
PORT=5078

# 检查 PID 文件是否存在
if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    
    if ps -p "$PID" > /dev/null 2>&1; then
        echo "正在停止服务 (PID: $PID)..."
        kill "$PID" 2>/dev/null
        
        # 等待进程结束
        for i in {1..10}; do
            if ! ps -p "$PID" > /dev/null 2>&1; then
                break
            fi
            sleep 1
        done
        
        # 如果进程还在，强制杀死
        if ps -p "$PID" > /dev/null 2>&1; then
            echo "强制停止服务..."
            kill -9 "$PID" 2>/dev/null
        fi
        
        rm -f "$PID_FILE"
        echo "服务已停止"
    else
        echo "PID 文件存在但进程已不存在，清理 PID 文件"
        rm -f "$PID_FILE"
    fi
fi

# 检查端口是否还有进程
PORT_PID=$(ss -lptn "sport = :$PORT" 2>/dev/null | grep -oP 'pid=\K[0-9]+' | head -1)

if [ -n "$PORT_PID" ]; then
    echo "发现端口 $PORT 上有进程 (PID: $PORT_PID)，正在停止..."
    kill "$PORT_PID" 2>/dev/null
    sleep 2
    
    if ps -p "$PORT_PID" > /dev/null 2>&1; then
        kill -9 "$PORT_PID" 2>/dev/null
    fi
    
    echo "进程已停止"
else
    echo "服务未运行"
fi

exit 0
