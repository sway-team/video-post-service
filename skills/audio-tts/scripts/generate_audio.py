#!/opt/anaconda3/bin/python
# -*- coding: utf-8 -*-
"""本地音频生成 CLI / Skill 脚本。

通过 video-post-service 现有 TTSService / AudioGenerator 把文本合成本地音频文件，
输出 JSON，供 Doubao Skill、其他本地 Agent 或后续 MCP 包装层调用。
"""
import argparse
import json
import os
import pathlib
import re
import sys
import uuid
from datetime import datetime

PROJECT_ROOT = pathlib.Path(
    os.environ.get('VIDEO_POST_SERVICE_ROOT')
    or pathlib.Path(__file__).resolve().parents[3]
).resolve()

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(PROJECT_ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from app import app  # noqa: E402,F401
from models import VoiceProfile  # noqa: E402
from services.audio_generator import AudioGenerator, EDGE_VOICES  # noqa: E402
from services.tts_service import TTSService  # noqa: E402


def safe_filename(value: str, fallback: str = 'audio') -> str:
    value = re.sub(r'[\\/:*?"<>|\s]+', '-', (value or '').strip())
    value = value.strip('-')[:40]
    return value or fallback


def parse_args():
    parser = argparse.ArgumentParser(description='本地 TTS 音频生成 Skill CLI')
    parser.add_argument('--text', help='要合成的文本；与 --text-file 二选一')
    parser.add_argument('--text-file', help='从 UTF-8 文本文件读取台词/旁白')
    parser.add_argument('--voice-id', help='音色库中的 voice_id，优先于 --voice')
    parser.add_argument('--voice', help='edge / OpenAI 兼容 TTS 的音色 ID')
    parser.add_argument('--provider', choices=['auto', 'edge', 'openai', 'qwen'], default='auto')
    parser.add_argument('--model', help='供应商模型名；Qwen 模式可为 design/clone/custom')
    parser.add_argument('--emotion', default='neutral', help='情绪：neutral/warm/friendly/professional/calm/excited/emotional 等')
    parser.add_argument('--strength', type=float, default=0.5, help='情绪强度 0.0-1.0')
    parser.add_argument('--speed', type=float, default=1.0, help='语速，常见 0.7-1.4')
    parser.add_argument('--format', default='mp3', choices=['mp3', 'wav', 'opus', 'aac', 'flac'])
    parser.add_argument('--title', default='', help='音频标题，用于文件名和结果描述')
    parser.add_argument('--output-dir', help='输出目录，默认 uploads/audio-tts')
    parser.add_argument('--output-file', help='精确输出文件路径；优先级高于 --output-dir')
    parser.add_argument('--voice-config-json', default='', help='额外音色配置 JSON，会覆盖默认配置')
    parser.add_argument('--list-voices', action='store_true', help='列出当前可用音色后退出')
    return parser.parse_args()


def list_voices():
    with app.app_context():
        profiles = VoiceProfile.query.filter_by(is_active=True).order_by(
            VoiceProfile.is_system.desc(), VoiceProfile.name
        ).all()
        voices = []
        for profile in profiles:
            voices.append({
                'voice_id': profile.voice_id,
                'name': profile.name,
                'provider': profile.provider or 'edge',
                'tts_mode': profile.tts_mode or '',
                'gender': profile.gender or '',
                'description': profile.description or profile.instruct or '',
                'emotion': profile.emotion or 'neutral',
                'strength': profile.strength if profile.strength is not None else 0.5,
                'is_system': bool(profile.is_system),
            })
        existing = {v['voice_id'] for v in voices}
        for voice in EDGE_VOICES:
            if voice not in existing:
                voices.append({
                    'voice_id': voice,
                    'name': voice,
                    'provider': 'edge',
                    'tts_mode': 'edge',
                    'gender': '',
                    'description': '本机 edge-tts 预设音色',
                    'emotion': 'neutral',
                    'strength': 0.5,
                    'is_system': True,
                })
    return voices


def resolve_generator(profile, args):
    provider = None if args.provider == 'auto' else args.provider

    if profile:
        if profile.provider == 'qwen':
            return AudioGenerator(provider='qwen', model=profile.tts_mode or 'design')
        return AudioGenerator(
            provider=profile.provider or provider,
            model=args.model or profile.model_name,
            voice=args.voice or profile.voice_id,
        )

    return AudioGenerator(
        provider=provider,
        model=args.model,
        voice=args.voice,
    )


def generate(args):
    if args.text_file:
        text = pathlib.Path(args.text_file).read_text(encoding='utf-8').strip()
    else:
        text = (args.text or '').strip()
    if not text:
        raise ValueError('请通过 --text 或 --text-file 提供合成文本')

    voice_config = {}
    if args.voice_config_json:
        voice_config = json.loads(args.voice_config_json)

    with app.app_context():
        profile = None
        if args.voice_id:
            profile = VoiceProfile.query.filter_by(
                voice_id=args.voice_id, is_active=True
            ).first()

        generator = resolve_generator(profile, args)
        service = TTSService(generator)

        _, audio_size, audio_data = service.synthesize_segment(
            text=text,
            voice_id=args.voice_id,
            emotion=args.emotion,
            speed=float(args.speed or 1.0),
            audio_format=args.format,
            strength=float(args.strength if args.strength is not None else 0.5),
            voice_config=voice_config or (profile.to_dict() if profile else {}),
        )

    if not audio_data:
        raise RuntimeError('音频合成失败：未返回音频数据，请检查 TTS 模型、音色配置或本机 edge-tts 状态')

    is_qwen = bool(profile and profile.provider == 'qwen') or args.provider == 'qwen'
    ext = 'wav' if is_qwen else 'mp3'
    content_type = 'audio/wav' if is_qwen else 'audio/mpeg'

    if args.output_file:
        output_path = pathlib.Path(args.output_file).expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        output_dir = pathlib.Path(args.output_dir or PROJECT_ROOT / 'uploads' / 'audio-tts')
        if not output_dir.is_absolute():
            output_dir = PROJECT_ROOT / output_dir
        output_dir = output_dir.resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        filename = f"{stamp}-{safe_filename(args.title)}-{uuid.uuid4().hex[:8]}.{ext}"
        output_path = output_dir / filename

    output_path.write_bytes(audio_data)

    return {
        'success': True,
        'file': str(output_path),
        'relative_file': str(output_path.relative_to(PROJECT_ROOT)),
        'size': len(audio_data),
        'format': ext,
        'content_type': content_type,
        'provider': 'qwen' if is_qwen else getattr(generator, 'provider', 'edge'),
        'voice_id': args.voice_id or '',
        'voice': args.voice or (profile.voice_id if profile else ''),
        'emotion': args.emotion,
        'strength': round(float(args.strength), 2),
        'speed': round(float(args.speed), 2),
        'text_length': len(text),
        'duration_estimate': round(len(text) / 4.0, 2),
        'project_root': str(PROJECT_ROOT),
    }


def main():
    args = parse_args()

    if args.list_voices:
        print(json.dumps({'success': True, 'voices': list_voices()}, ensure_ascii=False, indent=2))
        return

    try:
        result = generate(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:  # CLI 需要把失败原因结构化返回
        print(json.dumps({
            'success': False,
            'error': f'{type(exc).__name__}: {exc}',
        }, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == '__main__':
    main()
