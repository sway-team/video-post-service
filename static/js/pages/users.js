/**
 * 用户与额度（管理员）页面
 * 流程：app.start() → 拉概览 + 用户列表 → 行内操作（调额度 / 开会员 / 改角色）
 */
$(function () {
    'use strict';

    var state = { page: 1, size: 20, total: 0, keyword: '', role: '' };
    var modalUser = { id: null, balance: 0, nickname: '' };

    async function init() {
        if (!window.app) { console.error('AppManager 未初始化'); return; }
        if (!window.app.userToken) { window.location.href = '/app/login'; return; }

        await window.app.start();

        // 非管理员直接退回仪表盘（接口层也会拦，这里只是体验）
        var me = await window.app.get('/auth/me');
        if (!me || me.code !== 0 || !(me.data && me.data.user && me.data.user.is_admin)) {
            window.location.href = '/app/dashboard';
            return;
        }

        loadOverview();
        loadUsers();
        bindEvents();
    }

    // ==================== 数据 ====================

    function loadOverview() {
        window.app.get('/admin/overview').then(function (res) {
            if (res.code !== 0) { window.app.ui.error(res.msg); return; }
            var d = res.data || {};
            window.app.reloadById('users-stats', {
                s: {
                    users: d.users || 0,
                    members: d.members || 0,
                    consumed: d.token_consumed || 0,
                    balance: d.token_balance_total || 0,
                    revenue: d.revenue_cny || 0,
                    content: (d.medias || 0) + ' / ' + (d.texts || 0)
                }
            });
        });
    }

    function loadUsers() {
        var params = { p: state.page, size: state.size };
        if (state.keyword) params.keyword = state.keyword;
        if (state.role) params.role = state.role;

        window.app.get('/admin/users', params).then(function (res) {
            if (res.code !== 0) {
                window.app.ui.error(res.msg);
                return;
            }
            var users = (res.data || []).map(function (u) {
                // 模板引擎不支持 && / || 之类的复合表达式，展示字段全部在这里算好
                return {
                    id: u.id,
                    display_name: (u.nickname || '-') + ' #' + u.id,
                    phone: u.phone || '-',
                    role_class: u.is_admin ? 'admin' : 'user',
                    role_text: u.is_admin ? '管理员' : '用户',
                    member_class: u.membership_active ? 'member' : 'free',
                    member_text: u.membership_active ? (u.membership_level === 'yearly' ? '年费' : '月费') : '免费',
                    is_admin: !!u.is_admin,
                    balance_text: String(u.token_balance || 0),
                    used_text: String(u.token_used || 0),
                    created_text: u.created_at ? String(u.created_at).substring(0, 10) : '-'
                };
            });
            state.total = res.total || 0;
            window.app.reloadById('users-list', {
                hasUsers: users.length > 0,
                users: users,
                total: state.total,
                page: state.page,
                pages: Math.max(1, Math.ceil(state.total / state.size))
            });
        }).catch(function () {
            window.app.ui.error('加载用户列表失败');
        });
    }

    // ==================== 事件 ====================

    function bindEvents() {
        $(document).on('click', '#users-search-btn', function () {
            state.keyword = ($('#users-search').val() || '').trim();
            state.role = $('#users-role').val() || '';
            state.page = 1;
            loadUsers();
        });
        $(document).on('keydown', '#users-search', function (e) {
            if (e.key === 'Enter') $('#users-search-btn').trigger('click');
        });
        $(document).on('change', '#users-role', function () {
            $('#users-search-btn').trigger('click');
        });
        $(document).on('click', '#users-refresh-btn', function () {
            loadOverview();
            loadUsers();
        });
        $(document).on('click', '#users-prev', function () {
            if (state.page > 1) { state.page -= 1; loadUsers(); }
        });
        $(document).on('click', '#users-next', function () {
            if (state.page < Math.ceil(state.total / state.size)) { state.page += 1; loadUsers(); }
        });

        // 弹窗
        $(document).on('click', '[data-close]', function () {
            $('#' + $(this).data('close')).removeClass('show');
        });
        AppManager.bindOverlayClose('.u-overlay');
        $(document).on('click', '#token-submit', submitTokens);
        $(document).on('click', '#member-submit', submitMembership);
    }

    // ==================== 行内操作 ====================

    function openTokens(id, balance, nickname) {
        modalUser = { id: id, balance: balance || 0, nickname: nickname || ('#' + id) };
        $('#token-modal-sub').text(modalUser.nickname + ' 当前余额 ' + modalUser.balance + ' token');
        $('#token-amount').val('');
        $('#token-reason').val('');
        $('#token-modal').addClass('show');
        $('#token-amount').trigger('focus');
    }

    function submitTokens() {
        var amount = parseInt($('#token-amount').val(), 10);
        if (isNaN(amount) || amount === 0) {
            window.app.ui.error('请输入非 0 的整数');
            return;
        }
        var reason = ($('#token-reason').val() || '').trim() || '管理员调整';
        window.app.post('/admin/users/' + modalUser.id + '/tokens', {
            amount: amount,
            reason: reason
        }).then(function (res) {
            if (res.code !== 0) { window.app.ui.error(res.msg); return; }
            $('#token-modal').removeClass('show');
            window.app.ui.success('已调整，当前余额 ' + res.data.balance + ' token');
            loadOverview();
            loadUsers();
        }).catch(function () { window.app.ui.error('调整失败'); });
    }

    function openMembership(id, nickname) {
        modalUser = { id: id, nickname: nickname || ('#' + id) };
        $('#member-modal-sub').text('为 ' + modalUser.nickname + ' 开通会员（本地阶段不产生订单金额）');
        $('#member-plan').val('monthly');
        $('#member-modal').addClass('show');
    }

    function submitMembership() {
        var plan = $('#member-plan').val();
        window.app.post('/admin/users/' + modalUser.id + '/membership', { plan: plan }).then(function (res) {
            if (res.code !== 0) { window.app.ui.error(res.msg); return; }
            $('#member-modal').removeClass('show');
            window.app.ui.success('会员已开通');
            loadOverview();
            loadUsers();
        }).catch(function () { window.app.ui.error('开通失败'); });
    }

    function setRole(id, role) {
        var text = role === 'admin' ? '升为管理员' : '降为普通用户';
        AppManager.confirm({ title: '确认操作', content: '确定要将该用户' + text + '吗？' }).then(function (ok) {
            if (!ok) return;
            window.app.post('/admin/users/' + id + '/role', { role: role }).then(function (res) {
                if (res.code !== 0) { window.app.ui.error(res.msg); return; }
                window.app.ui.success('角色已更新');
                loadOverview();
                loadUsers();
            }).catch(function () { window.app.ui.error('更新失败'); });
        });
    }

    // 给模板里的 onclick 用
    window.usersPage = {
        openTokens: openTokens,
        openMembership: openMembership,
        setRole: setRole
    };

    init();
});
