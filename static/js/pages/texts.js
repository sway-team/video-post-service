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
    let pendingAiMeta = null;   // 重新生成后待保存的生成参数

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
        loadAiModels();
    }

    // ==================== AI 生成文案 ====================

    function loadAiModels() {
        window.app.get('/models/options', { category: 'text' }).then(function (res) {
            if (!res || res.code !== 0) return;
            var models = res.data || [];
            var $select = $('#ai-text-model');
            $select.find('option[data-model]').remove();
            models.forEach(function (m) {
                var label = m.name + (m.is_default ? '（默认）' : '');
                $select.append($('<option data-model="1"></option>').attr('value', m.id).text(label));
            });
            // 选了默认模型就默认选中它
            var def = models.filter(function (m) { return m.is_default; })[0];
            if (def) $select.val(String(def.id));
        }).catch(function () { /* 模型列表加载失败不阻塞页面 */ });
    }

    function showAiTextModal() {
        $('#ai-text-topic').val('');
        $('#ai-text-extra').val('');
        $('#ai-text-word-limit').val('300');
        $('#ai-text-modal').addClass('show');
        loadAiModels();
    }

    function hideAiTextModal() {
        $('#ai-text-modal').removeClass('show');
    }

    async function submitAiText() {
        var topic = ($('#ai-text-topic').val() || '').trim();
        if (!topic) { window.app.ui.error('请填写主题或原始素材'); return; }

        var modelId = $('#ai-text-model').val();
        var payload = {
            topic: topic,
            style: $('#ai-text-style').val(),
            variants: 1,
            word_limit: Math.max(50, parseInt($('#ai-text-word-limit').val() || '300', 10) || 300),
            extra: ($('#ai-text-extra').val() || '').trim() || null,
            save: true
        };
        if (modelId) payload.model_id = parseInt(modelId, 10);

        var $btn = $('#btn-submit-ai-text').prop('disabled', true).text('生成中...');
        try {
            var res = await window.app.post('/generate/text', payload);
            if (res.code !== 0) { window.app.ui.error(res.msg); return; }
            hideAiTextModal();
            var saved = res.data && res.data.medias ? res.data.medias.length : 0;
            window.app.ui.success(saved ? '已生成文案并存入文本库' : '已生成文案');
            currentPage = 1;
            loadTexts();
        } catch (e) {
            window.app.ui.error('生成失败');
        } finally {
            $btn.prop('disabled', false).html('<i class="ri-sparkling-line"></i><span>开始生成</span>');
        }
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
        AppManager.bindOverlayClose('#create-text-modal', hideCreateModal);

        // 创建文本表单
        $('#create-text-form').on('submit', handleCreateText);

        // 编辑框：重新生成 / 展开思考过程
        $(document).on('click', '#btn-regen-text', regenerateText);
        $(document).on('click', '#btn-toggle-reasoning', function() {
            var $reasoning = $('#text-ai-reasoning');
            var show = !$reasoning.is(':visible');
            $reasoning.toggle(show);
            $(this).find('span').text(show ? '收起' : '展开');
        });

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
                    window.app.ui.error('获取文本详情失败: ' + error.message);
                }
            }
        });

        // 查看模态框中的编辑按钮
        $(document).on('click', '#btn-edit-text', showEditModal);

        // 删除按钮
        $(document).on('click', '.text-action-btn.delete', async function(e) {
            e.stopPropagation();
            const textId = $(this).data('id');
            if (!textId) return;
            const ok = await AppManager.confirm({ title: '删除文本', content: '确定要删除该文本吗？' });
            if (ok) deleteText(textId);
        });

        // 关闭查看模态框
        $('#btn-close-view-modal, #btn-close-view').on('click', hideViewModal);
        AppManager.bindOverlayClose('#view-text-modal', hideViewModal);

        // 复制按钮
        $('#btn-copy').on('click', handleCopy);

        // 分页按钮
        $(document).on('click', '.pagination-btn[data-page]', function() {
            const page = parseInt($(this).data('page'));
            if (!isNaN(page)) {
                goToPage(page);
            }
        });

        // AI 生成文案
        $(document).on('click', '#btn-ai-text', showAiTextModal);
        $(document).on('click', '#btn-close-ai-text, #btn-cancel-ai-text', hideAiTextModal);
        $(document).on('click', '#btn-submit-ai-text', submitAiText);
        AppManager.bindOverlayClose('#ai-text-modal', hideAiTextModal);
        // 切换风格时给一个合适的默认字数（故事/科普要写长，口播类短）
        $(document).on('change', '#ai-text-style', function() {
            var suggest = { story: 600, knowledge: 400 };
            $('#ai-text-word-limit').val(suggest[$(this).val()] || 300);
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
                texts: formattedTexts,
                hasTexts: formattedTexts.length > 0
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
            app.reloadById('texts-list', { texts: [], hasTexts: false });
            app.reloadById('texts-pagination', { pagination: null });
        }
    }

    // 跳转页面
    function goToPage(page) {
        currentPage = page;
        loadTexts();
    }

    function parseAiMeta(text) {
        if (!text) return null;
        if (typeof text === 'object') return text;
        try { return JSON.parse(text); } catch (e) { return null; }
    }

    // 重新生成：按保存的生成参数再跑一次，结果填进表单，确认后保存
    async function regenerateText() {
        if (!currentText) return;
        var prompt = ($('#text-ai-prompt').val() || '').trim();
        var meta = parseAiMeta(currentText.ai_meta) || {};
        var topic = prompt || meta.topic || currentText.title || '';
        if (!topic) {
            window.app.ui.error('请先填写生成提示词');
            return;
        }
        var ok = await AppManager.confirm({
            title: '重新生成',
            content: '用当前提示词、原风格和字数重新调用模型，会消耗一次文案额度。生成结果只填入表单，确认后点保存才生效。'
        });
        if (!ok) return;

        var payload = {
            topic: topic,
            style: meta.style || 'grass',
            platform: meta.platform || '通用',
            word_limit: meta.word_limit || currentText.word_count || 300,
            extra: null,
            variants: 1,
            save: false
        };
        if (meta.model_id) payload.model_id = meta.model_id;

        var $btn = $('#btn-regen-text').prop('disabled', true);
        var $label = $btn.find('span').text('生成中...');
        try {
            var res = await window.app.post('/generate/text', payload);
            if (res.code !== 0) { window.app.ui.error(res.msg); return; }
            var item = (res.data.items || [])[0];
            if (!item) { window.app.ui.error('生成结果为空'); return; }

            $('#text-title').val(item.title || $('#text-title').val());
            $('#text-content').val(item.content || '');
            $('#text-tags').val((item.tags || []).join(', '));
            $('#text-ai-prompt').val(res.data.ai_prompt || topic);
            $('#text-ai-reasoning').val(res.data.ai_reasoning || '');
            $('#btn-toggle-reasoning').toggle(!!res.data.ai_reasoning);
            pendingAiMeta = res.data.ai_meta || null;

            var m2 = pendingAiMeta || {};
            var parts = [];
            if (m2.style) parts.push('风格：' + (styleNames[m2.style] || m2.style));
            if (m2.word_limit) parts.push('目标字数：' + m2.word_limit);
            if (m2.model_name) parts.push('模型：' + m2.model_name);
            $('#text-ai-info').text(parts.join(' · '));
            window.app.ui.success('已重新生成，确认无误后点保存');
        } catch (e) {
            window.app.ui.error('重新生成失败');
        } finally {
            $btn.prop('disabled', false);
            $label.text('重新生成');
        }
    }

    // 显示创建模态框
    function showCreateModal() {
        $('#modal-title').text('新建文本');
        $('#text-id').val('');
        $('#text-title').val('');
        $('#text-tags').val('');
        $('#text-source-type').val('manual');
        $('#text-content').val('');
        $('#text-ai-section').hide();
        $('#btn-regen-text').hide();
        $('#text-ai-prompt').val('');
        $('#text-ai-reasoning').val('').hide();
        $('#text-ai-info').text('');
        pendingAiMeta = null;
        $('#create-text-modal').addClass('show');
    }

    var styleNames = {
        grass: '种草推荐', knowledge: '知识科普', story: '故事叙述',
        promotion: '促销带货', news: '资讯播报'
    };
    
    // 显示编辑模态框
    function showEditModal() {
        if (!currentText) return;
        
        $('#modal-title').text('编辑文本');
        $('#text-id').val(currentText.id);
        $('#text-title').val(currentText.title || '');
        $('#text-tags').val((currentText.tags || []).join(', '));
        $('#text-source-type').val(currentText.source_type || 'manual');
        $('#text-content').val(currentText.content || '');

        // AI 来源才展示原文案、思考过程、重新生成
        var isAi = currentText.source_type === 'ai';
        pendingAiMeta = null;
        $('#text-ai-section').toggle(isAi);
        $('#btn-regen-text').toggle(isAi);
        $('#text-ai-reasoning').val('').hide();
        $('#btn-toggle-reasoning').toggle(false).find('span').text('展开');
        if (isAi) {
            var meta = parseAiMeta(currentText.ai_meta) || {};
            $('#text-ai-prompt').val(currentText.ai_prompt || meta.topic || currentText.title || '');
            var reasoning = currentText.ai_reasoning || '';
            if (reasoning) {
                $('#text-ai-reasoning').val(reasoning);
                $('#btn-toggle-reasoning').show();
            }
            var parts = [];
            if (meta.style) parts.push('风格：' + (styleNames[meta.style] || meta.style));
            if (meta.word_limit) parts.push('目标字数：' + meta.word_limit);
            if (meta.model_name) parts.push('模型：' + meta.model_name);
            if (meta.topic) parts.push('主题：' + (meta.topic.length > 40 ? meta.topic.slice(0, 40) + '…' : meta.topic));
            $('#text-ai-info').text(parts.length ? parts.join(' · ') : '这条记录没有保存生成参数，重新生成会以标题为主题');
        }
        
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
            window.app.ui.error('请输入标题');
            return;
        }
        if (!content) {
            window.app.ui.error('请输入文本内容');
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
            // AI 记录同时保存提示词、思考过程与生成参数
            if ($('#text-ai-section').is(':visible')) {
                var prompt = ($('#text-ai-prompt').val() || '').trim();
                data.ai_prompt = prompt || title;
                data.ai_reasoning = $('#text-ai-reasoning').val() || '';
                var meta = pendingAiMeta || parseAiMeta(currentText && currentText.ai_meta) || {};
                if (prompt && prompt !== meta.topic) {
                    // 提示词被改过：以新提示词为准，额外要求已经包含在文本里
                    meta.topic = prompt;
                    meta.extra = null;
                }
                data.ai_meta = JSON.stringify(meta);
                pendingAiMeta = null;
            }
            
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
            window.app.ui.error('保存文本失败: ' + error.message);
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
            window.app.ui.error('查看文本失败: ' + error.message);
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
            window.app.ui.success('已复制到剪贴板');
        } catch (error) {
            console.error('复制失败:', error);
            window.app.ui.error('复制失败');
        }
    }

    // 删除文本
    async function deleteText(textId) {
        try {
            await window.app.delete('/text-medias/' + textId);
            loadTexts();
        } catch (error) {
            console.error('删除文本失败:', error);
            window.app.ui.error('删除文本失败: ' + error.message);
        }
    }

    // 导出
    window.goToPage = goToPage;

    // 启动
    init();
});
