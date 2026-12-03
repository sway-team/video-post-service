# -*- coding: utf-8 -*-
"""
轻量 schema 升级：db.create_all() 只建表、不给老表补列。

启动时调用 ensure_schema(app)，对已有表按模型定义补齐缺失的列（幂等，纯 ADD COLUMN，
不删不改已有数据）。本项目是 SQLite，ALTER TABLE ADD COLUMN 足够用。

约定：模型里新增的列，一律给一个标量默认值（default=...），否则只能补 NULL 列。
"""
import logging

from sqlalchemy import inspect, text

logger = logging.getLogger(__name__)

# 用 SQLAlchemy 类型对象编译出来的 SQL 类型，直接拼进 ALTER 语句
SKIP_TABLES = {'sqlite_sequence'}


def _column_ddl(conn, column):
    """生成 ALTER TABLE ADD COLUMN 的片段

    给老表补列时不加 NOT NULL（SQLite 对带 NOT NULL 的新列要求默认值，容易踩坑），
    业务侧靠模型 default 和新数据保证非空。
    """
    type_sql = column.type.compile(dialect=conn.dialect)
    ddl = 'ADD COLUMN %s %s' % (column.name, type_sql)
    default = column.default
    if default is not None and getattr(default, 'is_scalar', False):
        arg = default.arg
        if isinstance(arg, bool):
            arg_sql = '1' if arg else '0'
        elif isinstance(arg, (int, float)):
            arg_sql = str(arg)
        elif isinstance(arg, str):
            arg_sql = "'%s'" % arg.replace("'", "''")
        else:
            arg_sql = None
        if arg_sql is not None:
            ddl += ' DEFAULT %s' % arg_sql
    return ddl


def ensure_schema(app):
    """补齐缺失的表列，返回本次新增的列（按 表名.列名 记录）"""
    from models import db

    added = []
    with app.app_context():
        engine = db.engine
        insp = inspect(engine)
        existing_tables = set(insp.get_table_names())

        for table in db.metadata.sorted_tables:
            if table.name in SKIP_TABLES:
                continue
            if table.name not in existing_tables:
                continue  # create_all 会处理新表
            existing_cols = {c['name'] for c in insp.get_columns(table.name)}
            with engine.begin() as conn:
                for column in table.columns:
                    if column.name in existing_cols:
                        continue
                    ddl = _column_ddl(conn, column)
                    try:
                        conn.execute(text('ALTER TABLE "%s" %s' % (table.name, ddl)))
                        added.append('%s.%s' % (table.name, column.name))
                    except Exception as exc:  # 单列失败不影响其他列
                        logger.warning('补列失败 %s.%s: %s', table.name, column.name, exc)
    if added:
        logger.info('schema 升级：新增 %d 列 %s', len(added), ', '.join(added))
    return added
