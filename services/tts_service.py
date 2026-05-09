#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TTS音频生成服务
"""
import json
import requests
import os
import tempfile
import time
from typing import Dict, List, Optional, Tuple
from datetime import datetime

# 尝试导入TTS SDK
try:
    from coze_coding_dev_sdk import TTSClient
    from coze_coding_utils.runtime_ctx.context import new_context
    TTS_AVAILABLE = True
except ImportError:
    TTS_AVAILABLE = False
    print("Warning: TTS SDK not available")


class TTSService:
    """TTS音频生成服务"""
    
    # SDK支持的音色列表（直接使用SDK speaker ID作为voice_id）
    # 不需要额外映射，voice_id就是speaker ID
    SDK_SUPPORTED_VOICES = [
        # General Purpose
        'zh_female_xiaohe_uranus_bigtts',  # 晓柔 - 温暖女声
        'zh_female_vv_uranus_bigtts',      # 小雅 - 活泼（Vivi中英双语）
        'zh_male_m191_uranus_bigtts',      # 云舟 - 沉稳男声
        'zh_male_taocheng_uranus_bigtts',  # 小天 - 年轻男声
        
        # Audiobook/Reading
        'zh_female_xueayi_saturn_bigtts',  # 雨萱 - 儿童有声书
        
        # Video Dubbing
        'zh_male_dayi_saturn_bigtts',      # 大义 - 视频解说男声
        'zh_female_mizai_saturn_bigtts',   # 米崽 - 视频解说女声
        'zh_female_jitangnv_saturn_bigtts', # 励志姐 - 励志女声
        'zh_female_meilinvyou_saturn_bigtts', # 魅力女友 - 甜美女声
        'zh_female_santongyongns_saturn_bigtts', # 三瞳 - 流畅女声
        'zh_male_ruyayichen_saturn_bigtts', # 儒雅一尘 - 儒雅男声
        
        # Role Playing
        'saturn_zh_female_keainvsheng_tob',    # 可爱女生
        'saturn_zh_female_tiaopigongzhu_tob',  # 调皮公主
        'saturn_zh_male_shuanglangshaonian_tob', # 爽朗少年
        'saturn_zh_male_tiancaitongzhuo_tob',  # 天才同桌
        'saturn_zh_female_cancan_tob',         # 灿灿
    ]
    
    # 默认音色
    DEFAULT_VOICE = 'zh_female_xiaohe_uranus_bigtts'
    
    # 情感映射
    EMOTION_SPEED_MAP = {
        'neutral': 0,
        'calm': -10,
        'warm': -5,
        'happy': 10,
        'sad': -15,
        'excited': 20,
        'serious': -5
    }
    
    def __init__(self):
        if TTS_AVAILABLE:
            ctx = new_context(method="tts.synthesize")
            self.client = TTSClient(ctx=ctx)
        else:
            self.client = None
    
    def synthesize_segment(
        self,
        text: str,
        voice_id: str = None,
        speaker: str = None,
        emotion: str = 'neutral',
        speed: float = 1.0,
        audio_format: str = 'mp3'
    ) -> Tuple[Optional[str], int, Optional[bytes]]:
        """
        合成单个段落的音频
        
        Args:
            text: 要合成的文本
            voice_id: SDK音色ID（直接使用）
            speaker: 直接指定TTS speaker ID（优先于voice_id）
            emotion: 情感
            speed: 语速倍率
            audio_format: 音频格式
        
        Returns:
            (音频URL, 音频大小, 音频数据)
        """
        if not text or not text.strip():
            return None, 0, None
        
        if not self.client:
            return None, 0, None
        
        # 确定使用的speaker - voice_id现在就是SDK的speaker ID
        if speaker:
            tts_speaker = speaker
        elif voice_id and voice_id in self.SDK_SUPPORTED_VOICES:
            tts_speaker = voice_id
        else:
            tts_speaker = self.DEFAULT_VOICE
        
        # 计算语速调整
        base_speed = self.EMOTION_SPEED_MAP.get(emotion, 0)
        adjusted_speed = int(base_speed + (speed - 1.0) * 50)
        adjusted_speed = max(-50, min(100, adjusted_speed))
        
        try:
            audio_url, audio_size = self.client.synthesize(
                uid="tts_user",
                text=text,
                speaker=tts_speaker,
                audio_format=audio_format,
                sample_rate=24000,
                speech_rate=adjusted_speed
            )
            
            # 下载音频数据
            audio_data = None
            if audio_url:
                response = requests.get(audio_url, timeout=30)
                if response.status_code == 200:
                    audio_data = response.content
            
            return audio_url, audio_size, audio_data
                
        except Exception as e:
            print(f"TTS合成失败: {e}")
            return None, 0, None
    
    def synthesize_script(
        self,
        script_content: dict,
        character_voices: dict,
        output_format: str = 'mp3',
        on_progress: callable = None,
        oss_uploader = None,
        user_id: int = None
    ) -> Dict:
        """
        合成完整剧本的音频
        
        Args:
            script_content: 剧本内容（JSON）
            character_voices: 角色音色映射 {角色名: voice_id}
            output_format: 输出格式
            on_progress: 进度回调函数
            oss_uploader: 阿里云OSS上传器
            user_id: 用户ID
        
        Returns:
            {
                'success': bool,
                'audio_url': str,  # 最终音频URL
                'duration': float,  # 总时长（秒）
                'segments': list,   # 各段落信息
                'oss_key': str,     # OSS存储key
                'audio_size': int   # 音频大小
            }
        """
        segments = script_content.get('segments', [])
        if not segments:
            return {
                'success': False,
                'error': '剧本内容为空'
            }
        
        if not self.client:
            return {
                'success': False,
                'error': 'TTS服务不可用，请联系管理员配置'
            }
        
        results = []
        total_duration = 0
        success_count = 0
        all_audio_data = []
        
        for i, segment in enumerate(segments):
            if on_progress:
                on_progress(i + 1, len(segments))
            
            text = segment.get('content') or segment.get('text', '')
            character = segment.get('character', '旁白')
            emotion = segment.get('emotion', 'neutral')
            speed = segment.get('speed', 1.0)
            
            # 获取该角色的音色
            voice_id = character_voices.get(character)
            
            audio_url, audio_size, audio_data = self.synthesize_segment(
                text=text,
                voice_id=voice_id,
                emotion=emotion,
                speed=speed,
                audio_format=output_format
            )
            
            if audio_url and audio_data:
                success_count += 1
                # 估算时长（假设平均语速：每秒约4个字）
                duration = len(text) / 4.0
                total_duration += duration
                
                all_audio_data.append(audio_data)
                
                results.append({
                    'segment_id': segment.get('id', i + 1),
                    'character': character,
                    'text': text[:50] + '...' if len(text) > 50 else text,
                    'audio_url': audio_url,
                    'audio_size': audio_size,
                    'duration': duration
                })
            else:
                results.append({
                    'segment_id': segment.get('id', i + 1),
                    'character': character,
                    'text': text[:50] + '...' if len(text) > 50 else text,
                    'error': '合成失败'
                })
        
        if success_count == 0:
            return {
                'success': False,
                'error': '所有段落合成失败'
            }
        
        # 合并音频数据
        merged_audio = b''.join(all_audio_data)
        final_audio_url = None
        oss_key = None
        
        # 上传到阿里云 OSS
        if oss_uploader and oss_uploader.enabled and merged_audio:
            filename = f'tts_{int(time.time())}.{output_format}'
            oss_path = f"audio/{user_id or 'public'}/{filename}"
            
            result = oss_uploader.upload_data(
                data=merged_audio,
                filename=oss_path,
                content_type='audio/mpeg'
            )
            
            if result['success']:
                final_audio_url = result['url']
                oss_key = result['key']
                print(f"音频已上传到阿里云OSS: {final_audio_url}")
            else:
                print(f"上传到阿里云OSS失败: {result.get('error')}")
        
        # 如果OSS上传失败或不可用，使用最后一个成功段落的URL
        if not final_audio_url and results:
            for r in reversed(results):
                if r.get('audio_url'):
                    final_audio_url = r['audio_url']
                    print(f"使用段落音频URL: {final_audio_url}")
                    break
        
        return {
            'success': success_count > 0,
            'audio_url': final_audio_url,
            'oss_key': oss_key,
            'duration': total_duration,
            'total_segments': len(segments),
            'success_count': success_count,
            'segments': results,
            'audio_size': len(merged_audio)
        }


# 便捷函数
def synthesize_text(
    text: str,
    voice_id: str = None,
    emotion: str = 'neutral',
    speed: float = 1.0
) -> Tuple[Optional[str], int, Optional[bytes]]:
    """合成单个文本"""
    service = TTSService()
    return service.synthesize_segment(
        text=text,
        voice_id=voice_id,
        emotion=emotion,
        speed=speed
    )
