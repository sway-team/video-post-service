/**
 * 视频分发助手 - 侧边栏脚本
 * 使用 storage.js 模块化重构
 */
// ==================== 配置 ====================

const PLATFORMS = {
  douyin: { name: '抖音', icon: '🎵', publishUrl: 'https://creator.douyin.com/creator-micro/content/upload' },
  xiaohongshu: { name: '小红书', icon: '📕', publishUrl: 'https://creator.xiaohongshu.com/publish/publish' },
  bilibili: { name: 'B站', icon: '📺', publishUrl: 'https://member.bilibili.com/platform/upload/video/frame' },
  weibo: { name: '微博', icon: '🐦', publishUrl: 'https://media.weibo.com/article/new' },
  weixin: { name: '视频号', icon: '💚', publishUrl: 'https://channels.weixin.qq.com/platform/post/create' }
};

// 状态
const state = {
  selectedPlatforms: new Set(),
  selectedTasks: new Set(),
  tasks: [],
  history: [],
  user: null,
  apiBase: ''
};

// ==================== 初始化 ====================

document.addEventListener('DOMContentLoaded', async () => {
  console.log('[Sidepanel] Initialized');
  
  await init();
});

/**
 * 加载数据
 */
async function init() {
  const [user, apiBase, token, history] = await Promise.all([
    Storage.getUser(),
    Storage.getApiBase(),
    Storage.getToken(),
    Storage.get('history')
  ]);
  
  state.user = user;
  state.apiBase = apiBase;
  state.token = token;
  state.history = history || [];

  bindEvents();
  checkLogin()
}

// ==================== 事件绑定 ====================

function bindEvents() {
  // 平台选择
  document.querySelectorAll('.platform-btn').forEach(btn => {
    btn.addEventListener('click', () => selectPlatform(btn.dataset.platform));
  });
  
  // 标签页切换
  document.querySelectorAll('.tab-nav-item').forEach(tab => {
    tab.addEventListener('click', () => switchTab(tab.dataset.tab));
  });
  
  // 按钮
  document.getElementById('refreshBtn')?.addEventListener('click', refreshTasks);
  document.getElementById('distributeBtn')?.addEventListener('click', startDistribute);
  document.getElementById('loginBtn')?.addEventListener('click', handleLogin);
  document.getElementById('saveSettingsBtn')?.addEventListener('click', saveSettings);

  document.getElementById('logoutBtn')?.addEventListener('click', handleLogout);
  
  // 设置输入框
  const apiBaseInput = document.getElementById('settingsApiBase');
  if (apiBaseInput) apiBaseInput.value = state.apiBase;
}

// ==================== 登录 ====================

async function checkLogin() {  
  if (state.user) {
    document.getElementById('loginSection')?.classList.add('hidden');
    document.getElementById('mainSection')?.classList.remove('hidden');
    document.getElementById('userDisplay').textContent = `${state.user.nickname}[ID:${state.user.id}]`;    

    API.baseUrl = state.apiBase;
    API.setToken(state.token);

    syncTasks();

  } else {
    document.getElementById('loginSection')?.classList.remove('hidden');
    document.getElementById('mainSection')?.classList.add('hidden');
  }
}

function handleLogout() {
  Storage.clear();
  state.user = null;
  state.apiBase = '';
  state.token = '';
  API.baseUrl = '';
  API.setToken(null);
  checkLogin();
}

async function handleLogin() {
  const apiBase = document.getElementById('apiBase')?.value.trim();
  const phone = document.getElementById('phone')?.value.trim();
  const password = document.getElementById('password')?.value;
  
  if (!apiBase || !phone || !password) {
    alert('请填写完整信息');
    return;
  }
  
  try {
    const baseUrl = apiBase;    
    const response = await fetch(`${baseUrl}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ phone, password })
    });
    
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.error || `HTTP ${response.status}`);
    }
    
    const res = await response.json();
    const data = res.data;
    
    if (!data.token) {
      throw new Error('登录返回数据异常');
    }
    
    // 使用 Storage 保存
    await Storage.setToken(data.token);
    await Storage.setUser(data.user);
    await Storage.setApiBase(baseUrl);
    
    state.user = data.user;
    state.token = data.token;
    state.apiBase = baseUrl;

    checkLogin()

    console.log('[Sidepanel] Login successful');
    
  } catch (error) {
    console.error('[Sidepanel] Login error:', error);
    alert('登录失败: ' + error.message);
  }
}

// ==================== 平台选择 ====================

function selectPlatform(platform) {
  const btn = document.querySelector(`.platform-btn[data-platform="${platform}"]`);
  if (!btn) return;
  
  if (state.selectedPlatforms.has(platform)) {
    state.selectedPlatforms.delete(platform);
    btn.classList.remove('active');
  } else {
    state.selectedPlatforms.add(platform);
    btn.classList.add('active');
  }
  
  updateDistributeBar();
  console.log('[Sidepanel] Selected platforms:', Array.from(state.selectedPlatforms));
}

// ==================== 标签页 ====================

function switchTab(tabName) {
  document.querySelectorAll('.tab-nav-item').forEach(tab => {
    tab.classList.toggle('active', tab.dataset.tab === tabName);
  });
  
  document.querySelectorAll('.tab-content').forEach(content => {
    content.classList.toggle('active', content.id === `${tabName}Tab`);
  });
  
  // if (tabName === 'history') {
  //   renderHistory();
  // }
}

// ==================== 任务 ====================

async function refreshTasks() {
  const btn = document.getElementById('refreshBtn');
  if (btn) btn.textContent = '⏳';   
  await syncTasks();
  if (btn) btn.textContent = '🔄';
}

async function syncTasks() {
  try {
    const response = await API.get('/api/plugin/tasks/sync');
    
    if (response.code != 0) {
      if (response.code == 13) {
        console.log('[Sidepanel] Login expired');
        handleLogout()
      }
      throw new Error(`HTTP ${response.status}`);
    }
    
    const tasks = response.data.tasks
    await Storage.set('syncTasks', tasks);
    state.tasks = tasks;

    renderTaskList();
    
    // 通知 background 更新徽章
    chrome.runtime.sendMessage({ type: 'UPDATE_BADGE' });
    
    console.log('[Sidepanel] Synced tasks:', state.tasks.length);
    
  } catch (error) {
    console.error('[Sidepanel] Sync error:', error);
  }
}

function renderTaskList() {
  const container = document.getElementById('taskList');
  if (!container) return;
  
  if (state.tasks.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <div class="icon">📭</div>
        <div>暂无待分发任务</div>
      </div>
    `;
    return;
  }
  
  container.innerHTML = state.tasks.map(task => {
    const isSelected = state.selectedTasks.has(String(task.id));
    const media = task.media || {};
    const platformInfo = PLATFORMS[task.platform] || { name: task.platform_name || '未分平台', icon: '📦' };

    // 格式化文件大小
    const formatFileSize = (bytes) => {
      if (bytes === 0) return '0 B';
      const k = 1024;
      const sizes = ['B', 'KB', 'MB', 'GB'];
      const i = Math.floor(Math.log(bytes) / Math.log(k));
      return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    };
    
    // 格式化时长
    const formatDuration = (seconds) => {
      if (!seconds) return '0:00';
      const mins = Math.floor(seconds / 60);
      const secs = Math.floor(seconds % 60);
      return `${mins}:${secs.toString().padStart(2, '0')}`;
    };
    
    return `
      <div class="task-item ${isSelected ? 'selected' : ''}" data-task-id="${task.id}">
        <div class="task-content">
          ${media.cover_url ? `
            <div class="cover-image">
              <img src="${media.cover_url}" alt="封面" onerror="this.style.display='none'">
            </div>
          ` : ''}
          
          <div class="task-info">
            <div class="task-header">
              <div class="title">
                <span class="platform-badge ${escapeHtml(task.platform || '')}">${platformInfo.icon} ${escapeHtml(platformInfo.name)}</span>
                ${escapeHtml(task.title || '无标题')}
              </div>
              <div class="status-badge ${task.status}">${escapeHtml(task.status_text || task.status)}</div>
            </div>
            <hr />
            
            ${task.description ? `
              <div class="description">${escapeHtml(task.description)}</div>
            ` : ''}
            <div class="task-header">
              ${task.tags && task.tags.length > 0 ? `
                <div class="tags">
                  ${task.tags.map(tag => `<span class="tag">${escapeHtml(tag)}</span>`).join('')}
                </div>
              ` : ''}
              
              <div class="task-meta">
                ${media.file_size ? `<span class="file-size">大小: ${formatFileSize(media.file_size)}</span>` : ''}
                ${media.duration ? `<span class="duration">时长: ${formatDuration(media.duration)}</span>` : ''}
                ${task.scheduled_at ? `<span class="scheduled">计划时间: ${formatDate(task.scheduled_at)}</span>` : ''}
              </div>
            </div>
          </div>
        </div>
      </div>
    `;
  }).join('');
  
  // 事件委托
  container.querySelectorAll('.task-item').forEach(item => {
    item.addEventListener('click', () => toggleTask(item.dataset.taskId));
  });
}

// function renderHistory() {
//   const container = document.getElementById('historyList');
//   if (!container) return;
  
//   if (state.history.length === 0) {
//     container.innerHTML = `
//       <div class="empty-state">
//         <div class="icon">📋</div>
//         <div>暂无历史记录</div>
//       </div>
//     `;
//     return;
//   }
  
//   container.innerHTML = state.history.slice(0, 50).map(task => {
//     const platform = task.platform || 'pending';
//     const platformInfo = PLATFORMS[platform] || { name: '未知', icon: '❓' };
//     const statusClass = task.status === 'success' ? 'text-green-600' : 'text-red-600';
//     const statusText = task.status === 'success' ? '成功' : '失败';
    
//     return `
//       <div class="task-item">
//         <div class="title">${escapeHtml(task.title || '无标题')}</div>
//         <div class="meta">
//           <span class="platform-badge ${platform}">${platformInfo.icon} ${platformInfo.name}</span>
//           <span class="${statusClass}">${statusText}</span>
//         </div>
//       </div>
//     `;
//   }).join('');
// }

function toggleTask(taskId) {
  const item = document.querySelector(`.task-item[data-task-id="${taskId}"]`);

  if (state.selectedTasks.has(taskId)) {
    state.selectedTasks.delete(taskId);
    item.classList.remove('selected');    
  } else {
    if (state.selectedTasks.size > 0) {
      state.selectedTasks.clear();
      document.querySelectorAll('.task-item.selected').forEach(item => {
        item.classList.remove('selected');
      });
    }
    state.selectedTasks.add(taskId);
    item.classList.add('selected');
  }

  updateDistributeBar();
}

function updateDistributeBar() {
  const taskCount = state.selectedTasks.size;
  const platformCount = state.selectedPlatforms.size;
  
  const platformNames = Array.from(state.selectedPlatforms).map(p => PLATFORMS[p]?.name || p);
  
  const countEl = document.getElementById('selectedCount');
  const platformEl = document.getElementById('selectedPlatform');
  const distributeBtn = document.getElementById('distributeBtn');
  const tabGroupInfo = document.getElementById('tabGroupInfo');
  
  if (countEl) countEl.textContent = taskCount;
  if (platformEl) platformEl.textContent = platformCount > 0 ? platformNames.join('、') : '未选择';
  if (distributeBtn) distributeBtn.disabled = !(taskCount > 0 && platformCount > 0);
  
  if (tabGroupInfo) {
    if (taskCount > 0 && platformCount > 0) {
      tabGroupInfo.innerHTML = `<span>💡</span><span>将打开 ${taskCount * platformCount} 个标签页</span>`;
    } else if (taskCount > 0) {
      tabGroupInfo.innerHTML = `<span>💡</span><span>已选择 ${taskCount} 个任务，请选择平台</span>`;
    } else if (platformCount > 0) {
      tabGroupInfo.innerHTML = `<span>💡</span><span>已选择 ${platformCount} 个平台，请选择任务</span>`;
    } else {
      tabGroupInfo.innerHTML = `<span>💡</span><span>选择平台和任务后点击分发</span>`;
    }
  }
}

// ==================== 分发 ====================

async function startDistribute() {
  const tasks = state.tasks.filter(t => state.selectedTasks.has(String(t.id)));
  if (tasks.length === 0) {
    alert('请选择要分发的视频任务');
    return;
  }

  const selectedPlatforms = Array.from(state.selectedPlatforms);
  const targets = [];

  for (const task of tasks) {
    const taskPlatforms = task.platform ? [task.platform] : selectedPlatforms;
    if (!taskPlatforms.length) {
      alert(`任务「${task.title || task.id}」没有平台，请先选择平台`);
      return;
    }

    for (const platform of taskPlatforms) {
      const platformInfo = PLATFORMS[platform];
      if (!platformInfo) continue;

      let publishUrl = task.payload?.publish_url || platformInfo.publishUrl;
      if (task.platform === platform) {
        try {
          const claimResult = await API.post(`/tasks/${task.id}/claim`, {});
          if (claimResult.code !== 0) {
            throw new Error(claimResult.msg || '认领任务失败');
          }
          publishUrl = claimResult.data?.publish_kit?.publish_url || publishUrl;
        } catch (error) {
          console.error('[Sidepanel] claim task failed:', error);
          alert(`任务「${task.title || task.id}」认领失败：${error.message}`);
          return;
        }
      }

      targets.push({ task, platform, publishUrl });
    }
  }

  if (!targets.length) {
    alert('请选择有效的发布平台');
    return;
  }

  const progress = document.getElementById('distributeProgress');
  const progressText = progress?.querySelector('.text');
  if (progress) progress.classList.remove('hidden');

  try {
    const allTabIds = [];

    for (const target of targets) {
      const platformInfo = PLATFORMS[target.platform];
      if (progressText) {
        progressText.textContent = `正在打开 ${platformInfo.name} 发布页面...`;
      }

      const tab = await chrome.tabs.create({
        url: target.publishUrl,
        active: allTabIds.length === 0
      });
      allTabIds.push(tab.id);

      await Storage.set('currentTask', { ...target.task, platform: target.platform });
      chrome.runtime.sendMessage({
        type: 'START_DISTRIBUTE',
        taskId: target.task.id,
        platform: target.platform,
        tabId: tab.id,
        taskData: { ...target.task, platform: target.platform }
      }).catch(() => {});
    }

    if (chrome.tabGroups) {
      try {
        const groupId = await chrome.tabs.group({ tabIds: allTabIds });
        const platformNames = [...new Set(targets.map(t => PLATFORMS[t.platform]?.name).filter(Boolean))].join('、');
        await chrome.tabGroups.update(groupId, {
          title: `📦 ${platformNames}分发`,
          color: 'blue'
        });
      } catch (e) {
        console.log('[Sidepanel] Tab grouping not supported');
      }
    }

    if (progress) progress.classList.add('hidden');

    state.selectedTasks.clear();
    state.selectedPlatforms.clear();
    document.querySelectorAll('.platform-btn').forEach(btn => btn.classList.remove('active'));
    renderTaskList();
    updateDistributeBar();

    showNotification(`已打开 ${allTabIds.length} 个平台发布页，请核对后手动发布`);
  } catch (error) {
    console.error('[Sidepanel] Distribute error:', error);
    if (progress) progress.classList.add('hidden');
    alert('分发失败: ' + error.message);
  }
}

// ==================== 设置 ====================

async function saveSettings() {
  const apiBase = document.getElementById('settingsApiBase')?.value.trim();
  if (!apiBase) {
    alert('请输入后台地址');
    return;
  }
  
  await Storage.setApiBase(apiBase);
  state.apiBase = apiBase;
  alert('设置已保存');
}

// ==================== 工具函数 ====================

function escapeHtml(str) {
  if (!str) return '';
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

function formatDate(dateStr) {
  if (!dateStr) return '';
  const date = new Date(dateStr);
  return date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' });
}

function showNotification(message) {
  const toast = document.createElement('div');
  toast.className = 'toast';
  toast.textContent = message;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 3000);
}
