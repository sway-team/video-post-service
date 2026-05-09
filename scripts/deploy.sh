#!/bin/bash

# 部署脚本
# 用于在部署时自动配置环境和构建扩展

echo "开始部署视频分发工具..."

# 检查环境变量文件
if [ ! -f .env ]; then
    echo "错误: .env 文件不存在，请先创建 .env 文件"
    echo "可以复制 .env.example 文件作为模板"
    exit 1
fi

# 加载环境变量
source .env

# 构建 Chrome 扩展配置
echo "构建 Chrome 扩展配置..."
node scripts/build-extension-config.js

# 创建必要的目录
mkdir -p uploads
mkdir -p instance

# 设置文件权限
chmod +x scripts/deploy.sh
chmod +x scripts/build-extension-config.js

# 安装依赖
echo "安装 Python 依赖..."
pip install -r requirements.txt

# 初始化数据库
echo "初始化数据库..."
python -c "from app import app, db; app.app_context().push(); db.create_all()"

echo "部署完成！"
echo "启动命令: python app.py"
echo "访问地址: http://localhost:5000"
