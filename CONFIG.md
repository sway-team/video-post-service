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

#### 统一生成服务配置
统一入口 `/api/generate`，把「文案 / 图片 / 音频 / 视频」四类生成能力收敛到同一套任务模型（`generation_tasks` 表）。模型选择优先级：请求里的 `model_id` → 该分类在后台设置的默认模型 → 环境变量内置默认值。

- `COMFY_BASE_URL`: ComfyUI 地址，默认 `http://127.0.0.1:8188`
- `COMFY_IMAGE_WORKFLOW`: 图片工作流（API 格式 JSON），默认 `workflows/flux_txt2img.json`
- `COMFY_TIMEOUT`: 单个 ComfyUI 任务超时（秒），默认 900
- `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`: 文案和剧本生成所用 OpenAI 兼容接口，默认指向本地 Ollama；模型名必须是服务端已加载的模型
- `TTS_BASE_URL` / `TTS_API_KEY` / `TTS_MODEL` / `TTS_VOICE`: OpenAI 兼容 TTS 接口；`TTS_BASE_URL` 留空且本机安装 `edge-tts` 时，自动回退到本机 edge-tts 中文音色
- Qwen3-TTS 本机模型：`QWEN_TTS_MODELS_DIR` 指定模型目录（默认 `models/qwen3-tts`，兜底读取旧 QwenVoice `models` 目录）；`QWEN_TTS_PYTHON` 指定带 MLX 运行时的 Python；`QWEN_TTS_PORT` 是本地 sidecar 端口，默认 5082
- 视频：当前不调用外部视频模型，默认走本地 `webtemplate` 供应商，生成网页模板 + Canvas 动画工程和浏览器预览；MP4 渲染后续接入

> 说明：这里的 Qwen3-TTS 是 1.7B MLX 语音合成模型，不是文本 LLM。项目通过独立 sidecar 调用本机 MLX 运行时，不启动 QwenVoice 桌面 App；音色分 `design`（文字描述设计）、`clone`（参考音频克隆）、`custom`（已注册音色）三类。若要接入 IndexTTS / CosyVoice / GPT-SoVITS / Kokoro 等，仍可使用兼容 `/audio/speech` 的 OpenAI TTS 服务。

> 生成文件存储：OSS 可用时上传云端；未配置/上传失败时自动回退到本地 `uploads/<user_id>/<media_type>/` 目录，并通过 `/api/medias/:id/file` 读取，本地开箱即用无需 OSS 密钥。

##### 接口一览

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/generate/config | 探测文本、图片、音频、视频能力和默认模型状态 |
| POST | /api/generate/text | 文案生成（同步，可写入文本素材库） |
| POST | /api/generate/image | 图片生成（异步任务，ComfyUI） |
| POST | /api/generate/audio | 文本转语音（同步，OpenAI 兼容 TTS、edge-tts 或本机 Qwen3-TTS，落素材库） |
| GET | /api/scripts/voices/models | 本机 Qwen3-TTS 模型目录、运行时和 sidecar 状态 |
| POST | /api/scripts/voices/design | 用文字描述创建 Qwen 设计音色 |
| POST | /api/scripts/voices/clone | 上传参考音频创建 Qwen 克隆音色 |
| POST | /api/scripts/voices/:voice_id/preview | 试听音色，支持情绪、情绪强度、语速参数 |
| DELETE | /api/scripts/voices/:voice_id | 删除自建音色（系统预设不可删除） |
| POST | /api/generate/video | 根据剧本 ID 或文本生成网页模板 Canvas 动画工程 |
| GET | /api/generate/video/:id/preview | 查看视频动画的 Canvas 浏览器预览页 |
| GET | /api/generate/tasks | 生成任务列表 |
| GET | /api/generate/tasks/:id | 任务详情（含进度） |
| POST | /api/generate/tasks/:id/retry | 重试失败的图片任务 |
| DELETE | /api/generate/tasks/:id | 删除任务记录 |

##### 更换图片模型 / 工作流

在 ComfyUI 中搭好工作流后「导出 → Save (API Format)」保存为 JSON，放到 `workflows/` 下，再把 `COMFY_IMAGE_WORKFLOW` 指过去即可。服务会自动注入这些参数：`prompt`、`negative_prompt`、`width`、`height`、`batch_size`、`seed`、`steps`、`cfg`、`guidance`、`filename_prefix` 以及 `unet_name`、`vae_name`。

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
