# 视频分发助手 Chrome 插件

一个强大的视频分发工具，支持将视频一键分发到多个主流平台，自动填写标题、描述、标签等信息。

## 功能特性

### 🎯 核心功能

- **双来源任务模式**
  - 本地上传：拖拽或选择视频文件创建分发任务
  - 网页端同步：登录账号后从管理系统获取待分发任务

- **多平台支持**
  - 📕 小红书
  - 🎵 抖音
  - 📺 B站（哔哩哔哩）
  - 📱 微博
  - 💚 微信视频号

- **智能填写**
  - 自动填写标题、描述、标签
  - 兼容 React 表单（使用原生 setter）
  - 实时显示填写状态

- **任务管理**
  - 任务列表清晰展示
  - 支持编辑、删除、分发操作
  - 区分本地任务和同步任务
  - 任务状态追踪

## 安装步骤

1. 打开 Chrome 浏览器，访问 `chrome://extensions/`
2. 开启右上角的 **「开发者模式」**
3. 点击 **「加载已解压的扩展程序」**
4. 选择 `chrome-extension` 文件夹
5. 插件图标将出现在浏览器工具栏

## 使用指南

### 创建任务

#### 方式一：本地上传
1. 点击插件图标
2. 点击 **「本地上传」**
3. 拖拽或选择视频文件
4. 填写标题、描述、标签
5. 选择发布平台（可多选）
6. 点击 **「创建任务」**

#### 方式二：网页端同步
1. 点击 **「网页同步」**
2. 首次使用需登录账号
3. 登录后自动获取待分发任务

### 分发视频

1. 在任务列表中找到待分发任务
2. 点击 **「分发」** 按钮
3. 插件自动打开对应平台的创作者中心
4. 等待页面加载，显示填写面板
5. 点击 **「一键填写」** 自动填写信息
6. 手动上传视频文件
7. 检查无误后点击发布

## 项目结构

```
chrome-extension/
├── manifest.json           # 插件配置文件
├── background.js           # 后台服务脚本
├── pages/
│   ├── popup.html          # 弹窗页面
│   ├── popup.js            # 弹窗逻辑
│   ├── options.html        # 设置页面
│   └── options.js          # 设置逻辑
├── content-scripts/        # 内容脚本（自动填写）
│   ├── xiaohongshu.js      # 小红书
│   ├── douyin.js           # 抖音
│   ├── bilibili.js         # B站
│   ├── weibo.js            # 微博
│   └── weixin.js           # 视频号
├── icons/                  # 图标资源
│   ├── icon16.png
│   ├── icon48.png
│   └── icon128.png
├── preview.html            # 预览页面
└── README.md               # 说明文档
```

## 配置选项

点击插件页面的 **设置** 按钮，可配置：

| 选项 | 说明 |
|------|------|
| API 地址 | 后端服务地址，用于同步任务数据 |
| 导出数据 | 备份所有任务到本地 JSON 文件 |
| 清除数据 | 删除所有本地任务数据 |

## 平台发布页地址

| 平台 | 创作者中心 |
|------|-----------|
| 小红书 | https://creator.xiaohongshu.com/publish/publish |
| 抖音 | https://creator.douyin.com/creator-micro/content/upload |
| B站 | https://member.bilibili.com/platform/upload/video/frame |
| 微博 | https://media.weibo.com/newpublish |
| 视频号 | https://channels.weixin.qq.com |

## 注意事项

1. **视频上传**：由于浏览器安全策略，插件无法自动上传视频文件，需手动上传
2. **账号登录**：首次使用各平台时，需要先在浏览器中登录对应账号
3. **数据存储**：任务数据存储在 Chrome Storage 中，清除浏览器数据会丢失任务记录
4. **文件大小**：本地视频文件限制 500MB 以内

## 技术实现

- **插件规范**：Chrome Extension Manifest V3
- **前端技术**：原生 JavaScript, HTML, CSS
- **存储方案**：Chrome Storage API (local)
- **消息通信**：Chrome Runtime Message API
- **表单填写**：模拟原生 input/textarea setter，兼容 React 表单

## 开发调试

1. 修改代码后，在 `chrome://extensions/` 点击刷新按钮
2. 右键插件图标选择 **「审查弹出内容」** 可查看弹窗控制台
3. Content Script 的日志在对应网页的控制台中查看
4. Background 的日志在 `chrome://extensions/` 点击 **「Service Worker」** 查看

## 后端服务（可选）

如需使用网页端同步功能，需要部署后端服务。后端 API 需提供以下接口：

- `POST /api/auth/login/sms` - 短信登录
- `GET /api/tasks` - 获取任务列表
- `PUT /api/tasks/:id/status` - 更新任务状态

## 更新日志

### v1.0.0
- 初始版本发布
- 支持 5 大平台分发
- 实现本地任务管理
- 实现网页端任务同步
- 自动填写表单功能

## License

MIT License
