#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模型配置路由

- /api/models/providers  供应商目录（含默认地址/默认模型/适用分类），设置页拿它渲染表单
- /api/models            每用户自己的模型配置，按分类隔离（text/image/audio/video）
- /api/models/<id>/default  设为该分类默认模型
- /api/models/<id>/test     连通性测试
- /api/models/options       生成页下拉用的「可用模型」列表
"""
from flask import request

from models import db, ModelConfig
from routes.auth import require_login
from services import json_ret
from services.model_providers import (CATEGORY_NAMES, get_provider,
                                      get_provider_catalog, test_connection)
from utils import dump_json_dict
from utils.crud import CRUDAbort, CRUDBlueprint

models_bp = CRUDBlueprint(
    'models', __name__,
    model=ModelConfig,
    required_fields=['category', 'provider'],
    filter_fields=['category', 'enabled'],
    wrap_key='model',
)

DEFAULT_ORDER = ModelConfig.sort_order.asc(), ModelConfig.id.asc()


def _prepare_payload(data, user):
    """校验分类/供应商，并按供应商目录补默认值"""
    category = data.get('category')
    provider = data.get('provider')

    if category is not None and category not in ModelConfig.CATEGORIES:
        raise CRUDAbort(1, '不支持的模型分类: %s' % category)
    if provider is not None and not get_provider(provider):
        raise CRUDAbort(1, '未知的模型供应商: %s' % provider)

    if provider and category and category not in get_provider(provider)['categories']:
        raise CRUDAbort(1, '「%s」不支持%s' % (get_provider(provider)['name'],
                                          CATEGORY_NAMES.get(category, category)))

    info = get_provider(provider) if provider else None
    if info:
        if not data.get('base_url'):
            data['base_url'] = info['base_url']
        if not data.get('model_name'):
            data['model_name'] = info['model']
        if not data.get('name'):
            data['name'] = '%s · %s' % (info['name'], CATEGORY_NAMES.get(category, ''))

    dump_json_dict(data, 'extra')
    return data


def _ensure_default(record):
    """同一用户同一分类只保留一个默认模型"""
    ModelConfig.query.filter(
        ModelConfig.user_id == record.user_id,
        ModelConfig.category == record.category,
        ModelConfig.id != record.id,
        ModelConfig.is_default.is_(True),
    ).update({'is_default': False}, synchronize_session=False)


def _default_of(user, category):
    return ModelConfig.query.filter_by(
        user_id=user.id, category=category, is_default=True).first()


@models_bp.hook('before_create')
def _create_payload(data, user):
    data = _prepare_payload(data, user)
    data.setdefault('enabled', True)
    if not _default_of(user, data['category']):
        data['is_default'] = True
    return data


@models_bp.hook('after_create')
def _create_default(payload, record, user):
    if record.is_default:
        _ensure_default(record)
        db.session.commit()
    return payload


@models_bp.hook('before_update')
def _update_payload(data, record, user):
    # 密钥留空表示不修改，避免前端回填掩码把真 key 覆盖掉
    if data.get('api_key') in (None, '', '****'):
        data.pop('api_key', None)
    return _prepare_payload(data, user)


@models_bp.hook('after_update')
def _update_default(payload, record, user):
    if record.is_default:
        _ensure_default(record)
    elif not _default_of(user, record.category):
        record.is_default = True
    db.session.commit()
    return payload


@models_bp.hook('after_delete')
def _promote_default(record_id, user):
    """删掉默认模型后，把同分类第一个补成默认"""
    for category in ModelConfig.CATEGORIES:
        if not ModelConfig.query.filter_by(user_id=user.id, category=category).count():
            continue
        if _default_of(user, category):
            continue
        first = ModelConfig.query.filter_by(user_id=user.id, category=category) \
            .order_by(*DEFAULT_ORDER).first()
        if first:
            first.is_default = True
    db.session.commit()


# ==================== 供应商目录 / 可用模型 ====================

@models_bp.route('/providers', methods=['GET'])
@require_login
def list_providers():
    category = request.args.get('category')
    if category and category not in ModelConfig.CATEGORIES:
        return json_ret(1, '不支持的模型分类')
    return json_ret(0, '获取成功', {
        'categories': [{'key': k, 'name': v} for k, v in CATEGORY_NAMES.items()],
        'providers': get_provider_catalog(category),
    })


@models_bp.route('/options', methods=['GET'])
@require_login
def list_options():
    """生成页用的下拉数据：只返回启用的模型"""
    category = request.args.get('category')
    query = ModelConfig.query.filter_by(user_id=request.current_user.id, enabled=True)
    if category:
        if category not in ModelConfig.CATEGORIES:
            return json_ret(1, '不支持的模型分类')
        query = query.filter_by(category=category)

    records = query.order_by(ModelConfig.category, ModelConfig.is_default.desc(), *DEFAULT_ORDER).all()
    return json_ret(0, '获取成功', [
        {
            'id': r.id,
            'name': r.name,
            'category': r.category,
            'provider': r.provider,
            'provider_name': (get_provider(r.provider) or {}).get('name', r.provider),
            'model_name': r.model_name,
            'is_default': r.is_default,
        } for r in records
    ])


# ==================== 默认 / 测试 ====================

@models_bp.route('/<int:record_id>/default', methods=['POST'])
@require_login
def set_default(record_id):
    record = ModelConfig.query.filter_by(id=record_id, user_id=request.current_user.id).first()
    if not record:
        return json_ret(19)

    ModelConfig.query.filter(
        ModelConfig.user_id == record.user_id,
        ModelConfig.category == record.category,
        ModelConfig.id != record.id,
    ).update({'is_default': False}, synchronize_session=False)
    record.is_default = True
    db.session.commit()
    return json_ret(0, '已设为默认模型', {'id': record.id})


@models_bp.route('/<int:record_id>/test', methods=['POST'])
@require_login
def test_model(record_id):
    record = ModelConfig.query.filter_by(id=record_id, user_id=request.current_user.id).first()
    if not record:
        return json_ret(19)

    result = test_connection(record)
    return json_ret(0 if result['ok'] else 1, result['message'], result)
