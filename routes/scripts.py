#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
剧本管理路由
"""
import json
import os
import uuid
from datetime import datetime
from flask import Blueprint, request
from werkzeug.utils import secure_filename
from services import json_ret
from utils.oss import UPLOAD_FOLDER

from models import db, Script, ScriptCharacter, TextMedia, VoiceProfile, AudioGenerationTask, User
from routes.auth import require_login, get_current_user
from services.script_generator import ScriptGenerator
from services.voice_profiles import init_voice_profiles
from services.model_choice import resolve_model
from services.audio_generator import AudioGenerator
from services.media_store import store_generated_media

scripts_bp = Blueprint('scripts', __name__)


# ==================== 剧本管理 ====================

@scripts_bp.route('', methods=['GET'])
@require_login
def list_scripts():
    """获取剧本列表"""
    user = request.current_user
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    script_type = request.args.get('script_type')
    status = request.args.get('status')
    
    query = Script.query.filter_by(user_id=user.id)
    
    if script_type:
        query = query.filter_by(script_type=script_type)
    if status:
        query = query.filter_by(status=status)
    
    query = query.order_by(Script.updated_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    # 统计
    total = Script.query.filter_by(user_id=user.id).count()
    draft = Script.query.filter_by(user_id=user.id, status='draft').count()
    completed = Script.query.filter_by(user_id=user.id, status='completed').count()
    
    return json_ret(0, '获取成功',
        data=[s.to_dict() for s in pagination.items],
        p=page,
        size=per_page,
        total=pagination.total
    )


@scripts_bp.route('/<int:script_id>', methods=['GET'])
@require_login
def get_script(script_id):
    """获取剧本详情"""
    user = request.current_user
    
    script = Script.query.filter_by(id=script_id, user_id=user.id).first()
    if not script:
        return json_ret(1, '剧本不存在')

    data = script.to_dict()
    content = data.get('script_content') or {}
    if isinstance(content, dict) and isinstance(content.get('segments'), list):
        content['segments'] = [
            _normalize_segment(segment, index, segment)
            for index, segment in enumerate(content['segments'])
        ]
    data['script_content'] = content

    return json_ret(0, '获取成功', data=data)


def _normalize_segment_speaker(segment):
    """兼容前端 speaker 字段和旧后端/视频模板 character 字段。"""
    if not isinstance(segment, dict):
        return '旁白'
    speaker = str(segment.get('speaker') or segment.get('character') or '旁白').strip() or '旁白'
    return speaker


_MUSIC_SPEAKERS = {'音乐', 'BGM', '背景音乐', '配乐', '开场音乐', '收尾音乐'}
_EFFECT_SPEAKERS = {'音效', '转场音效', '环境音', '提示音', '转场'}
_NON_SPEECH_TYPES = {'music', 'bgm', 'sound_effect', 'stage_direction', 'visual', 'note'}
_TIME_FIELDS = ('start_ms', 'end_ms', 'duration_ms', 'audio_media_id', 'audio_url',
                'source_start_ms', 'source_end_ms', 'volume', 'loop')


def _segment_track_type(segment):
    """按段落类型/说话人判断所属音轨与段落类型。

    音轨只分两类：voice 旁白/角色配音；ambient 背景音乐/音效素材。
    music、sound_effect 仍作为段落类型保留，方便后续区分素材用途。
    """
    speaker = _normalize_segment_speaker(segment)
    segment_type = str(segment.get('type') or '').strip().lower()

    if segment_type in {'music', 'bgm'} or speaker in _MUSIC_SPEAKERS:
        return 'ambient', 'music'
    if segment_type == 'sound_effect' or speaker in _EFFECT_SPEAKERS:
        return 'ambient', 'sound_effect'
    if speaker == '旁白' or segment_type == 'narration':
        return 'voice', 'narration'
    return 'voice', 'character'


def _normalize_segment(segment, index, old=None):
    """规整单段剧本，保留时间轴、素材引用和音色相关配置。"""
    old = old if isinstance(old, dict) else {}
    segment = segment if isinstance(segment, dict) else {'content': str(segment or '')}
    speaker = _normalize_segment_speaker(segment)
    track, segment_type = _segment_track_type(segment)

    normalized = {
        'id': segment.get('id') or old.get('id') or index + 1,
        'speaker': speaker,
        'character': speaker,
        'content': str(segment.get('content') or segment.get('text') or '').strip(),
        'type': segment_type,
        'track': track,
        'emotion': segment.get('emotion', old.get('emotion', 'neutral')),
        'speed': segment.get('speed', old.get('speed', 1.0)),
        'pause_after': segment.get('pause_after', old.get('pause_after', 0)),
    }
    for field in _TIME_FIELDS:
        if field in segment:
            normalized[field] = segment[field]
        elif old.get(field) is not None:
            normalized[field] = old[field]
    return normalized


def _normalize_manual_segments(segments, original_content):
    """把人工新建剧本的段落输入规整为剧本 segments 结构。"""
    normalized = []
    if isinstance(segments, list):
        for index, segment in enumerate(segments):
            if isinstance(segment, str):
                content = segment.strip()
                speaker = '旁白'
            elif isinstance(segment, dict):
                content = str(segment.get('content') or '').strip()
                speaker = _normalize_segment_speaker(segment)
            else:
                continue
            if not content:
                continue
            normalized.append(_normalize_segment({
                'speaker': speaker,
                'content': content,
                'emotion': segment.get('emotion', 'neutral') if isinstance(segment, dict) else 'neutral',
                'speed': segment.get('speed', 1.0) if isinstance(segment, dict) else 1.0,
            }, index))
    elif original_content:
        for index, raw_line in enumerate(str(original_content).splitlines()):
            line = raw_line.strip()
            if not line:
                continue
            speaker = '旁白'
            content = line
            colon_index = -1
            for separator in ('：', ':'):
                colon_index = line.find(separator)
                if 0 < colon_index <= 20:
                    break
            if colon_index > 0:
                speaker = line[:colon_index].strip() or '旁白'
                content = line[colon_index + 1:].strip()
            normalized.append(_normalize_segment({'speaker': speaker, 'content': content}, index))
    return normalized


@scripts_bp.route('/create', methods=['POST'])
@require_login
def create_script():
    """人工新建剧本：可建空白草稿，也可直接带入手工整理的段落。"""
    user = request.current_user

    data = request.get_json() or {}
    title = (data.get('title') or '未命名剧本').strip() or '未命名剧本'
    script_type = data.get('script_type', 'story')
    original_content = data.get('original_content') or ''
    segments = _normalize_manual_segments(data.get('segments'), original_content)

    script = Script(
        user_id=user.id,
        title=title,
        script_type=script_type,
        original_content=original_content,
        script_content=json.dumps({'title': title, 'segments': segments}, ensure_ascii=False),
        status='draft'
    )
    db.session.add(script)
    db.session.commit()

    narrator = ScriptCharacter(
        script_id=script.id,
        character_name='旁白',
        character_type='narrator',
        sort_order=0
    )
    db.session.add(narrator)

    speakers = []
    for segment in segments:
        speaker = segment['speaker']
        if speaker != '旁白' and speaker not in speakers:
            speakers.append(speaker)
            db.session.add(ScriptCharacter(
                script_id=script.id,
                character_name=speaker,
                character_type='character',
                sort_order=len(speakers)
            ))

    db.session.commit()

    return json_ret(0, '剧本创建成功', data=script.to_dict())


@scripts_bp.route('/generate', methods=['POST'])
@require_login
def generate_script():
    """从文本生成剧本"""
    user = request.current_user
    
    data = request.get_json()
    
    text_media_id = data.get('text_media_id')
    script_type = data.get('script_type', 'story')
    custom_prompt = data.get('custom_prompt')
    temperature = data.get('temperature', 0.7)
    
    # 获取原始文本
    text_content = None
    original_text = None
    
    if text_media_id:
        text_media = TextMedia.query.filter_by(id=text_media_id, user_id=user.id).first()
        if not text_media:
            return json_ret(1, '文本素材不存在')
        text_content = text_media.content
        original_text = text_media
    else:
        text_content = data.get('text_content')
        if not text_content:
            return json_ret(3, '请提供文本内容')
    
    # 选择文本模型：指定 model_id 优先，其次该分类默认模型，最后走环境变量默认值
    cfg, err = resolve_model(user, 'text', data.get('model_id'))
    if err:
        return err

    generator_kwargs = {}
    if cfg:
        generator_kwargs = {
            'base_url': cfg.base_url,
            'api_key': cfg.api_key,
            'model': cfg.model_name,
        }
    generator = ScriptGenerator(**generator_kwargs)

    # 调用 LLM 生成剧本（先扣 token）
    from services import quota
    amount = quota.price('script')
    try:
        quota.consume(user, amount, '剧本生成', 'script')
    except quota.InsufficientBalance as exc:
        return json_ret(18, '本次需要 %d token，当前余额 %d' % (exc.need, exc.balance))

    result = generator.generate_script(
        text=text_content,
        script_type=script_type,
        custom_prompt=custom_prompt,
        temperature=temperature
    )

    if not result['success']:
        quota.refund(user, amount, '剧本生成失败退款', 'script')
        return json_ret(1, f"生成失败: {result.get('error')}")
    
    # 保存剧本
    script = Script(
        user_id=user.id,
        text_media_id=text_media_id,
        title=result['script'].get('title', '未命名剧本'),
        script_type=script_type,
        original_content=text_content,
        script_content=json.dumps(result['script'], ensure_ascii=False),
        ai_model=result.get('model'),
        status='draft'
    )
    db.session.add(script)
    db.session.commit()
    
    # 自动创建角色配置
    if result['script'].get('characters'):
        for i, char in enumerate(result['script']['characters']):
            character = ScriptCharacter(
                script_id=script.id,
                character_name=char.get('name', '角色'),
                character_type=char.get('type', 'narrator'),
                sort_order=i
            )
            db.session.add(character)
        db.session.commit()
    
    return json_ret(0, '剧本生成成功', data=script.to_dict())


@scripts_bp.route('/<int:script_id>', methods=['PUT'])
@require_login
def update_script(script_id):
    """更新剧本"""
    user = request.current_user
    
    script = Script.query.filter_by(id=script_id, user_id=user.id).first()
    if not script:
        return json_ret(1, '剧本不存在')
    
    data = request.get_json()
    
    if 'title' in data:
        script.title = data['title']
    if 'script_content' in data:
        incoming_content = data['script_content']
        existing_content = {}
        try:
            parsed = json.loads(script.script_content) if isinstance(script.script_content, str) else script.script_content
            if isinstance(parsed, dict):
                existing_content = parsed
        except (TypeError, ValueError):
            existing_content = {}

        if isinstance(incoming_content, dict):
            script_content = dict(existing_content)
            if 'title' in incoming_content:
                script_content['title'] = incoming_content['title']
            if 'segments' in incoming_content:
                script_content['segments'] = incoming_content['segments']
        else:
            script_content = incoming_content

        raw_segments = script_content.get('segments', []) if isinstance(script_content, dict) else []
        old_segments = existing_content.get('segments', []) if isinstance(existing_content, dict) else []
        segments = []
        for index, segment in enumerate(raw_segments):
            old_segment = old_segments[index] if isinstance(old_segments[index], dict) else {}
            normalized = _normalize_segment(segment, index, old_segment)
            if normalized['content']:
                segments.append(normalized)
        script_content['segments'] = segments
        script.script_content = json.dumps(script_content, ensure_ascii=False)

        existing_characters = {c.character_name: c for c in script.characters}
        speaker_order = 0
        for segment in segments:
            speaker = segment['speaker']
            if segment['track'] != 'voice':
                continue
            if speaker not in existing_characters:
                db.session.add(ScriptCharacter(
                    script_id=script.id,
                    character_name=speaker,
                    character_type='narrator' if speaker == '旁白' else 'character',
                    sort_order=speaker_order
                ))
                existing_characters[speaker] = True
            speaker_order += 1
    if 'status' in data:
        script.status = data['status']

    db.session.commit()
    
    return json_ret(0, '更新成功', data=script.to_dict())


@scripts_bp.route('/<int:script_id>', methods=['DELETE'])
@require_login
def delete_script(script_id):
    """删除剧本"""
    user = request.current_user
    
    script = Script.query.filter_by(id=script_id, user_id=user.id).first()
    if not script:
        return json_ret(1, '剧本不存在')
    
    db.session.delete(script)
    db.session.commit()
    
    return json_ret(0, '删除成功')


@scripts_bp.route('/<int:script_id>/regenerate', methods=['POST'])
@require_login
def regenerate_script(script_id):
    """重新生成剧本"""
    user = request.current_user
    
    script = Script.query.filter_by(id=script_id, user_id=user.id).first()
    if not script:
        return json_ret(1, '剧本不存在')
    
    data = request.get_json(silent=True) or {}
    feedback = data.get('feedback')

    cfg, err = resolve_model(user, 'text', data.get('model_id'))
    if err:
        return err
    generator_kwargs = {}
    if cfg:
        generator_kwargs = {
            'base_url': cfg.base_url,
            'api_key': cfg.api_key,
            'model': cfg.model_name,
        }

    from services import quota
    amount = quota.price('script')
    try:
        quota.consume(user, amount, '剧本重新生成', 'script', script_id)
    except quota.InsufficientBalance as exc:
        return json_ret(18, '本次需要 %d token，当前余额 %d' % (exc.need, exc.balance))

    generator = ScriptGenerator(**generator_kwargs)
    
    if feedback:
        result = generator.regenerate_script(
            text=script.original_content,
            script_type=script.script_type,
            previous_script=json.loads(script.script_content) if script.script_content else {},
            feedback=feedback
        )
    else:
        result = generator.generate_script(
            text=script.original_content,
            script_type=script.script_type
        )
    
    if not result['success']:
        quota.refund(user, amount, '剧本重新生成失败退款', 'script', script_id)
        return json_ret(1, f"生成失败: {result.get('error')}")
    
    script.script_content = json.dumps(result['script'], ensure_ascii=False)
    script.title = result['script'].get('title', script.title)
    script.ai_model = result.get('model')
    
    # 更新角色配置
    # 先删除旧角色
    ScriptCharacter.query.filter_by(script_id=script_id).delete()
    
    # 添加新角色
    if result['script'].get('characters'):
        for i, char in enumerate(result['script']['characters']):
            character = ScriptCharacter(
                script_id=script.id,
                character_name=char.get('name', '角色'),
                character_type=char.get('type', 'narrator'),
                sort_order=i
            )
            db.session.add(character)
    
    db.session.commit()
    
    return json_ret(0, '重新生成成功', data=script.to_dict())


# ==================== 角色管理 ====================

@scripts_bp.route('/<int:script_id>/characters', methods=['GET'])
@require_login
def list_characters(script_id):
    """获取剧本角色列表"""
    user = request.current_user
    
    script = Script.query.filter_by(id=script_id, user_id=user.id).first()
    if not script:
        return json_ret(1, '剧本不存在')
    
    characters = ScriptCharacter.query.filter_by(script_id=script_id).order_by(ScriptCharacter.sort_order).all()
    
    return json_ret(0, '获取成功', data=[c.to_dict() for c in characters])


@scripts_bp.route('/<int:script_id>/characters', methods=['POST'])
@require_login
def create_character(script_id):
    """创建新角色"""
    user = request.current_user
    
    script = Script.query.filter_by(id=script_id, user_id=user.id).first()
    if not script:
        return json_ret(1, '剧本不存在')
    
    data = request.get_json()
    
    name = data.get('character_name', '').strip()
    if not name:
        return json_ret(1, '角色名称不能为空')
    
    # 检查是否已存在同名角色
    existing = ScriptCharacter.query.filter_by(script_id=script_id, character_name=name).first()
    if existing:
        return json_ret(1, '该角色名称已存在')
    
    # 获取最大排序号
    max_order = db.session.query(db.func.max(ScriptCharacter.sort_order)).filter_by(script_id=script_id).scalar() or 0
    
    character = ScriptCharacter(
        script_id=script_id,
        character_name=name,
        character_type=data.get('character_type', 'character'),
        description=data.get('description', ''),
        voice_id=data.get('voice_id') or None,
        voice_name=data.get('voice_name') or '',
        voice_config=json.dumps(data.get('voice_config') or {}, ensure_ascii=False),
        sort_order=max_order + 1
    )
    if character.voice_id and not character.voice_name:
        voice = VoiceProfile.query.filter_by(voice_id=character.voice_id).first()
        if voice:
            character.voice_name = voice.name
    db.session.add(character)
    db.session.commit()
    
    return json_ret(0, '角色创建成功', data=character.to_dict())


@scripts_bp.route('/<int:script_id>/characters/<int:char_id>', methods=['PUT'])
@require_login
def update_character(script_id, char_id):
    """更新角色配置"""
    user = request.current_user
    
    character = ScriptCharacter.query.join(Script).filter(
        ScriptCharacter.id == char_id,
        Script.id == script_id,
        Script.user_id == user.id
    ).first()
    
    if not character:
        return json_ret(1, '角色不存在')
    
    data = request.get_json()
    
    # 更新角色名称
    if 'character_name' in data:
        new_name = data['character_name'].strip()
        if new_name:
            # 检查是否与其他角色重名
            existing = ScriptCharacter.query.filter_by(script_id=script_id, character_name=new_name).first()
            if existing and existing.id != char_id:
                return json_ret(1, '该角色名称已存在')
            character.character_name = new_name
    
    # 更新角色类型
    if 'character_type' in data:
        character.character_type = data['character_type']
    
    # 更新描述
    if 'description' in data:
        character.description = data['description']
    
    # 更新音色
    if 'voice_id' in data:
        character.voice_id = data['voice_id']
        # 获取音色名称
        voice = VoiceProfile.query.filter_by(voice_id=data['voice_id']).first()
        if voice:
            character.voice_name = voice.name
    
    if 'voice_config' in data:
        character.voice_config = json.dumps(data['voice_config'], ensure_ascii=False)
    
    db.session.commit()
    
    return json_ret(0, '更新成功', data=character.to_dict())


@scripts_bp.route('/<int:script_id>/characters/<int:char_id>', methods=['DELETE'])
@require_login
def delete_character(script_id, char_id):
    """删除角色"""
    user = request.current_user
    
    character = ScriptCharacter.query.join(Script).filter(
        ScriptCharacter.id == char_id,
        Script.id == script_id,
        Script.user_id == user.id
    ).first()
    
    if not character:
        return json_ret(1, '角色不存在')
    
    # 不允许删除旁白角色
    if character.character_name == '旁白':
        return json_ret(1, '旁白角色不能删除')
    
    db.session.delete(character)
    db.session.commit()

    return json_ret(0, '删除成功')


@scripts_bp.route('/<int:script_id>/segments/<int:segment_index>', methods=['PUT'])
@require_login
def update_script_segment(script_id, segment_index):
    """更新单段剧本的台词、素材引用与时间轴信息。"""
    user = request.current_user
    script = Script.query.filter_by(id=script_id, user_id=user.id).first()
    if not script:
        return json_ret(1, '剧本不存在')

    script_content = json.loads(script.script_content) if isinstance(script.script_content, str) else (script.script_content or {})
    if not isinstance(script_content, dict):
        script_content = {}
    segments = script_content.get('segments', [])
    if segment_index < 0 or segment_index >= len(segments):
        return json_ret(1, '段落不存在')

    data = request.get_json(silent=True) or {}
    allowed = {'speaker', 'character', 'content', 'text', 'type', 'track', 'emotion', 'speed', 'pause_after'} | set(_TIME_FIELDS)
    old_segment = segments[segment_index] if isinstance(segments[segment_index], dict) else {}
    merged = dict(old_segment)
    for key, value in data.items():
        if key in allowed:
            merged[key] = value

    normalized = _normalize_segment(merged, segment_index, old_segment)
    if not normalized['content']:
        return json_ret(1, '段落内容不能为空')
    segments[segment_index] = normalized
    script_content['segments'] = segments
    script.script_content = json.dumps(script_content, ensure_ascii=False)
    db.session.commit()

    return json_ret(0, '段落已保存', data=normalized)


# ==================== 音色库 ====================

@scripts_bp.route('/voices', methods=['GET'])
@require_login
def list_voices():
    """获取音色库列表"""
    user = request.current_user
    
    gender = request.args.get('gender')
    category = request.args.get('category')
    style = request.args.get('style')
    
    from sqlalchemy import or_
    query = VoiceProfile.query.filter(
        VoiceProfile.is_active == True,
        or_(VoiceProfile.user_id.is_(None), VoiceProfile.user_id == user.id)
    )

    if gender:
        query = query.filter_by(gender=gender)
    if category:
        query = query.filter_by(category=category)
    if style:
        query = query.filter_by(style=style)
    
    voices = query.order_by(VoiceProfile.is_system.desc(), VoiceProfile.name).all()

    return json_ret(0, '获取成功', data=[v.to_dict() for v in voices])


def _voice_body():
    return request.get_json(silent=True) or request.form.to_dict()


def _save_reference_audio(user_id: int, voice_id: str, file) -> str:
    original = secure_filename(file.filename or 'ref.wav')
    ext = original.rsplit('.', 1)[-1].lower() if '.' in original else 'wav'
    if ext not in {'wav', 'mp3', 'm4a', 'ogg', 'flac', 'webm'}:
        ext = 'wav'
    abs_dir = os.path.join(UPLOAD_FOLDER, 'voice_refs', str(user_id))
    os.makedirs(abs_dir, exist_ok=True)
    abs_path = os.path.join(abs_dir, f'{voice_id}.{ext}')
    file.save(abs_path)
    return os.path.join('uploads', 'voice_refs', str(user_id), f'{voice_id}.{ext}')


@scripts_bp.route('/voices/models', methods=['GET'])
@require_login
def list_voice_models():
    """本机 Qwen3-TTS 模型与 sidecar 状态。"""
    from services.qwen_tts import model_status
    return json_ret(0, '获取成功', data=model_status())


@scripts_bp.route('/voices/design', methods=['POST'])
@require_login
def create_design_voice():
    """通过文字描述创建 Qwen3-TTS Design 音色。"""
    user = request.current_user
    data = _voice_body()
    name = (data.get('name') or '').strip()
    description = (data.get('description') or '').strip()
    instruct = (data.get('instruct') or description).strip()
    if not name or not instruct:
        return json_ret(1, '请填写音色名称和音色描述（人设、年龄、语气、风格等）')

    emotion = (data.get('emotion') or 'neutral').strip() or 'neutral'
    try:
        strength = float(data.get('strength', 0.5))
    except (TypeError, ValueError):
        strength = 0.5
    strength = max(0.0, min(1.0, strength))
    try:
        speed = float(data.get('speed', 1.0))
    except (TypeError, ValueError):
        speed = 1.0

    from services.qwen_tts import MODEL_REGISTRY
    voice_id = f'qwen-design-{uuid.uuid4().hex[:10]}'
    config = {'speed': speed, 'pitch': 0, 'emotion': emotion, 'strength': strength}
    voice = VoiceProfile(
        user_id=user.id,
        voice_id=voice_id,
        name=name[:100],
        description=description or instruct,
        gender=(data.get('gender') or 'neutral').strip(),
        category='custom',
        style='custom',
        provider='qwen',
        tts_mode='design',
        model_name=MODEL_REGISTRY['design']['folder'],
        ref_audio_path='',
        ref_text='',
        instruct=instruct,
        emotion=emotion,
        strength=strength,
        languages=json.dumps([data.get('language') or 'zh-CN']),
        default_config=json.dumps(config),
        is_active=True,
        is_system=False,
    )
    db.session.add(voice)
    db.session.commit()
    return json_ret(0, '音色已创建', data=voice.to_dict())


@scripts_bp.route('/voices/clone', methods=['POST'])
@require_login
def create_clone_voice():
    """上传参考音频，创建 Qwen3-TTS Clone 音色。"""
    user = request.current_user
    data = request.form.to_dict()
    file = request.files.get('reference_audio') or request.files.get('file')
    if not file:
        return json_ret(1, '请上传参考音频文件')

    name = (data.get('name') or '').strip()
    description = (data.get('description') or '').strip()
    if not name:
        return json_ret(1, '请填写音色名称')

    emotion = (data.get('emotion') or 'neutral').strip() or 'neutral'
    try:
        strength = max(0.0, min(1.0, float(data.get('strength', 0.5))))
    except (TypeError, ValueError):
        strength = 0.5
    try:
        speed = float(data.get('speed', 1.0))
    except (TypeError, ValueError):
        speed = 1.0

    from services.qwen_tts import MODEL_REGISTRY
    voice_id = f'qwen-clone-{uuid.uuid4().hex[:10]}'
    ref_audio_path = _save_reference_audio(user.id, voice_id, file)
    config = {'speed': speed, 'pitch': 0, 'emotion': emotion, 'strength': strength}
    voice = VoiceProfile(
        user_id=user.id,
        voice_id=voice_id,
        name=name[:100],
        description=description or '参考音频克隆音色',
        gender=(data.get('gender') or 'neutral').strip(),
        category='custom',
        style='custom',
        provider='qwen',
        tts_mode='clone',
        model_name=MODEL_REGISTRY['clone']['folder'],
        ref_audio_path=ref_audio_path,
        ref_text=(data.get('ref_text') or '').strip(),
        instruct=(data.get('instruct') or '').strip(),
        emotion=emotion,
        strength=strength,
        languages=json.dumps([data.get('language') or 'zh-CN']),
        default_config=json.dumps(config),
        is_active=True,
        is_system=False,
    )
    db.session.add(voice)
    db.session.commit()
    return json_ret(0, '克隆音色已创建', data=voice.to_dict())


@scripts_bp.route('/voices/<voice_id>', methods=['DELETE'])
@require_login
def delete_voice(voice_id):
    user = request.current_user
    voice = VoiceProfile.query.filter_by(voice_id=voice_id).first()
    if not voice and str(voice_id).isdigit():
        voice = VoiceProfile.query.filter_by(id=int(voice_id)).first()
    if not voice:
        return json_ret(1, '音色不存在')
    if voice.is_system:
        return json_ret(1, '系统预设音色不能删除')
    if voice.user_id != user.id and not getattr(user, 'is_admin', False):
        return json_ret(1, '只能删除自己创建的音色')

    if voice.ref_audio_path:
        ref_abs = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', voice.ref_audio_path))
        try:
            if os.path.exists(ref_abs):
                os.remove(ref_abs)
        except OSError:
            pass

    db.session.delete(voice)
    db.session.commit()
    return json_ret(0, '音色已删除')


@scripts_bp.route('/voices/<voice_id>', methods=['GET'])
@require_login
def get_voice(voice_id):
    """获取音色详情"""
    user = request.current_user
    
    voice = VoiceProfile.query.filter_by(voice_id=voice_id, is_active=True).first()
    if not voice:
        return json_ret(1, '音色不存在')
    
    return json_ret(0, '获取成功', data=voice.to_dict())


@scripts_bp.route('/voices/init', methods=['POST'])
@require_login
def init_voices():
    """初始化音色库（管理员功能）"""
    user = request.current_user
    
    init_voice_profiles()
    
    return json_ret(0, '音色库初始化成功')


@scripts_bp.route('/voices/<voice_id>/preview', methods=['POST'])
@require_login
def preview_voice(voice_id):
    """试听音色 - 生成一段测试音频，支持情绪、强度、语速控制。"""
    user = request.current_user

    voice = VoiceProfile.query.filter_by(voice_id=voice_id, is_active=True).first()
    if not voice and str(voice_id).isdigit():
        voice = VoiceProfile.query.filter_by(id=int(voice_id), is_active=True).first()
    if not voice:
        return json_ret(1, '音色不存在')

    data = _voice_body()
    preview_text = (data.get('text') or '').strip() or '大家好，这是音色试听效果，希望您能喜欢这个声音。'
    emotion = (data.get('emotion') or voice.emotion or 'neutral').strip()
    try:
        strength = float(data.get('strength', voice.strength if voice.strength is not None else 0.5))
    except (TypeError, ValueError):
        strength = 0.5
    strength = max(0.0, min(1.0, strength))
    try:
        speed = float(data.get('speed', voice.default_config and json.loads(voice.default_config).get('speed', 1.0) or 1.0))
    except (TypeError, ValueError):
        speed = 1.0

    try:
        from services.tts_service import TTSService

        audio_cfg, _ = resolve_model(user, 'audio')
        audio_kwargs = {}
        if audio_cfg:
            audio_kwargs = {
                'provider': audio_cfg.provider,
                'base_url': audio_cfg.base_url,
                'api_key': audio_cfg.api_key,
                'model': audio_cfg.model_name,
                'voice': audio_cfg.extra_dict().get('voice'),
            }
        tts = TTSService(AudioGenerator(**audio_kwargs))

        _, _, audio_data = tts.synthesize_segment(
            text=preview_text,
            voice_id=voice.voice_id,
            emotion=emotion,
            speed=speed,
            strength=strength,
            voice_config=voice.to_dict(),
        )

        if audio_data:
            is_qwen = voice.provider == 'qwen'
            ext = 'wav' if is_qwen else 'mp3'
            content_type = 'audio/wav' if is_qwen else 'audio/mpeg'
            media = store_generated_media(
                user_id=user.id,
                data=audio_data,
                media_type='audio',
                title=f'音色试听 - {voice.name}',
                ext=ext,
                content_type=content_type,
                description=preview_text,
            )
            voice.sample_audio_url = media['file_url']
            voice.sample_media_id = media['id']
            db.session.commit()
            return json_ret(0, '生成成功', data={
                'audio_url': media['file_url'],
                'voice_name': voice.name,
                'sample_media_id': media['id'],
            })
        return json_ret(1, '生成失败')

    except Exception as e:
        return json_ret(1, str(e))


# ==================== 音频生成任务 ====================

@scripts_bp.route('/<int:script_id>/generate-audio', methods=['POST'])
@require_login
def generate_audio(script_id):
    """生成音频（简化版API）"""
    user = request.current_user
    
    script = Script.query.filter_by(id=script_id, user_id=user.id).first()
    if not script:
        return json_ret(1, '剧本不存在')
    
    # 检查角色是否都配置了音色
    characters = ScriptCharacter.query.filter_by(script_id=script_id).all()
    unconfigured = [c for c in characters if not c.voice_id]
    
    if unconfigured:
        return json_ret(1, f"以下角色尚未配置音色: {', '.join([c.character_name for c in unconfigured])}")
    
    # 创建任务
    task = AudioGenerationTask(
        user_id=user.id,
        script_id=script_id,
        output_format='mp3',
        status='pending',
        provider='tts'
    )
    db.session.add(task)
    
    # 更新剧本状态
    script.status = 'producing'
    db.session.commit()
    
    # 异步处理任务
    import threading
    thread = threading.Thread(target=_process_audio_generation, args=(task.id,))
    thread.daemon = True
    thread.start()
    
    return json_ret(0, '音频生成任务已创建', data=task.to_dict())


def _process_audio_generation(task_id):
    """异步处理音频生成任务"""
    from services.tts_service import TTSService
    from app import app as flask_app

    with flask_app.app_context():
        task = db.session.get(AudioGenerationTask, task_id)
        if not task:
            print(f'[TTS] 任务 {task_id} 不存在')
            return
        
        print(f'[TTS] 开始处理任务 {task_id}')
        
        # 更新状态
        task.status = 'processing'
        task.progress = 0
        db.session.commit()
        
        try:
            # 获取剧本
            script = task.script_ref
            if not script:
                raise Exception('剧本不存在')
            
            print(f'[TTS] 剧本: {script.title}')
            
            # 解析剧本内容
            script_content = json.loads(script.script_content) if isinstance(script.script_content, str) else script.script_content
            
            # 获取角色音色配置
            characters = ScriptCharacter.query.filter_by(script_id=script.id).all()
            character_voices = {c.character_name: c.voice_id for c in characters if c.voice_id}
            
            print(f'[TTS] 角色音色: {character_voices}')

            script_user = db.session.get(User, task.user_id)
            audio_cfg, _ = resolve_model(script_user, 'audio') if script_user else (None, None)
            audio_kwargs = {}
            if audio_cfg:
                audio_kwargs = {
                    'provider': audio_cfg.provider,
                    'base_url': audio_cfg.base_url,
                    'api_key': audio_cfg.api_key,
                    'model': audio_cfg.model_name,
                    'voice': audio_cfg.extra_dict().get('voice'),
                }

            # 调用统一音频供应商：OpenAI 兼容 TTS 或本机 edge-tts
            tts = TTSService(AudioGenerator(**audio_kwargs))
            
            def update_progress(current, total):
                task.progress = int(current / total * 100)
                db.session.commit()
                print(f'[TTS] 进度: {task.progress}%')
            
            result = tts.synthesize_script(
                script_content=script_content,
                character_voices=character_voices,
                output_format=task.output_format or 'mp3',
                on_progress=update_progress,
                oss_uploader=oss_uploader,
                user_id=task.user_id
            )
            
            if result['success'] and result.get('audio_data'):
                # 音频二进制落素材库：OSS 可用则上传，否则回退本地 uploads
                media = store_generated_media(
                    user_id=task.user_id,
                    data=result['audio_data'],
                    media_type='audio',
                    title=script.title,
                    ext=result.get('audio_format') or task.output_format or 'mp3',
                    content_type=result.get('content_type') or 'audio/mpeg',
                    description=f'剧本配音：{script.title}',
                )

                task.status = 'completed'
                task.progress = 100
                task.duration = int(result['duration'])
                task.completed_at = datetime.utcnow()
                task.output_url = media['file_url']
                task.output_media_id = media['id']
                task.provider = result.get('provider') or (audio_cfg.provider if audio_cfg else 'edge')

                # 按配音结果回填旁白/角色音轨的起止时间：结束点 = 开始点 + 音频时长。
                voice_cursor_ms = 0
                result_segments = result.get('segments', [])
                for segment in script_content.get('segments', []):
                    if segment.get('track') != 'voice':
                        continue
                    result_segment = next(
                        (item for item in result_segments if str(item.get('segment_id')) == str(segment.get('id'))),
                        None
                    )
                    duration_ms = int((result_segment.get('duration') or 0) * 1000) if result_segment else 0
                    start_ms = voice_cursor_ms
                    end_ms = start_ms + duration_ms
                    segment['start_ms'] = start_ms
                    segment['end_ms'] = end_ms
                    segment['duration_ms'] = duration_ms
                    segment['audio_media_id'] = media['id']
                    voice_cursor_ms = end_ms + int(segment.get('pause_after') or 0)
                script.script_content = json.dumps(script_content, ensure_ascii=False)

                script.status = 'completed'

                print(f'[TTS] 任务 {task_id} 完成: {media["file_url"]}')
            else:
                task.status = 'failed'
                task.error_message = result.get('error', '生成失败')
                print(f'[TTS] 任务 {task_id} 失败: {result.get("error")}')
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            task.status = 'failed'
            task.error_message = str(e)
            print(f'[TTS] 任务 {task_id} 异常: {e}')
        
        db.session.commit()


@scripts_bp.route('/audio-tasks', methods=['GET'])
@require_login
def list_audio_tasks():
    """获取音频任务列表"""
    user = request.current_user
    
    status = request.args.get('status')
    
    query = AudioGenerationTask.query.filter_by(user_id=user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    tasks = query.order_by(AudioGenerationTask.created_at.desc()).limit(50).all()
    
    return json_ret(0, '获取成功', data=[t.to_dict() for t in tasks])


@scripts_bp.route('/audio-tasks/<int:task_id>', methods=['GET'])
@require_login
def get_audio_task(task_id):
    """获取任务详情"""
    user = request.current_user
    
    task = AudioGenerationTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return json_ret(1, '任务不存在')
    
    return json_ret(0, '获取成功', data=task.to_dict())


@scripts_bp.route('/audio-tasks/<int:task_id>', methods=['DELETE'])
@require_login
def delete_audio_task(task_id):
    """删除任务"""
    user = request.current_user
    
    task = AudioGenerationTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return json_ret(1, '任务不存在')
    
    db.session.delete(task)
    db.session.commit()
    
    return json_ret(0, '删除成功')


@scripts_bp.route('/audio-tasks/<int:task_id>/process', methods=['POST'])
@require_login
def process_audio_task(task_id):
    """触发处理待处理或重试失败的任务"""
    user = request.current_user
    
    task = AudioGenerationTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return json_ret(1, '任务不存在')
    
    # 检查任务状态
    if task.status not in ['pending', 'failed']:
        return json_ret(1, f'任务当前状态为 {task.status}，无法处理')
    
    # 重置任务状态
    task.status = 'pending'
    task.progress = 0
    task.error_message = None
    db.session.commit()
    
    # 异步处理任务
    import threading
    thread = threading.Thread(target=_process_audio_generation, args=(task.id,))
    thread.daemon = True
    thread.start()
    
    return json_ret(0, '任务处理已启动', data=task.to_dict())


# ==================== 剧本类型 ====================

@scripts_bp.route('/types', methods=['GET'])
def get_script_types():
    """获取剧本类型列表"""
    return json_ret(0, '获取成功', data=[
        {'id': 'story', 'name': '故事剧本', 'description': '适合儿童故事、小说改编、原创故事等'},
        {'id': 'book_review', 'name': '书评广播', 'description': '适合书籍推荐、读书心得、文学评论等'},
        {'id': 'news', 'name': '新闻播报', 'description': '适合新闻资讯、行业动态、时事评论等'},
        {'id': 'knowledge', 'name': '知识讲解', 'description': '适合科普内容、课程讲解、技能分享等'}
    ])
