/**
 * 视频分发助手 - API 通信模块
 */

const API = {
  baseUrl: window.EXTENSION_CONFIG?.API_BASE_URL || 'http://localhost:5000/api',
  token: null,

  /**
   * 设置 Token
   */
  setToken(token) {
    this.token = token;
  },

  /**
   * 获取请求头
   */
  getHeaders() {
    const headers = {
      'Content-Type': 'application/json'
    };
    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }
    return headers;
  },

  /**
   * GET 请求
   */
  async get(endpoint, params = {}) {
    const url = new URL(`${this.baseUrl}${endpoint}`);
    Object.keys(params).forEach(key => {
      if (params[key] !== undefined && params[key] !== null) {
        url.searchParams.append(key, params[key]);
      }
    });
    
    const response = await fetch(url.toString(), {
      method: 'GET',
      headers: this.getHeaders()
    });
    
    return this.handleResponse(response);
  },

  /**
   * POST 请求
   */
  async post(endpoint, data = {}) {
    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    
    return this.handleResponse(response);
  },

  /**
   * PUT 请求
   */
  async put(endpoint, data = {}) {
    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      method: 'PUT',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    
    return this.handleResponse(response);
  },

  /**
   * DELETE 请求
   */
  async delete(endpoint) {
    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      method: 'DELETE',
      headers: this.getHeaders()
    });
    
    return this.handleResponse(response);
  },

  /**
   * 处理响应
   */
  async handleResponse(response) {
    const text = await response.text();
    
    try {
      const data = JSON.parse(text);
      
      if (!response.ok) {
        throw new Error(data.msg || data.message || `HTTP ${response.status}`);
      }
      
      return data;
    } catch (e) {
      if (e instanceof SyntaxError) {
        throw new Error(`解析响应失败: ${text.substring(0, 100)}`);
      }
      throw e;
    }
  }
};

// 导出
window.DistributeAPI = API;
