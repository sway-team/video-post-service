#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地浏览器发布 Worker 的进程管理 API。"""
from __future__ import annotations

from flask import Blueprint, request

from models import DistributeTask
from routes.auth import require_login
from services import json_ret
from publisher.config import PublisherConfig
from publisher.processes import get_run, list_runs, start_worker, stop_run

publisher_bp = Blueprint('publisher', __name__)


def _config_for_user(user) -> PublisherConfig:
    config = PublisherConfig.from_env()
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        config.api_token = auth_header[7:]
    config.user_id = user.id
    return config


def _validate_task_ids(user, task_ids):
    if not task_ids:
        return []
    try:
        ids = [int(x) for x in task_ids]
    except (TypeError, ValueError):
        raise ValueError('task_ids 必须是整数数组')

    tasks = DistributeTask.query.filter(
        DistributeTask.id.in_(ids),
        DistributeTask.user_id == user.id,
    ).all()
    found = {task.id for task in tasks}
    missing = [task_id for task_id in ids if task_id not in found]
    if missing:
        raise ValueError(f'任务不存在或无权访问：{missing}')
    return ids


@publisher_bp.route('/start', methods=['POST'])
@require_login
def start_publisher():
    user = request.current_user
    data = request.get_json(silent=True) or {}
    config = _config_for_user(user)

    try:
        task_ids = _validate_task_ids(user, data.get('task_ids') or [])
    except ValueError as exc:
        return json_ret(3, str(exc))

    platform = (data.get('platform') or '').strip()
    if platform and platform not in {'douyin', 'xiaohongshu', 'wechat_channels', 'bilibili', 'weibo'}:
        return json_ret(3, '不支持的平台')

    try:
        limit = max(1, min(int(data.get('limit') or 10), 50))
    except (TypeError, ValueError):
        limit = 10

    run = start_worker(
        config,
        task_ids=task_ids or None,
        platform=platform,
        limit=limit,
        auto_submit=bool(data.get('auto_submit', True)),
        dry_run=bool(data.get('dry_run', False)),
        include_processing=bool(data.get('include_processing', False)),
    )
    return json_ret(0, '发布器已启动；请在弹出的浏览器中完成登录或验证码', run)


@publisher_bp.route('/runs', methods=['GET'])
@require_login
def publisher_runs():
    config = _config_for_user(request.current_user)
    return json_ret(0, '获取成功', {'runs': list_runs(config, limit=30)})


@publisher_bp.route('/runs/<run_id>', methods=['GET'])
@require_login
def publisher_run_detail(run_id):
    config = _config_for_user(request.current_user)
    run = get_run(config, run_id)
    if not run:
        return json_ret(1, '运行记录不存在')
    return json_ret(0, '获取成功', run)


@publisher_bp.route('/runs/<run_id>/stop', methods=['POST'])
@require_login
def stop_publisher_run(run_id):
    config = _config_for_user(request.current_user)
    result = stop_run(config, run_id)
    if not result.get('ok'):
        return json_ret(1, result.get('message') or '停止失败')
    return json_ret(0, '已请求停止', result.get('run'))
