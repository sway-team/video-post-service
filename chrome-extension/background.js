/**
 * 视频分发助手 - Background Service Worker
 * 模块化重构版本
 */

// ==================== 配置 ====================

/**
 * 视频分发助手 - 存储管理模块
 */

const Storage = {
  /**
   * 获取所有数据
   */
  async getAll() {
    return new Promise((resolve) => {
      chrome.storage.local.get(null, (items) => {
        resolve(items);
      });
    });
  },

  /**
   * 获取指定 key 的值
   */
  async get(key) {
    return new Promise((resolve) => {
      chrome.storage.local.get([key], (items) => {
        resolve(items[key]);
      });
    });
  },

  /**
   * 设置值
   */
  async set(key, value) {
    return new Promise((resolve) => {
      chrome.storage.local.set({ [key]: value }, resolve);
    });
  },

  /**
   * 设置多个值
   */
  async setMultiple(data) {
    return new Promise((resolve) => {
      chrome.storage.local.set(data, resolve);
    });
  },

  /**
   * 删除指定 key
   */
  async remove(key) {
    return new Promise((resolve) => {
      chrome.storage.local.remove(key, resolve);
    });
  },

  /**
   * 清空所有数据
   */
  async clear() {
    return new Promise((resolve) => {
      chrome.storage.local.clear(resolve);
    });
  },

  /**
   * 获取用户信息
   */
  async getUser() {
    return await this.get('user');
  },

  /**
   * 设置用户信息
   */
  async setUser(user) {
    return await this.set('user', user);
  },

  /**
   * 获取 Token
   */
  async getToken() {
    return await this.get('authToken');
  },

  /**
   * 设置 Token
   */
  async setToken(token) {
    return await this.set('authToken', token);
  },

  /**
   * 获取 API 地址
   */
  async getApiBase() {
    return await this.get('apiBase') || 'http://localhost:5000/api';
  },

  /**
   * 设置 API 地址
   */
  async setApiBase(baseUrl) {
    return await this.set('apiBase', baseUrl);
  },

  /**
   * 获取任务列表
   */
  async getTasks() {
    return await this.get('tasks') || [];
  },

  /**
   * 设置任务列表
   */
  async setTasks(tasks) {
    return await this.set('tasks', tasks);
  },

  /**
   * 添加任务
   */
  async addTask(task) {
    const tasks = await this.getTasks();
    tasks.push(task);
    return await this.setTasks(tasks);
  },

  /**
   * 更新任务
   */
  async updateTask(taskId, updates) {
    const tasks = await this.getTasks();
    const index = tasks.findIndex(t => t.id === taskId);
    if (index !== -1) {
      tasks[index] = { ...tasks[index], ...updates };
      return await this.setTasks(tasks);
    }
    return false;
  },

  /**
   * 删除任务
   */
  async deleteTask(taskId) {
    const tasks = await this.getTasks();
    const filtered = tasks.filter(t => t.id !== taskId);
    return await this.setTasks(filtered);
  },

  /**
   * 获取账号信息
   */
  async getAccounts() {
    return await this.get('accounts') || {};
  },

  /**
   * 设置账号信息
   */
  async setAccount(platform, account) {
    const accounts = await this.getAccounts();
    accounts[platform] = account;
    return await this.set('accounts', accounts);
  },

  /**
   * 获取指定平台账号
   */
  async getAccount(platform) {
    const accounts = await this.getAccounts();
    return accounts[platform] || null;
  }
};


const CONFIG = {
  API_BASE: 'http://localhost:5000/api',
  MAX_RETRIES: 3,
  RETRY_DELAY: 2000
};

// ==================== 模块管理器 ====================

/**
 * 任务管理器
 */
// const TaskManager = {
//   current: null,
  
//   /**
//    * 开始分发任务
//    */
//   start(taskData, tabId, platform) {
//     this.current = {
//       taskId: taskData.id,
//       tabId,
//       platform,
//       status: 'loading',
//       startTime: Date.now()
//     };
//     console.log('[TaskManager] Started:', this.current);
//     return this.current;
//   },
  
//   /**
//    * 获取当前任务
//    */
//   getCurrent() {
//     return this.current;
//   },
  
//   /**
//    * 更新状态
//    */
//   updateStatus(status) {
//     if (this.current) {
//       this.current.status = status;
//     }
//   },
  
//   /**
//    * 清除当前任务
//    */
//   clear() {
//     this.current = null;
//   },
  
//   /**
//    * 检查 tab 是否匹配
//    */
//   matchesTab(tabId) {
//     return this.current && this.current.tabId === tabId;
//   }
// };

/**
 * 徽章管理器
 */
const BadgeManager = {
  /**
   * 更新徽章
   */
  async update() {
    try {
      const localTasks = await Storage.get('localTasks') || [];
      const syncTasks = await Storage.get('syncTasks') || [];
      
      const pendingCount = 
        localTasks.filter(t => t.status === 'pending').length +
        syncTasks.filter(t => t.status === 'pending').length;
      
      if (pendingCount > 0) {
        await chrome.action.setBadgeText({ text: String(pendingCount) });
        await chrome.action.setBadgeBackgroundColor({ color: '#667eea' });
      } else {
        await chrome.action.setBadgeText({ text: '' });
      }
      
      console.log('[BadgeManager] Updated:', pendingCount);
      return { success: true, count: pendingCount };
    } catch (error) {
      console.error('[BadgeManager] Error:', error);
      return { success: false, error: error.message };
    }
  }
};

/**
 * 消息处理器
 */
const MessageHandler = {
  /**
   * 处理消息
   */
  async handle(message, sender) {
    console.log('[MessageHandler] Received:', message.type);
    
    const handlers = {
      // 'START_DISTRIBUTE': () => this.handleStartDistribute(message),
      // 'PAGE_READY': () => this.handlePageReady(sender),
      // 'FILL_COMPLETE': () => this.handleFillComplete(),
      // 'TASK_SUCCESS': () => this.handleTaskSuccess(message.taskId, message.data),
      // 'TASK_FAILED': () => this.handleTaskFailed(message.taskId, message.error),
      // 'GET_CURRENT_TASK': () => this.handleGetCurrentTask(),
      'UPDATE_BADGE': () => BadgeManager.update(),
      // 'SYNC_TASKS': () => this.handleSyncTasks(),
      // 'REPORT_RESULT': () => this.handleReportResult(message),
      // 'SYNC_ACCOUNT_DATA': () => this.handleSyncAccountData(message.platform, sender),
      // 'FETCH_PLATFORM_DATA': () => this.handleFetchPlatformData(message.platform)
    };
    
    const handler = handlers[message.type];
    if (!handler) {
      console.warn('[MessageHandler] Unknown type:', message.type);
      return { success: false, error: 'Unknown message type' };
    }
    
    try {
      return await handler();
    } catch (error) {
      console.error('[MessageHandler] Error:', error);
      return { success: false, error: error.message };
    }
  },
  
  /**
   * 开始分发
   */
  // async handleStartDistribute(message) {
  //   const { taskData } = message;
  //   TaskManager.start(taskData);
    
  //   // 存储当前任务
  //   // await Storage.set('currentTask', taskData);    
  //   return { success: true };
  // },
  
  /**
   * 页面准备就绪
   */
  // async handlePageReady(sender) {
  //   const current = TaskManager.getCurrent();
  //   if (!current) {
  //     return { success: false, error: 'No task in progress' };
  //   }
    
  //   // 更新 tabId
  //   if (!current.tabId && sender.tab?.id) {
  //     current.tabId = sender.tab.id;
  //   }
    
  //   const task = await Storage.get('currentTask');
  //   if (!task) {
  //     return { success: false, error: 'No task data' };
  //   }
    
  //   // 发送到 content script
  //   await chrome.tabs.sendMessage(current.tabId, {
  //     type: 'FILL_FORM',
  //     task
  //   });
    
  //   return { success: true };
  // },
  
  /**
   * 表单填写完成
   */
  // handleFillComplete() {
  //   TaskManager.updateStatus('filled');
  //   return { success: true };
  // },
  
  /**
   * 任务成功
   */
  // async handleTaskSuccess(taskId, data = {}) {
  //   console.log('[MessageHandler] Task success:', taskId);
    
  //   await TaskManager.updateStatus('success');
  //   await this.updateTaskStatus(taskId, 'success', data);
  //   await this.reportToBackend(taskId, 'success', data);
  //   await BadgeManager.update();
    
  //   TaskManager.clear();
  //   return { success: true };
  // },
  
  /**
   * 任务失败
   */
  // async handleTaskFailed(taskId, error) {
  //   console.log('[MessageHandler] Task failed:', taskId, error);
    
  //   await TaskManager.updateStatus('failed');
  //   await this.updateTaskStatus(taskId, 'failed', { error });
  //   await this.reportToBackend(taskId, 'failed', { error });
  //   await BadgeManager.update();
    
  //   TaskManager.clear();
  //   return { success: true };
  // },
  
  /**
   * 获取当前任务
   */
  // async handleGetCurrentTask() {
  //   const task = await Storage.get('currentTask');
  //   return { success: true, task, distribute: TaskManager.getCurrent() };
  // },
  
  /**
   * 同步任务
   */
  // async handleSyncTasks() {
  //   return await this.syncTasksFromBackend();
  // },
  
  /**
   * 上报结果
   */
  // async handleReportResult(message) {
  //   const { taskId, status, data } = message;
  //   return await this.reportToBackend(taskId, status, data);
  // },
  
  /**
   * 同步账号数据
   */
  // async handleSyncAccountData(platform, sender) {
  //   console.log('[MessageHandler] Sync account data:', platform);
  //   return { success: true };
  // },
  
  /**
   * 抓取平台数据
   */
  // async handleFetchPlatformData(platform) {
  //   console.log('[MessageHandler] Fetch platform data:', platform);
    
  //   const platformUrls = {
  //     douyin: 'https://creator.douyin.com/*',
  //     xiaohongshu: 'https://creator.xiaohongshu.com/*',
  //     bilibili: 'https://member.bilibili.com/*'
  //   };
    
  //   const urlPattern = platformUrls[platform];
  //   if (!urlPattern) {
  //     return { success: false, error: 'Unsupported platform' };
  //   }
    
  //   try {
  //     const tabs = await chrome.tabs.query({ url: urlPattern });
  //     if (tabs.length === 0) {
  //       return { success: false, error: 'Please open the platform page first' };
  //     }
      
  //     const response = await chrome.tabs.sendMessage(tabs[0].id, {
  //       type: 'SYNC_ACCOUNT_DATA',
  //       platform
  //     });
      
  //     return response || { success: false, error: 'No response' };
  //   } catch (error) {
  //     console.error('[MessageHandler] Fetch error:', error);
  //     return { success: false, error: error.message };
  //   }
  // },
  
  /**
   * 更新任务状态
   */
  async updateTaskStatus(taskId, status, data = {}) {
    // 更新本地任务
    let tasks = await Storage.get('localTasks') || [];
    let index = tasks.findIndex(t => t.id === taskId);
    if (index !== -1) {
      tasks[index] = { ...tasks[index], status, ...data, completedAt: new Date().toISOString() };
      await Storage.set('localTasks', tasks);
      await this.addToHistory(tasks[index]);
      return;
    }
    
    // 更新同步任务
    tasks = await Storage.get('syncTasks') || [];
    index = tasks.findIndex(t => t.id === taskId);
    if (index !== -1) {
      tasks[index] = { ...tasks[index], status, ...data, completedAt: new Date().toISOString() };
      await Storage.set('syncTasks', tasks);
      await this.addToHistory(tasks[index]);
    }
  },
  
  /**
   * 添加到历史
   */
  async addToHistory(task) {
    const history = await Storage.get('history') || [];
    history.unshift({
      id: task.id,
      title: task.title,
      platform: task.platform,
      status: task.status,
      completedAt: task.completedAt
    });
    
    // 只保留最近 100 条
    if (history.length > 100) {
      history.length = 100;
    }
    
    await Storage.set('history', history);
  },
  
  /**
   * 上报到后端
   */
  async reportToBackend(taskId, status, data = {}) {
    const apiBase = await Storage.getApiBase();
    const token = await Storage.getToken();
    
    if (!token) {
      return { success: false, error: 'Not authenticated' };
    }
    
    const realTaskId = taskId.replace(/^(local_|sync_)/, '');
    
    try {
      const response = await fetch(`${apiBase}/plugin/task/report`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          task_id: realTaskId,
          status,
          platform: data.platform,
          item_id: data.platformVideoId,
          platform_url: data.platformVideoUrl,
          error_message: data.error,
          published_at: data.publishedAt || new Date().toISOString()
        })
      });
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      
      return await response.json();
    } catch (error) {
      console.error('[MessageHandler] Report error:', error);
      return { success: false, error: error.message };
    }
  },
  
  /**
   * 从后端同步任务
   */
  // async syncTasksFromBackend() {
  //   const apiBase = await Storage.getApiBase();
  //   const token = await Storage.getToken();
    
  //   if (!token) {
  //     return { success: false, error: 'Not authenticated' };
  //   }
    
  //   try {
  //     const response = await fetch(`${apiBase}/plugin/tasks/sync`, {
  //       headers: { 'Authorization': `Bearer ${token}` }
  //     });
      
  //     if (!response.ok) {
  //       if (response.status === 401) {
  //         await Storage.remove('authToken');
  //         await Storage.remove('user');
  //         return { success: false, error: 'Auth expired' };
  //       }
  //       throw new Error(`HTTP ${response.status}`);
  //     }
      
  //     const data = await response.json();
  //     const tasks = (data.tasks || data.data || []).map(t => ({
  //       id: `sync_${t.id || t._id}`,
  //       title: t.title,
  //       description: t.description,
  //       tags: t.tags || [],
  //       platform: t.platform,
  //       status: t.status || 'pending',
  //       createdAt: t.created_at,
  //       videoId: t.media_id,
  //       source: 'sync'
  //     }));
      
  //     await Storage.set('syncTasks', tasks);
  //     await BadgeManager.update();
      
  //     return { success: true, count: tasks.length };
  //   } catch (error) {
  //     console.error('[MessageHandler] Sync error:', error);
  //     return { success: false, error: error.message };
  //   }
  // }
};

// ==================== 生命周期 ====================

// 扩展安装
chrome.runtime.onInstalled.addListener(async (details) => {
  console.log('[Background] Installed:', details.reason);
  
  if (details.reason === 'install') {
    // 初始化存储
    await Storage.setMultiple({
      localTasks: [],
      syncTasks: [],
      history: [],
      apiBase: CONFIG.API_BASE
    });
  }
  
  // 设置 sidePanel 行为
  await chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
  
  // 更新徽章
  await BadgeManager.update();
});

// 浏览器启动
chrome.runtime.onStartup.addListener(async () => {
  console.log('[Background] Startup');
  await BadgeManager.update();
});

// 消息监听
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  MessageHandler.handle(message, sender)
    .then(result => sendResponse(result))
    .catch(error => sendResponse({ success: false, error: error.message }));
  
  return true; // 保持消息通道
});

// 标签页关闭
// chrome.tabs.onRemoved.addListener((tabId) => {
//   if (TaskManager.matchesTab(tabId)) {
//     console.log('[Background] Tab closed, clearing task');
//     TaskManager.clear();
//   }
// });

console.log('[Background] Service worker loaded');
