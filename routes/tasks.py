#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分发任务路由：一个视频可按平台拆成多条任务。"""
import json
from datetime import datetime

from flask import Blueprint, request

from models import DistributeTask, TaskLog, db
from routes.auth import require_login
from services import json_ret
from services.distribution import (
    DEFAULT_PLATFORMS,
    PLATFORM_CONFIGS,
    DistributionError,
    apply_report,
    claim_task,
    create_distribution_batch,
    media_file_ready,
    parse_scheduled_at,
    platform_config,
    preview_distribution_copy,
    publish_kit,
)
from utils import dump_json_list, load_json_dict

tasks_bp = Blueprint('tasks', __name__)


def _error(exc: DistributionError):
    return json_ret(exc.code, exc.message, exc.extra or {})


@tasks_bp.route('/platforms', methods=['GET'])
@require_login
def list_platforms():
    return json_ret(0, data={
        'default_platforms': DEFAULT_PLATFORMS,
        'platforms': [
            {'code': code, 'name': cfg['name'], 'publish_url': cfg['publish_url']}
            for code, cfg in PLATFORM_CONFIGS.items()
        ],
    })


@tasks_bp.route('/preview-copy', methods=['POST'])
@require_login
def preview_copy():
    user = request.current_user
    data = request.get_json(silent=True) or {}
    try:
        return json_ret(0, '文案预览已生成', preview_distribution_copy(user, data))
    except DistributionError as exc:
        return _error(exc)


@tasks_bp.route('', methods=['GET'])
@require_login
def list_tasks():
    user = request.current_user

    p = request.args.get('p', 1, type=int)
    size = request.args.get('size', 20, type=int)
    status = request.args.get('status')
    platform = request.args.get('platform')
    batch_id = request.args.get('batch_id')
    limit = request.args.get('limit', type=int)

    query = DistributeTask.query.filter_by(user_id=user.id)
    if status:
        query = query.filter_by(status=status)
    if platform:
        query = query.filter_by(platform=platform)
    if batch_id:
        query = query.filter_by(batch_id=batch_id)

    query = query.order_by(DistributeTask.created_at.desc(), DistributeTask.id.desc())

    if limit:
        tasks = query.limit(limit).all()
        return json_ret(0, data=[task.to_dict() for task in tasks])

    pagination = query.paginate(page=p, per_page=size, error_out=False)
    return json_ret(
        0,
        data=[task.to_dict() for task in pagination.items],
        p=p,
        size=size,
        total=pagination.total,
    )


@tasks_bp.route('/<int:task_id>', methods=['GET'])
@require_login
def get_task(task_id):
    task = DistributeTask.query.filter_by(id=task_id, user_id=request.current_user.id).first()
    if not task:
        return json_ret(19, '任务不存在')
    return json_ret(0, data={'task': task.to_dict(), 'publish_kit': publish_kit(task)})


@tasks_bp.route('', methods=['POST'])
@require_login
def create_task():
    user = request.current_user
    data = request.get_json(silent=True) or {}

    # 兼容旧调用：单个 platform 或不传 platform 时，默认创建抖音 + 小红书两条。
    if not data.get('platforms') and not data.get('platform'):
        data['platforms'] = DEFAULT_PLATFORMS

    try:
        result = create_distribution_batch(user, data)
    except DistributionError as exc:
        return _error(exc)

    tasks = result['tasks']
    message = '分发任务创建成功，请在浏览器辅助流程中确认并发布' if result['created'] else '该批次任务已存在'
    return json_ret(0, message, data={
        'batch_id': result['batch_id'],
        'created': result['created'],
        'tasks': [task.to_dict() for task in tasks],
    })


@tasks_bp.route('/<int:task_id>', methods=['PUT'])
@require_login
def update_task(task_id):
    task = DistributeTask.query.filter_by(id=task_id, user_id=request.current_user.id).first()
    if not task:
        return json_ret(19, '任务不存在')

    if task.status not in ('pending', 'failed'):
        return json_ret(1, '只能修改待分发或失败的任务')

    data = request.get_json(silent=True) or {}
    if 'title' in data:
        task.title = data['title']
    if 'description' in data:
        task.description = data['description']
    if 'tags' in data:
        task.tags = json.dumps(data.get('tags') or [], ensure_ascii=False)
    if 'cover_url' in data:
        task.cover_url = data.get('cover_url')
    if 'scheduled_at' in data or 'scheduled_time' in data:
        try:
            task.scheduled_at = parse_scheduled_at(data.get('scheduled_at') or data.get('scheduled_time'))
        except DistributionError as exc:
            return _error(exc)

    payload = load_json_dict(task.payload)
    if payload.get('copy'):
        payload['copy'].update({
            'title': task.title,
            'description': task.description,
            'tags': json.loads(task.tags or '[]'),
        })
        task.payload = json.dumps(payload, ensure_ascii=False)

    db.session.add(TaskLog(task_id=task.id, action='update', message='任务内容已更新'))
    db.session.commit()
    return json_ret(0, '更新成功', data={'task': task.to_dict()})


@tasks_bp.route('/<int:task_id>', methods=['DELETE'])
@require_login
def delete_task(task_id):
    task = DistributeTask.query.filter_by(id=task_id, user_id=request.current_user.id).first()
    if not task:
        return json_ret(19, '任务不存在')

    if task.status == 'processing':
        return json_ret(1, '分发中的任务不能删除')

    TaskLog.query.filter_by(task_id=task.id).delete()
    db.session.delete(task)
    db.session.commit()
    return json_ret(0, '任务已取消')


@tasks_bp.route('/<int:task_id>/retry', methods=['POST'])
@require_login
def retry_task(task_id):
    task = DistributeTask.query.filter_by(id=task_id, user_id=request.current_user.id).first()
    if not task:
        return json_ret(19, '任务不存在')

    if task.status not in ('failed', 'cancelled'):
        return json_ret(1, '只能重试失败或已取消的任务')

    task.status = 'pending'
    task.error_message = None
    task.platform_item_id = None
    task.platform_url = None
    db.session.add(TaskLog(task_id=task.id, action='retry', message='任务已重置为待分发'))
    db.session.commit()
    return json_ret(0, '任务已重置，请重新执行分发', data={'task': task.to_dict()})


@tasks_bp.route('/<int:task_id>/claim', methods=['POST'])
@require_login
def claim_task_route(task_id):
    task = DistributeTask.query.filter_by(id=task_id, user_id=request.current_user.id).first()
    if not task:
        return json_ret(19, '任务不存在')
    try:
        claim_task(task)
    except DistributionError as exc:
        return _error(exc)
    return json_ret(0, '任务已认领', data={'task': task.to_dict(), 'publish_kit': publish_kit(task)})


@tasks_bp.route('/<int:task_id>/publish-kit', methods=['GET'])
@require_login
def get_publish_kit(task_id):
    task = DistributeTask.query.filter_by(id=task_id, user_id=request.current_user.id).first()
    if not task:
        return json_ret(19, '任务不存在')
    return json_ret(0, data=publish_kit(task))


@tasks_bp.route('/<int:task_id>/report', methods=['POST'])
@require_login
def report_task(task_id):
    task = DistributeTask.query.filter_by(id=task_id, user_id=request.current_user.id).first()
    if not task:
        return json_ret(19, '任务不存在')
    data = request.get_json(silent=True) or {}
    try:
        apply_report(task, data)
    except DistributionError as exc:
        return _error(exc)
    return json_ret(0, '任务结果已更新', data={'task': task.to_dict()})


@tasks_bp.route('/<int:task_id>/logs', methods=['GET'])
@require_login
def get_task_logs(task_id):
    task = DistributeTask.query.filter_by(id=task_id, user_id=request.current_user.id).first()
    if not task:
        return json_ret(19, '任务不存在')

    logs = [log.to_dict() for log in task.logs.order_by(TaskLog.created_at.desc())]
    return json_ret(0, data={'logs': logs})


@tasks_bp.route('/stats', methods=['GET'])
@require_login
def get_task_stats():
    user = request.current_user
    base_query = DistributeTask.query.filter_by(user_id=user.id)

    total = base_query.count()
    pending = base_query.filter_by(status='pending').count()
    processing = base_query.filter_by(status='processing').count()
    submitted = base_query.filter_by(status='submitted').count()
    success = base_query.filter_by(status='success').count()
    failed = base_query.filter_by(status='failed').count()
    cancelled = base_query.filter_by(status='cancelled').count()

    rows = db.session.query(
        DistributeTask.platform,
        DistributeTask.status,
        db.func.count(DistributeTask.id),
    ).filter_by(user_id=user.id).group_by(DistributeTask.platform, DistributeTask.status).all()

    by_platform = {}
    for platform, status, count in rows:
        item = by_platform.setdefault(platform or 'unknown', {
            'platform': platform or 'unknown',
            'platform_name': platform_config(platform)['name'] if platform else '未选择平台',
            'total': 0,
            'pending': 0,
            'processing': 0,
            'submitted': 0,
            'success': 0,
            'failed': 0,
            'cancelled': 0,
        })
        item['total'] += count
        item[status] = item.get(status, 0) + count

    return json_ret(0, data={
        'total': total,
        'pending': pending,
        'processing': processing,
        'submitted': submitted,
        'success': success,
        'failed': failed,
        'cancelled': cancelled,
        'by_platform': list(by_platform.values()),
    })
