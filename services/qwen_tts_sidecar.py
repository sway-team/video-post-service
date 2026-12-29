# -*- coding: utf-8 -*-
"""Qwen3-TTS MLX sidecar：由 services/qwen_tts.py 启动，不直接依赖 Flask。"""
import argparse
import base64
import json
import os
import tempfile
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASEDIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

MODEL_REGISTRY = {
    'clone': 'Qwen3-TTS-12Hz-1.7B-Base-8bit',
    'custom': 'Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit',
    'design': 'Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit',
}

_models = {}
_lock = threading.RLock()
_load_errors = {}


def models_root() -> str:
    env_dir = os.environ.get('QWEN_TTS_MODELS_DIR')
    project_dir = os.path.join(BASEDIR, 'models', 'qwen3-tts')
    legacy_dir = os.path.expanduser('~/Library/Application Support/QwenVoice/models')
    for directory in [c for c in [env_dir, project_dir, legacy_dir] if c]:
        if os.path.isdir(directory) and any(
            os.path.isdir(os.path.join(directory, folder))
            for folder in MODEL_REGISTRY.values()
        ):
            return directory
    return env_dir or project_dir or legacy_dir


def model_path(mode: str) -> str:
    folder = MODEL_REGISTRY.get(mode)
    if not folder:
        raise ValueError(f'不支持的 Qwen TTS 模式: {mode}')
    return os.path.join(models_root(), folder)


def load_model(mode: str):
    with _lock:
        if mode in _models:
            return _models[mode]
        if mode in _load_errors:
            raise RuntimeError(_load_errors[mode])
        path = model_path(mode)
        if not os.path.isdir(path):
            raise FileNotFoundError(f'Qwen TTS 模型目录不存在: {path}')
        try:
            from mlx_audio.tts.utils import load_model
            _models[mode] = load_model(path)
            return _models[mode]
        except Exception as exc:  # 把依赖/模型错误保留到响应里
            _load_errors[mode] = f'{type(exc).__name__}: {exc}'
            raise


def build_instruct(original: str, emotion: str, strength: float, speed: float) -> str:
    parts = []
    if emotion:
        parts.append(f'情绪：{emotion}')
    if strength is not None:
        parts.append(f'情绪强度：{float(strength):.2f}（0 到 1，越高越强烈）')
    if speed:
        parts.append(f'语速：{float(speed):.2f}')
    suffix = '；'.join(parts)
    original = (original or '').strip()
    return f'{original}\n{suffix}' if original else suffix


def generate_audio(params: dict) -> dict:
    mode = (params.get('mode') or 'design').lower()
    model = load_model(mode)

    instruct = build_instruct(
        params.get('instruct'),
        params.get('emotion') or 'neutral',
        params.get('strength', 0.5),
        params.get('speed', 1.0),
    )
    kwargs = {
        'text': params['text'],
        'temperature': float(params.get('temperature', 0.6)),
        'verbose': False,
        'lang_code': params.get('lang_code') or 'zh-CN',
    }
    voice = (params.get('voice') or '').strip()
    if voice:
        kwargs['voice'] = voice
    if instruct.strip():
        kwargs['instruct'] = instruct
    ref_audio = (params.get('ref_audio') or '').strip()
    if ref_audio:
        kwargs['ref_audio'] = os.path.abspath(ref_audio)
    ref_text = (params.get('ref_text') or '').strip()
    if ref_text:
        kwargs['ref_text'] = ref_text

    with _lock:
        result_or_generator = model.generate(**kwargs)

    result = None
    if hasattr(result_or_generator, 'audio'):
        result = result_or_generator
    else:
        for item in result_or_generator:
            result = item
    if result is None:
        raise RuntimeError('Qwen TTS 未返回音频结果')

    audio = result.audio
    sample_rate = int(getattr(result, 'sample_rate', 24000))

    import numpy as np
    import soundfile as sf

    fd, wav_path = tempfile.mkstemp(suffix='.wav')
    os.close(fd)
    try:
        sf.write(wav_path, np.asarray(audio), sample_rate)
        with open(wav_path, 'rb') as fh:
            audio_bytes = fh.read()
    finally:
        try:
            os.remove(wav_path)
        except OSError:
            pass

    return {
        'success': True,
        'audio_b64': base64.b64encode(audio_bytes).decode('utf-8'),
        'sample_rate': sample_rate,
        'size': len(audio_bytes),
        'mode': mode,
    }


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/health':
            self._send_json(200, {'ok': True, 'service': 'qwen-tts-sidecar'})
        elif self.path == '/status':
            root = models_root()
            self._send_json(200, {
                'root': root,
                'models': [
                    {'mode': mode, 'folder': folder, 'path': os.path.join(root, folder),
                     'exists': os.path.isdir(os.path.join(root, folder))}
                    for mode, folder in MODEL_REGISTRY.items()
                ],
                'loaded_modes': list(_models.keys()),
            })
        else:
            self._send_json(404, {'success': False, 'error': 'not found'})

    def do_POST(self):
        if self.path != '/generate':
            self._send_json(404, {'success': False, 'error': 'not found'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            params = json.loads(self.rfile.read(length).decode('utf-8') or '{}')
            self._send_json(200, generate_audio(params))
        except Exception as exc:
            traceback.print_exc()
            self._send_json(500, {'success': False, 'error': f'{type(exc).__name__}: {exc}'})

    def log_message(self, fmt, *args):
        return


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=5082)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'Qwen TTS sidecar listening on 127.0.0.1:{args.port}', flush=True)
    server.serve_forever()


if __name__ == '__main__':
    main()
