#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地 Worker 子进程管理，供 Flask API 和 MCP Server 复用。"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import PROJECT_ROOT, PublisherConfig


def _run_path(config: PublisherConfig, run_id: str) -> Path:
    return config.run_dir / f'{run_id}.json'


def start_worker(
    config: PublisherConfig,
    task_ids: Optional[List[int]] = None,
    platform: str = '',
    limit: int = 10,
    auto_submit: bool = True,
    dry_run: bool = False,
    include_processing: bool = False,
) -> Dict[str, Any]:
    config.ensure_dirs()
    run_id = time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:8]
    log_path = config.log_dir / f'{run_id}.log'
    meta_path = _run_path(config, run_id)

    args = [sys.executable, '-m', 'publisher.worker', '--json', '--limit', str(limit)]
    if task_ids:
        args += ['--task-ids', ','.join(str(int(x)) for x in task_ids)]
    if platform:
        args += ['--platform', platform]
    if dry_run or not auto_submit:
        args.append('--dry-run')
    if include_processing:
        args.append('--include-processing')

    env = os.environ.copy()
    env['VIDEO_POST_API_BASE'] = config.api_base
    if config.api_token:
        env['VIDEO_POST_API_TOKEN'] = config.api_token
    if config.user_id:
        env['VIDEO_POST_USER_ID'] = str(config.user_id)
    if config.headless:
        env['VIDEO_POST_HEADLESS'] = 'true'
    env['PYTHONPATH'] = str(PROJECT_ROOT) + os.pathsep + env.get('PYTHONPATH', '')

    log_handle = log_path.open('ab')
    process = subprocess.Popen(
        args,
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    log_handle.close()

    meta = {
        'run_id': run_id,
        'pid': process.pid,
        'started_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'status': 'running',
        'returncode': None,
        'command': args,
        'log_path': str(log_path),
        'task_ids': task_ids or [],
        'platform': platform,
        'limit': limit,
        'auto_submit': auto_submit,
        'dry_run': dry_run,
        'include_processing': include_processing,
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    return get_run(config, run_id) or meta


def get_run(config: PublisherConfig, run_id: str, tail_lines: int = 120) -> Optional[Dict[str, Any]]:
    meta_path = _run_path(config, run_id)
    if not meta_path.exists():
        return None
    meta = json.loads(meta_path.read_text(encoding='utf-8'))

    log_path = Path(meta.get('log_path', ''))
    lines: List[str] = []
    if log_path.exists():
        try:
            lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            meta['log_tail'] = lines[-tail_lines:]
        except OSError:
            meta['log_tail'] = []
    else:
        meta['log_tail'] = []

    pid = meta.get('pid')
    if pid and meta.get('status') == 'running':
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            final_result = None
            for line in reversed(lines):
                try:
                    candidate = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(candidate, dict) and 'results' in candidate:
                    final_result = candidate
                    break
            failed = (final_result or {}).get('failed', 0)
            had_traceback = any('Traceback (most recent call last)' in line or '发布器异常：' in line for line in lines)
            meta['status'] = 'failed' if failed or had_traceback or not final_result else 'succeeded'
            meta['finished_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
            if final_result:
                meta['result'] = final_result
        except PermissionError:
            pass

    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    return meta


def list_runs(config: PublisherConfig, limit: int = 20) -> List[Dict[str, Any]]:
    config.run_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(config.run_dir.glob('*.json'), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    runs = []
    for path in files:
        try:
            run_id = path.stem
            run = get_run(config, run_id, tail_lines=20)
            if run:
                runs.append(run)
        except Exception:
            continue
    return runs


def stop_run(config: PublisherConfig, run_id: str) -> Dict[str, Any]:
    run = get_run(config, run_id, tail_lines=20)
    if not run:
        return {'ok': False, 'message': '运行记录不存在'}

    pid = run.get('pid')
    if pid and run.get('status') == 'running':
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
            time.sleep(1)
        except ProcessLookupError:
            pass
        except PermissionError as exc:
            return {'ok': False, 'message': f'停止失败：{exc}'}

    run = get_run(config, run_id, tail_lines=120)
    if run:
        run['status'] = 'stopped'
        run['finished_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
        _run_path(config, run_id).write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'ok': True, 'run': run}
