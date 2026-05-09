/**
 * Chrome 扩展配置
 * 这些配置会在构建时被替换为实际值
 */

const CONFIG = {
  // API 服务器配置
  API_BASE_URL: 'http://localhost:5000/api',
  
  // 后台管理地址
  ADMIN_URL: 'http://localhost:5000',
    
  // 平台配置
  PLATFORMS: {
    douyin: {
      name: '抖音',
      icon: '🎵',
      publishUrl: 'https://creator.douyin.com/publish/publish/'
    },
    xiaohongshu: {
      name: '小红书',
      icon: '📝',
      publishUrl: 'https://creator.xiaohongshu.com/publish/publish/'
    },
    bilibili: {
      name: 'B站',
      icon: '📺',
      publishUrl: 'https://member.bilibili.com/video/upload.html'
    },
    weibo: {
      name: '微博',
      icon: '📱',
      publishUrl: 'https://media.weibo.com/article/new'
    },
    wechat: {
      name: '视频号',
      icon: '💬',
      publishUrl: 'https://channels.weixin.qq.com/'
    }
  }
};

// 导出配置
window.EXTENSION_CONFIG = CONFIG;
