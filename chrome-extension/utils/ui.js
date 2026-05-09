/**
 * 视频分发助手 - UI 组件模块（统一任务面板）
 */

const UI = {
  panel: null,
  currentPlatform: null,
  callbacks: {},

  /**
   * 注册回调
   */
  on(event, callback) {
    if (!this.callbacks[event]) {
      this.callbacks[event] = [];
    }
    this.callbacks[event].push(callback);
  },

  /**
   * 触发回调
   */
  emit(event, data) {
    if (this.callbacks[event]) {
      this.callbacks[event].forEach(cb => cb(data));
    }
  },

  /**
   * 创建任务面板
   */
  createTaskPanel(container) {
    this.removeTaskPanel();
    
    this.panel = document.createElement('div');
    this.panel.id = 'distribute-task-panel';
    this.panel.innerHTML = this.getPanelHTML();
    
    container.appendChild(this.panel);
    
    // 绑定事件
    this.bindPanelEvents();
    
    return this.panel;
  },

  /**
   * 获取面板 HTML
   */
  getPanelHTML() {
    return `
      <style>
        #distribute-task-panel {
          position: fixed;
          bottom: 20px;
          right: 20px;
          width: 380px;
          max-height: 70vh;
          background: white;
          border-radius: 16px;
          box-shadow: 0 8px 40px rgba(0,0,0,0.15);
          z-index: 99999;
          font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
          overflow: hidden;
          display: flex;
          flex-direction: column;
          animation: slideUp 0.3s ease;
        }
        @keyframes slideUp {
          from { transform: translateY(100%); opacity: 0; }
          to { transform: translateY(0); opacity: 1; }
        }
        
        /* 头部 */
        .panel-header {
          padding: 16px 20px;
          background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
          color: white;
          display: flex;
          justify-content: space-between;
          align-items: center;
        }
        .panel-header h3 {
          margin: 0;
          font-size: 16px;
          font-weight: 600;
          display: flex;
          align-items: center;
          gap: 8px;
        }
        .panel-close {
          background: rgba(255,255,255,0.2);
          border: none;
          color: white;
          width: 28px;
          height: 28px;
          border-radius: 50%;
          cursor: pointer;
          font-size: 18px;
        }
        .panel-close:hover {
          background: rgba(255,255,255,0.3);
        }
        
        /* 工具栏 */
        .panel-toolbar {
          display: flex;
          gap: 8px;
          padding: 12px 16px;
          background: #f8f9fa;
          border-bottom: 1px solid #e9ecef;
          flex-wrap: wrap;
        }
        .toolbar-btn {
          flex: 1;
          min-width: 80px;
          padding: 8px 12px;
          border: 1px solid #dee2e6;
          border-radius: 8px;
          background: white;
          color: #495057;
          font-size: 13px;
          cursor: pointer;
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
          transition: all 0.2s;
        }
        .toolbar-btn:hover {
          border-color: #667eea;
          color: #667eea;
          background: #f0f1ff;
        }
        .toolbar-btn:active {
          transform: scale(0.98);
        }
        .toolbar-btn.loading {
          opacity: 0.6;
          pointer-events: none;
        }
        .toolbar-btn .spinner {
          width: 14px;
          height: 14px;
          border: 2px solid #dee2e6;
          border-top-color: #667eea;
          border-radius: 50%;
          animation: spin 0.8s linear infinite;
        }
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
        
        /* 账号信息区域 */
        .account-section {
          padding: 16px;
          background: white;
          border-bottom: 1px solid #e9ecef;
        }
        .account-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 12px;
        }
        .account-title {
          font-size: 14px;
          font-weight: 600;
          color: #212529;
        }
        .account-refresh {
          font-size: 12px;
          color: #667eea;
          cursor: pointer;
        }
        .account-refresh:hover {
          text-decoration: underline;
        }
        .account-info {
          display: flex;
          align-items: center;
          gap: 12px;
        }
        .account-avatar {
          width: 48px;
          height: 48px;
          border-radius: 50%;
          background: #e9ecef;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 24px;
          overflow: hidden;
        }
        .account-avatar img {
          width: 100%;
          height: 100%;
          object-fit: cover;
        }
        .account-details {
          flex: 1;
        }
        .account-name {
          font-size: 15px;
          font-weight: 600;
          color: #212529;
        }
        .account-stats {
          font-size: 12px;
          color: #6c757d;
          margin-top: 4px;
        }
        .account-empty {
          text-align: center;
          padding: 16px;
          color: #6c757d;
          font-size: 13px;
        }
        
        /* 作品列表区域 */
        .works-section {
          flex: 1;
          overflow-y: auto;
          padding: 16px;
        }
        .works-header {
          font-size: 14px;
          font-weight: 600;
          color: #212529;
          margin-bottom: 12px;
        }
        .works-list {
          display: flex;
          flex-direction: column;
          gap: 8px;
        }
        .work-item {
          display: flex;
          gap: 12px;
          padding: 10px;
          border: 1px solid #e9ecef;
          border-radius: 8px;
          cursor: pointer;
          transition: all 0.2s;
        }
        .work-item:hover {
          border-color: #667eea;
          background: #f8f9ff;
        }
        .work-item.selected {
          border-color: #667eea;
          background: #f0f1ff;
        }
        .work-thumb {
          width: 80px;
          height: 60px;
          border-radius: 6px;
          background: #e9ecef;
          overflow: hidden;
          flex-shrink: 0;
        }
        .work-thumb img {
          width: 100%;
          height: 100%;
          object-fit: cover;
        }
        .work-info {
          flex: 1;
          min-width: 0;
        }
        .work-title {
          font-size: 13px;
          font-weight: 500;
          color: #212529;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .work-meta {
          font-size: 11px;
          color: #6c757d;
          margin-top: 4px;
        }
        .work-empty {
          text-align: center;
          padding: 24px;
          color: #6c757d;
          font-size: 13px;
        }
        
        /* 任务填写区域 */
        .task-section {
          padding: 16px;
          background: #f8f9fa;
          border-top: 1px solid #e9ecef;
        }
        .task-form {
          display: none;
        }
        .task-form.active {
          display: block;
        }
        .form-group {
          margin-bottom: 12px;
        }
        .form-label {
          font-size: 12px;
          font-weight: 500;
          color: #495057;
          margin-bottom: 4px;
          display: block;
        }
        .form-input {
          width: 100%;
          padding: 8px 12px;
          border: 1px solid #dee2e6;
          border-radius: 6px;
          font-size: 13px;
          box-sizing: border-box;
        }
        .form-input:focus {
          outline: none;
          border-color: #667eea;
        }
        .form-textarea {
          min-height: 60px;
          resize: vertical;
        }
        .form-tags {
          display: flex;
          flex-wrap: wrap;
          gap: 6px;
        }
        .form-tag {
          padding: 4px 10px;
          background: #e9ecef;
          border-radius: 4px;
          font-size: 12px;
          cursor: pointer;
        }
        .form-tag:hover {
          background: #dee2e6;
        }
        .task-actions {
          display: flex;
          gap: 8px;
          margin-top: 12px;
        }
        .task-btn {
          flex: 1;
          padding: 10px;
          border: none;
          border-radius: 8px;
          font-size: 14px;
          font-weight: 500;
          cursor: pointer;
        }
        .task-btn.primary {
          background: #667eea;
          color: white;
        }
        .task-btn.primary:hover {
          background: #5a6fd6;
        }
        .task-btn.secondary {
          background: #e9ecef;
          color: #495057;
        }
        .task-btn:disabled {
          opacity: 0.5;
          cursor: not-allowed;
        }
        
        /* 状态显示 */
        .status-indicator {
          display: inline-flex;
          align-items: center;
          gap: 4px;
          padding: 4px 8px;
          border-radius: 4px;
          font-size: 11px;
        }
        .status-indicator.success {
          background: #d4edda;
          color: #155724;
        }
        .status-indicator.error {
          background: #f8d7da;
          color: #721c24;
        }
        .status-indicator.loading {
          background: #cce5ff;
          color: #004085;
        }
        
        /* Toast 提示 */
        .toast {
          position: fixed;
          bottom: 100px;
          right: 20px;
          padding: 12px 20px;
          background: #333;
          color: white;
          border-radius: 8px;
          font-size: 13px;
          z-index: 100000;
          animation: fadeIn 0.3s ease;
        }
        .toast.success {
          background: #28a745;
        }
        .toast.error {
          background: #dc3545;
        }
        @keyframes fadeIn {
          from { opacity: 0; transform: translateY(20px); }
          to { opacity: 1; transform: translateY(0); }
        }
      </style>
      
      <div class="panel-header">
        <h3>
          <span>📤</span>
          <span id="panel-title">视频分发助手</span>
        </h3>
        <button class="panel-close" id="panel-close-btn">×</button>
      </div>
      
      <div class="panel-toolbar">
        <button class="toolbar-btn" id="btn-get-account">
          <span>👤</span>
          <span>获取账号</span>
        </button>
        <button class="toolbar-btn" id="btn-get-works">
          <span>📋</span>
          <span>获取作品</span>
        </button>
        <!--button class="toolbar-btn" id="btn-fill-form">
          <span>✏️</span>
          <span>填写任务</span>
        </button-->
        <button class="toolbar-btn" id="btn-auto-publish">
          <span>🚀</span>
          <span>自动发布</span>
        </button>
      </div>
      
      <div class="account-section">
        <div class="account-header">
          <span class="account-title">账号信息</span>
          <span class="account-refresh" id="refresh-account">刷新</span>
        </div>
        <div id="account-content">
          <div class="account-empty">点击"获取账号"按钮获取账号信息</div>
        </div>
      </div>
      
      <div class="works-section">
        <div class="works-header">最近作品</div>
        <div class="works-list" id="works-list">
          <div class="work-empty">点击"获取作品"按钮获取作品列表</div>
        </div>
      </div>
      
      <!--div class="task-section">
        <div class="task-form" id="task-form">
          <div class="form-group">
            <label class="form-label">标题</label>
            <input type="text" class="form-input" id="task-title" placeholder="输入视频标题">
          </div>
          <div class="form-group">
            <label class="form-label">描述</label>
            <textarea class="form-input form-textarea" id="task-desc" placeholder="输入视频描述"></textarea>
          </div>
          <div class="form-group">
            <label class="form-label">标签（点击添加）</label>
            <input type="text" class="form-input" id="task-tags-input" placeholder="输入标签后按回车">
            <div class="form-tags" id="task-tags-list"></div>
          </div>
          <div class="task-actions">
            <button class="task-btn secondary" id="task-cancel-btn">取消</button>
            <button class="task-btn primary" id="task-submit-btn">确认填写</button>
          </div>
        </div>
      </div-->
    `;
  },

  /**
   * 绑定面板事件
   */
  bindPanelEvents() {
    // 关闭按钮
    document.getElementById('panel-close-btn').addEventListener('click', () => {
      this.removeTaskPanel();
    });

    var bind = {
      'btn-get-account': 'getAccount',
      'btn-get-works':'getWorks',
      'refresh-account':'getAccount',
      'btn-auto-publish':'autoPublish'
    }

    for (var key in bind) {
      let value = bind[key]
      document.getElementById(key).addEventListener('click', () => {
        this.emit(value);
      });
    }

    // 工具栏按钮
    // document.getElementById('btn-get-account').addEventListener('click', () => {
    //   this.emit('getAccount');
    // });

    // document.getElementById('btn-get-works').addEventListener('click', () => {
    //   this.emit('getWorks');
    // });

    // // 刷新账号
    // document.getElementById('refresh-account').addEventListener('click', () => {
    //   this.emit('getAccount');
    // });

    // document.getElementById('btn-auto-publish').addEventListener('click', () => {
    //   this.emit('autoPublish');
    // });

    // document.getElementById('btn-fill-form').addEventListener('click', () => {
    //   this.toggleTaskForm();
    // });



    // 任务表单
    // document.getElementById('task-cancel-btn').addEventListener('click', () => {
    //   this.hideTaskForm();
    // });

    // document.getElementById('task-submit-btn').addEventListener('click', () => {
    //   this.submitTask();
    // });

    // 标签输入
    // const tagsInput = document.getElementById('task-tags-input');
    // tagsInput.addEventListener('keydown', (e) => {
    //   if (e.key === 'Enter') {
    //     e.preventDefault();
    //     const tag = tagsInput.value.trim();
    //     if (tag) {
    //       this.addTag(tag);
    //       tagsInput.value = '';
    //     }
    //   }
    // });
  },

  /**
   * 显示/隐藏任务表单
   */
  // toggleTaskForm() {
  //   const form = document.getElementById('task-form');
  //   form.classList.toggle('active');
  // },

  /**
   * 隐藏任务表单
   */
  // hideTaskForm() {
  //   const form = document.getElementById('task-form');
  //   form.classList.remove('active');
  // },

  /**
   * 添加标签
   */
  // addTag(tag) {
  //   const tagsList = document.getElementById('task-tags-list');
  //   const existingTags = tagsList.querySelectorAll('.form-tag');
  //   const existingTexts = Array.from(existingTags).map(t => t.textContent);
    
  //   if (!existingTexts.includes(tag)) {
  //     const tagEl = document.createElement('span');
  //     tagEl.className = 'form-tag';
  //     tagEl.textContent = tag;
  //     tagEl.addEventListener('click', () => tagEl.remove());
  //     tagsList.appendChild(tagEl);
  //   }
  // },

  /**
   * 获取标签列表
   */
  // getTags() {
  //   const tagsList = document.getElementById('task-tags-list');
  //   return Array.from(tagsList.querySelectorAll('.form-tag')).map(t => t.textContent);
  // },

  /**
   * 提交任务
   */
  // submitTask() {
  //   const title = document.getElementById('task-title').value;
  //   const desc = document.getElementById('task-desc').value;
  //   const tags = this.getTags();
    
  //   this.emit('fillForm', { title, description: desc, tags });
  //   this.hideTaskForm();
  // },

  /**
   * 设置任务表单值
   */
  // setTaskForm(task) {
  //   document.getElementById('task-title').value = task.title || '';
  //   document.getElementById('task-desc').value = task.description || '';
    
  //   // 清空并设置标签
  //   const tagsList = document.getElementById('task-tags-list');
  //   tagsList.innerHTML = '';
  //   if (task.tags && task.tags.length) {
  //     task.tags.forEach(tag => this.addTag(tag));
  //   }
  // },

  /**
   * 显示账号信息
   */
  showAccount(account) {
    const content = document.getElementById('account-content');
    if (!account) {
      content.innerHTML = '<div class="account-empty">未获取到账号信息</div>';
      return;
    }
    
    content.innerHTML = `
      <div class="account-info">
        <div class="account-avatar">
          ${account.avatar_url ? `<img src="${account.avatar_url}" alt="avatar">` : '👤'}
        </div>
        <div class="account-details">
          <div class="account-name">${account.account_name || '未知'}</div>
          <div class="account-stats">
            ${account.fans_count ? `粉丝: ${this.formatNumber(account.fans_count)}` : ''}
            ${account.like_count ? `获赞: ${this.formatNumber(account.like_count)}` : ''}
          </div>
        </div>
      </div>
    `;
  },

  /**
   * 显示作品列表
   */
  showWorks(works) {
    const list = document.getElementById('works-list');
    if (!works || works.length === 0) {
      list.innerHTML = '<div class="work-empty">暂无作品</div>';
      return;
    }
    
    list.innerHTML = works.map(work => `
      <div class="work-item" data-id="${work.item_id}">
        <div class="work-thumb">
          ${work.cover_url ? `<img src="${work.cover_url}" alt="cover">` : ''}
        </div>
        <div class="work-info">
          <div class="work-title">${work.title || work.description || '无标题'}</div>
          <div class="work-meta">
            时间: ${this.formatDate(work.publish_time)} 
            播放: ${this.formatNumber(work.play_count)} 
            赞: ${this.formatNumber(work.like_count)} 
          </div>
        </div>
      </div>
    `).join('');

    // 绑定作品点击事件
    // list.querySelectorAll('.work-item').forEach(item => {
    //   item.addEventListener('click', () => {
    //     const workId = item.dataset.id;
    //     const work = works.find(w => (w.aweme_id || w.id) === workId);
    //     this.emit('selectWork', work);
    //   });
    // });
  },

  /**
   * 设置按钮加载状态
   */
  setButtonLoading(btnId, loading) {
    const btn = document.getElementById(btnId);
    if (!btn) return;
    
    if (loading) {
      btn.classList.add('loading');
      btn.dataset.originalHTML = btn.innerHTML;
      btn.innerHTML = '<span class="spinner"></span><span>加载中...</span>';
    } else {
      btn.classList.remove('loading');
      btn.innerHTML = btn.dataset.originalHTML || btn.innerHTML;
    }
  },

  /**
   * 显示提示
   */
  showToast(message, type = 'info') {
    const existing = document.querySelector('.toast');
    if (existing) existing.remove();
    
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    
    setTimeout(() => toast.remove(), 3000);
  },

  /**
   * 移除任务面板
   */
  removeTaskPanel() {
    if (this.panel && this.panel.parentNode) {
      this.panel.parentNode.removeChild(this.panel);
      this.panel = null;
    }
  },

  /**
   * 格式化数字
   */
  formatNumber(num) {
    if(!num){
      return 0
    }

    if (num >= 100000000) {
      return (num / 100000000).toFixed(1) + '亿';
    }
    if (num >= 10000) {
      return (num / 10000).toFixed(1) + '万';
    }
    return num.toString();
  },

  /**
   * 格式化日期
   */
  formatDate(timestamp) {
    if (typeof timestamp === 'string') {
      timestamp = parseInt(timestamp) * 1000;
    }
    const date = new Date(timestamp);
    return `${date.getMonth() + 1}/${date.getDate()} ${date.getHours()}:${String(date.getMinutes()).padStart(2, '0')}`;
  }
};

// 导出
window.DistributeUI = UI;
