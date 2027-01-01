#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发布器配置：优先读取环境变量和项目根目录 .env。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / '.env', override=False)


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


@dataclass
class PublisherConfig:
    api_base: str = 'http://127.0.0.1:5000'
    api_token: Optional[str] = None
    user_id: Optional[int] = None
    phone: Optional[str] = None
    password: Optional[str] = None
    profile_root: Path = PROJECT_ROOT / 'instance' / 'browser-profiles'
    screenshot_dir: Path = PROJECT_ROOT / 'instance' / 'publisher-screenshots'
    cache_dir: Path = PROJECT_ROOT / 'instance' / 'publisher-cache'
    run_dir: Path = PROJECT_ROOT / 'instance' / 'publisher-runs'
    log_dir: Path = PROJECT_ROOT / 'instance' / 'publisher-logs'
    headless: bool = False
    browser_channel: str = 'chrome'
    login_wait_seconds: int = 300
    upload_wait_seconds: int = 240
    action_wait_seconds: int = 60
    auto_submit: bool = True
    cover_time_seconds: float = 2.0

    @classmethod
    def from_env(cls) -> 'PublisherConfig':
        api_base = os.getenv('VIDEO_POST_API_BASE') or os.getenv('API_BASE') or 'http://127.0.0.1:5000'
        user_id = os.getenv('VIDEO_POST_USER_ID')
        return cls(
            api_base=api_base.rstrip('/'),
            api_token=os.getenv('VIDEO_POST_API_TOKEN') or os.getenv('VIDEO_POST_TOKEN'),
            user_id=int(user_id) if user_id else None,
            phone=os.getenv('VIDEO_POST_PHONE'),
            password=os.getenv('VIDEO_POST_PASSWORD'),
            headless=_env_bool('VIDEO_POST_HEADLESS', False),
            browser_channel=os.getenv('VIDEO_POST_BROWSER_CHANNEL', 'chrome'),
            login_wait_seconds=_env_int('VIDEO_POST_LOGIN_WAIT', 300),
            upload_wait_seconds=_env_int('VIDEO_POST_UPLOAD_WAIT', 240),
            action_wait_seconds=_env_int('VIDEO_POST_ACTION_WAIT', 60),
            auto_submit=_env_bool('VIDEO_POST_AUTO_SUBMIT', True),
            cover_time_seconds=float(os.getenv('VIDEO_POST_COVER_TIME', '2')),
        )

    def ensure_dirs(self) -> None:
        for path in [
            self.profile_root,
            self.screenshot_dir,
            self.cache_dir,
            self.run_dir,
            self.log_dir,
        ]:
            path.mkdir(parents=True, exist_ok=True)

    def profile_dir(self, platform: str) -> Path:
        path = self.profile_root / platform
        path.mkdir(parents=True, exist_ok=True)
        return path
