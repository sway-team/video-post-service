# 配置说明

本项目使用 `.env` 文件管理所有配置参数，支持灵活的环境配置。

## 环境变量配置

### 1. 创建配置文件

```bash
# 复制模板文件
cp .env.example .env

# 编辑配置文件
vim .env
```

### 2. 配置项说明

#### Flask 应用配置
- `SECRET_KEY`: Flask 应用密钥
- `DATABASE_URL`: 数据库连接字符串
- `SQLALCHEMY_TRACK_MODIFICATIONS`: 是否跟踪数据库修改
- `MAX_CONTENT_LENGTH`: 最大上传文件大小（字节）

#### Flask 运行配置
- `FLASK_HOST`: 监听主机地址
- `FLASK_PORT`: 监听端口
- `FLASK_DEBUG`: 是否开启调试模式

#### OSS 配置
- `OSS_ENABLED`: 是否启用 OSS 存储
- `OSS_REGION`: OSS 区域
- `OSS_ACCESS_KEY_ID`: OSS 访问密钥 ID
- `OSS_ACCESS_KEY_SECRET`: OSS 访问密钥 Secret
- `OSS_BUCKET`: OSS 存储桶名称
- `OSS_PREFIX`: OSS 存储前缀
- `OSS_CUSTOM_DOMAIN`: OSS 自定义域名

#### API 配置
- `API_BASE_URL`: API 基础 URL
- `API_PREFIX`: API 路径前缀
- `BASE_URL`: 前端基础 URL

#### 日志配置
- `LOG_LEVEL`: 日志级别
- `LOG_FORMAT`: 日志格式

#### 上传配置
- `UPLOAD_FOLDER`: 上传文件夹
- `ALLOWED_EXTENSIONS`: 允许的文件扩展名
- `MAX_CONTENT_LENGTH_MB`: 最大上传文件大小（MB）
## 部署配置

### 1. 使用部署脚本

```bash
# 运行部署脚本
./scripts/deploy.sh
```

### 2. 手动部署

```bash
# 安装依赖
pip install -r requirements.txt

# 构建 Chrome 扩展配置
node scripts/build-extension-config.js

# 初始化数据库
python -c "from app import app, db; app.app_context().push(); db.create_all()"

# 启动应用
python app.py
```

## Chrome 扩展配置

Chrome 扩展的配置通过 `chrome-extension/config.js` 文件管理，在部署时会自动替换为环境变量中的值。

### 配置文件结构

```javascript
const CONFIG = {
  API_BASE_URL: 'http://localhost:5078/api',
  ADMIN_URL: 'http://localhost:5078',
  PLATFORMS: {
    // 平台配置...
  }
};
```

## 安全注意事项

1. **不要提交 `.env` 文件到版本控制系统**
2. **生产环境中使用强密钥**
3. **定期更换 OSS 访问密钥**
4. **限制 API 访问权限**

## 环境变量优先级

1. `.env` 文件中的环境变量
2. 系统环境变量
3. 代码中的默认值

## 调试配置

开发环境可以设置：
```bash
FLASK_DEBUG=True
LOG_LEVEL=DEBUG
```
