/**
 * 数据库管理页面 - 组件化模式
 */
$(function() {
    'use strict';

    // 状态管理
    let state = {
        currentTable: null,
        tables: [],
        stats: {},
        queryResult: null
    };

    // 初始化
    async function init() {
        console.log('数据库管理页面初始化...');

        if (!window.app) {
            console.error('AppManager 未初始化');
            return;
        }

        if (!window.app.userToken) {
            window.location.href = '/app/login';
            return;
        }

        await window.app.start();

        // 加载数据
        await loadStats();

        // 绑定事件
        bindEvents();
      
        setTimeout(fixQueryResultWidth, 0);
    }

    // 绑定事件
    function bindEvents() {
        // 刷新
        $(document).on('click', '#btn-refresh', function() {
            loadStats();
            loadTables();
        });

        // 备份
        $(document).on('click', '#btn-backup', showBackupModal);
        $(document).on('click', '#btn-close-backup, #btn-cancel-backup', hideBackupModal);
        $(document).on('click', '#btn-confirm-backup', exportBackup);

        // 查询
        $(document).on('click', '#btn-execute', executeQuery);
        $(document).on('click', '#btn-clear-query', clearQuery);

        // 危险操作
        $(document).on('click', '#btn-truncate', showTruncateModal);
        $(document).on('click', '#btn-close-truncate, #btn-cancel-truncate', hideTruncateModal);
        $(document).on('click', '#btn-confirm-truncate', truncateTable);

        $(document).on('click', '#btn-drop-table', showDropModal);
        $(document).on('click', '#btn-close-drop, #btn-cancel-drop', hideDropModal);
        $(document).on('click', '#btn-confirm-drop', dropTable);

        // 模态框点击背景关闭
        $(document).on('click', '.modal-overlay', function(e) {
            if (e.target === this) {
                $(this).removeClass('show');
            }
        });

        // 键盘快捷键
        $(document).on('keydown', function(e) {
            if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                e.preventDefault();
                executeQuery();
            }
        });

        // 表格选择
        $(document).on('click', '.table-item[data-table]', function() {
            const tableName = $(this).data('table');
            selectTable(tableName);
        });

        // AppManager 事件
        window.app.event('database:selectTable', function(tableName) {
            selectTable(tableName);
        });
    }

    // 加载统计数据
    async function loadStats() {
        try {
            const result = await window.app.get('/database/stats');
            if (result.code == 0) {
                var stats = result.data;
                var tables = result.data.tables_list

                state.stats = stats
                state.tables = tables

                // ✅ 使用 reloadById 刷新统计
                window.app.reloadById('database-stats', {
                    stats: {
                        tables: stats.tables || 0,
                        records: formatNumber(stats.records || 0),
                        size: stats.size || '-',
                        date: stats.lastUpdate || '-'
                    }
                });
               // ✅ 使用 reloadById 刷新表格列表
                window.app.reloadById('database-table-list', {
                    tables: tables
                });

                // 自动选择第一个表
                if (tables?.length > 0 && !state.currentTable) {
                    selectTable(tables[0].name);
                }
            }
        } catch (error) {
            console.error('加载统计失败:', error);
        }
    }

    // 格式化数字
    function formatNumber(num) {
        if (num >= 1000000) {
            return (num / 1000000).toFixed(1) + 'M';
        } else if (num >= 1000) {
            return (num / 1000).toFixed(1) + 'K';
        }
        return num.toString();
    }


    // 选择表格
    async function selectTable(tableName) {
        state.currentTable = tableName;
        var tables = state.tables

        // 更新高亮状态
        window.app.reloadById('database-table-list', {
            tables: tables.map(t => ({
                ...t,
                _active: t.name === tableName
            }))
        });

        // 自动生成查询语句
        $('#query-input').val(`SELECT * FROM ${tableName} LIMIT 100`);

        // 加载表结构
        await loadTableStructure(tableName);
    }

    // 加载表结构
    async function loadTableStructure(tableName) {
        try {
            const result = await window.app.get(`/database/tables/${tableName}/structure`);
            if (result.code == 0) {
                // ✅ 使用 reloadById 刷新表结构
                window.app.reloadById('database-structure', {
                    currentTable: tableName,
                    hasStructure: true,
                    columns: result.data
                });
            }
        } catch (error) {
            console.error('加载表结构失败:', error);
        }
    }

    // 执行查询
    async function executeQuery() {
        const sql = $('#query-input').val().trim();
        if (!sql) {
            window.app?.ui?.warning?.('请输入 SQL 语句');
            return;
        }

        try {
            const result = await window.app.post('/database/query', { sql });
            if (result.code == 0) {
                state.queryResult = result.data;

                // ✅ 使用 reloadById 刷新查询结果
                window.app.reloadById('database-query', {
                    maxWidth:state.maxWidth,
                    hasResult: true,
                    result: {
                        count: result.data.rows?.length || 0,
                        time: result.data.time || '0ms',
                        columns: result.data.columns || [],
                        rows: result.data.rows || []
                    }
                });
            }
        } catch (error) {
            console.error('查询失败:', error);
        }
    }

    // 设置查询结果宽度限制在屏幕范围内
    function fixQueryResultWidth() {
        const $queryCard = $('.query-input-wrapper');
        state.maxWidth = $queryCard.prop('offsetWidth');
    }

    // 清空查询输入
    function clearQuery() {
        $('#query-input').val('');
        state.queryResult = null;

        window.app.reloadById('database-query', {
            hasResult: false
        });
    }

    // 备份相关
    function showBackupModal() {
        $('#backup-modal').addClass('show');
    }

    function hideBackupModal() {
        $('#backup-modal').removeClass('show');
    }

    async function exportBackup() {
        const filename = $('#backup-filename').val().trim();

        window.app?.ui?.loading?.('正在导出备份...');

        try {
            const result = await window.app.post('/database/backup', { filename });
            window.app?.ui?.loading?.close?.();
            if (result.code == 0 && result.data?.url) {
                hideBackupModal();
                window.app?.ui?.success?.('备份导出成功');
                downloadFile(result.data.url, result.data.filename || 'backup.sql');
            } else {
                window.app?.ui?.error?.(result.message || '备份导出失败');
            }
        } catch (error) {
            window.app?.ui?.loading?.close?.();
            console.error('备份失败:', error);
            window.app?.ui?.error?.('备份导出失败');
        }
    }

    // 清空表数据
    function showTruncateModal() {
        if (!state.currentTable) {
            window.app?.ui?.warning?.('请先选择一个表');
            return;
        }
        $('#truncate-table-name').text(state.currentTable);
        $('#truncate-modal').addClass('show');
    }

    function hideTruncateModal() {
        $('#truncate-modal').removeClass('show');
    }

    async function truncateTable() {
        if (!state.currentTable) return;

        window.app?.ui?.loading?.('正在清空数据...');

        try {
            const result = await window.app.post(`/database/tables/${state.currentTable}/truncate`, {});
            window.app?.ui?.loading?.close?.();
            if (result.code == 0) {
                hideTruncateModal();
                window.app?.ui?.success?.('数据已清空');
                loadTables();
                loadStats();
            } else {
                window.app?.ui?.error?.(result.message || '清空失败');
            }
        } catch (error) {
            window.app?.ui?.loading?.close?.();
            console.error('清空失败:', error);
            window.app?.ui?.error?.('清空失败');
        }
    }

    // 删除表
    function showDropModal() {
        if (!state.currentTable) {
            window.app?.ui?.warning?.('请先选择一个表');
            return;
        }
        $('#drop-table-name').text(state.currentTable);
        $('#drop-modal').addClass('show');
    }

    function hideDropModal() {
        $('#drop-modal').removeClass('show');
    }

    async function dropTable() {
        if (!state.currentTable) return;

        window.app?.ui?.loading?.('正在删除表...');

        try {
            const result = await window.app.post(`/database/tables/${state.currentTable}/drop`, {});
            window.app?.ui?.loading?.close?.();
            if (result.code == 0) {
                hideDropModal();
                window.app?.ui?.success?.('表已删除');
                state.currentTable = null;
                loadTables();
                loadStats();
                clearQuery();
            } else {
                window.app?.ui?.error?.(result.message || '删除失败');
            }
        } catch (error) {
            window.app?.ui?.loading?.close?.();
            console.error('删除失败:', error);
            window.app?.ui?.error?.('删除失败');
        }
    }

    // 下载文件
    function downloadFile(url, filename) {
        const link = document.createElement('a');
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    }

    // HTML 转义
    function escapeHtml(text) {
        if (text === null || text === undefined) return '';
        const div = document.createElement('div');
        div.textContent = String(text);
        return div.innerHTML;
    }

    // 导出全局函数
    window.selectTable = selectTable;
    window.executeQuery = executeQuery;

    // 初始化
    init();
});
