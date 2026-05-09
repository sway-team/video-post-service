/**
 * 设置页面脚本
 */

document.addEventListener('DOMContentLoaded', async () => {
  console.log('[Options] Initialized');
  
  // 加载保存的设置
  const result = await chrome.storage.local.get(['apiBase', 'authToken', 'user']);
  
  const apiBaseInput = document.getElementById('apiBase');
  if (apiBaseInput && result.apiBase) {
    apiBaseInput.value = result.apiBase;
  }
  
  // 显示登录状态
  updateLoginStatus(result);
  
  // 保存设置
  document.getElementById('saveBtn').addEventListener('click', async () => {
    const apiBase = document.getElementById('apiBase').value.trim();
    const statusEl = document.getElementById('status');
    
    try {
      await chrome.storage.local.set({ apiBase });
      
      statusEl.textContent = '✓ 设置已保存';
      statusEl.className = 'status success';
      statusEl.style.display = 'block';
      
      setTimeout(() => {
        statusEl.style.display = 'none';
      }, 2000);
      
    } catch (error) {
      statusEl.textContent = '✗ 保存失败: ' + error.message;
      statusEl.className = 'status error';
      statusEl.style.display = 'block';
    }
  });
  
  // 登出按钮
  const logoutBtn = document.getElementById('logoutBtn');
  if (logoutBtn) {
    logoutBtn.addEventListener('click', async () => {
      if (confirm('确定要退出登录吗？')) {
        await chrome.storage.local.remove(['authToken', 'user', 'syncTasks']);
        location.reload();
      }
    });
  }
  
  // 清除数据按钮
  const clearBtn = document.getElementById('clearBtn');
  if (clearBtn) {
    clearBtn.addEventListener('click', async () => {
      if (confirm('确定要清除所有本地任务数据吗？此操作不可恢复！')) {
        await chrome.storage.local.set({
          localTasks: [],
          syncTasks: []
        });
        
        const statusEl = document.getElementById('status');
        statusEl.textContent = '✓ 数据已清除';
        statusEl.className = 'status success';
        statusEl.style.display = 'block';
        
        setTimeout(() => {
          statusEl.style.display = 'none';
        }, 2000);
      }
    });
  }
  
  // 导出数据按钮
  const exportBtn = document.getElementById('exportBtn');
  if (exportBtn) {
    exportBtn.addEventListener('click', async () => {
      const data = await chrome.storage.local.get(null);
      
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      
      const a = document.createElement('a');
      a.href = url;
      a.download = `video-distribute-backup-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      
      URL.revokeObjectURL(url);
    });
  }
});

// 更新登录状态
function updateLoginStatus(result) {
  const loginStatusEl = document.getElementById('loginStatus');
  const logoutBtn = document.getElementById('logoutBtn');
  
  if (loginStatusEl) {
    if (result.authToken && result.user) {
      loginStatusEl.innerHTML = `
        <span style="color: #52c41a;">✓ 已登录</span>
        ${result.user.phone ? `<span style="margin-left: 8px; color: #666;">${result.user.phone}</span>` : ''}
      `;
      if (logoutBtn) logoutBtn.style.display = 'inline-block';
    } else {
      loginStatusEl.innerHTML = '<span style="color: #999;">未登录</span>';
      if (logoutBtn) logoutBtn.style.display = 'none';
    }
  }
}
