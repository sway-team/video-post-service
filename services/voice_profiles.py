#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
音色库初始化数据
基于 coze-coding-dev-sdk TTS 实际支持的音色
"""
import json
from models import db, VoiceProfile


# 系统预设音色 - 基于SDK文档的Available Voices
DEFAULT_VOICES = [
    # ==================== 通用女声 ====================
    {
        'voice_id': 'zh_female_xiaohe_uranus_bigtts',
        'name': '晓柔',
        'description': '温柔甜美的女声，适合故事讲述、情感内容，通用场景',
        'gender': 'female',
        'category': 'general',
        'style': 'warm',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': 0, 'emotion': 'warm'})
    },
    {
        'voice_id': 'zh_female_vv_uranus_bigtts',
        'name': '小雅',
        'description': '活泼可爱的女声，支持中英双语，适合轻松有趣的内容',
        'gender': 'female',
        'category': 'general',
        'style': 'lively',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN', 'en-US']),
        'default_config': json.dumps({'speed': 1.1, 'pitch': 2, 'emotion': 'happy'})
    },
    
    # ==================== 通用男声 ====================
    {
        'voice_id': 'zh_male_m191_uranus_bigtts',
        'name': '云舟',
        'description': '沉稳有磁性的男声，适合叙述、新闻、专业内容',
        'gender': 'male',
        'category': 'general',
        'style': 'calm',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': -1, 'emotion': 'neutral'})
    },
    {
        'voice_id': 'zh_male_taocheng_uranus_bigtts',
        'name': '小天',
        'description': '年轻有力的男声，适合活力内容、新闻播报',
        'gender': 'male',
        'category': 'general',
        'style': 'professional',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': 0, 'emotion': 'neutral'})
    },
    
    # ==================== 有声书/朗读 ====================
    {
        'voice_id': 'zh_female_xueayi_saturn_bigtts',
        'name': '雨萱',
        'description': '儿童有声书专用女声，娓娓道来，适合童话故事',
        'gender': 'female',
        'category': 'audiobook',
        'style': 'warm',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 0.9, 'pitch': 0, 'emotion': 'warm'})
    },
    
    # ==================== 视频配音 ====================
    {
        'voice_id': 'zh_male_dayi_saturn_bigtts',
        'name': '大义',
        'description': '适合视频解说的男声，富有感染力',
        'gender': 'male',
        'category': 'video',
        'style': 'professional',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': -1, 'emotion': 'neutral'})
    },
    {
        'voice_id': 'zh_female_mizai_saturn_bigtts',
        'name': '米崽',
        'description': '适合视频解说的女声，清新自然',
        'gender': 'female',
        'category': 'video',
        'style': 'lively',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': 0, 'emotion': 'happy'})
    },
    {
        'voice_id': 'zh_female_jitangnv_saturn_bigtts',
        'name': '励志姐',
        'description': '充满力量的女声，适合励志、激励类内容',
        'gender': 'female',
        'category': 'video',
        'style': 'energetic',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.1, 'pitch': 1, 'emotion': 'excited'})
    },
    {
        'voice_id': 'zh_female_meilinvyou_saturn_bigtts',
        'name': '魅力女友',
        'description': '甜美魅力的女声，适合情感类内容',
        'gender': 'female',
        'category': 'video',
        'style': 'warm',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 0.95, 'pitch': 2, 'emotion': 'warm'})
    },
    {
        'voice_id': 'zh_female_santongyongns_saturn_bigtts',
        'name': '三瞳',
        'description': '流畅自然的女声，适合长篇朗读、有声书',
        'gender': 'female',
        'category': 'audiobook',
        'style': 'calm',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 0.9, 'pitch': 0, 'emotion': 'calm'})
    },
    {
        'voice_id': 'zh_male_ruyayichen_saturn_bigtts',
        'name': '儒雅一尘',
        'description': '儒雅沉稳的男声，适合历史故事、古风内容、老人角色',
        'gender': 'male',
        'category': 'audiobook',
        'style': 'calm',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 0.85, 'pitch': -2, 'emotion': 'calm'})
    },
    
    # ==================== 角色扮演 ====================
    {
        'voice_id': 'saturn_zh_female_keainvsheng_tob',
        'name': '可爱女生',
        'description': '可爱甜美的女声，适合年轻女性角色、儿童故事',
        'gender': 'female',
        'category': 'roleplay',
        'style': 'lively',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.1, 'pitch': 5, 'emotion': 'happy'})
    },
    {
        'voice_id': 'saturn_zh_female_tiaopigongzhu_tob',
        'name': '调皮公主',
        'description': '调皮活泼的女声，适合动漫、游戏角色',
        'gender': 'female',
        'category': 'roleplay',
        'style': 'lively',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.2, 'pitch': 5, 'emotion': 'happy'})
    },
    {
        'voice_id': 'saturn_zh_male_shuanglangshaonian_tob',
        'name': '爽朗少年',
        'description': '爽朗阳光的男声，适合年轻男性角色、小男孩',
        'gender': 'male',
        'category': 'roleplay',
        'style': 'lively',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.1, 'pitch': 3, 'emotion': 'happy'})
    },
    {
        'voice_id': 'saturn_zh_male_tiancaitongzhuo_tob',
        'name': '天才同桌',
        'description': '清亮的少年音，适合学生、小男孩角色',
        'gender': 'male',
        'category': 'roleplay',
        'style': 'calm',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': 5, 'emotion': 'neutral'})
    },
    {
        'voice_id': 'saturn_zh_female_cancan_tob',
        'name': '灿灿',
        'description': '知性优雅的女声，适合知性女性角色',
        'gender': 'female',
        'category': 'roleplay',
        'style': 'professional',
        'sample_audio_url': None,
        'languages': json.dumps(['zh-CN']),
        'default_config': json.dumps({'speed': 1.0, 'pitch': 0, 'emotion': 'neutral'})
    },
]


def init_voice_profiles():
    """初始化音色库 - 清空旧数据并插入新的SDK支持音色"""
    # 清空旧的音色数据
    VoiceProfile.query.delete()
    db.session.commit()
    print("已清空旧音色数据")
    
    # 插入新的音色数据
    for voice_data in DEFAULT_VOICES:
        voice = VoiceProfile(
            voice_id=voice_data['voice_id'],
            name=voice_data['name'],
            description=voice_data['description'],
            gender=voice_data['gender'],
            category=voice_data['category'],
            style=voice_data['style'],
            sample_audio_url=voice_data['sample_audio_url'],
            languages=voice_data['languages'],
            default_config=voice_data['default_config'],
            is_active=True,
            is_system=True
        )
        db.session.add(voice)
    
    db.session.commit()
    print(f"已初始化 {len(DEFAULT_VOICES)} 个预设音色（基于SDK实际支持的音色）")
