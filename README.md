# 视频分发工具

## 项目定位

**Chrome 插件 + 管理后台** 的视频分发解决方案。

### 核心原则
- **后端只做「存储 + 管理 + 生成编排」**：不直接调用平台分发 API
- **前端（插件）做「实际操作」**：在浏览器中执行分发和数据采集
- **数据由插件回传**：发布结果和统计数据通过插件同步到后台

### 当前生产流水线
```
文本素材 / 主题 → AI 文案 → 结构化剧本 → 角色配音 → 网页模板 Canvas 动画预览
```

- 文本、图片、音频、视频模型都可在后台按分类选择默认模型；请求传 `model_id` 时优先使用指定模型。
- 文本和剧本走 OpenAI 兼容 LLM，可接 Ollama / LM Studio / 其他本地兼容服务。
- 剧本库支持人工新建、人工编辑，也支持 AI 生成；AI 生成只是其中一个入口，不是新建剧本的唯一方式。
- 音频支持 OpenAI 兼容 TTS、本机 edge-tts，以及本机 Qwen3-TTS MLX 模型；Qwen 音色可在「音色管理」里用文字描述设计，或上传参考音频克隆，并调整情绪、强度和语速。
- 本地 `skills/audio-tts` Skill 通过 CLI 调用现有 TTS 服务并输出本地音频文件，可供其他 Agent 调用；后续如需标准 MCP 工具，可在 MCP 层包装同一脚本。
- 视频当前不接外部视频模型，默认生成本地网页模板 + Canvas 动画工程和浏览器预览；MP4 渲染、自动分发和其他平台适配器是后续阶段。

## 架构说明

```
┌─────────────────────────────────────────────────────────────┐
│                      系统架构                                │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  【后端服务 - Flask】                                        │
│  ├── 用户管理（登录、注册）                                  │
│  ├── 视频存储（上传、管理）                                  │
│  ├── 任务管理（创建、状态追踪）                              │
│  ├── 数据接收（插件回传的发布结果和统计数据）                │
│  └── 分发服务接口（预留，需配置第三方服务）                  │
│                                                             │
│  【Chrome 插件】                                             │
│  ├── 检测平台发布页面（抖音/小红书/B站/微博/视频号）         │
│  ├── 自动填充标题、描述、标签                                │
│  ├── 视频文件上传（自动添加到上传队列）                      │
│  ├── 监听发布结果（成功/失败）                               │
│  └── 回传数据到后端                                         │
│                                                             │
│  【管理后台】                                                │
│  ├── 视频管理（上传、编辑、删除）                            │
│  ├── 任务创建和管理                                          │
│  ├── 平台状态显示（来自插件同步）                            │
│  └── 数据统计展示（来自插件回传）                            │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Chrome 插件功能

### 支持平台
| 平台 | 发布页 URL | 功能支持 |
|------|------------|----------|
| 抖音 | creator.douyin.com | 标题、描述、视频上传、发布监听 |
| 小红书 | creator.xiaohongshu.com | 标题、描述、话题标签、视频上传、发布监听 |
| B站 | member.bilibili.com | 标题、简介、标签、视频上传、发布监听 |
| 微博 | media.weibo.com | 正文、视频上传、发布监听 |
| 视频号 | channels.weixin.qq.com | 标题、描述、视频上传、发布监听 |

### 核心功能

#### 1. 自动填充
- 自动识别平台发布页面的表单元素
- 兼容 React/Vue 等框架的输入控件
- 支持标题、描述、标签的自动填写

#### 2. 视频上传
- 支持从本地选择视频文件（最大 500MB）
- 自动将视频添加到平台上传队列
- 支持拖拽上传

#### 3. 发布监听
- 自动监听发布按钮点击
- 检测发布成功/失败状态
- 自动回传发布结果到后端

#### 4. 数据同步
- 任务状态实时同步
- 发布结果自动回传
- 账号登录状态上报

## 用户使用流程

### 1. 安装 Chrome 插件
```
1. 下载 chrome-extension 目录
2. Chrome 浏览器 → 扩展程序 → 开启「开发者模式」
3. 点击「加载已解压的扩展程序」→ 选择 chrome-extension 目录
```

### 2. 登录管理后台
```
1. 访问管理后台地址
2. 使用手机号 + 密码/验证码登录
3. 测试账号：任意手机号，密码或验证码均为 123456
```

### 3. 上传视频
```
管理后台 → 视频库 → 上传视频
→ 支持大文件分块上传
→ 可设置标题、描述、标签
→ 可创建文件夹分类管理
```

### 4. 创建分发任务
```
管理后台 → 分发管理 → 创建分发
→ 选择要分发的视频
→ 选择目标平台
→ 填写平台特定信息（可选）
→ 创建任务
```

### 5. 使用插件执行分发
```
方式一：从插件 Popup 执行
1. 点击浏览器工具栏的插件图标
2. 点击「创建本地任务」或「从网页同步」
3. 填写视频信息和选择平台
4. 点击「分发」按钮
5. 插件自动打开平台发布页并显示任务面板

方式二：直接访问平台
1. 手动打开平台发布页面
2. 插件自动检测并显示任务面板
3. 点击「一键填写」自动填充内容
4. 手动上传视频并点击发布
5. 插件自动监听发布结果并回传
```

### 6. 查看数据统计
```
管理后台 → 数据统计
→ 查看各平台发布数据
→ 数据由插件从平台页面采集并回传
```

## 视频分发流程（video -> 多平台任务）

一个视频素材可以按平台拆成多条 `distribute_tasks` 记录，`batch_id` 用于归组同一次创建：

1. 在「分发管理」选择视频素材，勾选抖音、小红书等平台。
2. 后端调用 `POST /api/tasks/preview-copy` 生成平台保守版标题、正文和话题。
3. 确认后调用 `POST /api/tasks`，一次创建多条待执行任务。
4. 点击任务上的「自动发布」会启动本地 Playwright Worker：打开有头 Chrome、上传视频、填充标题正文和话题、尝试设置封面并提交。
5. 首次使用时在弹出的浏览器里完成扫码/验证码；登录态按平台保存在 `instance/browser-profiles/<platform>/`，后续复用。
6. Worker 提交后回传 `submitted`（平台审核中/等待作品链接）；若拿到作品 ID 或链接则记录到任务。人工发布仍可点「手动发布」打开创作者后台。

> 说明：本地 RPA 是浏览器自动化，不是抖音/小红书官方发布 API。平台页面改版、风控、验证码或审核策略变化都可能导致中断；遇到登录/验证码时 Worker 会等待人工处理，不会绕过平台安全校验。只有存在可读取的 MP4/MOV 成片时才能创建发布任务；网页 Canvas 动画工程需要先导出为视频文件。

## 本地浏览器发布器

发布器由 `publisher/` 包实现，可独立运行，也可由 Flask API 或 MCP Server 拉起：

```bash
# 扫描待执行任务并自动发布
VIDEO_POST_API_BASE=http://127.0.0.1:5078 \
VIDEO_POST_USER_ID=2 \
/opt/anaconda3/bin/python -m publisher.worker --limit 1

# 只填充、不点击最终发布
/opt/anaconda3/bin/python -m publisher.worker --task-ids 1,2 --dry-run

# 只执行抖音
/opt/anaconda3/bin/python -m publisher.worker --platform douyin --limit 1
```

常用环境变量：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `VIDEO_POST_API_BASE` | Flask API 地址 | `http://127.0.0.1:5000` |
| `VIDEO_POST_USER_ID` | 本地单机自动签发 JWT 的用户 ID | 空 |
| `VIDEO_POST_API_TOKEN` | 已有的 Bearer Token；优先于 `USER_ID` | 空 |
| `VIDEO_POST_LOGIN_WAIT` | 等待扫码/验证码秒数 | `300` |
| `VIDEO_POST_UPLOAD_WAIT` | 等待上传/转码秒数 | `240` |
| `VIDEO_POST_AUTO_SUBMIT` | 是否自动点击发布 | `true` |
| `VIDEO_POST_BROWSER_CHANNEL` | `chrome` 或 `chromium` | `chrome` |
| `VIDEO_POST_HEADLESS` | 是否无头运行；首次登录建议 `false` | `false` |

运行日志和失败截图分别写入 `instance/publisher-logs/`、`instance/publisher-screenshots/`，运行元数据写入 `instance/publisher-runs/`。

## MCP Server

项目内置零第三方 SDK 依赖的 stdio MCP Server：`mcp_server.py`。它把视频查询、文案预览、批次创建、任务查询、重试和本地发布器启动/状态查询暴露为 MCP 工具。

示例配置见 `mcp-config.example.json`：

```json
{
  "mcpServers": {
    "video-post-service": {
      "command": "/opt/anaconda3/bin/python",
      "args": ["/Users/chenjian11/Sites/video-post-service/mcp_server.py"],
      "env": {
        "VIDEO_POST_API_BASE": "http://127.0.0.1:5078",
        "VIDEO_POST_USER_ID": "2",
        "VIDEO_POST_AUTO_SUBMIT": "true"
      }
    }
  }
}
```

对话中可直接要求：“列出素材库里的视频”“给视频 8 生成抖音和小红书文案”“创建分发任务”“启动自动发布并查看日志”。

## API 接口说明

### 分发任务接口 `/api/tasks`

| 接口 | 方法 | 说明 |
|------|------|------|
| `/platforms` | GET | 获取支持的平台和发布页 |
| `/preview-copy` | POST | 按视频和平台预览文案，不创建任务 |
| `/tasks` | GET/POST | 列表/创建多平台分发任务 |
| `/tasks/<id>` | GET/PUT/DELETE | 查看、修改、取消任务 |
| `/tasks/<id>/claim` | POST | 浏览器或插件认领任务 |
| `/tasks/<id>/publish-kit` | GET | 获取发布页、文件地址和文案 |
| `/tasks/<id>/report` | POST | 回传单条任务结果 |
| `/tasks/<id>/retry` | POST | 重试失败或已取消任务 |
| `/stats` | GET | 按状态和平台统计 |

### 插件接口 `/api/plugin`（新增）
| 接口 | 方法 | 说明 |
|------|------|------|
| `/task/report` | POST | 回传任务执行结果 |
| `/video/sync` | POST | 同步平台视频数据 |
| `/account/sync` | POST | 上报账号登录状态 |
| `/tasks/sync` | GET | 获取待执行任务列表 |

### 本地发布器接口 `/api/publisher`
| 接口 | 方法 | 说明 |
|------|------|------|
| `/start` | POST | 启动本地浏览器 Worker，可传 `task_ids/platform/limit/auto_submit/dry_run` |
| `/runs` | GET | 获取最近的 Worker 运行记录 |
| `/runs/<run_id>` | GET | 获取单次运行状态、结果和日志尾部 |
| `/runs/<run_id>/stop` | POST | 停止指定 Worker 进程组 |

### 请求示例

#### 回传任务结果
```json
POST /api/plugin/task/report
Authorization: Bearer <token>
{
  "task_id": "123",
  "status": "success",
  "item_id": "video_123",
  "platform_video_url": "https://...",
  "published_at": "2024-01-01T12:00:00Z"
}
```

#### 同步视频数据
```json
POST /api/plugin/video/sync
Authorization: Bearer <token>
{
  "platform": "douyin",
  "videos": [
    {
      "item_id": "video_123",
      "title": "视频标题",
      "cover_url": "https://...",
      "play_count": 1000,
      "like_count": 100
    }
  ]
}
```

#### 上报账号状态
```json
POST /api/plugin/account/sync
Authorization: Bearer <token>
{
  "platform": "douyin",
  "account_name": "用户名",
  "account_id": "user_123"
}
```

## 生成接口说明

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/generate/config | 查看文本、图片、音频、视频能力和默认模型状态 |
| POST | /api/generate/text | 生成文案并可写入文本素材库 |
| POST | /api/generate/image | 通过 ComfyUI 异步生成图片 |
| POST | /api/generate/audio | 合成语音并保存到音频素材库 |
| POST | /api/generate/video | 根据剧本 ID 或文本生成网页模板 Canvas 动画工程 |
| GET | /api/generate/video/:id/preview | 打开 Canvas 动画预览页 |

## 注意事项

1. **平台登录**：需要通过 Chrome 插件在浏览器中登录各平台
2. **数据同步**：发布数据和统计数据由插件采集并回传
3. **自动分发**：需要配置第三方分发服务，否则只能通过插件手动执行
4. **视频上传**：大文件上传可能需要较长时间，请耐心等待
5. **平台兼容**：各平台页面结构可能变化，如有问题请及时反馈

## 更新日志

### v1.1.0
- 新增视频文件上传功能
- 新增发布结果监听
- 新增数据回传到后端
- 新增账号状态检测
- 优化 UI 面板样式
- 支持所有主流平台
