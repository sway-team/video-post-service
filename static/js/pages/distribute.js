/**
 * 分发任务页面：一个 video 可创建抖音/小红书等多条平台任务。
 */
$(function () {
    'use strict';

    let currentPage = 1;
    const pageSize = 10;
    let currentTasks = [];
    let copyPreviewTimer = null;

    const statusConfig = {
        pending: { name: '待执行', icon: 'ri-time-line' },
        processing: { name: '执行中', icon: 'ri-loader-4-line' },
        submitted: { name: '已提交/审核中', icon: 'ri-shield-check-line' },
        running: { name: '执行中', icon: 'ri-loader-4-line' },
        success: { name: '已发布', icon: 'ri-check-line' },
        failed: { name: '失败', icon: 'ri-error-warning-line' },
        cancelled: { name: '已取消', icon: 'ri-forbid-line' }
    };

    function escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function formatDateTime(value) {
        if (!value) return '';
        const normalized = String(value).replace(' ', 'T');
        const date = new Date(normalized.endsWith('Z') ? normalized : normalized + 'Z');
        if (Number.isNaN(date.getTime())) return String(value);
        return date.toLocaleString('zh-CN', { hour12: false });
    }

    async function init() {
        if (!window.app) {
            console.error('AppManager 未初始化');
            return;
        }
        if (!window.app.userToken) {
            window.location.href = '/app/login';
            return;
        }

        await window.app.start();
        await loadTasks();
        bindEvents();
    }

    function bindEvents() {
        $(document).on('click', '#btn-create-task, #btn-create-task-empty', openTaskModal);
        $(document).on('click', '#btn-close-modal', closeTaskModal);
        AppManager.bindOverlayClose('#task-modal', closeTaskModal);
        $(document).on('submit', '#task-form', handleTaskSubmit);

        $(document).on('change', '#task-media, input[name="task-platform"], #task-auto-copy, #task-title, #task-description, #task-tags', scheduleCopyPreview);

        $(document).on('change', '#filter-platform, #filter-status', function () {
            currentPage = 1;
            loadTasks();
        });

        $(document).on('click', '.task-action-btn[data-action="publish"]', function (e) {
            e.stopPropagation();
            openPublishKit($(this).data('id'));
        });
        $(document).on('click', '.task-action-btn[data-action="auto-publish"]', function (e) {
            e.stopPropagation();
            startAutoPublish($(this).data('id'));
        });
        $(document).on('click', '.task-action-btn[data-action="copy"]', function (e) {
            e.stopPropagation();
            copyTaskText($(this).data('id'));
        });
        $(document).on('click', '.task-action-btn[data-action="delete"]', function (e) {
            e.stopPropagation();
            deleteTask($(this).data('id'));
        });

        $(document).on('click', '.pagination-btn[data-page]', function () {
            const page = parseInt($(this).data('page'), 10);
            if (!Number.isNaN(page)) {
                currentPage = page;
                loadTasks();
            }
        });

        window.app.event('distribute:filter', function (params) {
            currentPage = 1;
            loadTasks(params);
        });
        window.app.event('distribute:pagination', function (page) {
            currentPage = page;
            loadTasks();
        });
        window.app.event('distribute:openModal', openTaskModal);
    }

    function getSelectedPlatforms() {
        return $('input[name="task-platform"]:checked').map(function () {
            return $(this).val();
        }).get();
    }

    async function openTaskModal() {
        $('#task-modal').addClass('show');
        $('#task-form')[0].reset();
        $('#copy-preview').empty();
        await loadVideoSelect();
    }

    function closeTaskModal() {
        $('#task-modal').removeClass('show');
        $('#task-form')[0].reset();
        $('#copy-preview').empty();
    }

    async function loadVideoSelect() {
        const select = document.getElementById('task-media');
        const hint = document.getElementById('task-media-hint');
        select.innerHTML = '<option value="">加载中...</option>';

        try {
            const result = await window.app.get('/medias', { limit: 100, media_type: 'video' });
            const videos = result.data || [];
            if (!videos.length) {
                select.innerHTML = '<option value="">暂无视频素材</option>';
                hint.textContent = '当前素材库没有视频。请先上传 MP4/MOV，或先把网页动画工程导出为 MP4。';
                return;
            }

            select.innerHTML = '<option value="">请选择视频</option>' + videos.map(video => {
                const size = video.file_size ? `（${formatFileSize(video.file_size)}）` : '';
                return `<option value="${video.id}">${escapeHtml(video.title || '未命名视频')}${size}</option>`;
            }).join('');
            hint.textContent = '仅显示视频类型素材；发布前会检查视频文件是否可读取。';
        } catch (error) {
            console.error('加载视频列表失败:', error);
            select.innerHTML = '<option value="">视频列表加载失败</option>';
        }
    }

    function formatFileSize(bytes) {
        const units = ['B', 'KB', 'MB', 'GB'];
        let size = Number(bytes) || 0;
        let index = 0;
        while (size >= 1024 && index < units.length - 1) {
            size /= 1024;
            index += 1;
        }
        return `${size.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
    }

    function scheduleCopyPreview() {
        clearTimeout(copyPreviewTimer);
        copyPreviewTimer = setTimeout(refreshCopyPreview, 250);
    }

    async function refreshCopyPreview() {
        const mediaId = $('#task-media').val();
        const platforms = getSelectedPlatforms();
        const container = $('#copy-preview');

        if (!mediaId || !platforms.length) {
            container.empty();
            return;
        }

        const payload = {
            media_id: mediaId,
            platforms,
            auto_copy: $('#task-auto-copy').is(':checked'),
            title: $('#task-title').val().trim(),
            description: $('#task-description').val().trim(),
            tags: $('#task-tags').val().split(',').map(v => v.trim()).filter(Boolean)
        };

        const result = await window.app.post('/tasks/preview-copy', payload, { not_err_alert: true });
        if (result.code !== 0) {
            container.html(`<div class="copy-preview-empty">${escapeHtml(result.msg || '文案预览失败')}</div>`);
            return;
        }

        const copies = result.data.copies || {};
        container.html(platforms.map(platform => {
            const copy = copies[platform] || {};
            const tags = (copy.tags || []).map(tag => `<span class="copy-preview-tag">#${escapeHtml(tag)}</span>`).join('');
            return `
                <div class="copy-preview-card">
                    <div class="copy-preview-head">
                        <span>${escapeHtml(platformName(platform))}</span>
                        <span style="color:#91918c;font-weight:500;">${escapeHtml(copy.title?.length || 0)} 字标题</span>
                    </div>
                    <div class="copy-preview-title">${escapeHtml(copy.title || '（空标题）')}</div>
                    <div class="copy-preview-body">${escapeHtml(copy.description || '（无正文）')}</div>
                    ${tags ? `<div class="copy-preview-tags">${tags}</div>` : ''}
                </div>`;
        }).join(''));
    }

    function platformName(platform) {
        return { douyin: '抖音', xiaohongshu: '小红书', bilibili: 'B站', weibo: '微博', weixin: '视频号' }[platform] || platform || '通用平台';
    }

    async function handleTaskSubmit(event) {
        event.preventDefault();

        const mediaId = $('#task-media').val();
        const platforms = getSelectedPlatforms();
        if (!mediaId) {
            window.app.ui.error('请选择视频');
            return;
        }
        if (!platforms.length) {
            window.app.ui.error('请至少选择一个平台');
            return;
        }

        const payload = {
            media_id: Number(mediaId),
            platforms,
            auto_copy: $('#task-auto-copy').is(':checked'),
            title: $('#task-title').val().trim(),
            description: $('#task-description').val().trim(),
            tags: $('#task-tags').val().split(',').map(v => v.trim()).filter(Boolean)
        };

        const result = await window.app.post('/tasks', payload);
        if (result.code !== 0) return;

        const count = result.data.tasks?.length || 0;
        window.app.ui.success(`已生成 ${count} 条平台分发任务`);
        closeTaskModal();
        currentPage = 1;
        loadTasks();
    }

    async function loadTasks(filterParams) {
        const status = filterParams?.status ?? $('#filter-status').val() ?? '';
        const platform = filterParams?.platform ?? $('#filter-platform').val() ?? '';
        const params = { p: currentPage, size: pageSize };
        if (status) params.status = status;
        if (platform) params.platform = platform;

        const result = await window.app.get('/tasks', params);
        const tasks = result.data || [];
        currentTasks = tasks;
        const total = result.total || tasks.length;
        const totalPages = Math.max(1, Math.ceil(total / pageSize));

        window.app.reloadById('distribute-list', {
            tasks: tasks.map(formatTask),
            hasTasks: tasks.length > 0
        });
        renderPagination(total, totalPages);
    }

    function renderPagination(total, totalPages) {
        const container = document.getElementById('distribute-pagination');
        if (!container) return;
        if (total <= pageSize) {
            container.innerHTML = '';
            return;
        }

        let html = '<div class="pagination" style="display:flex;gap:8px;justify-content:center;margin-top:20px;">';
        html += `<button class="pagination-btn" data-page="${currentPage - 1}" ${currentPage <= 1 ? 'disabled' : ''}>上一页</button>`;
        html += `<span style="align-self:center;font-size:13px;color:#62625b;">${currentPage} / ${totalPages}，共 ${total} 条</span>`;
        html += `<button class="pagination-btn" data-page="${currentPage + 1}" ${currentPage >= totalPages ? 'disabled' : ''}>下一页</button>`;
        html += '</div>';
        container.innerHTML = html;
    }

    function formatTask(task) {
        const statusInfo = statusConfig[task.status] || { name: task.status, icon: 'ri-question-line' };
        return {
            ...task,
            statusText: statusInfo.name,
            statusIcon: statusInfo.icon,
            canAutoPublish: task.status === 'pending' || task.status === 'failed',
            created_at: formatDateTime(task.created_at),
            scheduled_at: formatDateTime(task.scheduled_at)
        };
    }

    async function startAutoPublish(taskId) {
        const ok = await AppManager.confirm({
            title: '启动本地自动发布',
            content: '将打开本机浏览器，自动上传视频、填充文案并提交。首次使用需要你扫码或完成验证码；确认继续吗？'
        });
        if (!ok) return;

        const result = await window.app.post('/publisher/start', {
            task_ids: [Number(taskId)],
            auto_submit: true,
            limit: 1
        });
        if (result.code !== 0) return;

        const runId = result.data?.run?.run_id;
        window.app.ui.success(runId ? `发布器已启动（${runId}），请在浏览器中完成登录` : '发布器已启动，请在浏览器中完成登录');
        setTimeout(loadTasks, 3000);
    }

    async function openPublishKit(taskId) {
        const kitResult = await window.app.get(`/tasks/${taskId}/publish-kit`);
        if (kitResult.code !== 0) return;
        const kit = kitResult.data || {};

        if (!kit.file_ready) {
            window.app.ui.error(kit.file_error || '视频文件未就绪，暂时不能打开发布页');
            return;
        }
        if (!kit.publish_url) {
            window.app.ui.error('该平台暂未配置发布页地址');
            return;
        }

        const popup = window.open('about:blank', '_blank');
        const claimResult = await window.app.post(`/tasks/${taskId}/claim`, {});
        if (claimResult.code !== 0) {
            popup?.close();
            return;
        }

        if (popup) {
            popup.location.href = kit.publish_url;
        } else {
            window.open(kit.publish_url, '_blank', 'noopener,noreferrer');
        }
        window.app.ui.success('已打开发布页，请核对内容后手动发布');
        loadTasks();
    }

    async function copyTaskText(taskId) {
        const task = currentTasks.find(item => String(item.id) === String(taskId));
        if (!task) return;

        const tags = (task.tags || []).map(tag => tag.startsWith('#') ? tag : `#${tag}`).join(' ');
        const text = [task.title, task.description, tags].filter(Boolean).join('\n\n');

        try {
            await navigator.clipboard.writeText(text);
            window.app.ui.success('发布文案已复制');
        } catch (error) {
            const textarea = document.createElement('textarea');
            textarea.value = text;
            document.body.appendChild(textarea);
            textarea.select();
            document.execCommand('copy');
            textarea.remove();
            window.app.ui.success('发布文案已复制');
        }
    }

    async function deleteTask(id) {
        const ok = await AppManager.confirm({ title: '删除任务', content: '确定要删除这个分发任务吗？' });
        if (!ok) return;
        const result = await window.app.delete(`/tasks/${id}`);
        if (result.code === 0) {
            window.app.ui.success('任务已删除');
            loadTasks();
        }
    }

    init();
});
