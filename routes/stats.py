#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据统计路由

数据来源：
- PlatformVideo 表：由 Chrome 插件回传的平台视频数据
- DistributeTask 表：分发任务数据
- VideoStats 表：任务统计数据

注意：不再从后端主动获取平台数据，所有数据由插件回传
"""
from datetime import datetime, timedelta
from flask import Blueprint, request
from services import json_ret

from models import db, DistributeTask, VideoStats, Video, PlatformAccount, PlatformVideo
from routes.auth import get_current_user

stats_bp = Blueprint('stats', __name__)


@stats_bp.route('', methods=['GET'])
def get_stats():
    """获取统计数据（根端点）"""
    user = get_current_user()
    
    # 如果未登录，返回默认数据用于展示
    if not user:
        return json_ret(0, data={
            'video_count': 0,
            'media_count': 0,
            'task_count': 0,
            'published_count': 0
        })
    
    # 已登录用户返回真实数据
    total_videos = Video.query.filter_by(user_id=user.id, media_type='video').count()
    total_medias = Video.query.filter_by(user_id=user.id).count()
    total_tasks = DistributeTask.query.filter_by(user_id=user.id).count()
    success_tasks = DistributeTask.query.filter_by(user_id=user.id, status='success').count()

    return json_ret(0, data={
        'video_count': total_videos,
        'media_count': total_medias,
        'task_count': total_tasks,
        'published_count': success_tasks
    })


@stats_bp.route('/overview', methods=['GET'])
def get_overview():
    """获取数据概览"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    # 从 PlatformVideo 表获取统计数据（由插件回传）
    videos = PlatformVideo.query.filter_by(user_id=user.id).all()
    
    total_views = sum(v.play_count for v in videos)
    total_likes = sum(v.like_count for v in videos)
    total_comments = sum(v.comment_count for v in videos)
    total_shares = sum(v.share_count for v in videos)
    
    total_tasks = DistributeTask.query.filter_by(user_id=user.id).count()
    success_tasks = DistributeTask.query.filter_by(user_id=user.id, status='success').count()
    total_videos = Video.query.filter_by(user_id=user.id, media_type='video').count()

    return json_ret(0, data={
        'total_videos': total_videos,
        'total_tasks': total_tasks,
        'success_tasks': success_tasks,
        'total_views': total_views,
        'total_likes': total_likes,
        'total_comments': total_comments,
        'total_shares': total_shares,
        'platform_videos': len(videos),
    })


@stats_bp.route('/platform', methods=['GET'])
def get_platform_stats_route():
    """获取各平台数据对比"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    platforms = ['xiaohongshu', 'douyin', 'bilibili', 'weibo', 'weixin']
    platform_stats = []
    
    for platform in platforms:
        videos = PlatformVideo.query.filter_by(user_id=user.id, platform=platform).all()
        if videos:
            platform_stats.append({
                'platform': platform,
                'platform_name': get_platform_name(platform),
                'video_count': len(videos),
                'total_views': sum(v.play_count for v in videos),
                'total_likes': sum(v.like_count for v in videos),
                'total_comments': sum(v.comment_count for v in videos),
            })
    
    return json_ret(0, data={'platform_stats': platform_stats})


@stats_bp.route('/videos', methods=['GET'])
def get_video_list():
    """获取平台视频列表（由插件同步的数据）"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    platform = request.args.get('platform')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    query = PlatformVideo.query.filter_by(user_id=user.id)
    
    if platform:
        query = query.filter_by(platform=platform)
    
    query = query.order_by(PlatformVideo.synced_at.desc())
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return json_ret(0, data=[v.to_dict() for v in pagination.items], p=page, size=per_page, total=pagination.total)


@stats_bp.route('/sync/<platform>', methods=['POST'])
def sync_platform(platform):
    """
    同步指定平台的视频数据
    
    注意：后端不再主动获取平台数据
    数据需要通过 Chrome 插件同步，调用 /api/plugin/video/sync 接口
    """
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    return json_ret(0, msg='请使用 Chrome 插件同步数据', data={
        'hint': '在插件中点击「同步数据」按钮，数据会自动回传到管理后台',
        'api_endpoint': '/api/plugin/video/sync'
    })


@stats_bp.route('/sync-all', methods=['POST'])
def sync_all():
    """
    同步所有已绑定平台的数据
    
    注意：后端不再主动获取平台数据
    数据需要通过 Chrome 插件同步
    """
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    return json_ret(0, msg='请使用 Chrome 插件同步数据', data={
        'hint': '在插件中点击「同步数据」按钮，数据会自动回传到管理后台',
        'api_endpoint': '/api/plugin/video/sync'
    })


@stats_bp.route('/trend', methods=['GET'])
def get_trend():
    """获取数据趋势"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    days = request.args.get('days', 7, type=int)
    
    # 从数据库计算趋势
    trend_data = []
    for i in range(days):
        date = datetime.now() - timedelta(days=days - i - 1)
        
        # 当日的数据统计
        day_start = date.replace(hour=0, minute=0, second=0)
        day_end = date.replace(hour=23, minute=59, second=59)
        
        videos = PlatformVideo.query.filter(
            PlatformVideo.user_id == user.id,
            PlatformVideo.synced_at >= day_start,
            PlatformVideo.synced_at <= day_end
        ).all()
        
        trend_data.append({
            'date': date.strftime('%Y-%m-%d'),
            'views': sum(v.play_count for v in videos),
            'likes': sum(v.like_count for v in videos),
            'comments': sum(v.comment_count for v in videos),
            'shares': sum(v.share_count for v in videos)
        })
    
    return json_ret(0, data={'trend': trend_data})


@stats_bp.route('/task/<int:task_id>', methods=['GET'])
def get_task_stats(task_id):
    """获取单个任务的统计数据"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    task = DistributeTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return json_ret(1, '任务不存在')
    
    stat = VideoStats.query.filter_by(task_id=task_id).first()
    
    if not stat:
        # 如果没有统计数据，从平台视频表查找
        if task.item_id:
            platform_video = PlatformVideo.query.filter_by(
                item_id=task.item_id
            ).first()
            
            if platform_video:
                stat = VideoStats(
                    task_id=task_id,
                    platform=task.platform,
                    view_count=platform_video.play_count,
                    like_count=platform_video.like_count,
                    comment_count=platform_video.comment_count,
                    share_count=platform_video.share_count,
                )
                db.session.add(stat)
                db.session.commit()
    
    if not stat:
        stat = VideoStats(
            task_id=task_id,
            platform=task.platform,
            view_count=0,
            like_count=0,
            comment_count=0,
            share_count=0,
        )
    
    return json_ret(0, data={'stats': stat.to_dict()})


# ==================== 辅助函数 ====================

def get_platform_name(platform):
    """获取平台中文名"""
    names = {
        'weixin': '视频号',
        'douyin': '抖音',
        'xiaohongshu': '小红书',
        'bilibili': 'bilibili',
        'weibo': '新浪微博',
        'pending': '待选择平台'
    }
    return names.get(platform, platform)
