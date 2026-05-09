/**
 * 通用初始化脚本
 */

$(document).ready(function () {
  let pageName = location.pathname.split('/').pop()
  if (pageName.endsWith('.html')) {
      pageName = pageName.slice(0, -5)
  }
  let search = location.search
  let dataSource = `/appdata/${pageName}${search}`

  // 获取配置
  const config = window.APP_CONFIG || {
      baseUrl: '/',
      apiBaseUrl: '/api',
      staticBaseUrl: '/static'
  };
  
  // 初始化 AppManager (全局变量)
  window.app = new AppManager('body', {
      host: config.baseUrl,
      netHost: config.apiBaseUrl,
      loadDataErrorTip: false,
      path: {
          tpl: config.staticBaseUrl + '/template/'
      },
      v: 'v1',
      dataSource: dataSource
  });

  // 兼容写法
  app = window.app;

  // 页面加载完成后
  app.event('app:ready', function() {
    // 激活当前菜单
    activateCurrentMenu();
    
    // 加载用户信息
    loadUserInfo();
    
    // 初始化移动端菜单
    initMobileMenu();
    
    // 初始化退出登录
    initLogout();
  });

  // 激活当前菜单项
  function activateCurrentMenu() {
    const path = window.location.pathname;
    const links = document.querySelectorAll('#main-sidebar .sidebar-item');
    
    links.forEach(function(link) {
      const href = link.getAttribute('href');
      if (href && path === href) {
        link.classList.add('active');
      }
    });
  }

  // 加载用户信息
  function loadUserInfo() {
    const user = window.app.auth || {};
    const username = user.name || user.username || '用户';
    const initial = username.charAt(0).toUpperCase();
    
    // 侧边栏用户信息
    const $userAvatar = $('#sidebar-user-avatar');
    const $userName = $('#sidebar-user-name');
    if ($userAvatar.length) $userAvatar.text(initial);
    if ($userName.length) $userName.text(username);
    
    // 头部用户信息
    const $headerAvatar = $('#header-user-avatar');
    const $headerName = $('#header-user-name');
    if ($headerAvatar.length) $headerAvatar.text(initial);
    if ($headerName.length) $headerName.text(username);
  }

  // 初始化移动端菜单
  function initMobileMenu() {
    const $menuBtn = $('#header-menu-btn');
    const $sidebar = $('#main-sidebar');
    const $overlay = $('#sidebar-overlay');
    
    // 点击菜单按钮
    $menuBtn.on('click', function() {
      $sidebar.addClass('open');
      $overlay.addClass('active');
      $('body').css('overflow', 'hidden');
    });
    
    // 点击遮罩关闭
    $overlay.on('click', function() {
      $sidebar.removeClass('open');
      $overlay.removeClass('active');
      $('body').css('overflow', '');
    });
    
    // 点击侧边栏链接关闭
    $('#main-sidebar .sidebar-item').on('click', function() {
      if (window.innerWidth <= 768) {
        $sidebar.removeClass('open');
        $overlay.removeClass('active');
        $('body').css('overflow', '');
      }
    });
  }

  // 初始化退出登录
  function initLogout() {
    $('#logout-btn').on('click', function(e) {
      e.preventDefault();
      if (confirm('确定要退出登录吗？')) {
        app.setUserToken(null)
        window.location.href = '/app/login';
      }
    });
  }
});
