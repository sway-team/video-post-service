#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分发任务路由
负责任务的创建、管理和状态更新
"""
import json
from datetime import datetime
from flask import Blueprint, request
from services import json_ret

from models import db, DistributeTask, Video, TaskLog
from routes.auth import get_current_user

tasks_bp = Blueprint('tasks', __name__)


@tasks_bp.route('', methods=['GET'])
def list_tasks():
    """获取任务列表"""
    user = get_current_user()

    # 如果未登录，返回空列表用于展示
    if not user:
        return json_ret(0, data=[])

    p = request.args.get('p', 1, type=int)
    size = request.args.get('size', 20, type=int)
    status = request.args.get('status')
    limit = request.args.get('limit')

    query = DistributeTask.query.filter_by(user_id=user.id)

    if status:
        query = query.filter_by(status=status)

    query = query.order_by(DistributeTask.created_at.desc())

    # 如果指定了 limit，直接返回前N条
    if limit:
        limit = int(limit)
        tasks = query.limit(limit).all()
        return json_ret(0, data=[task.to_dict() for task in tasks])

    # 否则返回分页数据
    pagination = query.paginate(page=p, per_page=size, error_out=False)

    return json_ret(0, data=[task.to_dict() for task in pagination.items], p=p, size=size, total=pagination.total)


@tasks_bp.route('/<int:task_id>', methods=['GET'])
def get_task(task_id):
    """获取任务详情"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    task = DistributeTask.query.filter_by(id=task_id, user_id=user.id).first()
    
    if not task:
        return json_ret(1, '任务不存在')
    
    return json_ret(0, data={'task': task.to_dict()})


@tasks_bp.route('', methods=['POST'])
def create_task():
    """
    创建分发任务
    
    请求体:
    {
        "media_id": 123,                    # 必填，素材ID
        "title": "视频标题",                 # 可选，覆盖素材原标题
        "description": "视频描述",           # 可选，覆盖素材原描述
        "tags": ["标签1", "标签2"],         # 可选，标签列表
        "scheduled_time": "2024-01-01T12:00:00"  # 可选，定时发布时间
    }
    """
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    
    media_id = data.get('media_id')
    if not media_id:
        return json_ret(1, '请选择要分发的素材')
    
    media = Video.query.filter_by(id=media_id, user_id=user.id).first()
    if not media:
        return json_ret(1, '素材不存在')
    
    # 创建任务
    task = DistributeTask(
        user_id=user.id,
        media_id=media_id,
        cover_url=data.get('cover_url') or media.cover_url,
        title=data.get('title') or media.title,
        description=data.get('description') or media.description,
        tags=json.dumps(data.get('tags', [])),
        status='pending',
        scheduled_at=datetime.fromisoformat(data['scheduled_time']) if data.get('scheduled_time') else None
    )
    
    db.session.add(task)
    db.session.flush()
    
    log = TaskLog(
        task_id=task.id,
        action='create',
        message='创建分发任务'
    )
    db.session.add(log)
    db.session.commit()
    
    return json_ret(0, '任务创建成功，请在Chrome插件中选择平台执行分发', data={'task': task.to_dict()})


@tasks_bp.route('/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    """更新任务"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    task = DistributeTask.query.filter_by(id=task_id, user_id=user.id).first()
    
    if not task:
        return json_ret(1, '任务不存在')
    
    if task.status != 'pending':
        return json_ret(1, '只能修改待分发的任务')
    
    data = request.get_json()
    
    if 'title' in data:
        task.title = data['title']
    if 'description' in data:
        task.description = data['description']
    if 'tags' in data:
        task.tags = json.dumps(data['tags'])
    
    db.session.commit()
    
    return json_ret(0, '更新成功', data={'task': task.to_dict()})


@tasks_bp.route('/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    """删除/取消任务"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    task = DistributeTask.query.filter_by(id=task_id, user_id=user.id).first()
    
    if not task:
        return json_ret(1, '任务不存在')
    
    if task.status == 'processing':
        return json_ret(1, '分发中的任务不能删除')
    
    # 先删除关联的任务日志
    TaskLog.query.filter_by(task_id=task_id).delete()
    
    db.session.delete(task)
    db.session.commit()
    
    return json_ret(0, '任务已取消')


@tasks_bp.route('/<int:task_id>/retry', methods=['POST'])
def retry_task(task_id):
    """重试失败的任务"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    task = DistributeTask.query.filter_by(id=task_id, user_id=user.id).first()
    
    if not task:
        return json_ret(1, '任务不存在')
    
    if task.status != 'failed':
        return json_ret(1, '只能重试失败的任务')
    
    task.status = 'pending'
    
    log = TaskLog(
        task_id=task.id,
        action='retry',
        message='重置任务状态'
    )
    db.session.add(log)
    db.session.commit()
    
    return json_ret(0, '任务已重置，请在Chrome插件中执行分发', data={'task': task.to_dict()})


@tasks_bp.route('/<int:task_id>/logs', methods=['GET'])
def get_task_logs(task_id):
    """获取任务日志"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    task = DistributeTask.query.filter_by(id=task_id, user_id=user.id).first()
    
    if not task:
        return json_ret(1, '任务不存在')
    
    logs = [log.to_dict() for log in task.logs.order_by(TaskLog.created_at.desc())]
    
    return json_ret(0, data={'logs': logs})


@tasks_bp.route('/stats', methods=['GET'])
def get_task_stats():
    """获取任务统计"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    total = DistributeTask.query.filter_by(user_id=user.id).count()
    pending = DistributeTask.query.filter_by(user_id=user.id, status='pending').count()
    processing = DistributeTask.query.filter_by(user_id=user.id, status='processing').count()
    success = DistributeTask.query.filter_by(user_id=user.id, status='success').count()
    failed = DistributeTask.query.filter_by(user_id=user.id, status='failed').count()
    
    return json_ret(0, data={
        'total': total,
        'pending': pending,
        'processing': processing,
        'success': success,
        'failed': failed
    })
