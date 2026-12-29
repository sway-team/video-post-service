#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
音频（配音）生成服务。

支持两类供应商：
1. OpenAI 兼容 TTS：/v1/audio/speech，如 IndexTTS / CosyVoice / GPT-SoVITS / Kokoro-FastAPI
2. edge-tts：本机 Python 包，免费中文神经音色，不需要自建 TTS 服务

环境变量：
    TTS_BASE_URL   如 http://127.0.0.1:8000/v1（为空且本机有 edge-tts 时自动用 edge-tts）
    TTS_API_KEY    默认 not-needed
    TTS_MODEL      默认 tts-1
    TTS_VOICE      默认 zh-CN-XiaoxiaoNeural
"""
import asyncio
import importlib.util
import os
import tempfile
from typing import Dict, Optional

import requests

EDGE_VOICES = [
    'zh-CN-XiaoxiaoNeural', 'zh-CN-XiaoyiNeural',
    'zh-CN-YunyangNeural', 'zh-CN-YunjianNeural',
    'zh-CN-YunxiNeural', 'zh-CN-YunxiaNeural',
]


class AudioGenerator:
    """OpenAI 兼容 TTS 或本机 edge-tts 语音合成器。"""

    FORMAT_CONTENT_TYPE = {
        'mp3': 'audio/mpeg',
        'wav': 'audio/wav',
        'opus': 'audio/ogg',
        'aac': 'audio/aac',
        'flac': 'audio/flac',
    }

    def __init__(self, base_url: str = None, api_key: str = None,
                 model: str = None, voice: str = None, provider: str = None):
        self.base_url = (base_url or os.environ.get('TTS_BASE_URL') or '').rstrip('/')
        self.api_key = api_key or os.environ.get('TTS_API_KEY') or 'not-needed'
        self.model = model or os.environ.get('TTS_MODEL') or 'tts-1'
        self.voice = voice or os.environ.get('TTS_VOICE') or 'zh-CN-XiaoxiaoNeural'
        self.timeout = int(os.environ.get('TTS_TIMEOUT') or 300)
        self.provider = provider or ('edge' if not self.base_url and self._edge_available() else 'openai')
        if self.provider == 'edge':
            # edge-tts 的“模型名”就是音色 ID；后台选音色时把 model_name 作为 voice 用
            self.voice = voice or model or self.voice
            self.model = model or self.voice
        elif self.provider == 'qwen':
            # Qwen3-TTS 的 model 字段保存模式：design / clone / custom
            self.model = model or 'design'

    @staticmethod
    def _edge_available() -> bool:
        return importlib.util.find_spec('edge_tts') is not None

    @property
    def configured(self) -> bool:
        if self.provider == 'edge':
            return self._edge_available()
        if self.provider == 'qwen':
            try:
                from services.qwen_tts import model_status
                return any(item['exists'] for item in model_status()['models'])
            except Exception:
                return False
        return bool(self.base_url)

    def is_available(self) -> bool:
        if self.provider == 'edge':
            return self._edge_available()
        if not self.configured:
            return False
        try:
            base = self.base_url[:-3] if self.base_url.endswith('/v1') else self.base_url
            resp = requests.get(f'{base}/health', timeout=5)
            return resp.status_code < 500
        except requests.RequestException:
            return False

    def list_voices(self) -> list:
        if self.provider == 'edge':
            return EDGE_VOICES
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
        speed: float = 1.0,
        emotion: str = 'neutral',
        strength: float = 0.5,
        voice_config: Dict = None,
    ) -> Dict:
        """合成语音，返回 {'success', 'data', 'content_type', 'error'}。"""
        if not text or not text.strip():
            return {'success': False, 'error': '文本内容为空'}
        if not self.configured:
            return {'success': False, 'error': '音频生成未配置：请添加 TTS 模型，或安装 edge-tts'}

        if self.provider == 'edge':
            return self._synthesize_edge(text, voice or self.voice, speed, audio_format)
        if self.provider == 'qwen':
            return self._synthesize_qwen(text, voice, speed, emotion, strength, voice_config or {})
        return self._synthesize_openai(text, voice, audio_format, speed)

    def _synthesize_qwen(self, text: str, voice: Optional[str], speed: float,
                         emotion: str, strength: float, voice_config: Dict) -> Dict:
        try:
            from services.qwen_tts import generate as qwen_generate
            output = qwen_generate(
                text=text,
                mode=self.model or voice_config.get('tts_mode') or 'design',
                voice=voice or self.voice,
                instruct=voice_config.get('instruct'),
                ref_audio=voice_config.get('ref_audio_path'),
                ref_text=voice_config.get('ref_text'),
                emotion=emotion or voice_config.get('emotion') or 'neutral',
                strength=strength if strength is not None else voice_config.get('strength', 0.5),
                speed=speed,
            )
            return {
                'success': True,
                'data': output['data'],
                'content_type': output.get('content_type', 'audio/wav'),
                'sample_rate': output.get('sample_rate'),
            }
        except Exception as exc:
            return {'success': False, 'error': f'Qwen TTS 合成失败: {exc}'}

    def _synthesize_openai(self, text: str, voice: Optional[str],
                          audio_format: str, speed: float) -> Dict:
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
        except requests.RequestException as exc:
            return {'success': False, 'error': f'无法连接 TTS 服务: {exc}'}

        if resp.status_code != 200:
            return {'success': False, 'error': f'TTS 调用失败 HTTP {resp.status_code}: {resp.text[:300]}'}

        return {
            'success': True,
            'data': resp.content,
            'content_type': self.FORMAT_CONTENT_TYPE.get(audio_format, 'audio/mpeg'),
        }

    def _synthesize_edge(self, text: str, voice: str, speed: float, audio_format: str) -> Dict:
        try:
            import edge_tts
        except ImportError:
            return {'success': False, 'error': '未安装 edge-tts：pip install edge-tts'}

        rate = f'{int((speed - 1.0) * 100):+d}%'
        fd, tmp = tempfile.mkstemp(suffix='.mp3')
        os.close(fd)

        async def _save():
            communicate = edge_tts.Communicate(text, voice=voice or self.voice, rate=rate)
            await communicate.save(tmp)

        try:
            asyncio.run(_save())
            with open(tmp, 'rb') as f:
                data = f.read()
            if not data:
                return {'success': False, 'error': 'edge-tts 返回空音频'}
            return {
                'success': True,
                'data': data,
                'content_type': 'audio/mpeg',
            }
        except Exception as exc:  # edge-tts 网络或音色错误统一兜底
            return {'success': False, 'error': f'edge-tts 合成失败: {exc}'}
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass


# 全局单例
audio_generator = AudioGenerator()
