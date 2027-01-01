#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分发任务执行器：认领任务 -> 准备本地视频 -> 浏览器发布 -> 回传结果。"""
from __future__ import annotations

import json
import time
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

from playwright.sync_api import sync_playwright

from .api_client import ApiClient, ApiError
from .browser import launch_context, screenshot
from .config import PROJECT_ROOT, PublisherConfig
from .platforms import PUBLISHERS


def _now() -> str:
    return time.strftime('%Y-%m-%d %H:%M:%S')


def resolve_video_path(api: ApiClient, kit: Dict[str, Any], config: PublisherConfig) -> Path:
    local_path = kit.get('local_path')
    if local_path and Path(local_path).exists():
        return Path(local_path)

    media = kit.get('media') or {}
    media_id = kit.get('media_id') or media.get('id')
    if not media_id:
        raise RuntimeError('发布包缺少 media_id，且没有可用的本地视频路径')

    ext = (media.get('file_ext') or 'mp4').lstrip('.')
    destination = config.cache_dir / f'video-{media_id}.{ext}'
    if destination.exists() and destination.stat().st_size > 0:
        return destination
    return api.download_media(int(media_id), destination)


def resolve_cover_path(kit: Dict[str, Any], config: PublisherConfig) -> Optional[Path]:
    cover_url = kit.get('cover_url')
    if not cover_url:
        return None

    candidate = Path(cover_url)
    if candidate.is_absolute() and candidate.exists():
        return candidate

    if cover_url.startswith('/uploads/'):
        local = PROJECT_ROOT / cover_url.lstrip('/')
        if local.exists():
            return local

    if cover_url.startswith('uploads/'):
        local = PROJECT_ROOT / cover_url
        if local.exists():
            return local

    # 远程封面可由平台自行抓取；本地 Worker 暂不把 OSS URL 下载为封面。
    return None


def _task_from_response(data: Any) -> Dict[str, Any]:
    if isinstance(data, dict) and 'task' in data:
        return data['task']
    return data if isinstance(data, dict) else {}


def run_task(
    api: ApiClient,
    task: Dict[str, Any],
    page: Any,
    config: PublisherConfig,
    log,
) -> Dict[str, Any]:
    task_id = task['id']
    platform = task.get('platform')
    log(f'任务 #{task_id} 开始：{platform} / {task.get("title") or "未命名"}')

    try:
        kit = api.publish_kit(task_id)
        if not kit.get('file_ready'):
            raise RuntimeError(kit.get('file_error') or '视频文件未就绪')

        video_path = resolve_video_path(api, kit, config)
        cover_path = resolve_cover_path(kit, config)
        log(f'任务 #{task_id} 视频：{video_path}（{video_path.stat().st_size / 1024 / 1024:.1f} MB）')
        if cover_path:
            log(f'任务 #{task_id} 封面：{cover_path}')

        publisher = PUBLISHERS.get(platform)
        if not publisher:
            raise RuntimeError(f'暂不支持平台：{platform}')

        result = publisher(page, kit, video_path, cover_path, config, log)
        status = result.get('status') or 'submitted'
        report = {
            'status': status,
            'message': result.get('message') or ('已提交平台' if status == 'submitted' else '处理完成'),
            'item_id': result.get('item_id'),
            'platform_url': result.get('platform_url'),
            'screenshot': result.get('screenshot'),
        }
        api.report_task(task_id, report)
        log(f'任务 #{task_id} 已回传：{status} / {report["message"]}')
        return {'task_id': task_id, 'platform': platform, 'ok': True, **report}

    except Exception as exc:
        traceback.print_exc()
        shot = None
        try:
            shot = screenshot(page, config, f'{platform or "unknown"}-task-{task_id}-error')
        except Exception:
            pass
        message = str(exc)
        try:
            api.report_task(task_id, {
                'status': 'failed',
                'error_message': message,
                'message': f'自动发布失败：{message}',
                'screenshot': str(shot) if shot else None,
            })
        except Exception as report_exc:
            log(f'任务 #{task_id} 失败状态回传失败：{report_exc}')
        log(f'任务 #{task_id} 失败：{message}')
        return {
            'task_id': task_id,
            'platform': platform,
            'ok': False,
            'status': 'failed',
            'error': message,
            'screenshot': str(shot) if shot else None,
        }


def select_tasks(
    api: ApiClient,
    task_ids: Optional[List[int]] = None,
    platform: str = '',
    limit: int = 10,
    include_processing: bool = False,
) -> List[Dict[str, Any]]:
    if task_ids:
        tasks = []
        for task_id in task_ids:
            data = api.get_task(int(task_id))
            tasks.append(_task_from_response(data))
        return tasks

    data = api.list_tasks(status='', platform=platform, limit=max(limit, 50))
    items = data.get('items') if isinstance(data, dict) else data
    if not items:
        return []

    allowed = {'pending', 'failed'}
    if include_processing:
        allowed.add('processing')
    return [task for task in items if task.get('status') in allowed][:limit]


def run_tasks(
    task_ids: Optional[List[int]] = None,
    platform: str = '',
    limit: int = 10,
    auto_submit: Optional[bool] = None,
    dry_run: bool = False,
    include_processing: bool = False,
    config: Optional[PublisherConfig] = None,
) -> Dict[str, Any]:
    config = config or PublisherConfig.from_env()
    config.ensure_dirs()
    if auto_submit is not None:
        config.auto_submit = auto_submit and not dry_run
    if dry_run:
        config.auto_submit = False

    api = ApiClient(config)
    tasks = select_tasks(api, task_ids, platform, limit, include_processing)
    if not tasks:
        return {'started_at': _now(), 'finished_at': _now(), 'total': 0, 'results': [], 'message': '没有可执行的分发任务'}

    # 认领：避免多个 Worker 同时处理同一条任务。
    claimable = []
    for task in tasks:
        if task.get('status') in {'pending', 'failed'}:
            try:
                claimed = api.claim_task(task['id'])
                task = _task_from_response(claimed) or task
            except ApiError as exc:
                if '已被认领' in str(exc) or '状态' in str(exc):
                    continue
                raise
        claimable.append(task)

    results: List[Dict[str, Any]] = []
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for task in claimable:
        grouped.setdefault(task.get('platform') or 'unknown', []).append(task)

    with sync_playwright() as playwright:
        for platform_name, platform_tasks in grouped.items():
            if platform_name not in PUBLISHERS:
                for task in platform_tasks:
                    api.report_task(task['id'], {
                        'status': 'failed',
                        'error_message': f'暂不支持平台：{platform_name}',
                    })
                    results.append({'task_id': task['id'], 'platform': platform_name, 'ok': False, 'error': 'unsupported platform'})
                continue

            context = launch_context(playwright, platform_name, config)
            try:
                for task in platform_tasks:
                    page = context.new_page()
                    try:
                        results.append(run_task(api, task, page, config, print))
                    finally:
                        try:
                            page.close()
                        except Exception:
                            pass
            finally:
                context.close()

    return {
        'started_at': _now(),
        'finished_at': _now(),
        'total': len(results),
        'success': sum(1 for item in results if item.get('ok') and item.get('status') != 'failed'),
        'failed': sum(1 for item in results if not item.get('ok') or item.get('status') == 'failed'),
        'results': results,
    }
