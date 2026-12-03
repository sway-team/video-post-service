# -*- coding: utf-8 -*-
"""
通用 CRUD Blueprint（适配本项目：Flask + SQLAlchemy + services.json_ret）

设计原则：
- 只处理"字段直通表"：按模型列赋值、按 user_id 隔离、分页/搜索/过滤
- 业务差异用钩子补，不要把状态机、外部服务调用塞进来
- 响应形状与现有前端契约一致（列表 data 是数组；单条可用 wrap_key 包一层）

用法：

    crud_bp = CRUDBlueprint(
        'text_medias', __name__,
        model=TextMedia,
        url_prefix='/api/text-medias',
        search_fields=['title', 'content'],
        filter_fields=['status', 'source_type'],
        int_filter_fields=['folder_id'],
        required_fields=['title'],
        wrap_key='text_media',        # 单条返回 {text_media: {...}}
        default_values={'status': 'draft'},
    )

    @crud_bp.hook('before_create')
    def prepare(data, user):
        data['word_count'] = count_words(data.get('content'))
        return data

不分页的从属资源（文件夹之类）：

    folders_bp = CRUDBlueprint(
        'text_media_folders', __name__,
        model=TextMediaFolder,
        url_prefix='/api/text-medias/folders',
        list_mode='all', list_wrap_key='folders', wrap_key='folder',
        order_by=TextMediaFolder.sort_order,
    )
"""
import logging

from flask import Blueprint, request
from sqlalchemy import or_

from services import json_ret

logger = logging.getLogger(__name__)

PAGE_KEYS = ('p', 'page')
SIZE_KEYS = ('size', 'pageSize', 'per_page', 'limit')


class CRUDAbort(Exception):
    """在钩子里中断请求：抛这个异常，CRUD 会原样返回 json_ret(code, msg)"""

    def __init__(self, code, msg=None):
        super().__init__(msg or str(code))
        self.code = code
        self.msg = msg


def _current_user():
    # 延迟导入，避免 routes.auth <-> utils.crud 循环引用
    from routes.auth import get_current_user
    return get_current_user()


class CRUDBlueprint(Blueprint):
    """按模型生成的通用 CRUD 蓝图（list / get / create / update / delete）"""

    def __init__(self, name, import_name=None, model=None, url_prefix=None,
                 search_fields=None, filter_fields=None, int_filter_fields=None,
                 required_fields=None, default_values=None, wrap_key=None,
                 list_mode='paged', list_wrap_key=None, order_by=None,
                 id_field='id', **kwargs):
        super().__init__(name, import_name or name, url_prefix=url_prefix, **kwargs)
        self.model = model
        self.search_fields = list(search_fields or [])
        self.filter_fields = list(filter_fields or [])
        self.int_filter_fields = list(int_filter_fields or [])
        self.required_fields = list(required_fields or [])
        self.default_values = dict(default_values or {})
        self.wrap_key = wrap_key
        self.list_mode = list_mode  # paged / all
        self.list_wrap_key = list_wrap_key
        self.id_field = id_field
        self._order_by = order_by
        self._hooks = {}
        self._register_routes()

    # ==================== 钩子 ====================

    def hook(self, hook_name):
        def decorator(func):
            self._hooks[hook_name] = func
            return func
        return decorator

    def _call_hook(self, hook_name, *args, **kwargs):
        hook = self._hooks.get(hook_name) or getattr(self, hook_name, None)
        if hook and callable(hook):
            return hook(*args, **kwargs)
        return None

    # 默认钩子（子类/调用方按需覆盖）
    def before_list(self, query, user):
        return query

    def before_create(self, data, user):
        return data

    def before_update(self, data, record, user):
        return data

    def before_delete(self, record, user):
        return True

    def serialize(self, record):
        if hasattr(record, 'to_dict'):
            return record.to_dict()
        return {c.name: getattr(record, c.name) for c in record.__table__.columns}

    # ==================== 内部工具 ====================

    def _model_columns(self):
        return {c.name for c in self.model.__table__.columns}

    def _wrap(self, payload):
        if self.wrap_key:
            return {self.wrap_key: payload}
        return payload

    def _get_record(self, record_id, user):
        q = self.model.query.filter(getattr(self.model, self.id_field) == record_id)
        if 'user_id' in self._model_columns() and user is not None:
            q = q.filter(self.model.user_id == user.id)
        return q.first()

    def _apply_payload(self, record, payload):
        cols = self._model_columns()
        for key, value in payload.items():
            if key in cols and key not in (self.id_field, 'user_id', 'created_at'):
                setattr(record, key, value)

    @staticmethod
    def _payload():
        data = request.get_json(silent=True)
        if isinstance(data, dict):
            return data
        return request.form.to_dict() or {}

    @staticmethod
    def _int_arg(keys, default):
        for key in keys:
            value = request.args.get(key)
            if value not in (None, ''):
                try:
                    return int(value)
                except (TypeError, ValueError):
                    continue
        return default

    # ==================== 路由注册 ====================

    def _register_routes(self):
        item = '/<%s:%s>' % ('int', 'record_id')
        self.add_url_rule('', 'list_records', self.list_records, methods=['GET'])
        self.add_url_rule(item, 'get_record', self.get_record, methods=['GET'])
        self.add_url_rule('', 'create_record', self.create_record, methods=['POST'])
        self.add_url_rule(item, 'update_record', self.update_record, methods=['PUT', 'POST'])
        self.add_url_rule(item, 'delete_record', self.delete_record, methods=['DELETE'])

    # ==================== 视图 ====================

    def list_records(self, **kwargs):
        try:
            user = _current_user()
            if not user:
                return json_ret(13)

            page = self._int_arg(PAGE_KEYS, 1)
            size = min(200, self._int_arg(SIZE_KEYS, 20))

            query = self.model.query
            cols = self._model_columns()
            if 'user_id' in cols:
                query = query.filter(self.model.user_id == user.id)

            for field in self.filter_fields:
                value = request.args.get(field)
                if value not in (None, ''):
                    query = query.filter(getattr(self.model, field) == value)
            for field in self.int_filter_fields:
                if request.args.get(field) not in (None, ''):
                    value = self._int_arg((field,), None)
                    if value is not None:
                        query = query.filter(getattr(self.model, field) == value)

            keyword = (request.args.get('keyword') or request.args.get('search') or '').strip()
            if keyword and self.search_fields:
                conds = [getattr(self.model, f).like('%' + keyword + '%')
                         for f in self.search_fields if f in cols]
                if conds:
                    query = query.filter(or_(*conds))

            query = self._call_hook('before_list', query, user) or query

            if self._order_by is not None:
                query = query.order_by(self._order_by)
            elif 'updated_at' in cols:
                query = query.order_by(self.model.updated_at.desc())
            elif 'created_at' in cols:
                query = query.order_by(self.model.created_at.desc())

            if self.list_mode == 'all':
                items = [self.serialize(r) for r in query.all()]
                data = {self.list_wrap_key: items} if self.list_wrap_key else items
                data = self._call_hook('after_list', data, user) or data
                return json_ret(0, '获取成功', data, total=len(items))

            pager = query.paginate(page=page, per_page=size, error_out=False)
            data = [self.serialize(r) for r in pager.items]
            data = self._call_hook('after_list', data, user) or data
            return json_ret(0, '获取成功', data, p=page, size=size, total=pager.total)
        except CRUDAbort as exc:
            return json_ret(exc.code, exc.msg)
        except Exception as exc:
            logger.exception('list %s failed', getattr(self.model, '__name__', '?'))
            return json_ret(17, str(exc))

    def get_record(self, record_id):
        try:
            user = _current_user()
            if not user:
                return json_ret(13)
            record = self._get_record(record_id, user)
            if not record:
                return json_ret(1, '记录不存在')

            payload = self.serialize(record)
            extra = self._call_hook('after_get', payload, record, user)
            if isinstance(extra, dict):
                payload = extra
            return json_ret(0, '获取成功', self._wrap(payload))
        except CRUDAbort as exc:
            return json_ret(exc.code, exc.msg)
        except Exception as exc:
            logger.exception('get %s failed', record_id)
            return json_ret(17, str(exc))

    def create_record(self):
        try:
            user = _current_user()
            if not user:
                return json_ret(13)
            data = self._payload()

            payload = dict(self.default_values)
            payload.update(data)

            missing = [f for f in self.required_fields if not payload.get(f)]
            if missing:
                return json_ret(3, '缺少必填字段: ' + ', '.join(missing))

            payload = self._call_hook('before_create', payload, user) or payload

            record = self.model()
            self._apply_payload(record, payload)
            if 'user_id' in self._model_columns():
                record.user_id = user.id

            from models import db
            db.session.add(record)
            db.session.commit()

            payload = self.serialize(record)
            extra = self._call_hook('after_create', payload, record, user)
            if isinstance(extra, dict):
                payload = extra
            return json_ret(0, '创建成功', self._wrap(payload))
        except CRUDAbort as exc:
            return json_ret(exc.code, exc.msg)
        except Exception as exc:
            logger.exception('create failed')
            return json_ret(17, str(exc))

    def update_record(self, record_id):
        try:
            user = _current_user()
            if not user:
                return json_ret(13)
            record = self._get_record(record_id, user)
            if not record:
                return json_ret(1, '记录不存在')

            data = self._payload()
            if not data:
                return json_ret(3, '缺少请求数据')
            data = self._call_hook('before_update', data, record, user) or data

            from models import db
            self._apply_payload(record, data)
            db.session.commit()

            payload = self.serialize(record)
            extra = self._call_hook('after_update', payload, record, user)
            if isinstance(extra, dict):
                payload = extra
            return json_ret(0, '更新成功', self._wrap(payload))
        except CRUDAbort as exc:
            return json_ret(exc.code, exc.msg)
        except Exception as exc:
            logger.exception('update %s failed', record_id)
            return json_ret(17, str(exc))

    def delete_record(self, record_id):
        try:
            user = _current_user()
            if not user:
                return json_ret(13)
            record = self._get_record(record_id, user)
            if not record:
                return json_ret(1, '记录不存在')
            if self._call_hook('before_delete', record, user) is False:
                return json_ret(14, '不允许删除')

            from models import db
            db.session.delete(record)
            db.session.commit()

            self._call_hook('after_delete', record_id, user)
            return json_ret(0, '删除成功', {'id': record_id})
        except CRUDAbort as exc:
            return json_ret(exc.code, exc.msg)
        except Exception as exc:
            logger.exception('delete %s failed', record_id)
            return json_ret(17, str(exc))
