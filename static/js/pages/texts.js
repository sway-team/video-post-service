/**
 * 文本库页面
 */
$(function() {
    'use strict';

    // 全局变量
    let currentPage = 1;
    const pageSize = 10;
    let currentFilter = 'all';
    let currentKeyword = '';
    let currentText = null;

    // 平台配置
    const platformConfig = {
        weixin: { name: '视频号', class: 'weixin' },
        douyin: { name: '抖音', class: 'douyin' },
        xiaohongshu: { name: '小红书', class: 'xiaohongshu' },
        bilibili: { name: 'B站', class: 'bilibili' },
        weibo: { name: '微博', class: 'weibo' }
    };

    // 类型配置
    const typeConfig = {
        manual: { name: '手动', class: 'manual' },
        ai: { name: 'AI生成', class: 'ai' },
        imported: { name: '导入', class: 'imported' }
    };

    // 页面初始化
    async function init() {
        console.log('文本库页面初始化...');

        if (!window.app.userToken) {
            window.location.href = '/app/login';
            return;
        }

        await window.app.start();

        // 绑定事件
        bindEvents();

        // 加载数据
        loadTexts();
    }

    // 绑定事件
    function bindEvents() {
        // 创建文本按钮
        $(document).on('click', '#btn-create-text, #btn-create-text-empty', showCreateModal);

        // 筛选按钮
        $(document).on('click', '.texts-filter-btn', function() {
            currentFilter = $(this).data('filter');
            currentPage = 1;
            loadTexts();
        });

        // 搜索框
        let searchTimeout = null;
        $(document).on('input', '#texts-search-input', function() {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                currentKeyword = $(this).val().trim();
                currentPage = 1;
                loadTexts();
            }, 500);
        });

        // 关闭新建模态框
        $('#btn-close-create-modal, #btn-cancel-create').on('click', hideCreateModal);
        $('#create-text-modal').on('click', function(e) {
            if (e.target === this) hideCreateModal();
        });

        // 创建文本表单
        $('#create-text-form').on('submit', handleCreateText);

        // 查看文本卡片点击
        $(document).on('click', '.text-card', function() {
            const textId = $(this).data('id');
            if (textId) viewText(textId);
        });

        // 编辑按钮（先查看详情再打开编辑）
        $(document).on('click', '.text-action-btn.edit', async function(e) {
            e.stopPropagation();
            const textId = $(this).data('id');
            if (textId) {
                try {
                    const result = await window.app.get('/text-medias/' + textId);
                    currentText = result.data?.text_media || result;
                    showEditModal();
                } catch (error) {
                    alert('获取文本详情失败: ' + error.message);
                }
            }
        });

        // 查看模态框中的编辑按钮
        $(document).on('click', '#btn-edit-text', showEditModal);

        // 删除按钮
        $(document).on('click', '.text-action-btn.delete', function(e) {
            e.stopPropagation();
            const textId = $(this).data('id');
            if (textId && confirm('确定要删除该文本吗？')) {
                deleteText(textId);
            }
        });

        // 关闭查看模态框
        $('#btn-close-view-modal, #btn-close-view').on('click', hideViewModal);
        $('#view-text-modal').on('click', function(e) {
            if (e.target === this) hideViewModal();
        });

        // 复制按钮
        $('#btn-copy').on('click', handleCopy);

        // 分页按钮
        $(document).on('click', '.pagination-btn[data-page]', function() {
            const page = parseInt($(this).data('page'));
            if (!isNaN(page)) {
                goToPage(page);
            }
        });
    }

    // 加载文本列表
    async function loadTexts() {
        const params = {
            page: currentPage,
            pageSize: pageSize
        };

        if (currentFilter !== 'all') {
            params.source_type = currentFilter;
        }

        if (currentKeyword) {
            params.keyword = currentKeyword;
        }

        try {
            const result = await window.app.get('/text-medias', params);
            const texts = result.data || [];
            
            // 格式化文本数据
            const formattedTexts = texts.map(function(text) {
                const sourceType = typeConfig[text.source_type] || { name: text.source_type, class: '' };
                
                return {
                    id: text.id,
                    title: text.title || (text.content ? text.content.substring(0, 30) : '无标题'),
                    content: text.content || '',
                    source_type: sourceType.class,
                    source_type_name: sourceType.name,
                    createdAt: text.created_at 
                        ? new Date(text.created_at).toLocaleDateString('zh-CN')
                        : ''
                };
            });

            // 构建分页数据
            let paginationData = null;
            const total = result.total || 0;
            if (total > 0) {
                const totalPages = Math.ceil(total / pageSize);
                const pages = [];
                for (let i = 1; i <= totalPages; i++) {
                    if (i === 1 || i === totalPages || (i >= currentPage - 1 && i <= currentPage + 1)) {
                        pages.push(i);
                    }
                }
                paginationData = {
                    currentPage: result.p || currentPage,
                    totalPages: totalPages,
                    total: total,
                    pages: pages
                };
            }

            // 刷新列表组件
            app.reloadById('texts-list', {
                texts: formattedTexts
            });

            // 刷新分页组件
            app.reloadById('texts-pagination', {
                pagination: paginationData
            });

            // 刷新筛选组件（保持筛选状态）
            app.reloadById('texts-search', {
                filter: currentFilter,
                keyword: currentKeyword
            });

        } catch (error) {
            console.error('加载文本列表失败:', error);
            app.reloadById('texts-list', { texts: [] });
            app.reloadById('texts-pagination', { pagination: null });
        }
    }

    // 跳转页面
    function goToPage(page) {
        currentPage = page;
        loadTexts();
    }

    // 显示创建模态框
    function showCreateModal() {
        $('#modal-title').text('新建文本');
        $('#text-id').val('');
        $('#text-title').val('');
        $('#text-tags').val('');
        $('#text-source-type').val('manual');
        $('#text-content').val('');
        $('#create-text-modal').addClass('show');
    }
    
    // 显示编辑模态框
    function showEditModal() {
        if (!currentText) return;
        
        $('#modal-title').text('编辑文本');
        $('#text-id').val(currentText.id);
        $('#text-title').val(currentText.title || '');
        $('#text-tags').val((currentText.tags || []).join(', '));
        $('#text-source-type').val(currentText.source_type || 'manual');
        $('#text-content').val(currentText.content || '');
        
        $('#view-text-modal').removeClass('show');
        $('#create-text-modal').addClass('show');
    }

    // 隐藏创建模态框
    function hideCreateModal() {
        $('#create-text-modal').removeClass('show');
    }

    // 处理创建/编辑文本
    async function handleCreateText(e) {
        e.preventDefault();

        const textId = $('#text-id').val();
        const title = $('#text-title').val().trim();
        const tags = $('#text-tags').val().trim();
        const sourceType = $('#text-source-type').val();
        const content = $('#text-content').val().trim();

        if (!title) {
            alert('请输入标题');
            return;
        }
        if (!content) {
            alert('请输入文本内容');
            return;
        }

        // 解析标签
        const tagsArray = tags ? tags.split(',').map(t => t.trim()).filter(t => t) : [];

        try {
            const data = {
                title: title,
                content: content,
                tags: tagsArray,
                source_type: sourceType
            };
            
            if (textId) {
                // 编辑
                await window.app.put('/text-medias/' + textId, data);
            } else {
                // 新建
                await window.app.post('/text-medias', data);
            }

            hideCreateModal();
            currentPage = 1;
            loadTexts();
        } catch (error) {
            console.error('保存文本失败:', error);
            alert('保存文本失败: ' + error.message);
        }
    }

    // 查看文本
    async function viewText(textId) {
        try {
            const result = await window.app.get('/text-medias/' + textId);
            currentText = result.data?.text_media || result;

            const sourceType = typeConfig[currentText.source_type] || { name: currentText.source_type, class: '' };
            const createdTime = currentText.created_at 
                ? new Date(currentText.created_at).toLocaleString('zh-CN') 
                : '';

            $('#view-text-meta').html(`
                <span class="type-tag ${sourceType.class}">${sourceType.name}</span>
                <span style="font-size: 12px; color: #91918c; margin-left: auto;">${createdTime}</span>
            `);

            $('#view-text-title').text(currentText.title || '无标题');
            $('#view-text-content').text(currentText.content);
            $('#view-text-modal').addClass('show');
        } catch (error) {
            console.error('查看文本失败:', error);
            alert('查看文本失败: ' + error.message);
        }
    }

    // 隐藏查看模态框
    function hideViewModal() {
        $('#view-text-modal').removeClass('show');
        currentText = null;
    }

    // 处理复制
    async function handleCopy() {
        if (!currentText) return;

        try {
            await navigator.clipboard.writeText(currentText.content);
            alert('已复制到剪贴板');
        } catch (error) {
            console.error('复制失败:', error);
            alert('复制失败');
        }
    }

    // 删除文本
    async function deleteText(textId) {
        try {
            await window.app.delete('/text-medias/' + textId);
            loadTexts();
        } catch (error) {
            console.error('删除文本失败:', error);
            alert('删除文本失败: ' + error.message);
        }
    }

    // 导出
    window.goToPage = goToPage;

    // 启动
    init();
});
