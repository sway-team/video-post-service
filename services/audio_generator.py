#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
音频（配音）生成服务 - 调用 OpenAI 兼容的 TTS 接口

适配对象（任选其一，只要暴露 /v1/audio/speech 即可）：
    - IndexTTS / CosyVoice / GPT-SoVITS 等本地 TTS 服务的 OpenAI 兼容封装
    - edge-tts-server / Kokoro-FastAPI 等轻量本地服务
    - 也可指向云端 OpenAI 兼容接口

环境变量：
    TTS_BASE_URL   如 http://127.0.0.1:8000/v1（为空表示未配置）
    TTS_API_KEY    默认 not-needed
    TTS_MODEL      默认 tts-1
    TTS_VOICE      默认 zh-CN-XiaoxiaoNeural
"""
import os
from typing import Dict, Optional

import requests


class AudioGenerator:
    """OpenAI 兼容协议的语音合成器"""

    FORMAT_CONTENT_TYPE = {
        'mp3': 'audio/mpeg',
        'wav': 'audio/wav',
        'opus': 'audio/ogg',
        'aac': 'audio/aac',
        'flac': 'audio/flac',
    }

    def __init__(self, base_url: str = None, api_key: str = None,
                 model: str = None, voice: str = None):
        self.base_url = (base_url or os.environ.get('TTS_BASE_URL') or '').rstrip('/')
        self.api_key = api_key or os.environ.get('TTS_API_KEY') or 'not-needed'
        self.model = model or os.environ.get('TTS_MODEL') or 'tts-1'
        self.voice = voice or os.environ.get('TTS_VOICE') or 'zh-CN-XiaoxiaoNeural'
        self.timeout = int(os.environ.get('TTS_TIMEOUT') or 300)

    @property
    def configured(self) -> bool:
        return bool(self.base_url)

    def is_available(self) -> bool:
        if not self.configured:
            return False
        try:
            base = self.base_url[:-3] if self.base_url.endswith('/v1') else self.base_url
            resp = requests.get(f'{base}/health', timeout=5)
            return resp.status_code < 500
        except requests.RequestException:
            return False

    def list_voices(self) -> list:
        if not self.configured:
            return []
        try:
            resp = requests.get(
                f'{self.base_url}/audio/voices',
                headers={'Authorization': f'Bearer {self.api_key}'},
                timeout=10
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get('data') or data.get('voices') or []
        except requests.RequestException:
            return []

    def synthesize(
        self,
        text: str,
        voice: str = None,
        audio_format: str = 'mp3',
        speed: float = 1.0
    ) -> Dict:
        """
        文本转语音

        Returns:
            {'success': bool, 'data': bytes, 'content_type': str, 'error': str}
        """
        if not text or not text.strip():
            return {'success': False, 'error': '文本内容为空'}
        if not self.configured:
            return {'success': False, 'error': '未配置 TTS_BASE_URL，音频生成不可用'}

        payload = {
            'model': self.model,
            'input': text,
            'voice': voice or self.voice,
            'response_format': audio_format,
            'speed': speed,
        }
        try:
            resp = requests.post(
                f'{self.base_url}/audio/speech',
                headers={
                    'Authorization': f'Bearer {self.api_key}',
                    'Content-Type': 'application/json',
                },
                json=payload,
                timeout=self.timeout
            )
        except requests.RequestException as e:
            return {'success': False, 'error': f'无法连接 TTS 服务: {e}'}

        if resp.status_code != 200:
            return {'success': False, 'error': f'TTS 调用失败 HTTP {resp.status_code}: {resp.text[:300]}'}

        return {
            'success': True,
            'data': resp.content,
            'content_type': self.FORMAT_CONTENT_TYPE.get(audio_format, 'audio/mpeg'),
        }


# 全局单例
audio_generator = AudioGenerator()
