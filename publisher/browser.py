#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Playwright 浏览器通用操作。"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any, Callable, Optional

from playwright.sync_api import BrowserContext, Page, TimeoutError as PlaywrightTimeoutError

from .config import PublisherConfig


class LoginRequired(RuntimeError):
    pass


def launch_context(playwright: Any, platform: str, config: PublisherConfig) -> BrowserContext:
    profile_dir = config.profile_dir(platform)
    launch_kwargs = {
        'user_data_dir': str(profile_dir),
        'headless': config.headless,
        'viewport': {'width': 1440, 'height': 1000},
        'locale': 'zh-CN',
        'timezone_id': 'Asia/Shanghai',
        'args': [
            '--disable-blink-features=AutomationControlled',
            '--disable-infobars',
            '--no-default-browser-check',
            '--no-first-run',
        ],
    }
    if config.browser_channel and config.browser_channel != 'chromium':
        launch_kwargs['channel'] = config.browser_channel
    return playwright.chromium.launch_persistent_context(**launch_kwargs)


def screenshot(page: Page, config: PublisherConfig, name: str) -> Optional[Path]:
    try:
        config.screenshot_dir.mkdir(parents=True, exist_ok=True)
        path = config.screenshot_dir / f'{int(time.time())}-{re.sub(r"[^a-zA-Z0-9_-]+", "_", name)[:80]}.png'
        page.screenshot(path=str(path), full_page=False)
        return path
    except Exception:
        return None


def is_login_page(page: Page) -> bool:
    url = page.url.lower()
    if any(key in url for key in ['login', 'passport', 'signin', 'qr-code']):
        return True
    try:
        text = page.locator('body').inner_text(timeout=1000)[:3000]
    except Exception:
        text = ''
    return bool(re.search(r'扫码登录|验证码登录|手机号登录|请登录|登录后|二维码', text)) and not page.locator('input[type="file"]').count()


def wait_for_login(
    page: Page,
    config: PublisherConfig,
    ready_check: Callable[[Page], bool],
    platform: str,
    log: Callable[[str], None],
) -> None:
    deadline = time.time() + config.login_wait_seconds
    hinted = False
    while time.time() < deadline:
        try:
            page.wait_for_load_state('domcontentloaded', timeout=5000)
        except PlaywrightTimeoutError:
            pass

        if ready_check(page):
            return

        if is_login_page(page):
            if not hinted:
                log(f'请在打开的浏览器中完成 {platform} 登录/扫码/验证码；登录态会保存在本地，后续无需重复登录。')
                hinted = True
        time.sleep(2)

    shot = screenshot(page, config, f'{platform}-login-timeout')
    raise LoginRequired(f'{platform} 登录等待超时{("，截图：" + str(shot)) if shot else ""}')


def fill_first(page: Page, selectors: list[str], value: str, label: str, timeout: int = 30000) -> None:
    last_error: Optional[Exception] = None
    for selector in selectors:
        locator = page.locator(selector).first
        try:
            locator.wait_for(state='visible', timeout=timeout)
            locator.click(timeout=5000)
            locator.fill(value, timeout=10000)
            return
        except Exception as exc:  # 尝试下一个平台选择器
            last_error = exc
    raise RuntimeError(f'未找到可填写的{label}输入框：{last_error}')


def insert_rich_text(page: Page, selectors: list[str], value: str, label: str) -> None:
    last_error: Optional[Exception] = None
    for selector in selectors:
        locator = page.locator(selector).first
        try:
            locator.wait_for(state='visible', timeout=30000)
            locator.click(timeout=5000)
            page.keyboard.press('Meta+A')
            page.keyboard.press('Control+A')
            page.keyboard.press('Delete')
            page.keyboard.insert_text(value)
            page.wait_for_timeout(500)
            return
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f'未找到可填写的{label}富文本框：{last_error}')


def click_visible_text(page: Page, texts: list[str], timeout: int = 10000, exact: bool = True) -> bool:
    for text in texts:
        locator = page.get_by_text(text, exact=exact).first
        try:
            locator.wait_for(state='visible', timeout=timeout)
            locator.click(timeout=5000)
            return True
        except Exception:
            continue
    return False


def wait_for_upload_complete(page: Page, config: PublisherConfig, log: Callable[[str], None]) -> None:
    deadline = time.time() + config.upload_wait_seconds
    stable_rounds = 0
    while time.time() < deadline:
        uploading = False
        for selector in [
            'text=上传中',
            'text=正在上传',
            'text=转码中',
            'text=视频上传中',
        ]:
            try:
                locator = page.locator(selector).first
                if locator.is_visible(timeout=300):
                    uploading = True
                    break
            except Exception:
                continue

        if uploading:
            stable_rounds = 0
            log('视频仍在上传/转码，继续等待...')
            page.wait_for_timeout(2000)
        else:
            stable_rounds += 1
            if stable_rounds >= 3:
                return
            page.wait_for_timeout(1000)
    raise TimeoutError('等待视频上传/转码完成超时')


def find_bottom_publish_button(page: Page):
    # 优先匹配真正的按钮/自定义元素，避免点到包含“发布”文案的整个表单容器。
    for selector in [
        'xhs-publish-btn',
        'button:has-text("发布")',
        '[role="button"]:has-text("发布")',
    ]:
        candidates = page.locator(selector)
        count = candidates.count()
        for index in range(count):
            element = candidates.nth(index)
            try:
                if not element.is_visible():
                    continue
                box = element.bounding_box()
                if not box or box['width'] < 60 or box['height'] < 24 or box['y'] < 560:
                    continue
                return element
            except Exception:
                continue

    exact_divs = page.locator('div, span').filter(has_text=re.compile(r'^发布(笔记)?$'))
    count = exact_divs.count()
    for index in range(count):
        element = exact_divs.nth(index)
        try:
            if not element.is_visible():
                continue
            box = element.bounding_box()
            if not box or box['width'] < 60 or box['height'] < 24 or box['y'] < 560:
                continue
            return element
        except Exception:
            continue
    return None


def wait_for_any_text(page: Page, texts: list[str], timeout: int = 60000) -> Optional[str]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        for text in texts:
            try:
                locator = page.get_by_text(text, exact=False).first
                if locator.is_visible(timeout=500):
                    return text
            except Exception:
                pass
        time.sleep(1)
    return None
