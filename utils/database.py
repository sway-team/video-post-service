"""
数据库管理工具函数
"""
import os
import sqlite3
from datetime import datetime
from flask import current_app


def get_db_path():
    """获取数据库文件路径"""
    instance_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance')
    db_path = os.path.join(instance_dir, 'video_distribute.db')
    return db_path


def get_db_connection():
    """获取数据库连接"""
    db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def get_database_info():
    """获取数据库统计信息"""
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # 获取所有表
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        tables = cursor.fetchall()
        table_list = []

        total_records = 0
        for table in tables:
            table_name = table['name']
            try:
                cursor.execute(f"SELECT COUNT(*) as count FROM `{table_name}`")
                count = cursor.fetchone()['count']
                total_records += count
                table_list.append({
                    'name': table_name,
                    'count': count
                })
            except Exception:
                table_list.append({
                    'name': table_name,
                    'count': 0
                })

        # 获取数据库文件大小
        db_path = get_db_path()
        if os.path.exists(db_path):
            size_bytes = os.path.getsize(db_path)
            if size_bytes >= 1024 * 1024 * 1024:
                size_str = f'{size_bytes / (1024 * 1024 * 1024):.2f} GB'
            elif size_bytes >= 1024 * 1024:
                size_str = f'{size_bytes / (1024 * 1024):.2f} MB'
            elif size_bytes >= 1024:
                size_str = f'{size_bytes / 1024:.2f} KB'
            else:
                size_str = f'{size_bytes} B'
        else:
            size_str = '-'

        # 获取最后更新时间（使用文件修改时间）
        if os.path.exists(db_path):
            try:
                file_mtime = os.path.getmtime(db_path)
                last_update = datetime.fromtimestamp(file_mtime).strftime('%Y-%m-%d %H:%M')
            except Exception:
                last_update = '-'
        else:
            last_update = '-'

        return {
            'tables': len(tables),
            'records': total_records,
            'size': size_str,
            'lastUpdate': last_update,
            'tables_list': table_list
        }
    finally:
        conn.close()


def execute_query(sql):
    """执行 SQL 查询"""
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        sql_upper = sql.strip().upper()

        if sql_upper.startswith('SELECT'):
            # 查询语句
            cursor.execute(sql)
            rows = cursor.fetchall()

            # 获取列名
            columns = [description[0] for description in cursor.description] if cursor.description else []

            # 转换行为数组列表（保证顺序与 columns 一致）
            result_rows = []
            for row in rows:
                result_rows.append(list(row))

            return {
                'columns': columns,
                'rows': result_rows,
                'rowCount': len(result_rows)
            }

        elif sql_upper.startswith(('INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'ALTER', 'TRUNCATE')):
            # DML/DDL 语句
            cursor.execute(sql)
            conn.commit()

            affected_rows = cursor.rowcount if cursor.rowcount >= 0 else 0

            # 如果是 INSERT，返回最后插入的 ID
            lastrowid = None
            if sql_upper.startswith('INSERT'):
                lastrowid = cursor.lastrowid

            return {
                'columns': [],
                'rows': [],
                'affectedRows': affected_rows,
                'lastRowId': lastrowid
            }

        else:
            # 其他语句（如 SHOW, DESCRIBE 等）
            cursor.execute(sql)
            rows = cursor.fetchall()
            columns = [description[0] for description in cursor.description] if cursor.description else []
            result_rows = [{columns[i]: row[i] for i in range(len(columns))} for row in rows]

            return {
                'columns': columns,
                'rows': result_rows,
                'rowCount': len(result_rows)
            }

    finally:
        conn.close()


def get_table_structure(table_name):
    """获取表结构"""
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # 检查表是否存在
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name=?
        """, (table_name,))
        
        if not cursor.fetchone():
            return None

        # 获取表结构
        cursor.execute(f"PRAGMA table_info(`{table_name}`)")
        columns = cursor.fetchall()

        result = []
        for col in columns:
            result.append({
                'name': col['name'],
                'type': col['type'] or 'TEXT',
                'nullable': not col['notnull'],
                'primary': bool(col['pk']),
                'default': col['dflt_value']
            })

        return result
    finally:
        conn.close()


def backup_database(filename=''):
    """备份数据库"""
    import io
    
    db_path = get_db_path()
    
    # 生成默认文件名
    if not filename:
        if not filename.endswith('.sql'):
            filename += '.sql'
    else:
        if not filename.endswith('.sql'):
            filename += '.sql'
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    if not filename:
        filename = f'backup_{timestamp}.sql'
    else:
        # 使用用户指定的文件名
        pass

    # 创建临时文件存储备份
    temp_dir = tempfile.gettempdir()
    backup_path = os.path.join(temp_dir, filename)

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        with open(backup_path, 'w', encoding='utf-8') as f:
            # 写入备份信息
            f.write(f"-- Database Backup\n")
            f.write(f"-- Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"-- Database: video_distribute.db\n\n")

            # 获取所有表
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
            """)
            tables = cursor.fetchall()

            for table in tables:
                table_name = table['name']
                
                # 获取建表语句
                cursor.execute(f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table_name}'")
                create_sql = cursor.fetchone()['sql']
                f.write(f"{create_sql};\n\n")

                # 获取表数据
                cursor.execute(f"SELECT * FROM `{table_name}`")
                rows = cursor.fetchall()

                if rows:
                    # 获取列名
                    columns = [description[0] for description in cursor.description]
                    
                    for row in rows:
                        values = []
                        for val in row:
                            if val is None:
                                values.append('NULL')
                            elif isinstance(val, (int, float)):
                                values.append(str(val))
                            elif isinstance(val, str):
                                # 转义单引号
                                val_escaped = val.replace("'", "''")
                                values.append(f"'{val_escaped}'")
                            elif isinstance(val, bytes):
                                # 处理二进制数据，转换为十六进制
                                values.append(f"X'{val.hex()}'")
                            else:
                                val_str = str(val)
                                val_escaped = val_str.replace("'", "''")
                                values.append(f"'{val_escaped}'")
                        
                        columns_str = ', '.join([f'`{c}`' for c in columns])
                        values_str = ', '.join(values)
                        f.write(f"INSERT INTO `{table_name}` ({columns_str}) VALUES ({values_str});\n")
                    
                    f.write("\n")

        return backup_path, filename
    finally:
        conn.close()
