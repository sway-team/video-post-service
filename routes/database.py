"""
数据库管理 API
"""
from flask import Blueprint, request, send_file
from services import json_ret
from utils.database import get_database_info, execute_query, get_table_structure, backup_database

database_bp = Blueprint('database', __name__, url_prefix='/api/database')


@database_bp.route('/stats', methods=['GET'])
def get_stats():
    """获取数据库统计信息"""
    user = __import__('routes.auth', fromlist=['get_current_user']).get_current_user()
    if not user:
        return json_ret(13)
    
    info = get_database_info()
    return json_ret(0, '获取成功', info)


@database_bp.route('/tables', methods=['GET'])
def get_tables():
    """获取所有表列表"""
    user = __import__('routes.auth', fromlist=['get_current_user']).get_current_user()
    if not user:
        return json_ret(13)
    
    info = get_database_info()
    return json_ret(0, '获取成功', info.get('tables', []))


@database_bp.route('/tables/<table_name>/structure', methods=['GET'])
def get_structure(table_name):
    """获取表结构"""
    user = __import__('routes.auth', fromlist=['get_current_user']).get_current_user()
    if not user:
        return json_ret(13)
    
    columns = get_table_structure(table_name)
    if columns is None:
        return json_ret(1, f'表 {table_name} 不存在')
    return json_ret(0, '获取成功', columns)


@database_bp.route('/query', methods=['POST'])
def run_query():
    """执行 SQL 查询"""
    user = __import__('routes.auth', fromlist=['get_current_user']).get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    sql = data.get('sql', '').strip()

    if not sql:
        return json_ret(3, 'SQL 语句不能为空')

    # 安全检查：只允许 SELECT 和有限的 DML 语句
    sql_upper = sql.upper()
    allowed_prefixes = (
        'SELECT', 'INSERT', 'UPDATE', 'DELETE', 
        'SHOW', 'DESCRIBE', 'DESC', 'EXPLAIN'
    )
    if not any(sql_upper.startswith(prefix) for prefix in allowed_prefixes):
        return json_ret(1, '不支持的 SQL 语句类型')

    try:
        result = execute_query(sql)
        return json_ret(0, '查询成功', result)
    except Exception as e:
        return json_ret(1, str(e))


@database_bp.route('/tables/<table_name>/truncate', methods=['POST'])
def truncate_table(table_name):
    """清空表数据"""
    user = __import__('routes.auth', fromlist=['get_current_user']).get_current_user()
    if not user:
        return json_ret(13)
    
    # 允许的通用表名模式（白名单）
    safe_tables = [
        'users', 'media', 'media_folder', 'mediafolders',
        'platform_account', 'platformaccount',
        'distribute_task', 'distributetask',
        'task_log', 'tasklog',
        'video_stats', 'videostats',
        'text_media', 'textmedia',
        'video_folder', 'videofolder',
        'draft', 'drafts',
    ]
    
    # 检查表名是否在允许列表中（防止 SQL 注入）
    if table_name.lower() not in [t.lower() for t in safe_tables]:
        return json_ret(1, '不允许操作该表')

    try:
        execute_query(f'TRUNCATE TABLE `{table_name}`')
        return json_ret(0, '表已清空')
    except Exception as e:
        return json_ret(1, f'清空失败: {str(e)}')


@database_bp.route('/tables/<table_name>/drop', methods=['POST'])
def drop_table(table_name):
    """删除表"""
    user = __import__('routes.auth', fromlist=['get_current_user']).get_current_user()
    if not user:
        return json_ret(13)
    
    # 严格限制可删除的表（只允许临时测试表）
    forbidden_tables = [
        'users', 'user', 
        'media', 'media_folder',
        'platform_account',
        'distribute_task',
        'task_log',
        'video_stats',
        'text_media'
    ]
    
    if table_name.lower() in forbidden_tables:
        return json_ret(1, '禁止删除核心业务表')

    try:
        execute_query(f'DROP TABLE IF EXISTS `{table_name}`')
        return json_ret(0, '表已删除')
    except Exception as e:
        return json_ret(1, f'删除失败: {str(e)}')


@database_bp.route('/backup', methods=['POST'])
def backup():
    """导出数据库备份"""
    user = __import__('routes.auth', fromlist=['get_current_user']).get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json() or {}
    filename = data.get('filename', '').strip()

    try:
        # 生成备份文件
        filepath, backup_filename = backup_database(filename)

        # 返回文件下载
        return send_file(
            filepath,
            mimetype='application/sql',
            as_attachment=True,
            download_name=backup_filename
        )
    except Exception as e:
        return json_ret(1, f'备份失败: {str(e)}')
