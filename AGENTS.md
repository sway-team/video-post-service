# 视频分发工具 - 项目架构文档

## 1. 项目概述

视频分发工具是一个 Chrome 插件 + 管理后台的解决方案，支持国内主流视频平台（视频号、抖音、小红书、B站、微博）的批量分发、任务管控和数据统计。

### 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 前端框架 | 原生 JS + jQuery | 轻量级，无构建依赖 |
| 模板引擎 | art-template | 高性能模板渲染 |
| CSS | Tailwind CSS (CDN) | 原子化 CSS |
| UI 框架 | AppManager + 自定义组件 | 页面管理和组件化 |
| 后端框架 | Flask (Python) | 轻量级 Web 框架 |
| ORM | SQLAlchemy | 数据库抽象 |
| 认证 | JWT | 无状态认证 |
| 存储 | SQLite + 阿里云 OSS | 本地/云端混合存储 |

## 2. 项目目录结构

```
D:\Sites\video-post-service\
├── app.py                     # Flask 应用入口（蓝图注册、页面路由、建表 + 补列）
├── models.py                  # 所有 SQLAlchemy 模型（User/TokenLog/MembershipOrder/Media/...）
├── requirements.txt
├── CONFIG.md / .env.example   # 生成服务、账号、计费的环境变量说明
│
├── routes/                    # API 路由层（每个文件一个蓝图，统一挂 /api/<name>）
│   ├── auth.py                # 注册/登录/当前用户/改密码 + require_login/require_admin 装饰器
│   ├── admin.py               # 管理端：用户、额度、会员、流水、平台概览
│   ├── appdata.py             # 页面配置（AppManager 的 dataSource）
│   ├── medias.py              # 素材（含文件夹、上传、文件读取）
│   ├── text_medias.py         # 文本素材（含文件夹）
│   ├── scripts.py             # 剧本、角色、配音、音频任务
│   ├── generate.py            # 统一生成入口：文案/图片/音频/网页模板视频，按默认模型或 model_id 选模型
│   ├── models.py              # 模型配置（ModelConfig CRUD + 供应商目录/测试连接/下拉选项）
│   ├── tasks.py               # 分发任务
│   ├── plugin.py              # 浏览器插件对接
│   ├── publisher.py           # 本地 Playwright Worker 进程管理
│   ├── stats.py               # 数据统计
│   └── database.py            # 运维：表结构、SQL 查询、备份/清空/删表
│
├── services/                  # 服务层（不依赖 HTTP）
│   ├── __init__.py            # json_ret(code, msg, data) + error_text 错误码表
│   ├── quota.py               # token 计费：consume/grant/refund/summary
│   ├── text_generator.py      # 文案生成（OpenAI 兼容 LLM）
│   ├── script_generator.py    # 剧本生成（LLM）
│   ├── comfy_client.py        # ComfyUI 客户端（图片/视频工作流）
│   ├── model_providers.py     # 模型供应商目录（云端/本地 edge-tts/Qwen3-TTS/网页模板）+ 连接测试
│   ├── model_choice.py        # 模型选择：model_id → 分类默认模型 → 环境变量默认值
│   ├── media_store.py         # 生成素材统一落库：OSS 上传或本地 uploads 回退
│   ├── audio_generator.py      # OpenAI 兼容 TTS、edge-tts 或本机 Qwen3-TTS 音频生成
│   ├── qwen_tts.py            # Qwen3-TTS sidecar 客户端与模型状态探测
│   ├── qwen_tts_sidecar.py    # 独立 MLX 语音合成进程，避免 Flask 环境直接依赖 mlx
│   ├── video_template.py      # 剧本段落转 Canvas 动画工程 JSON + 预览 HTML
│   ├── tts_service.py / voice_profiles.py
│
├── utils/                     # 通用工具
│   ├── __init__.py            # dump_json_list / load_json_list（JSON 字段收发）
│   ├── crud.py                # 通用 CRUDBlueprint（text_medias / medias 及其文件夹已接入）
│   ├── schema.py              # 启动时给老表补列（幂等 ALTER TABLE）
│   ├── database.py            # 备份/导出 SQL
│   └── oss.py                 # 阿里云 OSS
│
├── static/
│   ├── app/                   # 页面骨架（每页一个 html）
│   │   ├── dashboard.html / medias.html / texts.html
│   │   ├── scripts.html / voices.html / script-detail.html / distribute.html
│   │   ├── users.html         # 管理端：用户与额度
│   │   ├── settings.html      # 模型设置（文本/图片/音频/视频四类）
│   │   ├── database.html      # 管理端：数据库运维
│   │   └── login.html / register.html / index.html
│   ├── template/<page>/       # 组件片段（每个组件 <style> + <template>）
│   ├── js/pages/<page>.js     # 页面脚本
│   ├── js/comp/               # jquery / art-template / appmanager / common.js
│   └── css/
│
├── uploads/                   # 上传文件
├── instance/                  # SQLite 库（video_distribute.db，含 .bak-* 备份）
├── publisher/                 # 本地 Playwright 发布器：API 客户端、平台适配、Worker、进程管理
├── mcp_server.py              # 零依赖 stdio MCP Server，暴露视频/文案/任务/发布器工具
├── tests/
└── chrome-extension/          # 浏览器插件
```

## 3. 架构分层

### 3.1 后端架构 (Flask)

```
┌─────────────────────────────────────────────────────────┐
│                    API Routes (routes/)                 │
│  auth.py | medias.py | tasks.py | platforms.py | stats  │
└─────────────────────┬───────────────────────────────────┘
                      │ 调用
┌─────────────────────▼───────────────────────────────────┐
│                   Service Layer                         │
└─────────────────────┬───────────────────────────────────┘
                      │ 调用
┌─────────────────────▼───────────────────────────────────┐
│                   Model Layer                           │
│                   (models.py)                           │
│     User | Media | MediaFolder | Task | PlatformAccount │
└─────────────────────┬───────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────┐
│                Data Access Layer                        │
│                   (SQLAlchemy)                          │
└─────────────────────┬───────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────┐
│                  Database (SQLite)                      │
└─────────────────────────────────────────────────────────┘
```

### 3.2 前端架构

```
┌─────────────────────────────────────────────────────────┐
│                      Pages                              │
│   dashboard.html | medias.html | distribute.html | texts│
└─────────────────────┬───────────────────────────────────┘
                      │ 引入
┌─────────────────────▼───────────────────────────────────┐
│                   Page Scripts                          │
│         (static/js/pages/*.js)                          │
│    页面初始化 | 事件绑定 | 业务逻辑 | 状态管理                │
└─────────────────────┬───────────────────────────────────┘
                      │ 依赖
┌─────────────────────▼───────────────────────────────────┐
│                   AppManager                            │
│           (jquery.appmanager.js)                        │
│    页面管理 | 路由 | 模板渲染 | 网络请求                     │
└─────────────────────┬───────────────────────────────────┘
```

## 4. 核心模块说明

### 4.1 后端模块

#### routes/auth.py
- `POST /api/auth/register` - 用户注册
- `POST /api/auth/login` - 用户登录
- `POST /api/auth/logout` - 用户登出
- `GET /api/auth/me` - 获取当前用户信息
- JWT Token 生成与验证

#### routes/medias.py
- 素材 CRUD 操作
- 文件上传到 OSS
- 文件夹管理
- 素材搜索与分页
- 素材移动到文件夹

#### routes/tasks.py
- 分发任务管理
- 任务状态跟踪
- 批量任务执行
- 状态包含 `pending/processing/submitted/success/failed/cancelled`；`submitted` 表示平台已受理但仍在审核或未回传作品链接

#### routes/publisher.py + publisher/
- `/api/publisher/start` 启动本地 Playwright Worker；`/runs` 查看进程和日志
- Worker 用 `instance/browser-profiles/<platform>/` 保存登录态，扫码/验证码由人工完成
- 平台选择器集中在 `publisher/platforms.py`；页面改版时优先更新该文件和失败截图
- 这是浏览器 RPA，不是官方发布 API；不得绕过验证码、风控或平台安全校验

#### mcp_server.py
- stdio JSON-RPC MCP Server，无第三方 SDK 依赖
- 工具覆盖视频列表、文案预览、批次创建、任务查询/重试、发布器启动/状态/停止

#### routes/stats.py
- 统计数据聚合
- 趋势分析

### 4.2 前端模块

#### jquery.appmanager.js (核心框架)
页面管理框架，包含完整的工具函数库：

**核心类**：
- **AppManager** - 主应用类，管理页面生命周期，继承多个类方法
    - **DialogManager** - 对话框管理（modal/confirm/alert/tip）
    - **FormManager** - 表单管理（getFormData/setFormData）
    - **NetManager** - 网络请求（get/post/upload/batch）
    - **Timer** - 定时器工具（countdown/format）
- **AppElement** - 页面元素组件


### 4.3 数据模型

详见 `models.py`，主要模型：

| 模型 | 说明 |
|------|------|
| User | 用户信息 |
| Media | 素材（视频/图片/音频） |
| MediaFolder | 素材文件夹 |
| PlatformAccount | 平台账号 |
| DistributeTask | 分发任务 |
| TaskLog | 任务日志 |
| VideoStats | 视频统计数据 |
| VideoFolder | 视频文件夹（兼容旧版） |
| Draft | 草稿 |

## 5. API 规范

### 5.1 统一响应格式

所有 API 响应遵循统一格式：

```json
// 成功响应
{
    "code": 0,
    "msg": "操作成功",
    "data": { ... }
}

// 分页响应
{
    "code": 0,
    "msg": "获取成功",
    "data": [...],
    "p": 1,
    "size": 20,
    "total": 100
}

// 错误响应
{
    "code": -1,
    "msg": "错误描述"
}
```

### 5.2 认证方式

API 使用 Bearer Token 认证：
```
Authorization: Bearer <token>
```

### 5.3 常用 API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/medias | 获取素材列表 |
| POST | /api/medias | 创建素材 |
| GET | /api/medias/:id | 获取素材详情 |
| PUT | /api/medias/:id | 更新素材 |
| DELETE | /api/medias/:id | 删除素材 |
| POST | /api/medias/upload | 上传素材文件 |
| POST | /api/medias/move | 移动素材到文件夹 |
| GET | /api/medias/folders | 获取文件夹列表 |
| POST | /api/medias/folders | 创建文件夹 |
| GET | /api/tasks | 获取任务列表 |
| POST | /api/tasks | 创建任务 |

## 6. 开发指南

### 6.1 新增 API 端点

1. 在 `routes/` 目录修改对应蓝图文件（新领域就新建一个文件并在 `app.py` 注册）
2. 用 `services.json_ret(code, msg, data)` 返回，统一结构 `{code, data, msg}`；错误码表在 `services/__init__.py::error_text`
3. 需要登录用 `@require_login`，需要管理员用 `@require_admin`（都在 `routes/auth.py`），从 `request.current_user` 取用户；**不要再手写 `user = get_current_user(); if not user: return json_ret(13)`**
4. 会消耗算力/生成内容的接口，先 `services.quota.consume()` 扣额度，失败 `quota.refund()`
5. JSON 字段（如 `tags`）用 `utils.dump_json_list(payload)` 入库，读出来靠模型的 `to_dict()` 解析

**纯字段直通表优先用通用 CRUD**（`utils/crud.py::CRUDBlueprint`），一行配置就得到 list/get/create/update/delete：

```python
from utils.crud import CRUDBlueprint, CRUDAbort

# 有 user_id 列会自动按当前用户隔离；列表默认按 updated_at/created_at 倒序
tags_bp = CRUDBlueprint(
    'tags', __name__,
    model=Tag,
    search_fields=['name'],          # keyword 模糊搜索
    filter_fields=['status'],        # 精确过滤
    int_filter_fields=['folder_id'], # 数字型过滤
    required_fields=['name'],        # 创建必填校验
    wrap_key='tag',                  # 单条返回 {tag: {...}}；不加则直接返回对象
    default_values={'status': 'draft'},
    order_by=Tag.sort_order,
)

@tags_bp.hook('before_create')
def prepare(data, user):
    if bad(data):
        raise CRUDAbort(1, '参数不合法')
    return data
```

钩子：`before_list(query, user)` / `before_create(data, user)` / `before_update(data, record, user)` / `before_delete(record, user)` / `after_get|after_create|after_update(payload, record|payload, user)` / `after_list(data, user)`；`list_mode='all'` + `list_wrap_key='folders'` 用于不分页的从属资源（参考素材/文本文件夹）。状态流转、外部服务调用、批量语义接口继续写专用路由。

示例：

```python
from flask import request
from models import Media
from routes.auth import require_login
from services import json_ret

@media_bp.route('/<int:media_id>', methods=['GET'])
@require_login
def get_media(media_id):
    media = Media.query.filter_by(id=media_id, user_id=request.current_user.id).first()
    if not media:
        return json_ret(19)
    return json_ret(0, '获取成功', media.to_dict())
```

### 6.2 新增前端页面

1. 在 `static/app/` 创建页面骨架（组件用自定义标签 + `class="app_element"` + `data-path="<page>"` + `data-id="<comp>"`）
2. 在 `static/template/<page>/` 创建组件片段，文件名 = 标签名
3. 在 `static/js/pages/` 创建页面脚本
4. 到 `routes/appdata.py` 的 `pages` 字典里登记页面（含首屏占位数据）

```html
<!-- static/app/newpage.html -->
<body>
    <sidebar class="app_element"></sidebar>
    <main class="main-content">
        <header class="app_element" data-init-data="header"></header>
        <div class="page-content">
            <newpage-list data-id="newpage-list" class="app_element" data-path="newpage"></newpage-list>
        </div>
    </main>
    <script src="/static/js/comp/jquery-3.7.1.min.js"></script>
    <script src="/static/js/comp/art-template-web-4.13.2.js"></script>
    <script src="/static/js/comp/jquery.appmanager.js"></script>
    <script src="/static/js/comp/common.js"></script>
    <script src="/static/js/pages/newpage.js"></script>
</body>
```

### 6.3 使用 API 客户端

```javascript
// static/js/pages/newpage.js
$(function() {
    async function init() {
        await window.app.start();
        var res = await window.app.get('/medias', { p: 1, size: 20 });
        // 注意：提示一律用 window.app.ui.success/error，不要用原生 alert
        if (res.code !== 0) { window.app.ui.error(res.msg); return; }
        window.app.reloadById('newpage-list', { items: res.data });
    }
    init();
});

// 确认弹窗统一用 AppManager.confirm（返回 Promise<boolean>），不要用原生 confirm：
// const ok = await AppManager.confirm({ title: '删除', content: '确定删除吗？' });
// if (ok) doDelete(id);

// 弹窗点遮罩关闭统一用 AppManager.bindOverlayClose（common.js），不要手写 click + e.target===this：
// 它要求按下/抬起都在遮罩空白处且位移 ≤8px，避免弹窗内选字、拖动、误平移时把弹窗关掉
AppManager.bindOverlayClose('#xxx-modal', closeFn);   // 不传 closeFn 默认 removeClass('show')
```

**内置弹窗的 Tailwind 依赖**：`DialogManager`（`app.alert/confirm/modal`）生成的模板写的是 Tailwind 工具类（`fixed inset-0 bg-black/80 …`），但本项目没有全量引入 Tailwind（仅 `dashboard.html` 单独加载了 JIT）。为了不让 preflight 重置影响所有页面，`static/css/appmanager-dialog.css` 只补齐弹窗用到的那些类，并限定在 `div.fixed.inset-0` 根节点内；所有 `static/app/*.html` 都已引入这个补丁。
- 改框架弹窗模板或新增弹窗结构时，同步检查这个补丁是否需要补样式；另需注意框架用的是 FontAwesome 的 `fas fa-times`，项目只有 remixicon，补丁里给了 `×` 字形兜底。
- 优先继续用项目自己的 `.modal-overlay/.modal`（`modal.css`）做页面弹窗，内置 dialog 只用于 `confirm/alert` 这类临时交互。

### 6.4 组件化开发规范

基于 AppManager 的组件化开发模式，将大型页面拆分为独立组件。

#### 6.4.1 目录结构

```
static/template/
├── sidebar.html              # 公共侧边栏
└── {page}/
    ├── header.html           # 页面头部
    ├── {section1}.html       # 内容区块1
    ├── {section2}.html       # 内容区块2
    └── {section3}.html       # 内容区块3

static/app/
└── {page}.html              # 主页面（引用组件）
```

#### 6.4.2 组件模板格式

每个组件模板包含 `<style>` 和 `<template>` 两部分：

```html
<!-- static/template/dashboard/stats.html -->
<style>
/* 组件样式 - 作用域仅限组件 */
.stats-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
}
.stat-card {
    background: #ffffff;
    border-radius: 20px;
    padding: 24px;
}
</style>
<template id="stats-template">
    <div class="stats-grid" id="stats-grid">
        {{if stats}}
            {{each stats}}
                <div class="stat-card">
                    <div class="stat-card-icon {{$value.iconClass}}">
                        <i class="{{$value.icon}}"></i>
                    </div>
                    <div class="stat-card-value">{{$value.value}}</div>
                    <div class="stat-card-label">{{$value.label}}</div>
                </div>
            {{/each}}
        {{/if}}
    </div>
</template>
```

**模板命名规范**：
- 文件名：`{section}.html`
- template id：`{section}-template`

#### 6.4.3 主页面引用组件

```html
<!-- static/app/dashboard.html -->
<sidebar class="app_element"></sidebar>
<main class="main-content">
    <header class="app_element" data-path="dashboard"></header>
    <div class="page-content">
        <stats class="app_element" data-path="dashboard"></stats>
        <recent-tasks class="app_element" data-path="dashboard"></recent-tasks>
    </div>
</main>
<script src="/static/js/comp/common.js"></script>
<script src="/static/js/pages/dashboard.js"></script>
```

#### 6.4.4 页面脚本模式

使用 `reloadById` 刷新模块，禁止手动拼接 HTML：

```javascript
// static/js/pages/dashboard.js
$(function() {
    async function init() {
        // 等待 AppManager 初始化
        await window.app.start();
        loadStats();
        loadRecentTasks();
    }

    // ✅ 正确：数据格式化 + reloadById
    function loadStats() {
        window.app.get('/stats').then(function(res) {
            var stats = res.data;
            var new_data = {
                data: [{
                    iconClass: 'red',
                    icon: 'ri-video-line',
                    value: stats.video_count,
                    label: '视频总数'
                }, {
                    iconClass: 'sand',
                    icon: 'ri-folder-image-line',
                    value: stats.media_count,
                    label: '素材总数'
                }]
            };
            app.reloadById('stats', new_data);
        });
    }

    // ✅ 正确：提取配置常量，数据格式化
    const platformConfig = {
        weixin: { name: '视频号', class: 'weixin' },
        douyin: { name: '抖音', class: 'douyin' }
    };

    function loadRecentTasks() {
        window.app.get('/tasks', { limit: 5 }).then(function(res) {
            var tasks = res.data || [];
            var formattedTasks = tasks.map(function(task) {
                var platform = platformConfig[task.platform] || { name: task.platform, class: '' };
                return {
                    id: task.id,
                    title: task.title || '未命名任务',
                    platform: platform.class,
                    platformName: platform.name
                };
            });
            app.reloadById('recent-tasks', { data: formattedTasks });
        });
    }

    init();
});
```

#### 6.4.5 组件刷新流程

```
┌─────────────────────────────────────────────────────────┐
│                    主页面 ({page}.html)                   │
│  <stats class="app_element" data-path="dashboard">       │
└─────────────────────┬───────────────────────────────────┘
                      │ AppManager 解析
┌─────────────────────▼───────────────────────────────────┐
│              jquery.appmanager.js                        │
│  1. 加载模板 → static/template/dashboard/stats.html     │
│  2. 使用 art-template 渲染初始数据                        │
│  3. 挂载到 DOM                                          │
│  4. 保存 elementData 和 element 映射                     │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│                   页面脚本 ({page}.js)                    │
│  app.get('/api/stats') → 格式化数据 → reloadById()       │
└─────────────────────────────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────┐
│              reloadById(id, newData)                     │
│  1. 获取 elementData[id] 合并 newData                   │
│  2. 重新渲染模板 → 生成 newNode                         │
│  3. parent.replaceWith(newNode) 替换 DOM                │
│  4. 销毁旧实例，创建新实例                              │
└─────────────────────────────────────────────────────────┘
```

#### 6.4.6 通用初始化 (common.js)

公共逻辑统一在 `common.js` 中处理：

```javascript
// static/js/comp/common.js
$(document).ready(function() {
    window.app = new AppManager('body', {
        host: '/',
        netHost: '/api',
        path: { tpl: '/static/template/' }
    });

    app.event('app:ready', function() {
        activateCurrentMenu();     // 激活当前菜单
        loadUserInfo();            // 加载用户信息
        initMobileMenu();          // 初始化移动端菜单
        initLogout();              // 初始化退出登录
    });
});
```

#### 6.4.7 移动端适配

```css
/* 响应式断点 */
@media (max-width: 1024px) { ... }
@media (max-width: 768px) { ... }
@media (max-width: 480px) { ... }

/* 侧边栏移动端 */
.sidebar { transform: translateX(-100%); }
.sidebar.open { transform: translateX(0); }
.sidebar-overlay { display: none; }
.sidebar-overlay.active { display: block; }
```

### 6.5 页面拆分示例

#### texts.html (文本库) 拆分

```
static/template/texts/
├── header.html         # 页面头部
├── search-filter.html  # 搜索筛选
├── texts-list.html     # 文本列表
├── pagination.html     # 分页组件
└── modal.html          # 模态框样式

static/app/texts.html   # 主页面
static/js/pages/texts.js # 页面逻辑
```

**主页面结构：**
```html
<sidebar class="app_element"></sidebar>
<main class="main-content">
    <texts-header class="app_element" data-path="texts"></texts-header>
    <div class="page-content">
        <texts-search class="app_element" data-path="texts"></texts-search>
        <texts-list class="app_element" data-path="texts"></texts-list>
        <texts-pagination class="app_element" data-path="texts"></texts-pagination>
    </div>
</main>
```

**页面逻辑 (texts.js)：**
```javascript
// 加载文本列表
async function loadTexts() {
    const result = await window.app.get('/text-medias', params);
    const formattedTexts = texts.map(formatText);
    
    // 刷新列表和分页
    app.reloadById('texts-list', { texts: formattedTexts });
    app.reloadById('texts-pagination', { pagination: paginationData });
}
```

## 7. 部署说明

### 7.1 环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| SECRET_KEY | Flask / JWT 密钥 | dev-secret-key-2024 |
| DATABASE_URL | 数据库连接 | sqlite:///video_distribute.db |
| FLASK_PORT | 服务端口 | 5000 |
| APP_ENV | dev / prod，prod 下短信测试码失效 | dev |
| TOKEN_EXPIRE_DAYS | JWT 有效期（天） | 7 |
| WELCOME_TOKENS | 新用户赠送 token | 500 |
| SMS_TEST_CODE | 本地短信验证码 | 123456 |
| QUOTA_*_UNIT | 各能力 token 单价 | 见 `.env.example` |

### 7.2 启动服务

```bash
python app.py
```

启动时会 `db.create_all()` 建新表，再由 `utils/schema.py::ensure_schema()` 给老表补齐新增列（幂等，不动已有数据）。

## 8. 安全注意事项

1. **密码安全**：`generate_password_hash` / `check_password_hash`
2. **认证**：除 `/api/auth/register|login|login/sms|send-sms|health` 外，所有接口都要带 JWT（`Authorization: Bearer`，文件类请求可用 `?token=`）。**不要再加 host 白名单之类的免登录后门**
3. **管理员**：`role=admin` 才能调 `/api/admin/*`，且不允许把最后一个管理员降级
4. **CORS**：生产环境要收敛到具体域名
5. **上传**：限制 10GB，校验扩展名
6. **SQL**：一律走 ORM；`routes/database.py` 的原始 SQL 查询只对管理员开放
7. **备份文件**：`static/backup/` 是静态目录，上线前应移出静态区或加鉴权

## 9. 账号体系与 token 计费（现行设计）

- **账号**：手机号 + 密码（正式）、手机号 + 验证码（本地测试用 `SMS_TEST_CODE`）。注册即赠 `WELCOME_TOKENS`，第一个注册用户自动成为管理员。
- **字段**：`users.role / token_balance / token_used / membership_level / membership_expire_at / last_login_at`。
- **计费入口**：`services/quota.py`
  - `quota.price(kind, units)` 估算费用
  - `quota.consume()` 失败抛 `InsufficientBalance`（接口返回 code 18）
  - `quota.refund()` 生成失败退款
  - 每次变动写 `token_logs`（kind: grant/consume/refund/adjust）
- **已接入**：文案（每变体）、图片（每张，异步任务失败自动退款）、音频（每 100 字）、剧本生成/重生成。视频待接入。
- **管理端**：`/app/users` 页面 + `/api/admin/*`（概览、用户列表、调额度、改角色、开会员、流水、订单）。侧边栏「系统」分组即管理员区。
- **会员**：`MembershipOrder` 表已建，本地阶段由管理员手工开通（`/api/admin/users/<id>/membership`），上云后把支付回调写进同一张表即可。

## 10. 模型设置与生成链路（ModelConfig）

四类模型分开配置、分开调用，不要混：`text`（文本生成）/ `image`（图片生成）/ `audio`（音频生成）/ `video`（视频生成）。

- **表**：`model_configs`（`models.py::ModelConfig`）。字段 `user_id / category / provider / name / base_url / api_key / model_name / extra(JSON) / enabled / is_default / sort_order / note`。
  - `to_dict()` 会把 `api_key` 掩码成 `****`（附 `api_key_set` 布尔），前端改配置时若原样回传 `****` 或留空，`before_update` 会丢弃该字段、不覆盖库里真 key。
  - `extra` 是各供应商的附加参数（如 ComfyUI 的 `workflow`、TTS 的 `voice`），用 `extra_dict()` 读。
- **供应商目录**：`services/model_providers.py::PROVIDERS`。每项含 `categories`（支持哪些分类）、`base_url`、`model` 默认模型、`models` 推荐列表、`api_key_hint`、`doc`。
  - 云端：volcengine（火山引擎方舟）、openai、deepseek、dashscope（阿里百炼）、siliconflow、zhipu、moonshot。
  - 本地：ollama（`http://127.0.0.1:11434/v1`）、lmstudio（`http://127.0.0.1:1234/v1`，都走 OpenAI 兼容协议）、comfyui（`http://127.0.0.1:8188`，图片/视频，走 ComfyUI 协议）。
  - `custom` 为任意 OpenAI 兼容端点，四类都支持。
  - **新增供应商只改这个文件**，前端下拉和模板提示自动带出。
- **接口**（`routes/models.py`，挂在 `/api/models`）：CRUD 走 `CRUDBlueprint`，另有
  - `GET /api/models/providers?category=` 供应商目录（按分类过滤，`?category=` 不传则全量）
  - `GET /api/models/options?category=` 当前用户已启用模型（生成下拉用，含 `is_default`）
  - `POST /api/models/<id>/default` 设为默认（同用户同分类只留一个）
  - `POST /api/models/<id>/test` 测连接：openai 协议打 `{base}/models`，comfyui 打 `{base}/system_stats`
- **默认模型规则**：某分类第一条自动成为默认；删掉默认后自动把同分类第一条补成默认。
- **生成时选模型**：`routes/generate.py::_resolve_model(user, data, category)` 读 `model_id`，校验存在、启用、分类匹配（不匹配或不存在返回 code 19，停用返回 code 1）。
  - `/generate/config` 会返回 `models: {text:[], image:[], audio:[], video:[]}` 给前端。
  - 文案 → `TextGenerator(base_url/api_key/model)`：风格规范在 `services/text_generator.py::STYLE_GUIDES`（story 等按风格给完整写作约束，别只给一行形容词），`variants` 默认 1（一次一条），`word_limit` 由前端「字数」传入，只是提示词里的目标篇幅（服务端不再夹上限）。
  - 长文案：`_generate_long_text` 按字数推算 `max_tokens`（给思考模型留空间），`finish_reason=length` 或 JSON 不完整时把已生成内容作为 assistant 消息回传、要求「接着写」，最多 4 轮；content 为空但 reasoning 有字视为思考吃光预算，加大预算重试。正文不足目标 65% 时 `_expand_text` 再要一版更长的，取更长者。
  - 仍被截断时 `_parse_items` 会兜底抢救 title/content/tags（正文 ≥50 字才算）。
  - `LLM_TIMEOUT` 默认 600 秒（本地 9B 模型 1200 字带思考约 1–2 分钟）。
  - 图片 → `ComfyUIClient(base_url)`，工作流可被 `extra.workflow` 覆盖，`comfy_base_url` 会写进异步任务 params 供线程内重建客户端；音频 → `AudioGenerator(base_url/api_key/model/voice=extra.voice)`。
  - 视频生成目前只有配置位，调用链尚未接。
- **前端**：`/app/settings`（`static/app/settings.html` + `template/settings/` + `js/pages/settings.js`）。四个分类 tab、模型卡片、供应商切换自动回填 `base_url/model_name/name`、`extra` 按 JSON 校验。侧边栏「系统」分组第一条。
  - 文本库工具栏「AI 生成文案」→ `texts.html` 的 `#ai-text-modal`，模型下拉来自 `/models/options?category=text`，提交带 `model_id` + `save:true` 直接入库。
  - AI 生成留痕：`text_medias.ai_prompt`（用户最初填写的提示词，主题 + 额外要求，可编辑）、`ai_reasoning`（思考过程）、`ai_meta`（JSON：topic/extra/style/platform/word_limit/model_id/model_name）。`/api/generate/text` 无论 `save` 与否都返回 `ai_prompt` / `ai_reasoning` / `ai_meta`。
  - 文本库编辑弹窗（`#create-text-modal`）对 `source_type=ai` 的记录展示「生成提示词（可修改）」+ 思考过程；`重新生成` 用提示词框里的当前文本当 `topic`（`extra` 传 null，避免与提示词里已包含的额外要求重复）调 `/api/generate/text`（`save:false`），结果只回填表单，用户确认保存后才落库，并消耗一次文案额度；保存时若提示词被改过，同步写回 `ai_meta.topic`。
  - 新页面的模型下拉都按这个套路接：先 `options`，有默认就预选。

## 11. 前端两条硬约束（踩过坑）

1. **模板不支持复合表达式**：`art-template` 里不要写 `{{a && b}}`、`{{a || b}}`、`{{a === b}}`，会被转义导致 `TemplateError`。所有判断在页面脚本里算好，用布尔/字符串字段传给模板（如 `hasTexts`、`display_name`）。
2. **组件根节点 id 会被覆盖**（变成 `app_node_xxx`）：页面脚本不要依赖组件根节点，只能依赖组件内部元素的固定 id；组件内弹窗必须包一层固定 id 的容器（参考 `database-modal.html` 的 `#database-modals`）。
3. `reloadById(id, data)` 找不到组件时**静默返回 false**，排错先确认 id 与页面 `data-id` 一致；首屏渲染拿不到后端 data，模板里必须对空数据有兜底（`{{if}}` 分支或占位值）。

## 12. 未来优化方向

1. [ ] 引入 Redis 缓存热点数据
2. [ ] 添加 WebSocket 支持实时任务状态推送
3. [ ] 实现更细粒度的权限控制
4. [ ] 添加操作日志审计
5. [ ] 支持更多视频平台
6. [ ] 优化大文件分片上传
7. [ ] 添加数据导出功能（Excel/CSV）
