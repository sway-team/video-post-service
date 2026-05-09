#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Chrome 插件数据回传接口

插件通过这些接口回传：
1. 发布成功的任务结果
2. 平台作品数据（播放量、点赞等）
3. 账号登录状态

设计原则：
- 客户端只抓取原始JSON数据回传
- 服务端存储原始数据，需要时再解析
- 不同平台的解析逻辑在服务端实现
"""
import json
from datetime import datetime
from flask import Blueprint, request
from services import json_ret
import logging

from models import db, DistributeTask, PlatformVideo, PlatformAccount, TaskLog
from routes.auth import get_current_user

logger = logging.getLogger(__name__)

plugin_bp = Blueprint('plugin', __name__)

# ==================== 任务回传 ====================

@plugin_bp.route('/task/report', methods=['POST'])
def report_task_result():
    """
    插件回传任务执行结果
    
    请求体:
    {
        "task_id": 123,           # 任务ID（可选，如果有）
        "platform": "douyin",     # 平台（可选，从任务中获取）
        "video_title": "xxx",     # 视频标题
        "status": "success",      # success/failed
        "item_id": "xxx",  # 平台视频ID
        "platform_url": "https://xxx",  # 作品链接（兼容 platform_video_url）
        "platform_video_url": "https://xxx",  # 作品链接（兼容字段）
        "error_message": "",      # 失败原因
        "published_at": "2024-01-01T12:00:00"  # 发布时间
    }
    """
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    task_id = data.get('task_id')
    platform = data.get('platform')
    status = data.get('status')
    
    # 兼容两种字段名
    platform_url = data.get('platform_url') or data.get('platform_video_url')
    item_id = data.get('item_id')
    
    if not status:
        return json_ret(3, '缺少必要参数 status')
    
    # 如果有 task_id，更新任务状态
    if task_id:
        try:
            task_id_int = int(task_id)
        except (ValueError, TypeError):
            task_id_int = None
        
        if task_id_int:
            task = DistributeTask.query.filter_by(id=task_id_int, user_id=user.id).first()
            if task:
                task.status = status
                task.item_id = item_id
                task.platform_url = platform_url
                task.error_message = data.get('error_message')
                
                # 如果没有传递 platform，从任务中获取
                if not platform:
                    platform = task.platform
                
                if status == 'success':
                    try:
                        task.published_at = datetime.fromisoformat(data['published_at']) if data.get('published_at') else datetime.utcnow()
                    except (ValueError, TypeError):
                        task.published_at = datetime.utcnow()
                
                # 记录日志
                log = TaskLog(
                    task_id=task.id,
                    action='success' if status == 'success' else 'failed',
                    message='发布成功' if status == 'success' else f'发布失败: {data.get("error_message", "未知错误")}'
                )
                db.session.add(log)
                db.session.commit()
                
                return json_ret(0, '任务状态已更新', {'task': task.to_dict()})
    
    # 没有 task_id 或任务不存在，创建新的记录
    if not platform:
        return json_ret(3, '缺少必要参数 platform')
    
    platform_video = PlatformVideo(
        user_id=user.id,
        platform=platform,
        item_id=item_id or '',
        title=data.get('video_title', ''),
        video_url=platform_url or '',
        video_type='video',
        play_count=0,
        like_count=0,
        comment_count=0,
        share_count=0
    )
    db.session.add(platform_video)
    db.session.commit()
    
    return json_ret(0, '数据已记录', {'item_id': platform_video.id})

@plugin_bp.route('/video/sync', methods=['POST'])
def sync_video_data():
    """
    插件同步平台视频数据（播放量、点赞等）- 兼容旧接口
    
    请求体:
    {
        "platform": "douyin",
        "videos": [
            {
                "item_id": "xxx",
                "title": "视频标题",
                "cover_url": "https://xxx.jpg",
                "video_url": "https://xxx",
                "play_count": 1000,
                "like_count": 100,
                "comment_count": 10,
                "share_count": 5,
                "publish_time": "2024-01-01T12:00:00",
                "raw_data": {...}  // 原始数据（可选）
            }
        ]
    }
    """
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    platform = data.get('platform')
    videos = data.get('videos', [])
    
    if not platform or not videos:
        return json_ret(3, '缺少必要参数')
    
    for video_data in videos:
        item_id = video_data.get('item_id')
        if not item_id:
            continue
        
        # 查找是否已存在
        video = PlatformVideo.query.filter_by(
            user_id=user.id,
            platform=platform,
            item_id=item_id
        ).first()
        
        if not video:
            video = PlatformVideo(
                user_id=user.id,
                platform=platform,
                account_id=video_data.get('account_id'),
                item_id=item_id
            )

            db.session.add(video)

        # 更新视频数据
        update_fields = [
            'title',
            'description',
            'caption',
            'cover_url',
            'h_cover_url',
            'duration',
            'download_url',
            'audio_url',
            'play_count',
            'like_count',
            'comment_count',
            'share_count',
            'favorite_count',
            'coin_count',
            'status'
        ]
        
        for field in update_fields:
            if field in video_data:
                setattr(video, field, video_data[field])
        
        raw_json_str = None
        if video_data.get('raw_data'):
            raw_json_str = json.dumps(video_data['raw_data'], ensure_ascii=False)
            if raw_json_str:
                video.raw_data = raw_json_str

        video.publish_time = datetime.fromtimestamp(video_data.get('publish_time', 0))

        video.synced_at = datetime.now()

        db.session.commit()
            
    logger.info(f"用户 {user.id} 同步 {platform} 数据完成")
    
    return json_ret(0, f'同步完成')


# ==================== 账号状态 ====================

@plugin_bp.route('/account/sync', methods=['POST'])
def report_account_status():
    """
    插件上报平台账号登录状态
    
    请求体（兼容多种字段名）:
    {
        "platform": "douyin",
        "logged_in": true,           # 状态（布尔值）
        "login_status": "logged_in", # 状态（字符串，兼容字段）
        "username": "xxx",           # 账号名称
        "account_name": "xxx",       # 账号名称（兼容字段）
        "user_id": "xxx",            # 平台用户ID
        "account_id": "xxx",         # 平台用户ID（兼容字段）
        "avatar": "https://xxx",     # 头像
        "avatar_url": "https://xxx", # 头像（兼容字段）
        "fans_count": 10000,         # 粉丝数
        "follow_count": 500,         # 关注数
        "video_count": 30,           # 视频数
        "like_count": 50000,         # 获赞数
        "raw_data": {...}            # 原始数据（可选）
    }
    """
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    platform = data.get('platform')
        
    if not platform:
        return json_ret(3, '缺少平台参数')
    
    # 存储原始数据
    raw_json_str = None
    if data.get('raw_data'):
        raw_json_str = json.dumps(data['raw_data'], ensure_ascii=False)
    
    # 查找或创建账号记录
    account = PlatformAccount.query.filter_by(
        user_id=user.id,
        platform=platform
    ).first()
    
    if not account:
        account = PlatformAccount(
            user_id=user.id,
            platform=platform,
            status='active'
        )
        db.session.add(account)

    account.account_name = data.get('account_name')
    account.account_id = data.get('account_id')
    account.avatar_url = data.get('avatar_url')
    account.fans_count = data.get('fans_count')
    account.follow_count = data.get('follow_count')
    account.video_count = data.get('video_count')
    account.like_count = data.get('like_count')
    account.description = data.get('description')
    account.raw_data = raw_json_str
    
    db.session.commit()
    
    return json_ret(0, '账号信息已更新', {'account': account.to_dict() if account else None})

# ==================== 任务同步 ====================

@plugin_bp.route('/tasks/sync', methods=['GET'])
def get_pending_tasks():
    """
    获取待执行的分发任务列表（供插件拉取）
    
    插件可以定期调用此接口获取待执行的任务
    """
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    platform = request.args.get('platform')
    
    query = DistributeTask.query.filter_by(
        user_id=user.id,
        status='pending'
    )
    
    if platform:
        query = query.filter_by(platform=platform)
    
    tasks = query.order_by(DistributeTask.created_at).limit(20).all()
    
    return json_ret(0, '获取成功', {'tasks': [task.to_dict() for task in tasks], 'total': len(tasks)})


@plugin_bp.route('/task/<int:task_id>/claim', methods=['POST'])
def claim_task(task_id):
    """
    插件认领任务（表示正在处理）
    """
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    task = DistributeTask.query.filter_by(id=task_id, user_id=user.id).first()
    
    if not task:
        return json_ret(1, '任务不存在')
    
    if task.status != 'pending':
        return json_ret(1, '任务状态不正确')
    
    task.status = 'processing'
    db.session.commit()
    
    return json_ret(0, '任务已认领', {'task': task.to_dict()})
