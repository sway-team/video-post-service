/**
 * 剧本库页面 - 组件化模式
 */
$(function() {
    'use strict';

    // 状态管理
    let state = {
        scripts: [],
        currentFilter: 'all',
        searchKeyword: '',
        currentPage: 1,
        totalPages: 1,
        deleteTargetId: null
    };

    // 剧本类型配置
    const typeConfig = {
        story: { name: '故事', icon: 'ri-book-open-line' },
        book_review: { name: '书评广播', icon: 'ri-book-line' },
        news: { name: '新闻播报', icon: 'ri-newspaper-line' },
        knowledge: { name: '知识讲解', icon: 'ri-briefcase-line' }
    };

    // 状态配置
    const statusConfig = {
        draft: { name: '草稿', class: 'draft' },
        ready: { name: '待生成', class: 'ready' },
        producing: { name: '生成中', class: 'producing' },
        completed: { name: '已完成', class: 'completed' },
        failed: { name: '失败', class: 'failed' }
    };

    // 初始化
    init();

    async function init() {
        console.log('剧本库页面初始化...');

        if (!window.app) {
            console.error('AppManager 未初始化');
            return;
        }

        if (!window.app.userToken) {
            window.location.href = '/app/login';
            return;
        }

        await window.app.start();

        // 加载剧本列表
        await loadScripts();

        // 绑定事件
        bindEvents();
        
        // 调试：检查按钮是否存在
        setTimeout(function() {
            console.log('检查按钮是否存在:', {
                'btn-create': $('#btn-create').length,
                'btn-create-empty': $('#btn-create-empty').length,
                'create-form': $('#create-form').length
            });
        }, 1000);
    }

    // 绑定事件
    function bindEvents() {
        // 刷新
        $(document).on('click', '#btn-refresh', function() {
            loadScripts();
        });

        // 创建剧本
        $(document).on('click', '#btn-create, #btn-create-empty', function() {
            console.log('点击了创建剧本按钮');
            showCreateModal();
        });
        $(document).on('click', '#btn-close-create, #btn-cancel-create', hideCreateModal);
        $(document).on('submit', '#create-form', handleCreate);
        $(document).on('change', 'input[name="creation_mode"]', updateCreateMode);

        // 删除
        $(document).on('click', '#btn-close-delete, #btn-cancel-delete', hideDeleteModal);
        $(document).on('click', '#btn-confirm-delete', handleDelete);

        // 进入剧本详情：卡片或编辑按钮
        $(document).on('click', '.script-card', function () {
            goScriptDetail($(this).data('script-id'));
        });
        $(document).on('click', '.script-action-btn', function (event) {
            event.stopPropagation();
            const $card = $(this).closest('.script-card');
            const scriptId = $card.data('script-id');
            const action = $(this).data('action');
            if (action === 'delete') {
                showDeleteModal(scriptId);
            } else {
                goScriptDetail(scriptId);
            }
        });

        // 筛选
        $(document).on('click', '.filter-tab', function() {
            const filter = $(this).data('filter');
            state.currentFilter = filter;
            state.currentPage = 1;

            // ✅ 刷新筛选组件
            window.app.reloadById('scripts-filter', { 
                currentFilter: filter,
                searchKeyword: state.searchKeyword
            });

            loadScripts();
        });

        // 搜索
        let searchTimer;
        $(document).on('input', '#search-input', function() {
            clearTimeout(searchTimer);
            searchTimer = setTimeout(function() {
                state.searchKeyword = $('#search-input').val().trim();
                state.currentPage = 1;
                loadScripts();
            }, 300);
        });

        // 模态框背景点击关闭（防拖动/选中文字误关）
        AppManager.bindOverlayClose('.modal-overlay');

        // 文本素材选择变化
        $(document).on('change', '#text-source', function() {
            const textId = $(this).val();
            if (textId) {
                loadTextContent(textId);
            }
        });

        // AppManager 事件
        window.app.event('scripts:filter', function(params) {
            state.currentFilter = params.filter || 'all';
            state.currentPage = 1;
            loadScripts();
        });

        window.app.event('scripts:pagination', function(page) {
            state.currentPage = page;
            loadScripts();
        });
    }

    // 加载剧本列表
    async function loadScripts() {
        try {
            const params = {
                page: state.currentPage,
                per_page: 12
            };

            if (state.currentFilter !== 'all') {
                params.status = state.currentFilter;
            }

            const result = await window.app.get('/scripts', params);

            if (result.code == 0) {
                state.scripts = result.data || [];
                state.totalPages = Math.ceil((result.total || 0) / (result.size || 20));

                // ✅ 使用 reloadById 刷新列表
                const formattedScripts = formatScripts(state.scripts);
                window.app.reloadById('scripts-list', { 
                    scripts: formattedScripts,
                    hasScripts: formattedScripts.length > 0
                });

                // ✅ 刷新分页
                window.app.reloadById('texts-pagination', {
                    currentPage: result.p || state.currentPage,
                    totalPages: state.totalPages,
                    total: result.total || state.scripts.length
                });
            }
        } catch (error) {
            console.error('加载剧本失败:', error);
            if (error instanceof AuthError) {
                window.location.href = '/app/login';
            }

            // ✅ 刷新空状态
            window.app.reloadById('scripts-list', { 
                scripts: [],
                hasScripts: false
            });
        }
    }

    // 格式化剧本数据
    function countScriptWords(script) {
        const original = (script.original_content || '').replace(/\s/g, '');
        if (original) return original.length;

        let content = script.script_content;
        if (typeof content === 'string') {
            try { content = JSON.parse(content); } catch (e) { content = null; }
        }
        const segments = content?.segments || [];
        return segments.reduce((sum, segment) => sum + ((segment.content || '').replace(/\s/g, '').length), 0);
    }

    function formatScripts(scripts) {
        // 过滤搜索
        let filteredScripts = scripts;
        if (state.searchKeyword) {
            const keyword = state.searchKeyword.toLowerCase();
            filteredScripts = scripts.filter(s => 
                s.title && s.title.toLowerCase().includes(keyword)
            );
        }

        return filteredScripts.map(script => {
            const preview = getScriptPreview(script);
            const typeInfo = typeConfig[script.script_type] || { name: '故事', icon: 'ri-file-text-line' };
            const statusInfo = statusConfig[script.status] || { name: '未知', class: '' };

            return {
                id: script.id,
                title: script.title || '未命名剧本',
                preview: preview,
                typeName: typeInfo.name,
                typeIcon: typeInfo.icon,
                createdTime: formatDate(script.updated_at),
                wordCount: countScriptWords(script),
                status: statusInfo.class,
                statusName: statusInfo.name
            };
        });
    }

    // 加载文本素材列表
    async function loadTextMedias() {
        try {
            const result = await window.app.get('/text-medias', { per_page: 100 });
            if (result.code == 0 && result.data) {
                const options = result.data.map(t => 
                    `<option value="${t.id}">${escapeHtml(t.title || t.content?.substring(0, 50) || '文本素材 ' + t.id)}</option>`
                ).join('');
                $('#text-source').append(options);
            }
        } catch (error) {
            console.error('加载文本素材失败:', error);
        }
    }

    // 加载文本内容
    async function loadTextContent(textId) {
        try {
            const result = await window.app.get(`/text-medias/${textId}`);
            if (result.code == 0 && result.data) {
                $('#text-content').val(result.data.content || '');
            }
        } catch (error) {
            console.error('加载文本内容失败:', error);
        }
    }

    // 显示创建模态框
    function showCreateModal() {
        $('#create-modal').addClass('show');
        updateCreateMode();
        loadTextMedias();
    }

    // 隐藏创建模态框
    function hideCreateModal() {
        $('#create-modal').removeClass('show');
        $('#create-form')[0].reset();
        $('#text-content').val('');
        $('#manual-content').val('');
        updateCreateMode();
    }

    function updateCreateMode() {
        const mode = $('input[name="creation_mode"]:checked').val() || 'manual';
        const isManual = mode === 'manual';
        $('#manual-section').toggle(isManual);
        $('#ai-section').toggle(!isManual);
        $('#submit-label').text(isManual ? '创建空白剧本' : '开始生成');
        $('#btn-submit-create i').attr('class', isManual ? 'ri-edit-line' : 'ri-magic-line');
    }

    // 处理创建
    async function handleCreate(e) {
        e.preventDefault();

        const mode = $('input[name="creation_mode"]:checked').val() || 'manual';
        const scriptType = $('#script-type').val();

        try {
            if (mode === 'manual') {
                const title = $('#manual-title').val().trim() || '未命名剧本';
                const originalContent = $('#manual-content').val().trim();
                window.app?.ui?.loading?.('正在创建剧本...');
                const result = await window.app.post('/scripts/create', {
                    title: title,
                    script_type: scriptType,
                    original_content: originalContent
                });
                window.app?.ui?.loading?.close?.();
                if (result.code == 0 && result.data) {
                    hideCreateModal();
                    window.app?.ui?.success?.('剧本创建成功');
                    window.location.href = `/app/script-detail?id=${result.data.id}`;
                } else {
                    window.app?.ui?.error?.(result.msg || '创建失败');
                }
                return;
            }

            const textContent = $('#text-content').val().trim();
            const textMediaId = $('#text-source').val();
            if (!textContent && !textMediaId) {
                window.app?.ui?.warning?.('请选择文本素材或输入文本内容');
                return;
            }

            window.app?.ui?.loading?.('正在生成剧本，请稍候...');
            const data = {
                script_type: scriptType,
                text_content: textContent
            };
            if (textMediaId) {
                data.text_media_id = parseInt(textMediaId);
            }

            const result = await window.app.post('/scripts/generate', data);
            window.app?.ui?.loading?.close?.();
            if (result.code == 0 && result.data) {
                hideCreateModal();
                window.app?.ui?.success?.('剧本生成成功');
                window.location.href = `/app/script-detail?id=${result.data.id}`;
            } else {
                window.app?.ui?.error?.(result.msg || '生成失败');
            }
        } catch (error) {
            window.app?.ui?.loading?.close?.();
            console.error('创建剧本失败:', error);
            window.app?.ui?.error?.(error.message || '创建失败，请重试');
        }
    }

    function goScriptDetail(scriptId) {
        if (!scriptId) return;
        window.location.href = `/app/script-detail?id=${scriptId}`;
    }

    // 显示删除确认
    function showDeleteModal(id) {
        state.deleteTargetId = id;
        $('#delete-modal').addClass('show');
    }

    // 隐藏删除确认
    function hideDeleteModal() {
        $('#delete-modal').removeClass('show');
        state.deleteTargetId = null;
    }

    // 处理删除
    async function handleDelete() {
        if (!state.deleteTargetId) return;

        window.app?.ui?.loading?.('正在删除...');

        try {
            const result = await window.app.delete(`/scripts/${state.deleteTargetId}`);
            window.app?.ui?.loading?.close?.();
            if (result.code == 0) {
                hideDeleteModal();
                window.app?.ui?.success?.('删除成功');
                loadScripts();
            } else {
                window.app?.ui?.error?.(result.msg || '删除失败');
            }
        } catch (error) {
            window.app?.ui?.loading?.close?.();
            console.error('删除失败:', error);
            window.app?.ui?.error?.(error.message || '删除失败');
        }
    }

    // 获取剧本预览文本
    function getScriptPreview(script) {
        if (!script.script_content) {
            return script.original_content?.substring(0, 200) || '暂无内容预览';
        }

        let content = script.script_content;
        if (typeof content === 'string') {
            try { content = JSON.parse(content); } catch (e) { content = null; }
        }
        const segments = content?.segments || [];
        
        if (segments.length === 0) {
            return '暂无内容预览';
        }

        const firstSegment = segments[0];
        const preview = firstSegment.content || '';
        return preview.substring(0, 150) + (preview.length > 150 ? '...' : '');
    }

    // 格式化日期
    function formatDate(dateStr) {
        if (!dateStr) return '-';
        const date = new Date(dateStr);
        const now = new Date();
        const diff = now - date;
        
        if (diff < 60000) return '刚刚';
        if (diff < 3600000) return Math.floor(diff / 60000) + '分钟前';
        if (diff < 86400000) return Math.floor(diff / 3600000) + '小时前';
        if (diff < 604800000) return Math.floor(diff / 86400000) + '天前';
        
        return date.toLocaleDateString('zh-CN');
    }

    // HTML 转义
    function escapeHtml(text) {
        if (text === null || text === undefined) return '';
        const div = document.createElement('div');
        div.textContent = String(text);
        return div.innerHTML;
    }

    // 导出全局函数
    window.showDeleteModal = showDeleteModal;
});
