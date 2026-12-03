/**
 * 仪表盘页面
 * 使用 jQuery 操作 DOM
 */
$(function() {
    'use strict';

    // 获取问候语
    function getGreeting() {
        const hour = new Date().getHours();
        if (hour < 6) return '凌晨好';
        if (hour < 9) return '早上好';
        if (hour < 12) return '上午好';
        if (hour < 14) return '中午好';
        if (hour < 18) return '下午好';
        if (hour < 22) return '晚上好';
        return '夜深了';
    }

    // 页面初始化
    async function init() {
        console.log('仪表盘页面初始化...');

        // 检查登录
        if (!window.app.userToken) {
            window.location.href = '/app/login';
            return;
        }

        // 等待 AppManager 初始化
        await window.app.start();

        // 获取用户信息
        const user = window.app.auth || {};
        const username = user.nickname || '用户';

        // 渲染欢迎区域
        renderWelcome(username);

        // 绑定事件
        bindEvents();

        // 加载统计数据
        loadStats();

        // 加载最近任务
        loadRecentTasks();
    }

    // 绑定事件
    function bindEvents() {
        // 通知按钮
        $('#btn-notifications').on('click', function() {
            window.app?.ui?.info?.('暂无新通知');
        });

        // 设置按钮
        $('#btn-settings').on('click', function() {
            window.location.href = '/app/settings';
        });

        // 搜索框回车
        $('#header-search-input').on('keypress', function(e) {
            if (e.which === 13) {
                const keyword = $(this).val().trim();
                if (keyword) {
                    window.location.href = '/app/medias?search=' + encodeURIComponent(keyword);
                }
            }
        });
    }

    // 渲染欢迎区域
    function renderWelcome(username) {
        $('#welcome-title').text(getGreeting() + '，' + username);
        $('#welcome-subtitle').text('管理你的视频内容，轻松分发到各大平台');
    }

    // 加载统计数据
    function loadStats() {
        window.app.get('/stats').then(function(res) {
          if(res.data){
            var stats = res.data
            var new_data = {
              data:[{
                iconClass:'red',
                icon:'ri-video-line',
                value:stats.video_count,
                label:'视频总数'
              },{
                iconClass:'sand',
                icon:'ri-folder-image-line',
                value:stats.media_count,
                label:'素材总数'
              },{
                iconClass:'warm',
                icon:'ri-video-line',
                value:stats.task_count,
                label:'任务总数'
              },{
                iconClass:'green',
                icon:'ri-check-line',
                value:stats.published_count,
                label:'成功发布'
              }]
            }
            app.reloadById('stats', new_data)
          }
        })
    }

    // 平台配置
    const platformConfig = {
        weixin: { name: '视频号', class: 'weixin' },
        douyin: { name: '抖音', class: 'douyin' },
        xiaohongshu: { name: '小红书', class: 'xiaohongshu' },
        bilibili: { name: 'B站', class: 'bilibili' },
        weibo: { name: '微博', class: 'weibo' }
    };

    // 状态配置
    const statusConfig = {
        pending: { text: '待执行', class: 'pending' },
        running: { text: '执行中', class: 'pending' },
        success: { text: '成功', class: 'success' },
        failed: { text: '失败', class: 'failed' }
    };

    // 加载最近任务
    function loadRecentTasks() {
        window.app.get('/tasks', { limit: 5 }).then(function(res) {
            var tasks = res.data || [];
            
            // 格式化任务数据
            var formattedTasks = tasks.map(function(task) {
                var platform = platformConfig[task.platform] || { name: task.platform, class: '' };
                var status = statusConfig[task.status] || { text: task.status, class: 'pending' };
                var createdAt = task.created_at 
                    ? new Date(task.created_at).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
                    : '-';
                
                return {
                    id: task.id,
                    title: task.title || '未命名任务',
                    thumb: task.thumbnail || '',
                    platform: platform.class,
                    platformName: platform.name,
                    createdAt: createdAt,
                    status: status.class,
                    statusText: status.text
                };
            });
            
            // 使用 reloadById 刷新模块
            app.reloadById('recent-tasks', {
                data: formattedTasks,
                hasTasks: formattedTasks.length > 0
            });
        }).catch(function(error) {
            console.error('加载最近任务失败:', error);
        });
    }

    // 启动
    init();
});
