/**
 * 视频分发助手 - 平台基类
 */

class PlatformBase {
  constructor(name) {
    this.name = name;
    this.platform = name; // 平台标识
  }

  /**
   * 获取平台名称
   */
  getName() {
    return this.name;
  }

  /**
   * 获取平台标识
   */
  getPlatform() {
    return this.platform;
  }

  /**
   * 获取当前页面 URL 模式
   */
  getPagePattern() {
    throw new Error('子类必须实现 getPagePattern()');
  }

  /**
   * 判断是否为支持的页面
   */
  isSupportedPage() {
    return window.location.href.match(this.getPagePattern());
  }
  /**
   * 等待元素出现
   */
  async waitForElement(selector, timeout = 10000) {
    return new Promise((resolve, reject) => {
      const element = document.querySelector(selector);
      if (element) return resolve(element);
      
      const startTime = Date.now();
      const observer = new MutationObserver(() => {
        const el = document.querySelector(selector);
        if (el) {
          resolve(el);
          observer.disconnect();
        }
      });
      
      observer.observe(document.body, { childList: true, subtree: true });
      
      const checkTimeout = setInterval(() => {
        if (Date.now() - startTime >= timeout) {
          observer.disconnect();
          clearInterval(checkTimeout);
          reject(new Error(`元素 ${selector} 在 ${timeout}ms 内未找到`));
        }
      }, 1000);
    });
  }

  /**
   * 模拟输入
   */
  simulateInput(element, value) {
    // 聚焦
    element.focus();
    
    // 清空
    element.value = '';
    
    // 设置值
    element.value = value;
    
    // 触发事件
    element.dispatchEvent(new Event('input', { bubbles: true }));
    element.dispatchEvent(new Event('change', { bubbles: true }));
    
    // 失焦
    element.blur();
  }

  /**
   * 获取账号信息（需要子类实现）
   */
  async getAccountInfo() {
    throw new Error('子类必须实现 getAccountInfo()');
  }

  /**
   * 获取作品列表（需要子类实现）
   */
  async getWorksList() {
    throw new Error('子类必须实现 getWorksList()');
  }

  /**
   * 填写表单（需要子类实现）
   */
  async fillForm(task) {
    throw new Error('子类必须实现 fillForm(task)');
  }

  /**
   * 自动发布（需要子类实现）
   */
  async autoPublish() {
    throw new Error('子类必须实现 autoPublish()');
  }

  /**
   * 监听页面变化
   */
  // observePage(callback) {
  //   let lastUrl = window.location.href;
    
  //   const observer = new MutationObserver(() => {
  //     if (window.location.href !== lastUrl) {
  //       lastUrl = window.location.href;
  //       callback(window.location.href);
  //     }
  //   });
    
  //   observer.observe(document.body, { childList: true, subtree: true });
    
  //   // 也监听 popstate（SPA 页面导航）
  //   window.addEventListener('popstate', () => {
  //     if (window.location.href !== lastUrl) {
  //       lastUrl = window.location.href;
  //       callback(window.location.href);
  //     }
  //   });
  // }
}

// 平台管理器
const PlatformManager = {
  platforms: {},
  currentPlatform: null,

  /**
   * 注册平台
   */
  register(platform) {
    this.platforms[platform.getPlatform()] = platform;
    console.log(`[PlatformManager] 注册平台: ${platform.getName()}`);
  },

  /**
   * 获取平台
   */
  get(platformName) {
    return this.platforms[platformName];
  },

  /**
   * 检测当前页面平台
   */
  detectCurrentPlatform() {
    for (const name in this.platforms) {
      const platform = this.platforms[name];
      if (platform.isSupportedPage()) {
        this.currentPlatform = platform;
        console.log(`[PlatformManager] 检测到平台: ${platform.getName()}`);
        return platform;
      }
    }
    return null;
  },

  /**
   * 获取当前平台
   */
  getCurrentPlatform() {
    if (!this.currentPlatform) {
      this.detectCurrentPlatform();
    }
    return this.currentPlatform;
  }
};

// 导出
window.PlatformBase = PlatformBase;
window.PlatformManager = PlatformManager;
