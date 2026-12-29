# -*- coding: utf-8 -*-
"""音色库初始化数据。

音色 ID 对应 OpenAI 兼容 TTS 或本机 edge-tts 的 voice 名称，不再绑定 Coze SDK speaker。
"""
import json

from models import db, VoiceProfile


DEFAULT_VOICES = [
    {
        'voice_id': 'zh-CN-XiaoxiaoNeural',
        'name': '晓晓',
        'description': '温暖自然的女声，适合故事讲述、情感内容和通用旁白',
        'gender': 'female',
        'category': 'storytelling',
        'style': 'warm',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': 0, 'emotion': 'warm'})
    },
    {
        'voice_id': 'zh-CN-XiaoyiNeural',
        'name': '晓伊',
        'description': '活泼可爱的女声，适合轻松有趣、年轻化的内容',
        'gender': 'female',
        'category': 'commercial',
        'style': 'lively',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.1, 'pitch': 2, 'emotion': 'happy'})
    },
    {
        'voice_id': 'zh-CN-YunyangNeural',
        'name': '云扬',
        'description': '沉稳专业的男声，适合新闻播报、知识讲解和正式叙述',
        'gender': 'male',
        'category': 'news',
        'style': 'professional',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': -1, 'emotion': 'neutral'})
    },
    {
        'voice_id': 'zh-CN-YunjianNeural',
        'name': '云健',
        'description': '有力量感的男声，适合励志、体育和热情解说类内容',
        'gender': 'male',
        'category': 'commercial',
        'style': 'professional',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.05, 'pitch': 0, 'emotion': 'excited'})
    },
    {
        'voice_id': 'zh-CN-YunxiNeural',
        'name': '云希',
        'description': '阳光年轻的男声，适合对话角色、故事叙述和轻松话题',
        'gender': 'male',
        'category': 'storytelling',
        'style': 'lively',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': 0, 'emotion': 'happy'})
    },
    {
        'voice_id': 'zh-CN-YunxiaNeural',
        'name': '云夏',
        'description': '清亮可爱的少年音，适合儿童故事、角色对白和轻松场景',
        'gender': 'male',
        'category': 'audiobook',
        'style': 'calm',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 0.95, 'pitch': 1, 'emotion': 'neutral'})
    },
]


def init_voice_profiles():
    """初始化/更新系统 edge-tts 预设音色，保留用户自建的 Qwen 音色。"""
    for voice_data in DEFAULT_VOICES:
        voice = VoiceProfile.query.filter_by(voice_id=voice_data['voice_id']).first()
        if voice is None:
            voice = VoiceProfile(voice_id=voice_data['voice_id'])
            db.session.add(voice)
        voice.name = voice_data['name']
        voice.description = voice_data['description']
        voice.gender = voice_data['gender']
        voice.category = voice_data['category']
        voice.style = voice_data['style']
        voice.sample_audio_url = voice_data['sample_audio_url']
        voice.languages = voice_data['languages']
        voice.default_config = voice_data['default_config']
        voice.provider = 'edge'
        voice.tts_mode = ''
        voice.model_name = ''
        voice.ref_audio_path = ''
        voice.ref_text = ''
        voice.instruct = ''
        voice.emotion = 'neutral'
        voice.strength = 0.5
        voice.is_active = True
        voice.is_system = True

    db.session.commit()
    print(f'已更新 {len(DEFAULT_VOICES)} 个系统预设音色')
