# -*- coding: utf-8 -*-
"""
本机 Qwen3-TTS (MLX) 适配层。

Flask 进程运行在 anaconda Python 3.11，不直接加载 mlx/mlx-audio；这里通过一个短生命周期
sidecar HTTP 进程调用 QwenVoice App 自带的 MLX 运行时，或由 QWEN_TTS_PYTHON 指定的 Python。
模型权重可放在项目 models/qwen3-tts 下，也兼容原有 QwenVoice models 目录作为兜底。
"""
import base64
import os
import subprocess
import sys
import time
from typing import Dict, Optional

import requests

BASEDIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
INSTANCE_DIR = os.path.join(BASEDIR, 'instance')
SIDECAR_PATH = os.path.join(BASEDIR, 'services', 'qwen_tts_sidecar.py')

MODEL_REGISTRY = {
    'clone': {
        'folder': 'Qwen3-TTS-12Hz-1.7B-Base-8bit',
        'label': '声音克隆',
        'required': 'ref_audio',
    },
    'custom': {
        'folder': 'Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit',
        'label': '固定自定义音色',
        'required': 'voice',
    },
    'design': {
        'folder': 'Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit',
        'label': '文字描述设计音色',
        'required': 'instruct',
    },
}

_sidecar_proc: Optional[subprocess.Popen] = None
_sidecar_lock = __import__('threading').Lock()


def models_root() -> str:
    """返回实际用于扫描 Qwen3-TTS 模型权重的目录。"""
    env_dir = os.environ.get('QWEN_TTS_MODELS_DIR')
    project_dir = os.path.join(BASEDIR, 'models', 'qwen3-tts')
    legacy_dir = os.path.expanduser('~/Library/Application Support/QwenVoice/models')

    candidates = [c for c in [env_dir, project_dir, legacy_dir] if c]
    for directory in candidates:
        if os.path.isdir(directory) and any(
            os.path.isdir(os.path.join(directory, item['folder']))
            for item in MODEL_REGISTRY.values()
        ):
            return directory
    return env_dir or project_dir or legacy_dir


def model_path(mode: str) -> str:
    mode = (mode or 'design').lower()
    if mode not in MODEL_REGISTRY:
        raise ValueError(f'不支持的 Qwen TTS 模式: {mode}')
    return os.path.join(models_root(), MODEL_REGISTRY[mode]['folder'])


def model_status() -> Dict:
    root = models_root()
    models = []
    for mode, item in MODEL_REGISTRY.items():
        path = os.path.join(root, item['folder'])
        models.append({
            'mode': mode,
            'label': item['label'],
            'folder': item['folder'],
            'path': path,
            'exists': os.path.isdir(path),
            'required': item['required'],
        })
    return {
        'provider': 'qwen',
        'root': root,
        'python': python_exe(),
        'models': models,
        'sidecar': sidecar_health(),
    }


def python_exe() -> str:
    env_python = os.environ.get('QWEN_TTS_PYTHON')
    if env_python and os.path.exists(env_python):
        return env_python
    bundled = '/Applications/QwenVoice.app/Contents/Resources/python/bin/python3'
    if os.path.exists(bundled):
        return bundled
    return sys.executable


def sidecar_port() -> int:
    try:
        return int(os.environ.get('QWEN_TTS_PORT', '5082'))
    except ValueError:
        return 5082


def sidecar_base_url() -> str:
    return f'http://127.0.0.1:{sidecar_port()}'


def sidecar_health() -> Dict:
    try:
        resp = requests.get(f'{sidecar_base_url()}/health', timeout=2)
        if resp.ok:
            return {'running': True, 'info': resp.json()}
    except requests.RequestException:
        pass
    return {'running': False}


def _ensure_sidecar() -> None:
    global _sidecar_proc
    with _sidecar_lock:
        if sidecar_health().get('running'):
            return
        os.makedirs(INSTANCE_DIR, exist_ok=True)
        log_path = os.path.join(INSTANCE_DIR, 'qwen-tts-sidecar.log')
        log_fh = open(log_path, 'ab')
        cmd = [python_exe(), SIDECAR_PATH, '--port', str(sidecar_port())]
        _sidecar_proc = subprocess.Popen(
            cmd,
            stdout=log_fh,
            stderr=subprocess.STDOUT,
            close_fds=True,
        )
        last_error = None
        for _ in range(30):
            time.sleep(1)
            health = sidecar_health()
            if health.get('running'):
                return
            if _sidecar_proc.poll() is not None:
                last_error = f'sidecar 退出，返回码 {_sidecar_proc.returncode}，日志：{log_path}'
                break
        message = last_error or '等待健康检查超时'
        raise RuntimeError(f'Qwen TTS sidecar 启动失败：{message}')


def _resolve_ref_audio(ref_audio: str = None) -> str:
    if not ref_audio:
        return ''
    if os.path.isabs(ref_audio) and os.path.exists(ref_audio):
        return ref_audio
    candidate = os.path.join(BASEDIR, ref_audio)
    if os.path.exists(candidate):
        return os.path.abspath(candidate)
    return ref_audio


def generate(
    text: str,
    mode: str = 'design',
    voice: str = None,
    instruct: str = None,
    ref_audio: str = None,
    ref_text: str = None,
    emotion: str = 'neutral',
    strength: float = 0.5,
    speed: float = 1.0,
    temperature: float = 0.6,
) -> Dict:
    """调用 sidecar 合成 WAV，返回 {'data', 'sample_rate', 'size'}。"""
    if not text or not text.strip():
        raise ValueError('合成文本为空')

    _ensure_sidecar()
    payload = {
        'text': text,
        'mode': mode,
        'voice': voice or '',
        'instruct': instruct or '',
        'ref_audio': _resolve_ref_audio(ref_audio),
        'ref_text': ref_text or '',
        'emotion': emotion or 'neutral',
        'strength': float(strength if strength is not None else 0.5),
        'speed': float(speed if speed is not None else 1.0),
        'temperature': float(temperature),
    }
    resp = requests.post(f'{sidecar_base_url()}/generate', json=payload, timeout=300)
    if not resp.ok:
        raise RuntimeError(f'Qwen TTS sidecar HTTP {resp.status_code}: {resp.text[:300]}')
    data = resp.json()
    if not data.get('success'):
        raise RuntimeError(data.get('error') or 'Qwen TTS 合成失败')
    audio_data = base64.b64decode(data['audio_b64'])
    return {
        'data': audio_data,
        'sample_rate': data.get('sample_rate', 24000),
        'size': data.get('size', len(audio_data)),
        'content_type': 'audio/wav',
    }
