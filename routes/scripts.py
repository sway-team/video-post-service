#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
剧本管理路由
"""
import json
from datetime import datetime
from flask import Blueprint, request
from services import json_ret

from models import db, Script, ScriptCharacter, TextMedia, VoiceProfile, AudioGenerationTask, Media
from routes.auth import require_login, get_current_user
from services.script_generator import ScriptGenerator
from services.voice_profiles import init_voice_profiles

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
    
    return json_ret(0, '获取成功', data=script.to_dict())


@scripts_bp.route('/create', methods=['POST'])
@require_login
def create_script():
    """创建空白剧本"""
    user = request.current_user
    
    data = request.get_json() or {}
    
    # 创建空白剧本
    script = Script(
        user_id=user.id,
        title=data.get('title', '未命名剧本'),
        script_type=data.get('script_type', 'story'),
        original_content=data.get('original_content', ''),
        script_content=json.dumps({'title': data.get('title', '未命名剧本'), 'segments': []}, ensure_ascii=False),
        status='draft'
    )
    db.session.add(script)
    db.session.commit()
    
    # 创建默认旁白角色
    narrator = ScriptCharacter(
        script_id=script.id,
        character_name='旁白',
        character_type='narrator',
        sort_order=0
    )
    db.session.add(narrator)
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
    
    # 调用LLM生成剧本（先扣 token）
    from services import quota
    amount = quota.price('script')
    try:
        quota.consume(user, amount, '剧本生成', 'script')
    except quota.InsufficientBalance as exc:
        return json_ret(18, '本次需要 %d token，当前余额 %d' % (exc.need, exc.balance))

    generator = ScriptGenerator()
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
        script.script_content = json.dumps(data['script_content'], ensure_ascii=False)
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
    
    data = request.get_json()
    feedback = data.get('feedback')

    from services import quota
    amount = quota.price('script')
    try:
        quota.consume(user, amount, '剧本重新生成', 'script', script_id)
    except quota.InsufficientBalance as exc:
        return json_ret(18, '本次需要 %d token，当前余额 %d' % (exc.need, exc.balance))

    generator = ScriptGenerator()
    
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
        sort_order=max_order + 1
    )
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


# ==================== 音色库 ====================

@scripts_bp.route('/voices', methods=['GET'])
@require_login
def list_voices():
    """获取音色库列表"""
    user = request.current_user
    
    gender = request.args.get('gender')
    category = request.args.get('category')
    style = request.args.get('style')
    
    query = VoiceProfile.query.filter_by(is_active=True)
    
    if gender:
        query = query.filter_by(gender=gender)
    if category:
        query = query.filter_by(category=category)
    if style:
        query = query.filter_by(style=style)
    
    voices = query.order_by(VoiceProfile.is_system.desc(), VoiceProfile.name).all()
    
    return json_ret(0, '获取成功', data=[v.to_dict() for v in voices])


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
    """试听音色 - 生成一段测试音频"""
    user = request.current_user
    
    voice = VoiceProfile.query.filter_by(voice_id=voice_id, is_active=True).first()
    if not voice:
        return json_ret(1, '音色不存在')
    
    # 试听文本
    preview_text = "大家好，这是音色试听效果，希望您能喜欢这个声音。"
    
    try:
        from services.tts_service import TTSService
        tts = TTSService()
        
        # 直接使用voice_id作为speaker（现在voice_id就是SDK的speaker ID）
        audio_url, audio_size, audio_data = tts.synthesize_segment(
            text=preview_text,
            voice_id=voice_id,  # 直接传入，synthesize_segment会处理
            emotion='neutral',
            speed=1.0
        )
        
        if audio_url:
            return json_ret(0, '生成成功', data={
                'audio_url': audio_url,
                'voice_name': voice.name
            })
        else:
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
    from utils.oss import oss_uploader
    from app import app as flask_app
    
    with flask_app.app_context():
        # 在子线程中重新初始化 OSS
        oss_uploader.init_app(flask_app)
        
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
            
            # 调用TTS服务
            tts = TTSService()
            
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
            
            if result['success']:
                # 更新任务状态
                task.status = 'completed'
                task.progress = 100
                task.duration = int(result['duration'])
                task.completed_at = datetime.utcnow()
                
                # 存储结果
                if result.get('audio_url'):
                    task.output_url = result['audio_url']
                
                # 创建音频记录，保存到音频库
                if result.get('audio_url'):
                    audio_media = Media(
                        user_id=task.user_id,
                        media_type='audio',
                        title=script.title,
                        oss_url=result['audio_url'],  # 使用 oss_url 字段
                        file_size=result.get('audio_size', 0),
                        duration=int(result['duration']),
                        file_ext=task.output_format or 'mp3',
                        mime_type='audio/mpeg',
                        oss_key=result.get('oss_key'),
                        status='ready'
                    )
                    db.session.add(audio_media)
                
                # 更新剧本状态
                script.status = 'completed'
                
                print(f'[TTS] 任务 {task_id} 完成: {result.get("audio_url")}')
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
