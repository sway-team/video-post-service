#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地发布 Worker 命令行入口。

示例：
  python -m publisher.worker --platform douyin --limit 1
  python -m publisher.worker --task-ids 1,2 --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .config import PublisherConfig
from .runner import run_tasks


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='video-post-service 本地浏览器发布器')
    parser.add_argument('--task-ids', default='', help='逗号分隔的任务 ID；不传则扫描待执行任务')
    parser.add_argument('--platform', default='', help='只执行指定平台，如 douyin/xiaohongshu')
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--dry-run', action='store_true', help='只上传和填充，不点击最终发布')
    parser.add_argument('--no-submit', action='store_true', help='同 dry-run：填充后等待人工确认')
    parser.add_argument('--include-processing', action='store_true', help='允许继续处理 processing 状态任务')
    parser.add_argument('--headless', action='store_true', help='无头模式；首次登录不建议开启')
    parser.add_argument('--login-wait', type=int, default=None)
    parser.add_argument('--api-base', default=None)
    parser.add_argument('--user-id', type=int, default=None)
    parser.add_argument('--token', default=None)
    parser.add_argument('--json', action='store_true', help='最后输出 JSON 结果')
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    config = PublisherConfig.from_env()
    if args.api_base:
        config.api_base = args.api_base.rstrip('/')
    if args.user_id is not None:
        config.user_id = args.user_id
    if args.token:
        config.api_token = args.token
    if args.headless:
        config.headless = True
    if args.login_wait is not None:
        config.login_wait_seconds = args.login_wait

    task_ids = [int(x) for x in args.task_ids.split(',') if x.strip()] if args.task_ids else None
    started = time.time()
    try:
        result = run_tasks(
            task_ids=task_ids,
            platform=args.platform,
            limit=args.limit,
            auto_submit=not args.no_submit,
            dry_run=args.dry_run or args.no_submit,
            include_processing=args.include_processing,
            config=config,
        )
        result['duration_seconds'] = round(time.time() - started, 1)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"完成：成功 {result.get('success', 0)}，失败 {result.get('failed', 0)}，共 {result.get('total', 0)}")
            for item in result.get('results', []):
                print(f"- #{item.get('task_id')} {item.get('platform')}: {item.get('status') or ('ok' if item.get('ok') else 'failed')} {item.get('message') or item.get('error') or ''}")
        return 0 if result.get('failed', 0) == 0 else 2
    except Exception as exc:
        print(f'发布器异常：{exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
