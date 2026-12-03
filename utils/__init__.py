# -*- coding: utf-8 -*-
"""utils 公共包：这里只放跨模块复用的小工具"""
import json


def dump_json_list(payload, key='tags'):
    """接口层收数组、数据库存 JSON 字符串：统一在这里转换"""
    if key not in payload:
        return payload
    value = payload.get(key)
    if isinstance(value, (list, tuple)):
        payload[key] = json.dumps(list(value), ensure_ascii=False)
    elif value is None:
        payload[key] = json.dumps([])
    return payload


def load_json_list(value):
    """数据库里的 JSON 字符串转回数组，解析失败按空数组处理"""
    if not value:
        return []
    try:
        data = json.loads(value)
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


def dump_json_dict(payload, key='extra'):
    """接口收对象、数据库存 JSON 字符串"""
    if key not in payload:
        return payload
    value = payload.get(key)
    if isinstance(value, dict):
        payload[key] = json.dumps(value, ensure_ascii=False)
    elif value is None or value == '':
        payload[key] = json.dumps({})
    return payload


def load_json_dict(value):
    """数据库里的 JSON 字符串转回对象，解析失败按空对象处理"""
    if not value:
        return {}
    try:
        data = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}
