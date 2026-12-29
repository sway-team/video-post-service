#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""音色库与 Qwen3-TTS 模型状态的轻量回归测试。

不默认触发大模型首次加载；设置环境变量 RUN_QWEN_GENERATION=1 时，会额外做一次真实 WAV 合成。
"""
import io
import os
import time
import uuid
import wave

import requests

BASE_URL = os.environ.get('BASE_URL', 'http://localhost:5078')
API = f'{BASE_URL}/api'


def make_silent_wav(seconds: float = 1.0, sample_rate: int = 24000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(b'\x00\x00' * int(sample_rate * seconds))
    return buf.getvalue()


def main():
    session = requests.Session()
    phone = f'138{int(time.time()) % 100000000:08d}'

    reg = session.post(f'{API}/auth/register', json={
        'phone': phone,
        'password': 'test123456',
        'nickname': '音色库测试用户'
    }, timeout=10).json()
    login = session.post(f'{API}/auth/login/sms', json={
        'phone': phone,
        'code': '123456'
    }, timeout=10).json()
    assert login.get('code') == 0, f'登录失败: {login}'
    token = login['data']['token']
    headers = {'Authorization': f'Bearer {token}'}

    created = []
    try:
        status = session.get(f'{API}/scripts/voices/models', headers=headers, timeout=10).json()
        assert status.get('code') == 0, f'模型状态失败: {status}'
        models = status['data']['models']
        assert any(item['exists'] for item in models), f'未找到本机 Qwen3-TTS 模型: {models}'
        print('✓ Qwen3-TTS 模型状态接口正常')

        voices = session.get(f'{API}/scripts/voices', headers=headers, timeout=10).json()
        assert voices.get('code') == 0, f'音色列表失败: {voices}'
        print('✓ 音色列表接口正常')

        design = session.post(f'{API}/scripts/voices/design', headers=headers, json={
            'name': '回归测试设计音色',
            'instruct': '平和、年轻、清晰的中性声音，适合知识讲解。',
            'gender': 'neutral',
            'emotion': 'calm',
            'strength': 0.4,
            'speed': 1.0,
        }, timeout=10).json()
        assert design.get('code') == 0, f'设计音色创建失败: {design}'
        design_voice = design['data']
        created.append(design_voice['voice_id'])
        assert design_voice['provider'] == 'qwen'
        assert design_voice['tts_mode'] == 'design'
        assert design_voice['strength'] == 0.4
        print('✓ 文字描述设计音色创建正常')

        clone_file = make_silent_wav()
        clone = session.post(
            f'{API}/scripts/voices/clone',
            headers=headers,
            data={
                'name': '回归测试克隆音色',
                'ref_text': '测试参考音频',
                'gender': 'neutral',
                'emotion': 'neutral',
                'strength': '0.5',
                'speed': '1.0',
            },
            files={'reference_audio': ('ref.wav', clone_file, 'audio/wav')},
            timeout=10,
        ).json()
        assert clone.get('code') == 0, f'克隆音色创建失败: {clone}'
        clone_voice = clone['data']
        created.append(clone_voice['voice_id'])
        assert clone_voice['provider'] == 'qwen'
        assert clone_voice['tts_mode'] == 'clone'
        assert clone_voice['ref_audio_path']
        print('✓ 参考音频克隆音色创建正常')

        if os.environ.get('RUN_QWEN_GENERATION') == '1':
            preview = session.post(
                f"{API}/scripts/voices/{design_voice['voice_id']}/preview",
                headers=headers,
                json={'text': '你好，这是本机 Qwen TTS 回归测试。', 'emotion': 'calm', 'strength': 0.4, 'speed': 1.0},
                timeout=300,
            ).json()
            assert preview.get('code') == 0, f'真实合成失败: {preview}'
            assert preview['data']['audio_url']
            print('✓ Qwen3-TTS 真实 WAV 合成正常')

        print('音色库回归测试通过')
    finally:
        for voice_id in created:
            session.delete(f'{API}/scripts/voices/{voice_id}', headers=headers, timeout=10)


if __name__ == '__main__':
    main()
