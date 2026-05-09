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
/workspace/projects/
├── app.py                    # Flask 应用入口
├── models.py                 # 数据模型定义
├── requirements.txt          # Python 依赖
│
├── routes/                   # API 路由层
│   ├── __init__.py
│   ├── auth.py              # 认证相关 API
│   ├── medias.py            # 素材管理 API
│   ├── text_medias.py        # 文本素材 API
│   ├── tasks.py             # 分发任务 API
│   ├── platforms.py         # 平台管理 API
│   ├── stats.py             # 数据统计 API
│   ├── plugin.py            # 插件相关 API
│   └── scripts.py           # 脚本执行 API
│
│
├── utils/                     # 工具函数层
│   ├── oss.py               # 阿里云 OSS 工具
│   ├── response.py          # 统一 API 响应工具 ⭐ 新增
│   └── ...
│
├── templates/                 # HTML 模板
│   ├── index.html           # 首页
│   ├── login.html           # 登录页
│   ├── dashboard.html        # 仪表盘
│   ├── medias.html          # 素材库页面
│   ├── distribute.html      # 分发页面
│   └── texts.html           # 文本素材页面
│
├── static/                    # 静态资源
│   ├── js/
│   ├── comp/            # 公共组件
│   │   │
│   │   ├── pages/           # 页面脚本
│   │   │   ├── dashboard.js
│   │   │   ├── medias.js     # 素材库逻辑
│   │   │   ├── distribute.js
│   │   │   └── texts.js
│   │   │
│   │   └── template/        # HTML 片段模板
│   │       └── sidebar.html
│   │
│   └── css/
│
├── uploads/                  # 上传文件目录
├── instance/                 # SQLite 数据库目录
├── tests/                     # 测试文件
│
└── MultiPost-Extension/      # Chrome 插件源码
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

1. 在 `routes/` 目录创建或修改路由文件
2. 使用 `APIResponse` 工具类返回标准化响应
3. 使用 `@require_auth` 装饰器保护需要登录的接口

```python
from utils.response import APIResponse, require_auth, handle_api_error

@medias_bp.route('/medias/<int:id>', methods=['GET'])
@handle_api_error
@require_auth
def get_media(id):
    media = Media.query.get_or_404(id)
    return APIResponse.success(media.to_dict())
```

### 6.2 新增前端页面

1. 在 `templates/` 创建 HTML 文件
2. 在 `static/js/pages/` 创建对应的 JS 文件
3. 引入必要的组件库

```html
<!-- templates/newpage.html -->
<!DOCTYPE html>
<html>
<head>
    <link href="/static/fonts/remixicon.css" rel="stylesheet">
</head>
<body>
    <!-- 页面内容 -->
    <script src="/static/js/comp/jquery-3.7.1.min.js"></script>
    <script src="/static/js/comp/art-template-web-4.13.2.js"></script>
    <script src="/static/js/comp/jquery.appmanager.js"></script>
    <script src="/static/js/comp/common.js"></script>
    <script src="/static/js/pages/newpage.js"></script>
</body>
</html>
```

### 6.3 使用 API 客户端

```javascript
// static/js/pages/newpage.js
$(function() {
    // 使用 API 客户端
    api.get('/medias').then(result => {
        console.log(result.data);
    })
});
```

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
| SECRET_KEY | Flask 密钥 | dev-secret-key-2024 |
| DATABASE_URL | 数据库连接 | sqlite:///video_distribute.db |
| DEPLOY_RUN_PORT | 服务端口 | 5000 |

### 7.2 启动服务

```bash
python app.py
```

服务将在 5000 端口启动。

## 8. 安全注意事项

1. **密码安全**：用户密码使用 Werkzeug 的 `generate_password_hash` 加密存储
2. **Token 过期**：JWT Token 设置 30 天过期
3. **CORS 配置**：已启用跨域支持，生产环境需配置具体域名
4. **文件上传**：限制文件大小为 10GB，验证文件类型
5. **SQL 注入**：使用 SQLAlchemy ORM 防止 SQL 注入
6. **XSS 防护**：前端使用 textContent 而非 innerHTML 设置用户输入内容

## 9. 未来优化方向

1. [ ] 引入 Redis 缓存热点数据
2. [ ] 添加 WebSocket 支持实时任务状态推送
3. [ ] 实现更细粒度的权限控制
4. [ ] 添加操作日志审计
5. [ ] 支持更多视频平台
6. [ ] 优化大文件分片上传
7. [ ] 添加数据导出功能（Excel/CSV）
