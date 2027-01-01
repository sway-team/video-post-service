/**
 * 视频分发助手 - 内容脚本主入口
 * 
 * 职责：
 * 1. 检测当前平台
 * 2. 初始化任务面板
 * 3. 处理与 background 的通信
 * 4. 协调各平台功能
 */

(function() {
  'use strict';

  // 当前任务
  let currentTask = null;
  let currentPlatform = null;
  
  // 防止重复加载
  if (window.__DistributeHelperLoaded) {
    console.log('[视频分发助手] 内容脚本已加载');
    return;
  }
  window.__DistributeHelperLoaded = true;
  
  // 等待 DOM 加载完成
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
  
  
  /**
   * 初始化
   */
  async function init() {
    console.log('[视频分发助手] 正在初始化...');
    
    // 初始化存储
    await initStorage();
    
    // 检测平台
    detectPlatform();
    
    // 设置消息监听
    setupMessageListener();
    
    // 初始化任务面板
    await initTaskPanel();
    
    console.log('[视频分发助手] 初始化完成');
  }
  
  /**
   * 初始化存储
   */
  async function initStorage() {
    // 加载 API 配置
    const apiBase = await Storage.getApiBase();
    API.baseUrl = apiBase;
    
    // 加载 Token
    const token = await Storage.getToken();
    if (token) {
      API.setToken(token);
    }
  }
  
  /**
   * 检测平台
   */
  function detectPlatform() {
    // 优先使用 PlatformManager 检测
    currentPlatform = PlatformManager.detectCurrentPlatform();
    
    if (currentPlatform) {
      console.log(`[视频分发助手] 当前平台: ${currentPlatform.getName()}`);
    } else {
      console.log('[视频分发助手] 未检测到支持的平台');
    }
  }
  
  /**
   * 设置消息监听
   */
  function setupMessageListener() {
    chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
      handleMessage(message, sendResponse);
      return true; // 保持消息通道
    });
  }
  
  /**
   * 处理消息
   */
  async function handleMessage(message, sendResponse) {
    console.log('[视频分发助手] 收到消息:', message.type);
    
    switch (message.type) {
      // case 'FILL_FORM':
      //   await handleFillForm(message);
      //   sendResponse({ success: true });
      //   break;
        
      // case 'GET_ACCOUNT':
      //   await handleGetAccount();
      //   sendResponse({ success: true });
      //   break;
        
      // case 'GET_WORKS':
      //   await handleGetWorks();
      //   sendResponse({ success: true });
      //   break;
        
      // case 'AUTO_PUBLISH':
      //   await handleAutoPublish();
      //   sendResponse({ success: true });
      //   break;
        
      case 'PAGE_READY':
        console.log('[视频分发助手] 页面就绪:', message.platform);
        break;
        
      default:
        console.log('[视频分发助手] 未知消息类型:', message.type);
    }
  }
  
  /**
   * 处理填写表单
   */
  // async function handleFillForm(message) {
  //   if (!currentPlatform) {
  //     UI.showToast('当前页面不支持填写表单', 'error');
  //     return;
  //   }
    
  //   currentTask = message.task;
    
  //   try {
  //     UI.setButtonLoading('btn-fill-form', true);
  //     UI.showToast('正在填写表单...', 'info');
      
  //     await currentPlatform.fillForm(currentTask);
      
  //     UI.showToast('表单填写完成', 'success');
  //   } catch (e) {
  //     console.error('[视频分发助手] 填写表单失败:', e);
  //     UI.showToast(e.message, 'error');
  //   } finally {
  //     UI.setButtonLoading('btn-fill-form', false);
  //   }
  // }
  
  /**
   * 处理获取账号
   */
  async function handleGetAccount() {
    if (!currentPlatform) {
      UI.showToast('当前页面不支持获取账号', 'error');
      return;
    }
    
    try {
      UI.setButtonLoading('btn-get-account', true);
      UI.showToast('正在获取账号信息...', 'info');
      
      const account = await currentPlatform.getAccountInfo();
      UI.showAccount(account);
      console.log('account', account);
      // 保存到存储
      await Storage.setAccount(currentPlatform.platform, account);
      await API.post('/api/plugin/account/sync', account);
      
      UI.showToast('账号信息获取成功', 'success');
    } catch (e) {
      console.error('[视频分发助手] 获取账号失败:', e);
      UI.showToast(e.message, 'error');
    } finally {
      UI.setButtonLoading('btn-get-account', false);
    }
  }
  
  /**
   * 处理获取作品
   */
  async function handleGetWorks() {
    if (!currentPlatform) {
      UI.showToast('当前页面不支持获取作品', 'error');
      return;
    }
    
    try {
      UI.setButtonLoading('btn-get-works', true);
      UI.showToast('正在获取作品列表...', 'info');
      
      const videos = await currentPlatform.getWorksList();
      UI.showWorks(videos);

      await API.post('/api/plugin/video/sync', {platform: currentPlatform.platform, videos:videos});
      
      UI.showToast(`获取到 ${videos.length} 个作品`, 'success');
    } catch (e) {
      console.error('[视频分发助手] 获取作品失败:', e);
      UI.showToast(e.message, 'error');
    } finally {
      UI.setButtonLoading('btn-get-works', false);
    }
  }
  
  /**
   * 处理自动发布
   */
  async function handleAutoPublish() {
    if (!currentPlatform) {
      UI.showToast('当前页面不支持自动发布', 'error');
      return;
    }
    
    try {
      UI.setButtonLoading('btn-auto-publish', true);
      UI.showToast('正在自动发布...', 'info');
      
      var currentTask = await Storage.get('currentTask');
      if(currentTask){
        console.log('[视频分发助手] currentTask:', currentTask);
        await currentPlatform.autoPublish(currentTask);
        UI.showToast('发布成功', 'success');
      }

    } catch (e) {
      console.error('[视频分发助手] 自动发布失败:', e);
      UI.showToast(e.message, 'error');
    } finally {
      UI.setButtonLoading('btn-auto-publish', false);
    }
  }
  
  /**
   * 初始化任务面板
   */
  async function initTaskPanel() {
    // 注册 UI 回调
    UI.on('getAccount', handleGetAccount);
    UI.on('getWorks', handleGetWorks);
    UI.on('autoPublish', handleAutoPublish);
    // UI.on('fillForm', handleFillForm);
    // UI.on('selectWork', handleSelectWork);
    UI.createTaskPanel(document.body);    

    if(currentPlatform){
      var account = await Storage.getAccount(currentPlatform.platform)
      account && UI.showAccount(account)
    }

    // 安全策略：打开平台页后不自动点击发布。
    // 由用户在插件面板确认文案、视频和封面后，再手动触发填写/发布流程。
    var currentTask = await Storage.get('currentTask');
    if (currentTask) {
      console.log('[视频分发助手] 已载入待确认任务:', currentTask.id || currentTask.task_id);
    }

    console.log('[视频分发助手] 任务面板已初始化');
  }
  
  /**
   * 处理选择作品
   */
  // function handleSelectWork(work) {
  //   console.log('[视频分发助手] 选择作品:', work);
    
  //   // 可以用于自动填充任务信息
  //   if (work) {
  //     // 显示作品信息到任务表单
  //     UI.setTaskForm({
  //       title: work.title || '',
  //       description: work.desc || '',
  //       tags: []
  //     });
  //     UI.toggleTaskForm();
  //   }
  // }
  
  // 导出到全局
  window.DistributeHelper = {
    version: '2.0.0',
    platform: currentPlatform,
    API,
    Storage,
    UI,
    PlatformManager,
  };
  
})();
