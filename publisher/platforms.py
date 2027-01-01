#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抖音、小红书等平台的浏览器发布适配。

这些选择器面向创作者后台常见结构；平台改版后应优先根据失败截图更新本文件。
所有平台都只在用户已登录的持久化浏览器中操作，不保存账号密码。
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from playwright.sync_api import Page

from .browser import (
    LoginRequired,
    fill_first,
    find_bottom_publish_button,
    insert_rich_text,
    screenshot,
    wait_for_any_text,
    wait_for_login,
    wait_for_upload_complete,
)
from .config import PublisherConfig

PublishResult = Dict[str, Any]
LogFn = Callable[[str], None]


def _copy(kit: Dict[str, Any]) -> Dict[str, Any]:
    return kit.get('copy') or {}


def _title(copy: Dict[str, Any], fallback: str = '') -> str:
    return (copy.get('title') or fallback or '').strip()


def _description(copy: Dict[str, Any]) -> str:
    return (copy.get('description') or copy.get('content') or '').strip()


def _set_video_file(page: Page, video_path: Path, accept: str = 'video') -> None:
    selectors = [
        f'input[type="file"][accept*="{accept}"]',
        'input[type="file"]',
    ]
    last_error: Optional[Exception] = None
    for selector in selectors:
        locator = page.locator(selector).first
        try:
            locator.wait_for(state='attached', timeout=30000)
            locator.set_input_files(str(video_path))
            return
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f'未找到视频上传控件：{last_error}')


def _wait_upload_ready(page: Page, config: PublisherConfig, title_selectors: list[str], log: LogFn) -> None:
    deadline = time.time() + config.upload_wait_seconds
    while time.time() < deadline:
        for selector in title_selectors:
            try:
                locator = page.locator(selector).first
                if locator.is_visible(timeout=500):
                    page.wait_for_timeout(1500)
                    return
            except Exception:
                pass
        if page.locator('text=上传中').count() or page.locator('text=正在上传').count():
            log('视频仍在上传/转码，继续等待...')
        time.sleep(2)
    raise TimeoutError('视频上传后未出现标题/简介表单，可能上传失败或仍在转码')


def _click_publish(page: Page, config: PublisherConfig, platform: str, log: LogFn) -> None:
    button = find_bottom_publish_button(page)
    if button is None:
        # 某些平台发布按钮是普通 button，兜底按文本找可见且位于底部的元素。
        button = page.locator('button:has-text("发布")').last
    try:
        button.wait_for(state='visible', timeout=10000)
        button.scroll_into_view_if_needed(timeout=5000)
        page.wait_for_timeout(500)
        button.click(timeout=10000)
    except Exception as exc:
        shot = screenshot(page, config, f'{platform}-publish-click-failed')
        raise RuntimeError(f'点击发布失败：{exc}；截图：{shot}') from exc

    # 二次确认弹窗（如有）
    for text in ['确认发布', '确定发布', '继续发布', '确定']:
        try:
            confirm = page.get_by_role('button', name=text, exact=True).first
            if confirm.is_visible(timeout=1200):
                confirm.click(timeout=3000)
                break
        except Exception:
            pass


def _extract_item_id(page: Page, patterns: list[str]) -> Optional[str]:
    for pattern in patterns:
        match = re.search(pattern, page.url)
        if match:
            return match.group(1)
    return None


def publish_douyin(
    page: Page,
    kit: Dict[str, Any],
    video_path: Path,
    cover_path: Optional[Path],
    config: PublisherConfig,
    log: LogFn,
) -> PublishResult:
    copy = _copy(kit)
    title = _title(copy, kit.get('title', ''))
    description = _description(copy)
    page.goto('https://creator.douyin.com/creator-micro/content/upload', wait_until='domcontentloaded', timeout=60000)

    def ready(p: Page) -> bool:
        return p.locator('input[type="file"]').count() > 0 or p.locator('input[placeholder*="标题"]').count() > 0

    wait_for_login(page, config, ready, '抖音', log)
    log('抖音：开始上传视频')
    _set_video_file(page, video_path)

    title_selectors = [
        'input[placeholder*="作品标题"]',
        'input[placeholder*="标题"]',
        'textarea[placeholder*="标题"]',
    ]
    _wait_upload_ready(page, config, title_selectors, log)
    log('抖音：填写标题和简介')
    fill_first(page, title_selectors, title[:30], '标题')
    insert_rich_text(page, [
        'div[contenteditable="true"][data-placeholder*="简介"]',
        'div[contenteditable="true"]',
        'textarea[placeholder*="简介"]',
        'textarea[placeholder*="描述"]',
    ], description, '简介')
    wait_for_upload_complete(page, config, log)

    if cover_path and cover_path.exists():
        log('抖音：尝试上传自定义封面（失败不阻断发布）')
        try:
            trigger = page.locator('text=选择封面, text=设置封面, button:has-text("封面")').first
            if trigger.is_visible(timeout=3000):
                trigger.click(timeout=3000)
                page.wait_for_timeout(1500)
                image_input = page.locator('input[type="file"][accept*="image"]').first
                image_input.set_input_files(str(cover_path))
                page.wait_for_timeout(3000)
                confirm = page.get_by_role('button', name='完成', exact=True).first
                if confirm.is_visible(timeout=5000):
                    confirm.click(timeout=5000)
                page.wait_for_timeout(1500)
        except Exception as exc:
            log(f'抖音封面设置跳过：{exc}')

    shot = screenshot(page, config, 'douyin-before-submit')
    if not config.auto_submit:
        return {
            'status': 'processing',
            'message': f'已填充抖音发布表单，等待人工确认；截图：{shot}',
            'screenshot': str(shot) if shot else None,
        }

    log('抖音：提交发布')
    _click_publish(page, config, 'douyin', log)
    found = wait_for_any_text(page, ['审核中', '发布成功', '作品已发布'], config.action_wait_seconds)
    item_id = _extract_item_id(page, [r'mid=(\d+)', r'/video/(\d+)'])
    platform_url = page.url if '/content/manage' in page.url or '/video/' in page.url else None
    if found or '/content/manage' in page.url:
        return {
            'status': 'submitted',
            'message': f'抖音已提交，平台提示：{found or "已进入内容管理"}；审核结果以平台为准',
            'item_id': item_id,
            'platform_url': platform_url,
            'screenshot': str(screenshot(page, config, 'douyin-after-submit') or ''),
        }

    error_text = ''
    try:
        error_text = page.locator('body').inner_text(timeout=2000)[-1200:]
    except Exception:
        pass
    shot = screenshot(page, config, 'douyin-submit-uncertain')
    raise RuntimeError(f'抖音提交后未确认成功，可能需要验证码或平台校验；截图：{shot}；页面尾部：{error_text[-500:]}')


def _set_xhs_cover(page: Page, cover_path: Path, config: PublisherConfig, log: LogFn) -> None:
    try:
        trigger = page.locator('text=设置封面, text=编辑封面, button:has-text("封面")').first
        trigger.wait_for(state='visible', timeout=8000)
        trigger.click(timeout=5000)
        page.wait_for_timeout(1500)

        image_input = page.locator('input[type="file"][accept*="image"]').first
        image_input.wait_for(state='attached', timeout=8000)
        image_input.set_input_files(str(cover_path))
        page.wait_for_timeout(4000)

        done = page.get_by_role('button', name='完成', exact=True).first
        if done.is_visible(timeout=8000):
            done.click(timeout=5000)
            page.wait_for_timeout(2500)

        # 封面编辑器偶尔留下透明遮罩；只在遮罩拦截发布按钮时移除。
        page.evaluate("""
          document.querySelectorAll('.d-modal-mask').forEach(el => {
            const style = getComputedStyle(el);
            if (style.opacity === '0' || style.display === 'none') {
              el.style.setProperty('display', 'none', 'important');
              el.style.setProperty('pointer-events', 'none', 'important');
            }
          });
        """)
    except Exception as exc:
        shot = screenshot(page, config, 'xhs-cover-failed')
        log(f'小红书封面设置跳过：{exc}；截图：{shot}')


def publish_xiaohongshu(
    page: Page,
    kit: Dict[str, Any],
    video_path: Path,
    cover_path: Optional[Path],
    config: PublisherConfig,
    log: LogFn,
) -> PublishResult:
    copy = _copy(kit)
    title = _title(copy, kit.get('title', ''))
    description = _description(copy)
    page.goto('https://creator.xiaohongshu.com/publish/publish?source=official', wait_until='domcontentloaded', timeout=60000)

    def ready(p: Page) -> bool:
        return p.locator('input[type="file"]').count() > 0 or p.locator('input[placeholder*="标题"]').count() > 0

    wait_for_login(page, config, ready, '小红书', log)
    log('小红书：开始上传视频')
    _set_video_file(page, video_path)

    title_selectors = [
        'input[placeholder*="标题"]',
        'input[placeholder*="填写标题"]',
        'textarea[placeholder*="标题"]',
    ]
    _wait_upload_ready(page, config, title_selectors, log)
    log('小红书：填写标题和正文')
    fill_first(page, title_selectors, title[:20], '标题')
    insert_rich_text(page, [
        'div[contenteditable="true"][data-placeholder*="正文"]',
        'div[contenteditable="true"]',
        '.ql-editor',
        'textarea[placeholder*="正文"]',
    ], description, '正文')
    wait_for_upload_complete(page, config, log)

    if cover_path and cover_path.exists():
        log('小红书：设置自定义封面')
        _set_xhs_cover(page, cover_path, config, log)

    shot = screenshot(page, config, 'xhs-before-submit')
    if not config.auto_submit:
        return {
            'status': 'processing',
            'message': f'已填充小红书发布表单，等待人工确认；截图：{shot}',
            'screenshot': str(shot) if shot else None,
        }

    log('小红书：提交发布')
    _click_publish(page, config, 'xiaohongshu', log)
    found = wait_for_any_text(page, ['发布成功', '审核中', '发布完成'], config.action_wait_seconds)
    item_id = _extract_item_id(page, [r'[?&]id=([a-f0-9]{24})', r'/explore/([a-f0-9]+)', r'/search_result/([a-f0-9]+)'])
    platform_url = page.url if 'published=true' in page.url or 'note-manager' in page.url or '/explore/' in page.url else None
    if found or 'published=true' in page.url or 'note-manager' in page.url:
        return {
            'status': 'submitted',
            'message': f'小红书已提交，平台提示：{found or "已进入发布结果/笔记管理"}；审核结果以平台为准',
            'item_id': item_id,
            'platform_url': platform_url,
            'screenshot': str(screenshot(page, config, 'xhs-after-submit') or ''),
        }

    error_text = ''
    try:
        error_text = page.locator('body').inner_text(timeout=2000)[-1200:]
    except Exception:
        pass
    shot = screenshot(page, config, 'xhs-submit-uncertain')
    raise RuntimeError(f'小红书提交后未确认成功，可能有封面/校验弹窗；截图：{shot}；页面尾部：{error_text[-500:]}')


PUBLISHERS = {
    'douyin': publish_douyin,
    'xiaohongshu': publish_xiaohongshu,
}
