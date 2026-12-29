# -*- coding: utf-8 -*-
"""剧本配音服务。

底层调用统一的 AudioGenerator：OpenAI 兼容 TTS 或本机 edge-tts。
服务本身不绑定 Coze SDK、不绑定固定 speaker ID。
"""
from typing import Callable, Dict, Optional, Tuple

from services.audio_generator import AudioGenerator


class TTSService:
    """按剧本段落合成音频，并合并为整条音频二进制。"""

    def __init__(self, generator: AudioGenerator = None):
        self.generator = generator or AudioGenerator()

    @staticmethod
    def _resolve_profile(voice_id: str):
        if not voice_id:
            return None
        try:
            from models import VoiceProfile
            return VoiceProfile.query.filter_by(voice_id=voice_id, is_active=True).first()
        except Exception:
            return None

    def _segment_generator(self, profile):
        if profile and profile.provider == 'qwen':
            return AudioGenerator(provider='qwen', model=profile.tts_mode or 'design'), profile
        return self.generator, profile

    def synthesize_segment(
        self,
        text: str,
        voice_id: str = None,
        emotion: str = 'neutral',
        speed: float = 1.0,
        audio_format: str = 'mp3',
        strength: float = None,
        voice_config: Dict = None,
    ) -> Tuple[Optional[str], int, Optional[bytes]]:
        """合成单段，返回 (audio_url, audio_size, audio_data)。

        统一供应商返回的是二进制，没有远程 URL；audio_url 留空，由路由落库后生成文件地址。
        """
        if not text or not text.strip():
            return None, 0, None

        profile = self._resolve_profile(voice_id)
        generator, profile = self._segment_generator(profile)
        if voice_config is None and profile:
            voice_config = profile.to_dict()
        if strength is None and profile:
            strength = profile.strength
        strength = float(strength if strength is not None else 0.5)

        result = generator.synthesize(
            text=text,
            voice=voice_id,
            audio_format=audio_format,
            speed=float(speed or 1.0),
            emotion=emotion or 'neutral',
            strength=strength,
            voice_config=voice_config or {},
        )
        if not result.get('success'):
            print(f"[TTS] 段落合成失败: {result.get('error')}")
            return None, 0, None

        data = result.get('data') or b''
        return '', len(data), data

    def synthesize_script(
        self,
        script_content: dict,
        character_voices: dict,
        output_format: str = 'mp3',
        on_progress: Callable = None,
        oss_uploader=None,
        user_id: int = None,
    ) -> Dict:
        """合成完整剧本音频。

        返回：
            success / audio_data / duration / segments / audio_size
            audio_url、oss_key 由调用方落库后填充。
        """
        segments = script_content.get('segments', [])
        if not segments:
            return {'success': False, 'error': '剧本内容为空'}

        qwen_profiles = [p for p in (self._resolve_profile(v) for v in character_voices.values()) if p]
        has_qwen_profile = any(p.provider == 'qwen' for p in qwen_profiles)
        if not self.generator.configured and not has_qwen_profile:
            return {'success': False, 'error': '音频生成未配置：请添加 TTS 模型，或安装 edge-tts'}

        audio_format = 'wav' if has_qwen_profile else output_format
        content_type = 'audio/wav' if has_qwen_profile else AudioGenerator.FORMAT_CONTENT_TYPE.get(output_format, 'audio/mpeg')
        provider = 'qwen' if has_qwen_profile else getattr(self.generator, 'provider', 'edge')

        non_speech_types = {'sound_effect', 'music', 'bgm', 'stage_direction', 'visual', 'note'}
        results = []
        all_audio_data = []
        total_duration = 0.0
        success_count = 0

        for i, segment in enumerate(segments):
            if on_progress:
                on_progress(i + 1, len(segments))

            segment_type = segment.get('type', 'narration')
            text = segment.get('content') or segment.get('text', '')
            character = segment.get('character') or segment.get('speaker') or '旁白'
            speed = segment.get('speed', 1.0)
            voice_id = character_voices.get(character)

            if segment.get('track') == 'ambient' or segment_type in non_speech_types:
                results.append({
                    'segment_id': segment.get('id', i + 1),
                    'character': character,
                    'type': segment_type,
                    'text': text[:50] + '...' if len(text) > 50 else text,
                    'skipped': True,
                })
                continue

            _, audio_size, audio_data = self.synthesize_segment(
                text=text,
                voice_id=voice_id,
                emotion=segment.get('emotion', 'neutral'),
                speed=speed,
                audio_format=output_format,
            )

            if audio_data:
                success_count += 1
                duration = len(text) / 4.0
                total_duration += duration
                all_audio_data.append(audio_data)
                results.append({
                    'segment_id': segment.get('id', i + 1),
                    'character': character,
                    'text': text[:50] + '...' if len(text) > 50 else text,
                    'audio_size': audio_size,
                    'duration': duration,
                })
            else:
                results.append({
                    'segment_id': segment.get('id', i + 1),
                    'character': character,
                    'text': text[:50] + '...' if len(text) > 50 else text,
                    'error': '合成失败',
                })

        if success_count == 0:
            return {'success': False, 'error': '所有段落合成失败', 'segments': results}

        merged_audio = b''.join(all_audio_data)
        return {
            'success': True,
            'audio_url': '',
            'oss_key': None,
            'audio_data': merged_audio,
            'duration': total_duration,
            'total_segments': len(segments),
            'success_count': success_count,
            'segments': results,
            'audio_size': len(merged_audio),
            'audio_format': audio_format,
            'content_type': content_type,
            'provider': provider,
        }


def synthesize_text(
    text: str,
    voice_id: str = None,
    emotion: str = 'neutral',
    speed: float = 1.0
) -> Tuple[Optional[str], int, Optional[bytes]]:
    """合成单个文本的便捷函数。"""
    service = TTSService()
    return service.synthesize_segment(
        text=text,
        voice_id=voice_id,
        emotion=emotion,
        speed=speed,
    )
