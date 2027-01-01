#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""video-post-service MCP Server（零第三方 MCP SDK 依赖，stdio JSON-RPC）。

让对话助手可以查询视频、生成多平台文案、创建分发任务，并启动本地浏览器发布器。
"""
from __future__ import annotations

import json
import sys
import traceback
from typing import Any, Dict, List, Optional

from publisher.api_client import ApiClient, ApiError
from publisher.config import PublisherConfig
from publisher.processes import get_run, list_runs, start_worker, stop_run

SERVER_INFO = {'name': 'video-post-service', 'version': '1.0.0'}
PROTOCOL_VERSION = '2024-11-05'

TOOLS = [
    {
        'name': 'video_list',
        'description': '列出素材库中可分发的视频。可按关键词搜索。',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'keyword': {'type': 'string', 'description': '标题或描述关键词'},
                'limit': {'type': 'integer', 'default': 50},
            },
        },
    },
    {
        'name': 'distribution_preview',
        'description': '根据一个视频预览抖音、小红书等平台的标题、正文和话题，不创建任务。',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'media_id': {'type': 'integer'},
                'platforms': {'type': 'array', 'items': {'type': 'string'}, 'default': ['douyin', 'xiaohongshu']},
                'title': {'type': 'string'},
                'description': {'type': 'string'},
                'tags': {'type': 'array', 'items': {'type': 'string'}},
                'auto_copy': {'type': 'boolean', 'default': True},
            },
            'required': ['media_id'],
        },
    },
    {
        'name': 'distribution_create',
        'description': '从一个视频创建多个平台的分发批次任务。',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'media_id': {'type': 'integer'},
                'platforms': {'type': 'array', 'items': {'type': 'string'}, 'default': ['douyin', 'xiaohongshu']},
                'title': {'type': 'string'},
                'description': {'type': 'string'},
                'tags': {'type': 'array', 'items': {'type': 'string'}},
                'auto_copy': {'type': 'boolean', 'default': True},
            },
            'required': ['media_id', 'platforms'],
        },
    },
    {
        'name': 'task_list',
        'description': '查询分发任务，可按状态或平台过滤。',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'status': {'type': 'string', 'description': 'pending/processing/submitted/success/failed/cancelled'},
                'platform': {'type': 'string'},
                'limit': {'type': 'integer', 'default': 50},
            },
        },
    },
    {
        'name': 'task_get',
        'description': '查询单个分发任务详情、平台文案、错误和作品链接。',
        'inputSchema': {
            'type': 'object',
            'properties': {'task_id': {'type': 'integer'}},
            'required': ['task_id'],
        },
    },
    {
        'name': 'task_retry',
        'description': '把失败或已取消的任务重新置为待执行。',
        'inputSchema': {
            'type': 'object',
            'properties': {'task_id': {'type': 'integer'}},
            'required': ['task_id'],
        },
    },
    {
        'name': 'publisher_start',
        'description': '启动本地有头浏览器发布器：自动上传视频、填充文案并提交；首次需要用户扫码登录。默认自动发布。',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'task_ids': {'type': 'array', 'items': {'type': 'integer'}, 'description': '指定任务 ID；不传则扫描待执行任务'},
                'platform': {'type': 'string', 'description': '只执行指定平台'},
                'limit': {'type': 'integer', 'default': 10},
                'auto_submit': {'type': 'boolean', 'default': True, 'description': 'false 时只填充不点击发布'},
                'dry_run': {'type': 'boolean', 'default': False},
                'include_processing': {'type': 'boolean', 'default': False},
            },
        },
    },
    {
        'name': 'publisher_status',
        'description': '查询本地发布器运行状态和最近日志；不传 run_id 时列出最近运行。',
        'inputSchema': {
            'type': 'object',
            'properties': {'run_id': {'type': 'string'}},
        },
    },
    {
        'name': 'publisher_stop',
        'description': '停止指定的本地发布器进程。',
        'inputSchema': {
            'type': 'object',
            'properties': {'run_id': {'type': 'string'}},
            'required': ['run_id'],
        },
    },
]


def _config() -> PublisherConfig:
    return PublisherConfig.from_env()


def _api() -> ApiClient:
    return ApiClient(_config())


def _tool_text(payload: Any, is_error: bool = False) -> Dict[str, Any]:
    return {
        'content': [{
            'type': 'text',
            'text': json.dumps(payload, ensure_ascii=False, indent=2, default=str),
        }],
        'isError': is_error,
    }


def _distribution_payload(args: Dict[str, Any]) -> Dict[str, Any]:
    return {
        'media_id': args['media_id'],
        'platforms': args.get('platforms') or ['douyin', 'xiaohongshu'],
        'title': args.get('title') or '',
        'description': args.get('description') or '',
        'tags': args.get('tags') or [],
        'auto_copy': args.get('auto_copy', True),
    }


def call_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    args = args or {}
    config = _config()

    if name == 'video_list':
        return _tool_text({'videos': _api().list_videos(
            keyword=args.get('keyword') or '',
            limit=int(args.get('limit') or 50),
        )})

    if name == 'distribution_preview':
        return _tool_text(_api().preview_distribution(_distribution_payload(args)))

    if name == 'distribution_create':
        return _tool_text(_api().create_batch(_distribution_payload(args)))

    if name == 'task_list':
        return _tool_text(_api().list_tasks(
            status=args.get('status') or '',
            platform=args.get('platform') or '',
            limit=int(args.get('limit') or 50),
        ))

    if name == 'task_get':
        return _tool_text(_api().get_task(int(args['task_id'])))

    if name == 'task_retry':
        return _tool_text(_api().retry_task(int(args['task_id'])))

    if name == 'publisher_start':
        task_ids = args.get('task_ids') or None
        run = start_worker(
            config,
            task_ids=[int(x) for x in task_ids] if task_ids else None,
            platform=args.get('platform') or '',
            limit=int(args.get('limit') or 10),
            auto_submit=bool(args.get('auto_submit', True)),
            dry_run=bool(args.get('dry_run', False)),
            include_processing=bool(args.get('include_processing', False)),
        )
        return _tool_text({
            'message': '发布器已启动。若浏览器要求登录，请在浏览器中完成扫码/验证码；运行日志可通过 publisher_status 查询。',
            'run': run,
        })

    if name == 'publisher_status':
        run_id = args.get('run_id')
        if run_id:
            run = get_run(config, run_id)
            if not run:
                return _tool_text({'ok': False, 'message': '运行记录不存在'}, is_error=True)
            return _tool_text(run)
        return _tool_text({'runs': list_runs(config, limit=10)})

    if name == 'publisher_stop':
        return _tool_text(stop_run(config, args['run_id']))

    return _tool_text({'error': f'未知工具：{name}'}, is_error=True)


def handle_message(message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = message.get('method')
    msg_id = message.get('id')
    params = message.get('params') or {}

    if method == 'initialize':
        return {
            'jsonrpc': '2.0',
            'id': msg_id,
            'result': {
                'protocolVersion': PROTOCOL_VERSION,
                'capabilities': {'tools': {'listChanged': False}},
                'serverInfo': SERVER_INFO,
            },
        }

    if method == 'notifications/initialized':
        return None

    if method == 'ping':
        return {'jsonrpc': '2.0', 'id': msg_id, 'result': {}}

    if method == 'tools/list':
        return {'jsonrpc': '2.0', 'id': msg_id, 'result': {'tools': TOOLS}}

    if method == 'tools/call':
        name = params.get('name')
        arguments = params.get('arguments') or {}
        try:
            result = call_tool(name, arguments)
        except (ApiError, KeyError, ValueError, TypeError) as exc:
            result = _tool_text({'ok': False, 'error': str(exc), 'code': getattr(exc, 'code', None)}, is_error=True)
        except Exception as exc:  # noqa: BLE001 - MCP 层需要把异常返回给调用方
            traceback.print_exc(file=sys.stderr)
            result = _tool_text({'ok': False, 'error': f'{type(exc).__name__}: {exc}'}, is_error=True)
        return {'jsonrpc': '2.0', 'id': msg_id, 'result': result}

    if msg_id is not None:
        return {
            'jsonrpc': '2.0',
            'id': msg_id,
            'error': {'code': -32601, 'message': f'Method not found: {method}'},
        }
    return None


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle_message(message)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + '\n')
            sys.stdout.flush()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
