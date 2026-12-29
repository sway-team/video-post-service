#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一生成路由 - 文案 / 图片 / 音频 / 网页模板视频

统一入口：
    POST /api/generate/text    文案生成（同步）
    POST /api/generate/image   图片生成（异步任务）
    POST /api/generate/audio   音频生成（同步）
    GET  /api/generate/tasks   生成任务列表
    GET  /api/generate/config  生成能力探测
"""
import io
import json
import os
import random
import threading
import time
from datetime import datetime

from flask import Blueprint, request

from models import db, GenerationTask, Media, TextMedia, ModelConfig, Script
from routes.auth import require_login, get_current_user
from services import json_ret
from services import quota
from services.comfy_client import ComfyUIClient, ComfyUIError
from services.text_generator import TextGenerator
from services.audio_generator import AudioGenerator
from services.model_choice import resolve_model as _resolve_model
from services.video_template import build_project, render_preview_html
from services.media_store import (
    store_generated_media as _store_media,
    media_extra as _media_extra,
    save_local_file as _save_local_file,
)

generate_bp = Blueprint('generate', __name__)


def _charge(user, kind, units=1, reason='', ref_type=None, ref_id=None):
    """按能力类型扣 token。返回 (amount, error_response)，二者只有一个非 None。"""
    amount = quota.price(kind, units)
    try:
        quota.consume(user, amount, reason or ('%s 生成' % kind), ref_type or kind, ref_id)
    except quota.InsufficientBalance as exc:
        return None, json_ret(18, '本次需要 %d token，当前余额 %d' % (exc.need, exc.balance))
    return amount, None


def _refund_generation(task, kind, units=1, reason='生成失败，已退回 token'):
    """异步任务失败时把预扣的额度退回去"""
    from models import User
    user = db.session.get(User, task.user_id)
    if user:
        quota.refund(user, quota.price(kind, units), reason, kind, task.id)


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: 默认工作流
DEFAULT_IMAGE_WORKFLOW = 'workflows/flux_txt2img.json'

IMAGE_CONTENT_TYPE = {'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'webp': 'image/webp'}


# ==================== 工具函数 ====================

def _resolve_path(path: str) -> str:
    return path if os.path.isabs(path) else os.path.join(PROJECT_ROOT, path)


def _image_workflow_path() -> str:
    return os.environ.get('COMFY_IMAGE_WORKFLOW') or DEFAULT_IMAGE_WORKFLOW


def _progress_callback(task_id: int):
    """构造写入任务进度的回调"""
    def callback(value: int, total: int):
        if not total:
            return
        task = db.session.get(GenerationTask, task_id)
        if not task:
            return
        percent = int(value / total * 100)
        if percent != task.progress:
            task.progress = percent
            db.session.commit()
    return callback


# ==================== 能力探测 ====================

@generate_bp.route('/config', methods=['GET'])
@require_login
def get_config():
    """返回各生成能力的可用状态，以及用户已配置的模型"""
    user = request.current_user

    text_cfg, _ = _resolve_model(user, 'text')
    audio_cfg, _ = _resolve_model(user, 'audio')
    video_cfg, _ = _resolve_model(user, 'video')

    comfy = ComfyUIClient()
    text_llm = TextGenerator(
        base_url=text_cfg.base_url if text_cfg else None,
        api_key=text_cfg.api_key if text_cfg else None,
        model=text_cfg.model_name if text_cfg else None,
    )
    audio_tts = AudioGenerator(
        provider=audio_cfg.provider if audio_cfg else None,
        base_url=audio_cfg.base_url if audio_cfg else None,
        api_key=audio_cfg.api_key if audio_cfg else None,
        model=audio_cfg.model_name if audio_cfg else None,
        voice=(audio_cfg.extra_dict().get('voice') if audio_cfg else None),
    )

    workflow_path = _image_workflow_path()
    comfy_ok = comfy.is_available()

    models = {}
    for category in ('text', 'image', 'audio', 'video'):
        models[category] = [
            {'id': m.id, 'name': m.name, 'provider': m.provider, 'model_name': m.model_name,
             'is_default': m.is_default}
            for m in ModelConfig.query.filter_by(user_id=user.id, category=category, enabled=True)
            .order_by(ModelConfig.is_default.desc(), ModelConfig.sort_order, ModelConfig.id).all()
        ]

    return json_ret(0, '获取成功', data={
        'text': {
            'provider': 'llm',
            'available': text_llm.is_available(),
            'base_url': text_llm.base_url,
            'model': text_llm.model,
            'styles': [{'key': k, 'desc': v} for k, v in TextGenerator.STYLES.items()],
        },
        'image': {
            'provider': 'comfyui',
            'available': comfy_ok and os.path.isfile(_resolve_path(workflow_path)),
            'base_url': comfy.base_url,
            'workflow': workflow_path,
        },
        'audio': {
            'provider': audio_tts.provider,
            'available': audio_tts.configured,
            'base_url': audio_tts.base_url,
            'voice': audio_tts.voice,
        },
        'video': {
            'provider': (video_cfg.provider if video_cfg else 'webtemplate'),
            'available': True,
            'model': (video_cfg.model_name if video_cfg else 'canvas-basic'),
            'message': '网页模板 Canvas 动画预览；MP4 渲染后续接入',
        },
        'models': models,
    })


# ==================== 文案生成 ====================

@generate_bp.route('/text', methods=['POST'])
@require_login
def generate_text():
    """生成文案并保存到文本素材库"""
    user = request.current_user

    data = request.get_json() or {}
    topic = (data.get('topic') or data.get('prompt') or '').strip()
    if not topic:
        return json_ret(3, '请提供主题或原始素材')

    variants = max(1, min(int(data.get('variants', 1)), 10))
    try:
        word_limit = int(data.get('word_limit', 300))
    except (TypeError, ValueError):
        word_limit = 300
    word_limit = max(1, word_limit)  # 只是提示词里的目标篇幅，不做上限限制
    style = data.get('style', 'grass')
    platform = data.get('platform', '通用')
    extra = data.get('extra')
    save_to_library = data.get('save', True)

    cfg, err = _resolve_model(user, 'text', data.get('model_id'))
    if err:
        return err

    amount, err = _charge(user, 'text', variants, '文案生成（%d 篇）' % variants)
    if err:
        return err

    if cfg:
        generator = TextGenerator(base_url=cfg.base_url, api_key=cfg.api_key, model=cfg.model_name)
    else:
        generator = TextGenerator()
    result = generator.generate_copy(
        topic=topic,
        style=style,
        platform=platform,
        variants=variants,
        extra=extra,
        temperature=float(data.get('temperature', 0.8)),
        word_limit=word_limit
    )

    if not result['success']:
        quota.refund(user, amount, '文案生成失败退款', 'text')
        return json_ret(1, f"生成失败: {result.get('error')}")

    medias = []
    ai_reasoning = result.get('reasoning') or ''
    ai_prompt = topic if not extra else f'{topic}\n额外要求：{extra}'
    ai_meta = json.dumps({
        'topic': topic,
        'extra': extra,
        'style': style,
        'platform': platform,
        'word_limit': word_limit,
        'model_id': data.get('model_id'),
        'model_name': result.get('model'),
    }, ensure_ascii=False)
    if save_to_library:
        for item in result['items']:
            text_media = TextMedia(
                user_id=user.id,
                title=item['title'] or topic[:20],
                content=item['content'],
                content_type='plain',
                tags=json.dumps(item['tags'], ensure_ascii=False),
                word_count=len(item['content']),
                status='draft',
                source_type='ai',
                ai_prompt=ai_prompt,
                ai_reasoning=ai_reasoning,
                ai_meta=ai_meta,
            )
            db.session.add(text_media)
            medias.append(text_media)
        db.session.commit()

    return json_ret(0, '生成成功', data={
        'items': result['items'],
        'model': result.get('model'),
        'ai_prompt': ai_prompt,
        'ai_reasoning': ai_reasoning,
        'ai_meta': json.loads(ai_meta),
        'medias': [m.to_dict() for m in medias]
    })


# ==================== 图片生成 ====================

@generate_bp.route('/image', methods=['POST'])
@require_login
def generate_image():
    """创建图片生成任务（异步执行）"""
    user = request.current_user

    data = request.get_json() or {}
    prompt = (data.get('prompt') or '').strip()
    if not prompt:
        return json_ret(3, '请提供提示词')

    cfg, err = _resolve_model(user, 'image', data.get('model_id'))
    if err:
        return err

    client = ComfyUIClient(base_url=cfg.base_url if cfg else None, timeout=None)
    if not client.is_available():
        return json_ret(1, f'ComfyUI 不可用，请检查 {client.base_url}')

    workflow_path = _image_workflow_path()
    if cfg:
        workflow_path = (cfg.extra_dict().get('workflow') or workflow_path)
    if not os.path.isfile(_resolve_path(workflow_path)):
        return json_ret(1, f'工作流文件不存在: {workflow_path}')

    params = {
        'prompt': prompt,
        'negative_prompt': data.get('negative_prompt', ''),
        'width': data.get('width', 1024),
        'height': data.get('height', 1024),
        'batch_size': max(1, min(int(data.get('batch_size', 1)), 8)),
        'steps': data.get('steps', 20),
        'cfg': data.get('cfg', 1.0),
        'guidance': data.get('guidance'),
        'seed': random.randint(1, 2 ** 53) if data.get('seed') in (None, -1) else int(data['seed']),
        'filename_prefix': f'videopost/{user.id}',
        'unet_name': data.get('unet_name'),
        'vae_name': data.get('vae_name'),
        'comfy_base_url': client.base_url,
    }

    task = GenerationTask(
        user_id=user.id,
        task_type='image',
        provider='comfyui',
        title=data.get('title') or prompt[:30],
        status='pending',
        progress=0,
        params=json.dumps(params, ensure_ascii=False)
    )

    # 扣费放在建任务之前：余额不足直接拒绝，不会留下空任务
    amount, err = _charge(user, 'image', params['batch_size'], '图片生成（%d 张）' % params['batch_size'])
    if err:
        return err

    db.session.add(task)
    db.session.commit()

    thread = threading.Thread(target=_run_comfy_task, args=(task.id, _resolve_path(workflow_path)))
    thread.daemon = True
    thread.start()

    return json_ret(0, '图片生成任务已创建', data=task.to_dict())


def _run_comfy_task(task_id: int, workflow_path: str):
    """线程内执行 ComfyUI 工作流并落库"""
    from app import app as flask_app

    with flask_app.app_context():
        from utils.oss import oss_uploader
        oss_uploader.init_app(flask_app)

        task = db.session.get(GenerationTask, task_id)
        if not task:
            return

        task.status = 'processing'
        task.progress = 0
        db.session.commit()

        units = 1
        try:
            params = json.loads(task.params) if task.params else {}
            units = max(1, int(params.get('batch_size', 1)))
            client = ComfyUIClient(base_url=params.get('comfy_base_url'))
            template = client.load_workflow(workflow_path)
            workflow = client.build_workflow(template, params)

            outputs = client.run_workflow(workflow, on_progress=_progress_callback(task_id))

            media_ids = []
            urls = []
            for output in outputs:
                data = output['data']
                ext = os.path.splitext(output['filename'])[1].lstrip('.') or 'png'
                media = _store_media(
                    user_id=task.user_id,
                    data=data,
                    media_type='image',
                    title=task.title or 'AI 图片',
                    ext=ext,
                    content_type=IMAGE_CONTENT_TYPE.get(ext.lower(), 'image/png'),
                    description=params.get('prompt', '')
                )
                media_ids.append(media['id'])
                urls.append(media.get('file_url'))

            task.status = 'completed'
            task.progress = 100
            task.completed_at = datetime.utcnow()
            task.external_id = outputs[0].get('prompt_id')
            task.output_media_id = media_ids[0] if media_ids else None
            task.output_url = urls[0] if urls else None
            task.result = json.dumps({'media_ids': media_ids, 'urls': urls}, ensure_ascii=False)
            db.session.commit()

        except ComfyUIError as e:
            task.status = 'failed'
            task.error_message = str(e)
            db.session.commit()
            _refund_generation(task, 'image', units)
        except Exception as e:
            import traceback
            traceback.print_exc()
            task.status = 'failed'
            task.error_message = f'{type(e).__name__}: {e}'
            db.session.commit()
            _refund_generation(task, 'image', units)


# ==================== 音频生成 ====================

@generate_bp.route('/audio', methods=['POST'])
@require_login
def generate_audio():
    """文本转语音并保存到素材库"""
    user = request.current_user

    data = request.get_json() or {}
    text = (data.get('text') or '').strip()
    if not text:
        return json_ret(3, '请提供文本内容')

    audio_format = data.get('format', 'mp3')
    audio_params = {
        'text': text[:500],
        'voice': data.get('voice'),
        'format': audio_format,
        'speed': data.get('speed', 1.0),
    }

    cfg, err = _resolve_model(user, 'audio', data.get('model_id'))
    if err:
        return err

    if cfg:
        generator = AudioGenerator(
            provider=cfg.provider,
            base_url=cfg.base_url, api_key=cfg.api_key,
            model=cfg.model_name, voice=(cfg.extra_dict().get('voice') or None))
    else:
        generator = AudioGenerator()
    if not generator.configured:
        return json_ret(1, '音频生成未配置，请到设置页添加音频模型，或设置 TTS_BASE_URL')

    # 音频按每 100 字计价
    units = max(1, (len(text) + 99) // 100)
    amount, err = _charge(user, 'audio', units, '音频合成（%d 字）' % len(text))
    if err:
        return err

    result = generator.synthesize(
        text=text,
        voice=data.get('voice'),
        audio_format=audio_format,
        speed=float(data.get('speed', 1.0))
    )

    task = GenerationTask(
        user_id=user.id,
        task_type='audio',
        provider=generator.provider,
        title=data.get('title') or text[:30],
        status='processing',
        progress=0,
        params=json.dumps(audio_params, ensure_ascii=False)
    )
    db.session.add(task)

    if not result['success']:
        task.status = 'failed'
        task.error_message = result.get('error')
        db.session.commit()
        quota.refund(user, amount, '音频合成失败退款', 'audio', task.id)
        return json_ret(1, f"生成失败: {result.get('error')}")

    media = _store_media(
        user_id=user.id,
        data=result['data'],
        media_type='audio',
        title=task.title,
        ext=audio_format,
        content_type=result.get('content_type', 'audio/mpeg'),
        description=text[:200]
    )

    task.status = 'completed'
    task.progress = 100
    task.completed_at = datetime.utcnow()
    task.output_media_id = media['id']
    task.output_url = media.get('file_url')
    task.result = json.dumps({'media_ids': [media['id']], 'urls': [media.get('file_url')]}, ensure_ascii=False)
    db.session.commit()

    return json_ret(0, '生成成功', data={'task': task.to_dict(), 'media': media})


# ==================== 网页模板视频 ====================

@generate_bp.route('/video', methods=['POST'])
@require_login
def generate_video():
    """基于剧本或文本生成网页模板 Canvas 动画工程，暂不导出 MP4。"""
    user = request.current_user
    data = request.get_json() or {}

    script_id = data.get('script_id')
    title = (data.get('title') or '').strip()
    script_content = None

    if script_id:
        script = Script.query.filter_by(id=script_id, user_id=user.id).first()
        if not script:
            return json_ret(19, '剧本不存在或无权访问')
        script_content = json.loads(script.script_content) if isinstance(script.script_content, str) else script.script_content
        title = title or script.title
    else:
        text = (data.get('text') or data.get('topic') or '').strip()
        if not text:
            return json_ret(3, '请提供剧本 ID，或直接提供视频文本')
        title = title or text[:30]
        script_content = {
            'title': title,
            'segments': [{
                'type': 'narration',
                'character': '旁白',
                'content': text,
                'emotion': 'neutral',
                'speed': 1.0,
            }]
        }

    cfg, err = _resolve_model(user, 'video', data.get('model_id'))
    if err:
        return err

    template = data.get('template') or (cfg.model_name if cfg else 'canvas-basic')
    extra = data.get('extra') or (cfg.extra_dict() if cfg else {}) or {}
    audio_media_id = data.get('audio_media_id')
    image_media_ids = data.get('image_media_ids') or []

    amount, err = _charge(user, 'video', 1, '网页模板动画视频')
    if err:
        return err

    task = GenerationTask(
        user_id=user.id,
        task_type='video',
        provider=cfg.provider if cfg else 'webtemplate',
        title=title,
        status='processing',
        progress=0,
        params=json.dumps({
            'script_id': script_id,
            'template': template,
            'audio_media_id': audio_media_id,
            'image_media_ids': image_media_ids,
            'extra': extra,
        }, ensure_ascii=False)
    )
    db.session.add(task)
    db.session.commit()

    try:
        project = build_project(
            script_content=script_content,
            title=title,
            template=template,
            extra=extra,
            audio_media_id=audio_media_id,
            image_media_ids=image_media_ids,
        )
        preview_url = f'/api/generate/video/{task.id}/preview'

        task.status = 'completed'
        task.progress = 100
        task.completed_at = datetime.utcnow()
        task.output_url = preview_url
        task.result = json.dumps({
            'project': project,
            'preview_url': preview_url,
            'scene_count': len(project['scenes']),
        }, ensure_ascii=False)
        db.session.commit()
    except Exception as e:
        import traceback
        traceback.print_exc()
        task.status = 'failed'
        task.error_message = f'{type(e).__name__}: {e}'
        db.session.commit()
        quota.refund(user, amount, '视频动画生成失败退款', 'video', task.id)
        return json_ret(1, f'生成失败: {e}')

    return json_ret(0, '视频动画工程已生成', data={
        'task': task.to_dict(),
        'preview_url': preview_url,
        'project': project,
    })


@generate_bp.route('/video/<int:task_id>/preview', methods=['GET'])
@require_login
def video_preview(task_id):
    """返回单个视频动画任务的 Canvas 预览页面。"""
    task = GenerationTask.query.filter_by(id=task_id, user_id=request.current_user.id).first()
    if not task:
        return json_ret(19, '视频任务不存在或无权访问')

    result = {}
    if task.result:
        try:
            result = json.loads(task.result)
        except json.JSONDecodeError:
            result = {}
    project = result.get('project') or {
        'title': task.title,
        'canvas': {'width': 1080, 'height': 1920, 'fps': 30, 'background': '#101827', 'accent': '#7dd3fc'},
        'scenes': [],
    }
    return render_preview_html(project)


# ==================== 任务管理 ====================

@generate_bp.route('/tasks', methods=['GET'])
@require_login
def list_tasks():
    """生成任务列表"""
    user = request.current_user

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    task_type = request.args.get('task_type')
    status = request.args.get('status')

    query = GenerationTask.query.filter_by(user_id=user.id)
    if task_type:
        query = query.filter_by(task_type=task_type)
    if status:
        query = query.filter_by(status=status)

    query = query.order_by(GenerationTask.created_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return json_ret(0, '获取成功',
        data=[t.to_dict() for t in pagination.items],
        p=page,
        size=per_page,
        total=pagination.total
    )


@generate_bp.route('/tasks/<int:task_id>', methods=['GET'])
@require_login
def get_task(task_id):
    """生成任务详情"""
    user = request.current_user

    task = GenerationTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return json_ret(1, '任务不存在')

    return json_ret(0, '获取成功', data=task.to_dict())


@generate_bp.route('/tasks/<int:task_id>/retry', methods=['POST'])
@require_login
def retry_task(task_id):
    """重试失败的图片生成任务"""
    user = request.current_user

    task = GenerationTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return json_ret(1, '任务不存在')

    if task.task_type != 'image':
        return json_ret(1, '仅支持重试图片生成任务')

    if task.status not in ('pending', 'failed'):
        return json_ret(1, f'任务当前状态为 {task.status}，无法重试')

    task.status = 'pending'
    task.progress = 0
    task.error_message = None
    task.external_id = None
    db.session.commit()

    thread = threading.Thread(target=_run_comfy_task, args=(task.id, _resolve_path(_image_workflow_path())))
    thread.daemon = True
    thread.start()

    return json_ret(0, '任务已重新提交', data=task.to_dict())


@generate_bp.route('/tasks/<int:task_id>', methods=['DELETE'])
@require_login
def delete_task(task_id):
    """删除生成任务记录"""
    user = request.current_user

    task = GenerationTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return json_ret(1, '任务不存在')

    db.session.delete(task)
    db.session.commit()

    return json_ret(0, '删除成功')
