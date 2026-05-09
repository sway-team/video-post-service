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