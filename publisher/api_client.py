#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""video-post-service HTTP API 客户端。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from .config import PublisherConfig


class ApiError(RuntimeError):
    def __init__(self, message: str, code: Any = None, payload: Any = None):
        super().__init__(message)
        self.code = code
        self.payload = payload


class ApiClient:
    def __init__(self, config: PublisherConfig):
        self.config = config
        self.session = requests.Session()
        self.token = self._resolve_token()
        if self.token:
            self.session.headers['Authorization'] = f'Bearer {self.token}'

    def _resolve_token(self) -> Optional[str]:
        if self.config.api_token:
            return self.config.api_token

        if self.config.user_id:
            # 本地单机运行时直接签发 JWT；生产环境建议使用登录接口或长期服务 token。
            os.environ.setdefault('SECRET_KEY', os.getenv('SECRET_KEY', 'dev-secret-key-2024'))
            from routes.auth import generate_token
            return generate_token(self.config.user_id)

        if self.config.phone and self.config.password:
            data = self.post('/auth/login', {
                'phone': self.config.phone,
                'password': self.config.password,
            }, auth=True)
            return data.get('token')

        return None

    def request(
        self,
        method: str,
        path: str,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        auth: bool = True,
        stream: bool = False,
        timeout: int = 120,
    ) -> Any:
        url = f'{self.config.api_base}/api{path}'
        headers = {}
        if auth and self.token:
            headers['Authorization'] = f'Bearer {self.token}'

        response = self.session.request(
            method,
            url,
            json=json_data,
            params=params,
            headers=headers,
            timeout=timeout,
            stream=stream,
        )
        if stream:
            return response

        try:
            payload = response.json()
        except ValueError as exc:
            raise ApiError(f'接口返回非 JSON：HTTP {response.status_code} {response.text[:300]}') from exc

        if response.status_code >= 400 or payload.get('code') not in (0, None):
            raise ApiError(
                payload.get('msg') or f'HTTP {response.status_code}',
                payload.get('code'),
                payload,
            )
        return payload.get('data', payload)

    def get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        return self.request('GET', path, params=params)

    def post(self, path: str, data: Optional[Dict[str, Any]] = None) -> Any:
        return self.request('POST', path, json_data=data or {})

    def put(self, path: str, data: Optional[Dict[str, Any]] = None) -> Any:
        return self.request('PUT', path, json_data=data or {})

    def list_videos(self, keyword: str = '', limit: int = 50) -> List[Dict[str, Any]]:
        data = self.get('/medias', {
            'media_type': 'video',
            'status': 'ready',
            'keyword': keyword,
            'p': 1,
            'size': limit,
        })
        if isinstance(data, list):
            return data
        return data.get('items') or data.get('list') or []

    def preview_distribution(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.post('/tasks/preview-copy', payload)

    def create_batch(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.post('/tasks', payload)

    def list_tasks(
        self,
        status: str = '',
        platform: str = '',
        limit: int = 50,
        page: int = 1,
    ) -> Any:
        params = {'p': page, 'size': limit}
        if status:
            params['status'] = status
        if platform:
            params['platform'] = platform
        return self.get('/tasks', params)

    def get_task(self, task_id: int) -> Dict[str, Any]:
        return self.get(f'/tasks/{task_id}')

    def claim_task(self, task_id: int) -> Dict[str, Any]:
        return self.post(f'/tasks/{task_id}/claim')

    def report_task(self, task_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.post(f'/tasks/{task_id}/report', payload)

    def retry_task(self, task_id: int) -> Dict[str, Any]:
        return self.post(f'/tasks/{task_id}/retry')

    def publish_kit(self, task_id: int) -> Dict[str, Any]:
        return self.get(f'/tasks/{task_id}/publish-kit')

    def download_media(self, media_id: int, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        response = self.request(
            'GET',
            f'/medias/{media_id}/file',
            stream=True,
            timeout=300,
        )
        if response.status_code >= 400:
            raise ApiError(f'视频下载失败：HTTP {response.status_code}')

        with destination.open('wb') as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    handle.write(chunk)
        return destination
