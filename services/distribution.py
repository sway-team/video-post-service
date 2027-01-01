# -*- coding: utf-8 -*-
"""视频 -> 多平台分发任务构建服务。

当前阶段不直接调用平台开放 API，也不自动点击发布：
1. 从 Media(video) 构建每个平台独立的分发任务；
2. 生成平台保守版标题/正文/话题；
3. 插件或浏览器辅助流程领取任务、上传并回传结果。
"""
import glob
import json
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from flask import current_app

from models import DistributeTask, Media, PlatformVideo, TaskLog, db
from utils import load_json_dict, load_json_list

# 说明：字数限制按各平台创作者后台常见公开限制做保守截断，页面改版后以实际上传页为准。
PLATFORM_CONFIGS: Dict[str, Dict[str, Any]] = {
    'douyin': {
        'name': '抖音',
        'publish_url': 'https://creator.douyin.com/creator-micro/content/upload',
        'title_limit': 30,
        'body_limit': 2200,
        'tag_limit': 10,
        'tag_style': 'hash',
        'instructions': [
            '在抖音创作者中心上传 MP4/MOV 成片。',
            '粘贴标题、简介和话题；确认封面、位置、合集与可见范围。',
            '核对无误后手动点击发布；插件自动发布需后续适配当前页面。',
        ],
    },
    'xiaohongshu': {
        'name': '小红书',
        'publish_url': 'https://creator.xiaohongshu.com/publish/publish?source=official',
        'title_limit': 20,
        'body_limit': 1000,
        'tag_limit': 10,
        'tag_style': 'hash',
        'instructions': [
            '在小红书创作服务平台选择“上传视频”。',
            '粘贴标题、正文和话题；封面建议使用 3:4 或 9:16 清晰帧。',
            '确认原创声明、地点和可见范围后手动发布。',
        ],
    },
    'bilibili': {
        'name': 'B站',
        'publish_url': 'https://member.bilibili.com/platform/upload/video/frame',
        'title_limit': 80,
        'body_limit': 2000,
        'tag_limit': 10,
        'tag_style': 'plain',
        'instructions': ['上传视频后填写标题、简介和标签。', '确认分区、封面与定时发布设置。'],
    },
    'weibo': {
        'name': '微博',
        'publish_url': 'https://media.weibo.com/newpublish',
        'title_limit': 30,
        'body_limit': 2000,
        'tag_limit': 10,
        'tag_style': 'hash',
        'instructions': ['上传视频并填写正文和话题。', '确认发布范围后手动提交。'],
    },
    'weixin': {
        'name': '视频号',
        'publish_url': 'https://channels.weixin.qq.com/platform/post/create',
        'title_limit': 30,
        'body_limit': 1000,
        'tag_limit': 10,
        'tag_style': 'hash',
        'instructions': ['在视频号助手上传视频。', '填写描述、话题和封面后发表。'],
    },
}

DEFAULT_PLATFORMS = ['douyin', 'xiaohongshu']
VIDEO_EXTENSIONS = {'mp4', 'mov', 'avi', 'mkv', 'flv', 'wmv', 'webm', 'm4v'}


class DistributionError(Exception):
    def __init__(self, message: str, code: int = 1, extra: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.extra = extra or {}


def platform_config(platform: Optional[str]) -> Dict[str, Any]:
    if not platform:
        return {
            'name': '通用平台',
            'publish_url': '',
            'title_limit': 100,
            'body_limit': 2000,
            'tag_limit': 20,
            'tag_style': 'hash',
            'instructions': ['上传视频并填写标题、简介和标签。'],
        }
    if platform not in PLATFORM_CONFIGS:
        raise DistributionError(f'暂不支持的平台：{platform}', 3)
    return PLATFORM_CONFIGS[platform]


def normalize_platforms(value: Any) -> List[str]:
    if value is None:
        return list(DEFAULT_PLATFORMS)
    if isinstance(value, str):
        value = [p.strip() for p in value.split(',') if p.strip()]
    if not isinstance(value, (list, tuple)):
        raise DistributionError('platforms 必须是数组或逗号分隔字符串', 3)

    result: List[str] = []
    for item in value:
        platform = str(item or '').strip().lower()
        if not platform:
            continue
        platform_config(platform)
        if platform not in result:
            result.append(platform)
    if not result:
        raise DistributionError('请至少选择一个发布平台', 3)
    return result


def normalize_tags(tags: Any, limit: int = 10) -> List[str]:
    if tags is None:
        raw_tags: List[Any] = []
    elif isinstance(tags, str):
        raw_tags = [part for part in tags.replace('，', ',').split(',')]
    elif isinstance(tags, (list, tuple)):
        raw_tags = list(tags)
    else:
        raw_tags = []

    result: List[str] = []
    for tag in raw_tags:
        text = str(tag or '').strip().lstrip('#').strip()
        if text and text not in result:
            result.append(text[:30])
        if len(result) >= limit:
            break
    return result


def truncate_text(text: str, limit: int) -> str:
    text = (text or '').strip()
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip() + '…'


def _hashtag_line(tags: List[str], style: str) -> str:
    if not tags:
        return ''
    if style == 'plain':
        return ' '.join(tags)
    return ' '.join(f'#{tag}' for tag in tags)


def build_platform_copy(
    media: Media,
    platform: Optional[str],
    overrides: Optional[Dict[str, Any]] = None,
    base: Optional[Dict[str, Any]] = None,
    adapt: bool = True,
) -> Dict[str, Any]:
    """根据视频素材和平台规则生成保守版发布文案。

    不调用 LLM：用户未确认文案前，只做确定性整理和长度适配。
    """
    overrides = overrides or {}
    base = base or {}
    cfg = platform_config(platform)

    raw_title = overrides.get('title') if 'title' in overrides else base.get('title')
    raw_description = overrides.get('description') if 'description' in overrides else base.get('description')
    raw_tags = overrides.get('tags') if 'tags' in overrides else base.get('tags')

    title = str(raw_title or media.title or '').strip()
    description = str(raw_description or media.description or '').strip()
    tags = normalize_tags(raw_tags if raw_tags is not None else load_json_list(media.tags), cfg['tag_limit'])

    if not adapt:
        return {
            'title': title,
            'description': description,
            'tags': tags,
            'hashtag_line': _hashtag_line(tags, cfg['tag_style']),
            'warnings': [] if title else ['标题为空，发布前请补充'],
        }

    # 小红书标题限制最严格；正文里保留完整标题，避免信息丢失。
    if platform == 'xiaohongshu':
        short_title = truncate_text(title, cfg['title_limit'])
        body_parts = []
        if title and title != short_title:
            body_parts.append(title)
        if description:
            body_parts.append(description)
        hashtag_line = _hashtag_line(tags, cfg['tag_style'])
        body = '\n\n'.join(body_parts)
        if hashtag_line:
            body = f'{body}\n\n{hashtag_line}' if body else hashtag_line
        description = truncate_text(body, cfg['body_limit'])
        title = short_title
    elif platform == 'douyin':
        full_caption_parts = []
        if description:
            full_caption_parts.append(description)
        hashtag_line = _hashtag_line(tags, cfg['tag_style'])
        if hashtag_line:
            full_caption_parts.append(hashtag_line)
        description = truncate_text('\n\n'.join(full_caption_parts), cfg['body_limit'])
        title = truncate_text(title, cfg['title_limit'])
    else:
        title = truncate_text(title, cfg['title_limit'])
        hashtag_line = _hashtag_line(tags, cfg['tag_style'])
        body = description
        if hashtag_line:
            body = f'{body}\n\n{hashtag_line}' if body else hashtag_line
        description = truncate_text(body, cfg['body_limit'])

    return {
        'title': title,
        'description': description,
        'tags': tags,
        'hashtag_line': _hashtag_line(tags, cfg['tag_style']),
        'warnings': [] if title else ['标题为空，发布前请补充'],
    }


def media_file_ready(media: Media) -> Dict[str, Any]:
    """检查视频是否可交给浏览器/插件上传。"""
    if media.media_type != 'video':
        return {'ready': False, 'reason': '所选素材不是视频类型'}

    ext = (media.file_ext or '').lower().lstrip('.')
    if ext not in VIDEO_EXTENSIONS:
        return {'ready': False, 'reason': f'不支持的视频格式：{ext or "未知"}'}

    if media.oss_url:
        return {'ready': True, 'reason': '', 'file_url': media.oss_url}

    upload_root = current_app.config.get('UPLOAD_FOLDER', 'uploads')
    pattern = os.path.join(upload_root, str(media.user_id), 'video', f'{media.id}.*')
    matches = glob.glob(pattern)
    if matches:
        return {'ready': True, 'reason': '', 'file_url': f'/api/medias/{media.id}/file', 'local_path': matches[0]}

    return {
        'ready': False,
        'reason': '视频文件不存在：当前只有网页动画工程，尚未导出 MP4，或本地文件已被移动/删除',
        'render_required': True,
    }


def parse_scheduled_at(value: Any) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip().replace('Z', '+00:00')
    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is not None:
            parsed = parsed.replace(tzinfo=None)
        return parsed
    except ValueError:
        raise DistributionError('定时时间格式不正确，应为 YYYY-MM-DDTHH:MM:SS', 1)


def _task_payload(media: Media, platform: Optional[str], copy_data: Dict[str, Any], file_info: Dict[str, Any]) -> Dict[str, Any]:
    cfg = platform_config(platform)
    return {
        'schema_version': 1,
        'source': 'video',
        'media_id': media.id,
        'file_url': file_info.get('file_url') or media.oss_url or f'/api/medias/{media.id}/file',
        'file_name': f'{media.title}.{media.file_ext or "mp4"}',
        'mime_type': Media.get_mime_map(media.file_ext),
        'publish_url': cfg.get('publish_url', ''),
        'instructions': cfg.get('instructions', []),
        'copy_strategy': 'deterministic_v1',
        'copy': copy_data,
    }


def create_distribution_batch(user, data: Dict[str, Any]) -> Dict[str, Any]:
    media_id = data.get('media_id') or data.get('video_id')
    if not media_id:
        raise DistributionError('请选择要分发的视频', 3)

    media = Media.query.filter_by(id=media_id, user_id=user.id).first()
    if not media:
        raise DistributionError('视频不存在或无权访问', 19)

    file_info = media_file_ready(media)
    if not file_info['ready'] and not data.get('allow_missing_file'):
        raise DistributionError(file_info['reason'], 1, file_info)

    platforms = normalize_platforms(data.get('platforms') or data.get('platform'))
    batch_id = str(data.get('batch_id') or uuid.uuid4().hex)

    existing = DistributeTask.query.filter_by(
        user_id=user.id, media_id=media.id, batch_id=batch_id
    ).all()
    if existing:
        return {'tasks': existing, 'batch_id': batch_id, 'created': False}

    base = {
        'title': data.get('title'),
        'description': data.get('description'),
        'tags': data.get('tags'),
    }
    platform_options = data.get('platform_options') or data.get('platform_configs') or {}
    if not isinstance(platform_options, dict):
        raise DistributionError('platform_options 必须是对象', 3)

    scheduled_at = parse_scheduled_at(data.get('scheduled_at') or data.get('scheduled_time'))
    source_generation_task_id = data.get('source_generation_task_id')
    adapt_copy = data.get('auto_copy', True) is not False
    tasks: List[DistributeTask] = []

    for platform in platforms:
        overrides = platform_options.get(platform) or {}
        copy_data = build_platform_copy(
            media, platform, overrides=overrides, base=base, adapt=adapt_copy
        )
        platform_scheduled_at = parse_scheduled_at(
            overrides.get('scheduled_at') or overrides.get('scheduled_time')
        ) or scheduled_at
        payload = _task_payload(media, platform, copy_data, file_info)

        task = DistributeTask(
            user_id=user.id,
            media_id=media.id,
            platform=platform,
            batch_id=batch_id,
            title=copy_data['title'],
            description=copy_data['description'],
            cover_url=overrides.get('cover_url') or media.cover_url,
            tags=json.dumps(copy_data['tags'], ensure_ascii=False),
            status='pending',
            scheduled_at=platform_scheduled_at,
            payload=json.dumps(payload, ensure_ascii=False),
            source_generation_task_id=source_generation_task_id,
            attempt_count=0,
        )
        db.session.add(task)
        db.session.flush()
        db.session.add(TaskLog(
            task_id=task.id,
            action='create',
            message=f'已根据视频《{media.title}》创建{platform_config(platform)["name"]}分发任务',
        ))
        tasks.append(task)

    db.session.commit()
    return {'tasks': tasks, 'batch_id': batch_id, 'created': True}


def preview_distribution_copy(user, data: Dict[str, Any]) -> Dict[str, Any]:
    media_id = data.get('media_id') or data.get('video_id')
    if not media_id:
        raise DistributionError('请选择要分发的视频', 3)
    media = Media.query.filter_by(id=media_id, user_id=user.id).first()
    if not media:
        raise DistributionError('视频不存在或无权访问', 19)

    platforms = normalize_platforms(data.get('platforms') or data.get('platform'))
    base = {
        'title': data.get('title'),
        'description': data.get('description'),
        'tags': data.get('tags'),
    }
    platform_options = data.get('platform_options') or {}
    adapt_copy = data.get('auto_copy', True) is not False
    result = {}
    for platform in platforms:
        overrides = platform_options.get(platform) or {}
        result[platform] = build_platform_copy(
            media, platform, overrides=overrides, base=base, adapt=adapt_copy
        )
    return {'copies': result, 'platforms': platforms}


def claim_task(task: DistributeTask) -> DistributeTask:
    if task.status == 'success':
        raise DistributionError('任务已发布，不能重复认领', 1)
    if task.status == 'processing':
        return task
    if task.status not in ('pending', 'failed'):
        raise DistributionError(f'当前状态 {task.status} 不能认领', 1)

    task.status = 'processing'
    task.attempt_count = (task.attempt_count or 0) + 1
    db.session.add(TaskLog(task_id=task.id, action='start', message='浏览器/插件已认领任务'))
    db.session.commit()
    return task


def apply_report(task: DistributeTask, data: Dict[str, Any]) -> DistributeTask:
    status = data.get('status')
    if status not in ('success', 'failed', 'processing', 'submitted'):
        raise DistributionError('status 仅支持 success/failed/processing/submitted', 3)

    task.status = status
    task.error_message = data.get('error_message') if status == 'failed' else None
    item_id = data.get('item_id') or data.get('platform_item_id')
    platform_url = data.get('platform_url') or data.get('platform_video_url')

    if item_id:
        task.platform_item_id = str(item_id)
    if platform_url:
        task.platform_url = platform_url

    if status == 'success':
        published_at = data.get('published_at')
        if published_at:
            try:
                task.published_at = datetime.fromisoformat(str(published_at).replace('Z', '+00:00')).replace(tzinfo=None)
            except ValueError:
                task.published_at = datetime.utcnow()
        else:
            task.published_at = datetime.utcnow()

        if item_id and task.platform:
            platform_video = PlatformVideo.query.filter_by(
                user_id=task.user_id,
                platform=task.platform,
                item_id=str(item_id),
            ).first()
            if not platform_video:
                platform_video = PlatformVideo(
                    user_id=task.user_id,
                    platform=task.platform,
                    item_id=str(item_id),
                    video_type='video',
                )
                db.session.add(platform_video)
            platform_video.title = task.title or platform_video.title
            platform_video.description = task.description or platform_video.description
            platform_video.cover_url = task.cover_url or platform_video.cover_url
            platform_video.video_url = platform_url or platform_video.video_url
            platform_video.publish_time = task.published_at

    action_map = {
        'success': 'success',
        'failed': 'fail',
        'processing': 'start',
        'submitted': 'submit',
    }
    default_message = {
        'success': '发布成功',
        'failed': f'发布失败：{task.error_message or "未知错误"}',
        'processing': '浏览器正在处理任务',
        'submitted': '已提交平台，等待审核或平台返回作品链接',
    }
    db.session.add(TaskLog(
        task_id=task.id,
        action=action_map[status],
        message=data.get('message') or default_message[status],
    ))
    db.session.commit()
    return task


def publish_kit(task: DistributeTask) -> Dict[str, Any]:
    payload = load_json_dict(task.payload)
    media = task.media
    file_info = media_file_ready(media) if media else {'ready': False, 'reason': '视频素材不存在'}
    cfg = platform_config(task.platform)
    return {
        'task_id': task.id,
        'platform': task.platform,
        'platform_name': task.get_platform_name(),
        'publish_url': payload.get('publish_url') or cfg.get('publish_url', ''),
        'file_url': payload.get('file_url') or file_info.get('file_url'),
        'local_path': file_info.get('local_path'),
        'file_ready': file_info.get('ready', False),
        'file_error': file_info.get('reason'),
        'cover_url': task.cover_url or media.cover_url if media else task.cover_url,
        'copy': payload.get('copy') or {
            'title': task.title,
            'description': task.description,
            'tags': load_json_list(task.tags),
        },
        'instructions': payload.get('instructions') or cfg.get('instructions', []),
        'status': task.status,
        'status_text': task.get_status_text(),
    }
