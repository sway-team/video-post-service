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
      v: 'v3',
      dataSource: dataSource
  });

  // 兼容写法
  app = window.app;

  // 兼容页面脚本中使用的 app.ui.* 提示接口
  // （AppManager 本身提供 tip / stip / etip / loading，页面脚本写的是 app.ui.xxx）
  var uiLoading = function (msg) {
    if (typeof app.loading === 'function' && app.element && app.element.get('loading')) {
      app.loading(true);
      return;
    }
    app.tip(msg || '处理中...', 'info');
  };
  uiLoading.close = function () {
    if (typeof app.loading === 'function' && app.element && app.element.get('loading')) {
      app.loading(false);
    }
  };
  window.app.ui = {
    loading: uiLoading,
    success: function (msg) { app.tip(msg || '操作成功', 'success'); },
    error: function (msg) { app.tip(msg || '操作失败', 'error'); },
    warning: function (msg) { app.tip(msg || '请注意', 'warning'); },
    info: function (msg) { app.tip(msg || '', 'info'); }
  };

  // 遮罩点击关闭：只在「按下和抬起都落在遮罩空白处、且没有明显拖动」时才触发。
  // 直接绑 click 会在弹窗内选文字、拖选、轻微平移时误关，这里用 mousedown 记录起点 + 位移阈值兜住。
  // 用法：AppManager.bindOverlayClose('#xxx-modal', closeFn)；不传 closeFn 时默认 removeClass('show')
  AppManager.bindOverlayClose = function (selector, onClose) {
    var threshold = 8;
    var down = null;

    $(document).on('mousedown', selector, function (e) {
      // 只有按在遮罩本身（不是里面的对话框）才记录
      down = (e.target === this) ? { el: this, x: e.clientX, y: e.clientY } : null;
    });

    $(document).on('mouseup', selector, function (e) {
      var start = down;
      down = null;
      if (!start || start.el !== this) return;
      if (e.target !== this) return;
      if (Math.abs(e.clientX - start.x) + Math.abs(e.clientY - start.y) > threshold) return;
      if (typeof onClose === 'function') {
        onClose.call(this, e);
      } else {
        $(this).removeClass('show');
      }
    });
  };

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
    const username = user.nickname || user.name || user.username || '用户';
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

    // 角色 + token 余额（以 /auth/me 为准，页面配置里的可能是旧数据）
    const applyIdentity = function (info) {
      const u = info.user || user;
      const q = info.quota || {};
      const roleText = (u.is_admin ? '管理员' : '创作者') +
        (typeof q.balance === 'number' ? ' · ' + q.balance + ' token' : '');
      $('#sidebar-user-role').text(roleText);

      // 非管理员隐藏管理员菜单（用户与额度）
      if (!u.is_admin) {
        document.querySelectorAll('[data-admin-only]').forEach(function (el) { el.remove(); });
      }
    };

    if (app.get && app.userToken) {
      app.get('/auth/me').then(function (res) {
        if (res && res.code === 0) applyIdentity(res.data || {});
        else applyIdentity({ user: user, quota: {} });
      }).catch(function () { applyIdentity({ user: user, quota: {} }); });
    } else {
      applyIdentity({ user: user, quota: {} });
    }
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
