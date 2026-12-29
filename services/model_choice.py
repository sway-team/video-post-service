# -*- coding: utf-8 -*-
"""模型配置选择：优先指定 model_id，其次同分类默认模型，最后走环境变量默认值。"""
from models import ModelConfig
from services import json_ret


def resolve_model(user, category, model_id=None):
    """返回 (ModelConfig|None, error_response|None)。

    没有配置时返回 (None, None)，由各生成服务使用环境变量内置默认值。
    """
    query = ModelConfig.query.filter_by(
        user_id=user.id, category=category, enabled=True
    )

    if model_id:
        cfg = query.filter_by(id=model_id).first()
        if not cfg:
            return None, json_ret(19, '模型配置不存在，或分类与当前生成类型不匹配')
        return cfg, None

    return query.filter_by(is_default=True).first(), None
