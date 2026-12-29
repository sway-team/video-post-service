/**
 * 模型设置页
 * 流程：app.start() → 拉供应商目录 + 已配置模型 → 按分类渲染（文本/图片/音频/视频）
 */
$(function () {
    'use strict';

    var state = {
        category: 'text',
        categories: [],
        providers: [],
        models: [],
        editing: null
    };

    var CATEGORY_HINTS = {
        text: '用于文案、标题、标签生成，走 OpenAI 兼容的 /chat/completions',
        image: '用于图片生成，本地走 ComfyUI 工作流，云端按服务商图像接口',
        audio: '用于文本转语音，走 OpenAI 兼容的 /audio/speech；未配置服务时可用本机 edge-tts',
        video: '当前使用本地网页模板 + Canvas 动画预览；可选 canvas-basic、canvas-podcast、canvas-title'
    };

    async function init() {
        if (!window.app) { console.error('AppManager 未初始化'); return; }
        if (!window.app.userToken) { window.location.href = '/app/login'; return; }

        await window.app.start();
        bindEvents();
        await loadAll();
    }

    // ==================== 数据 ====================

    async function loadAll() {
        try {
            var catalog = await window.app.get('/models/providers');
            if (catalog.code !== 0) { window.app.ui.error(catalog.msg); return; }
            state.categories = catalog.data.categories || [];
            state.providers = catalog.data.providers || [];

            var res = await window.app.get('/models', { size: 200, p: 1 });
            if (res.code !== 0) { window.app.ui.error(res.msg); return; }
            state.models = res.data || [];

            renderTabs();
            renderList();
        } catch (e) {
            window.app.ui.error('加载模型配置失败');
        }
    }

    function modelsOf(category) {
        return state.models.filter(function (m) { return m.category === category; });
    }

    function catName(key) {
        var hit = state.categories.filter(function (c) { return c.key === key; })[0];
        return hit ? hit.name : key;
    }

    function providerName(key) {
        var hit = state.providers.filter(function (p) { return p.key === key; })[0];
        return hit ? hit.name : key;
    }

    function renderTabs() {
        var tabs = state.categories.map(function (c) {
            return {
                key: c.key,
                name: c.name,
                count: modelsOf(c.key).length,
                active_class: c.key === state.category ? 'active' : ''
            };
        });
        window.app.reloadById('settings-tabs', { hasTabs: tabs.length > 0, tabs: tabs });
    }

    function renderList() {
        var list = modelsOf(state.category).map(function (m) {
            return {
                id: m.id,
                name: m.name || ('模型 #' + m.id),
                provider_name: providerName(m.provider),
                model_text: m.model_name || '-',
                base_url: m.base_url || '-',
                note: m.note || '',
                is_default: !!m.is_default,
                show_default_btn: !m.is_default,
                status_class: m.enabled ? 'enabled' : 'disabled',
                status_text: m.enabled ? '启用' : '已停用'
            };
        });
        window.app.reloadById('settings-list', {
            hasModels: list.length > 0,
            models: list,
            catName: catName(state.category),
            catHint: CATEGORY_HINTS[state.category] || ''
        });
    }

    // ==================== 弹窗 ====================

    function providersOf(category) {
        return state.providers.filter(function (p) {
            return (p.categories || []).indexOf(category) >= 0;
        });
    }

    function fillProviderSelect(category, selected) {
        var list = providersOf(category);
        var html = list.map(function (p) {
            var sel = p.key === selected ? ' selected' : '';
            return '<option value="' + p.key + '"' + sel + '>' + p.name + '</option>';
        }).join('');
        $('#sm-provider').html(list.length ? html : '<option value="">当前分类没有可用供应商</option>');
        applyProviderTemplate(false);
    }

    function currentProvider() {
        return state.providers.filter(function (p) { return p.key === $('#sm-provider').val(); })[0] || null;
    }

    function applyProviderTemplate(force) {
        var p = currentProvider();
        if (!p) { $('#sm-provider-hint').text(''); return; }

        var hint = [];
        if (p.note) hint.push(p.note);
        if (p.api_key_hint) hint.push('密钥：' + p.api_key_hint);
        if (p.models && p.models.length) hint.push('常用模型：' + p.models.join('、'));
        if (p.doc) hint.push('文档：' + p.doc);
        $('#sm-provider-hint').text(hint.join('　|　'));

        if (force) {
            $('#sm-base-url').val(p.base_url || '');
            $('#sm-model').val(p.model || '');
            $('#sm-name').val(p.name + ' · ' + catName(state.category));
            $('#sm-api-key').attr('placeholder', p.api_key_hint || '');
        }
    }

    function openAdd() {
        state.editing = null;
        $('#sm-title').text('添加' + catName(state.category) + '模型');
        $('#sm-sub').text('先选供应商，再确认地址与模型名；本地服务一般不需要密钥');
        $('#sm-name').val('');
        $('#sm-api-key').val('');
        $('#sm-extra').val('');
        $('#sm-note').val('');
        $('#sm-enabled').prop('checked', true);
        $('#sm-key-hint').text('');

        var first = providersOf(state.category)[0];
        fillProviderSelect(state.category, first ? first.key : '');
        applyProviderTemplate(true);
        $('#settings-modal').addClass('show');
    }

    function openEdit(id) {
        var m = state.models.filter(function (x) { return x.id === id; })[0];
        if (!m) return;
        state.editing = m;

        $('#sm-title').text('编辑模型');
        $('#sm-sub').text('留空的字段不会覆盖已有值；密钥留空表示不修改');
        fillProviderSelect(m.category, m.provider);
        $('#sm-name').val(m.name || '');
        $('#sm-base-url').val(m.base_url || '');
        $('#sm-model').val(m.model_name || '');
        $('#sm-extra').val(m.extra && Object.keys(m.extra).length ? JSON.stringify(m.extra) : '');
        $('#sm-note').val(m.note || '');
        $('#sm-enabled').prop('checked', !!m.enabled);
        $('#sm-api-key').val('');
        $('#sm-key-hint').text(m.api_key_set ? '当前已配置密钥，留空则不修改' : '尚未配置密钥');
        $('#settings-modal').addClass('show');
    }

    function save() {
        var provider = $('#sm-provider').val();
        var baseUrl = ($('#sm-base-url').val() || '').trim();
        var modelName = ($('#sm-model').val() || '').trim();

        if (!provider) { window.app.ui.error('请选择供应商'); return; }

        var p = currentProvider();
        var localProvider = p && ['edge', 'template'].indexOf(p.protocol) >= 0;
        if (!localProvider && !baseUrl) { window.app.ui.error('请填写 API 地址'); return; }
        if (!modelName && p && p.model) modelName = p.model;
        if (!modelName) { window.app.ui.error('请填写模型名'); return; }

        var extraText = ($('#sm-extra').val() || '').trim();
        var extra = {};
        if (extraText) {
            try {
                extra = JSON.parse(extraText);
            } catch (e) {
                window.app.ui.error('附加参数不是合法 JSON');
                return;
            }
        }

        var payload = {
            category: state.category,
            provider: provider,
            name: ($('#sm-name').val() || '').trim(),
            base_url: baseUrl,
            model_name: modelName,
            extra: extra,
            note: ($('#sm-note').val() || '').trim(),
            enabled: $('#sm-enabled').is(':checked')
        };

        var apiKey = ($('#sm-api-key').val() || '').trim();
        if (apiKey) payload.api_key = apiKey;

        var req = state.editing
            ? window.app.put('/models/' + state.editing.id, payload, { not_err_alert: true })
            : window.app.post('/models', payload, { not_err_alert: true });

        req.then(function (res) {
            if (res.code !== 0) { window.app.ui.error(res.msg); return; }
            $('#settings-modal').removeClass('show');
            window.app.ui.success(state.editing ? '模型已更新' : '模型已添加');
            loadAll();
        }).catch(function () { window.app.ui.error('保存失败'); });
    }

    // ==================== 行内操作 ====================

    function testModel(id) {
        window.app.ui.info('正在测试连接...');
        window.app.post('/models/' + id + '/test', {}, { not_err_alert: true }).then(function (res) {
            var d = res.data || {};
            if (res.code === 0) {
                var extra = d.models && d.models.length ? '，可用模型 ' + d.models.length + ' 个' : '';
                window.app.ui.success('连接成功（' + (d.latency_ms || 0) + 'ms' + extra + '）');
            } else {
                window.app.ui.error('连接失败：' + (res.msg || ''));
            }
        }).catch(function () { window.app.ui.error('测试失败'); });
    }

    function setDefault(id) {
        window.app.post('/models/' + id + '/default', {}, { not_err_alert: true }).then(function (res) {
            if (res.code !== 0) { window.app.ui.error(res.msg); return; }
            window.app.ui.success('已设为默认');
            loadAll();
        }).catch(function () { window.app.ui.error('设置失败'); });
    }

    function removeModel(id) {
        var m = state.models.filter(function (x) { return x.id === id; })[0];
        AppManager.confirm({
            title: '删除模型',
            content: '确定删除「' + (m ? m.name : '#' + id) + '」吗？'
        }).then(function (ok) {
            if (!ok) return;
            window.app.delete('/models/' + id, { not_err_alert: true }).then(function (res) {
                if (res.code !== 0) { window.app.ui.error(res.msg); return; }
                window.app.ui.success('已删除');
                loadAll();
            }).catch(function () { window.app.ui.error('删除失败'); });
        });
    }

    // ==================== 事件 ====================

    function bindEvents() {
        $(document).on('click', '#settings-tabs-bar .s-tab', function () {
            state.category = $(this).data('cat');
            renderTabs();
            renderList();
        });
        $(document).on('click', '#settings-add', openAdd);
        $(document).on('click', '#settings-refresh', loadAll);
        $(document).on('change', '#sm-provider', function () { applyProviderTemplate(true); });

        $(document).on('click', '#sm-submit', save);
        $(document).on('click', '[data-close]', function () {
            $('#' + $(this).data('close')).removeClass('show');
        });
        AppManager.bindOverlayClose('.s-overlay');

        // 注意：组件根节点（settings-list）的 id 会被 AppManager 改写成 app_node_xxx，
        // 所以不能写 #settings-list 前缀，只能按卡片内部的按钮绑
        $(document).on('click', '.s-card button[data-act]', function () {
            var act = $(this).data('act');
            var id = $(this).data('id');
            if (act === 'test') testModel(id);
            if (act === 'default') setDefault(id);
            if (act === 'edit') openEdit(id);
            if (act === 'delete') removeModel(id);
        });
    }

    init();
});
