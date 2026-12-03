/**
 * 分发任务页面 - 组件化模式
 */
$(function() {
    'use strict';

    // 全局变量
    let currentPage = 1;
    let pageSize = 10;


    // 状态配置常量
    const statusConfig = {
        pending: { name: '待执行', icon: 'ri-time-line' },
        running: { name: '执行中', icon: 'ri-loader-4-line' },
        success: { name: '成功', icon: 'ri-check-line' },
        failed: { name: '失败', icon: 'ri-error-warning-line' }
    };

    // 页面初始化
    async function init() {
        console.log('分发任务页面初始化...');

        if (!window.app) {
            console.error('AppManager 未初始化');
            return;
        }

        if (!window.app.userToken) {
            window.location.href = '/app/login';
            return;
        }

        await window.app.start();

        // 加载任务列表
        await loadTasks();

        // 绑定事件
        bindEvents();
    }

    // 绑定事件
    function bindEvents() {
        // 创建任务按钮
        $(document).on('click', '#btn-create-task, #btn-create-task-empty', openTaskModal);

        // 关闭模态框
        $(document).on('click', '#btn-close-modal', closeTaskModal);
        AppManager.bindOverlayClose('#task-modal', closeTaskModal);

        // 表单提交
        $(document).on('submit', '#task-form', handleTaskSubmit);

        // AppManager 事件
        window.app.event('distribute:filter', function(params) {
            currentPage = 1;
            loadTasks(params);
        });

        window.app.event('distribute:pagination', function(page) {
            currentPage = page;
            loadTasks();
        });

        window.app.event('distribute:openModal', openTaskModal);
    }

    // 打开任务模态框
    async function openTaskModal() {
        $('#task-modal').addClass('show');

        // 加载视频列表
        await loadVideoSelect();
    }

    // 关闭任务模态框
    function closeTaskModal() {
        $('#task-modal').removeClass('show');

        // 重置表单
        document.getElementById('task-form').reset();
    }

    // 加载视频选择列表
    async function loadVideoSelect() {
        try {
            const result = await window.app.get('/medias', { limit: 100 });
            const videos = result.data || [];
            const select = document.getElementById('task-media');

            let html = '<option value="">请选择视频</option>';
            videos.forEach(video => {
                html += `<option value="${video.id}">${video.title || '未命名视频'}</option>`;
            });
            select.innerHTML = html;
        } catch (error) {
            console.error('加载视频列表失败:', error);
        }
    }

    // 加载账号列表


    // 处理任务提交
    async function handleTaskSubmit(e) {
        e.preventDefault();

        const mediaId = document.getElementById('task-media').value;
        if (!mediaId) {
            window.app.ui.error('请选择视频');
            return;
        }

        const title = document.getElementById('task-title').value;
        const description = document.getElementById('task-description').value;
        const tagsStr = document.getElementById('task-tags').value;
        const tags = tagsStr ? tagsStr.split(',').map(t => t.trim()).filter(t => t) : [];

        try {

      
            await window.app.post('/tasks', {
                media_id: mediaId,
                title: title,
                description: description,
                tags: tags
            });

            window.app.ui.success('任务创建成功！');
            closeTaskModal();
            loadTasks();
        } catch (error) {
            console.error('创建任务失败:', error);
            window.app.ui.error('创建任务失败: ' + error.message);
        }
    }

    // 加载任务列表
    async function loadTasks(filterParams) {
        try {
            // 从筛选组件获取参数
            const status = filterParams?.status || '';

            const params = { p: currentPage, size: pageSize };
            if (status) params.status = status;

            const result = await window.app.get('/tasks', params);
            const tasks = result.data || [];
            const total = result.total || tasks.length;
            const totalPages = Math.ceil(total / pageSize);

            console.log('加载任务列表:', tasks);

            const formattedTasks = tasks.map(formatTask);
            window.app.reloadById('distribute-list', { 
                tasks: formattedTasks,
                hasTasks: !!formattedTasks.length 
            });

            // ✅ 刷新分页
            window.app.reloadById('texts-pagination', {
                currentPage: currentPage,
                totalPages: totalPages,
                total: total
            });
        } catch (error) {
            console.error('加载任务列表失败:', error);
        }
    }

    // 格式化任务数据
    function formatTask(task) {
        const statusInfo = statusConfig[task.status] || { name: task.status, icon: 'ri-question-line' };
        

        return {...task, ...{
            statusText: statusInfo.name,
            statusIcon: statusInfo.icon,
            created_at: new Date(task.created_at).toLocaleString('zh-CN')
        }};
    }

    // 删除任务
    async function deleteTask(id) {
        const ok = await AppManager.confirm({ title: '删除任务', content: '确定要删除这个任务吗？' });
        if (!ok) return;
        try {
            await window.app.delete('/' + id);
            loadTasks();
        } catch (error) {
            console.error('删除任务失败:', error);
            window.app.ui.error('删除任务失败: ' + error.message);
        }
    }

    // 查看任务
    function viewTask(id) {
        window.location.href = `/tasks/${id}`;
    }

    // 初始化
    init();
});
