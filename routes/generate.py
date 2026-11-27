#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一生成路由 - 文案 / 图片 / 音频（视频预留）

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

from models import db, GenerationTask, Media, TextMedia
from routes.auth import get_current_user
from services import json_ret
from services.comfy_client import ComfyUIClient, ComfyUIError
from services.text_generator import TextGenerator
from services.audio_generator import AudioGenerator

generate_bp = Blueprint('generate', __name__)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: 默认工作流
DEFAULT_IMAGE_WORKFLOW = 'workflows/flux_txt2img.json'

IMAGE_CONTENT_TYPE = {'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'webp': 'image/webp'}


# ==================== 工具函数 ====================

def _resolve_path(path: str) -> str:
    return path if os.path.isabs(path) else os.path.join(PROJECT_ROOT, path)


def _image_workflow_path() -> str:
    return os.environ.get('COMFY_IMAGE_WORKFLOW') or DEFAULT_IMAGE_WORKFLOW


def _media_extra(kind: str, data: bytes):
    """计算图片宽高/音频时长等附加信息"""
    info = {}
    try:
        if kind == 'image':
            from PIL import Image
            with Image.open(io.BytesIO(data)) as img:
                info['width'], info['height'] = img.width, img.height
        elif kind == 'audio':
            import tempfile
            fd, tmp = tempfile.mkstemp(suffix='.mp3')
            os.close(fd)
            with open(tmp, 'wb') as f:
                f.write(data)
            try:
                from utils.oss import oss_uploader
                info.update({k: v for k, v in oss_uploader.get_media_info(tmp, 'audio').items() if v})
            finally:
                os.remove(tmp)
    except Exception:
        pass
    return info


def _store_media(user_id: int, data: bytes, media_type: str, title: str,
                 ext: str, content_type: str, description: str = None) -> dict:
    """把生成结果写入素材库；OSS 可用则上传云端，否则回退到本地 uploads 目录"""
    from utils.oss import oss_uploader

    info = _media_extra(media_type, data)
    ext = ext.lstrip('.').lower()

    media = Media(
        user_id=user_id,
        media_type=media_type,
        title=title[:200],
        description=description or '',
        file_size=len(data),
        file_ext=ext,
        duration=info.get('duration'),
        width=info.get('width'),
        height=info.get('height'),
        status='ready',
        source_type='ai',
    )

    if oss_uploader.enabled:
        oss_result = oss_uploader.upload_data(
            data=data,
            filename=f'gen_{int(time.time())}.{ext}',
            content_type=content_type
        )
        if oss_result.get('success'):
            media.oss_url = oss_result.get('url')
            media.oss_key = oss_result.get('key')
            if media_type == 'image':
                media.cover_url = oss_result.get('url')

    db.session.add(media)
    db.session.commit()

    # OSS 未启用或上传失败时，回退到本地 uploads 目录，供 /api/medias/<id>/file 读取
    if not media.oss_url:
        _save_local_file(user_id, media.id, media_type, ext, data)

    return media.to_dict()


def _save_local_file(user_id: int, media_id: int, media_type: str, ext: str, data: bytes):
    """把生成文件保存到本地 uploads 目录（OSS 不可用时的回退）"""
    from utils.oss import UPLOAD_FOLDER

    folder = os.path.join(UPLOAD_FOLDER, str(user_id), media_type)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, f'{media_id}.{ext}'), 'wb') as f:
        f.write(data)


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
def get_config():
    """返回各生成能力的可用状态"""
    user = get_current_user()
    if not user:
        return json_ret(13)

    comfy = ComfyUIClient()
    text_llm = TextGenerator()
    audio_tts = AudioGenerator()

    workflow_path = _image_workflow_path()
    comfy_ok = comfy.is_available()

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
            'provider': 'tts',
            'available': audio_tts.configured,
            'base_url': audio_tts.base_url,
            'voice': audio_tts.voice,
        },
        'video': {
            'provider': 'comfyui',
            'available': False,
            'message': '视频生成暂未接入',
        },
    })


# ==================== 文案生成 ====================

@generate_bp.route('/text', methods=['POST'])
def generate_text():
    """生成文案并保存到文本素材库"""
    user = get_current_user()
    if not user:
        return json_ret(13)

    data = request.get_json() or {}
    topic = (data.get('topic') or data.get('prompt') or '').strip()
    if not topic:
        return json_ret(3, '请提供主题或原始素材')

    variants = max(1, min(int(data.get('variants', 3)), 10))
    style = data.get('style', 'grass')
    platform = data.get('platform', '通用')
    extra = data.get('extra')
    save_to_library = data.get('save', True)

    generator = TextGenerator()
    result = generator.generate_copy(
        topic=topic,
        style=style,
        platform=platform,
        variants=variants,
        extra=extra,
        temperature=float(data.get('temperature', 0.8)),
        word_limit=int(data.get('word_limit', 300))
    )

    if not result['success']:
        return json_ret(1, f"生成失败: {result.get('error')}")

    medias = []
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
                source_type='ai'
            )
            db.session.add(text_media)
            medias.append(text_media)
        db.session.commit()

    return json_ret(0, '生成成功', data={
        'items': result['items'],
        'model': result.get('model'),
        'medias': [m.to_dict() for m in medias]
    })


# ==================== 图片生成 ====================

@generate_bp.route('/image', methods=['POST'])
def generate_image():
    """创建图片生成任务（异步执行）"""
    user = get_current_user()
    if not user:
        return json_ret(13)

    data = request.get_json() or {}
    prompt = (data.get('prompt') or '').strip()
    if not prompt:
        return json_ret(3, '请提供提示词')

    client = ComfyUIClient()
    if not client.is_available():
        return json_ret(1, f'ComfyUI 不可用，请检查 {client.base_url}')

    workflow_path = _image_workflow_path()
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

        try:
            params = json.loads(task.params) if task.params else {}
            client = ComfyUIClient()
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
        except Exception as e:
            import traceback
            traceback.print_exc()
            task.status = 'failed'
            task.error_message = f'{type(e).__name__}: {e}'
            db.session.commit()


# ==================== 音频生成 ====================

@generate_bp.route('/audio', methods=['POST'])
def generate_audio():
    """文本转语音并保存到素材库"""
    user = get_current_user()
    if not user:
        return json_ret(13)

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

    generator = AudioGenerator()
    if not generator.configured:
        return json_ret(1, '音频生成未配置，请设置 TTS_BASE_URL 指向本地 TTS 服务')

    result = generator.synthesize(
        text=text,
        voice=data.get('voice'),
        audio_format=audio_format,
        speed=float(data.get('speed', 1.0))
    )

    task = GenerationTask(
        user_id=user.id,
        task_type='audio',
        provider='tts',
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


# ==================== 任务管理 ====================

@generate_bp.route('/tasks', methods=['GET'])
def list_tasks():
    """生成任务列表"""
    user = get_current_user()
    if not user:
        return json_ret(13)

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
def get_task(task_id):
    """生成任务详情"""
    user = get_current_user()
    if not user:
        return json_ret(13)

    task = GenerationTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return json_ret(1, '任务不存在')

    return json_ret(0, '获取成功', data=task.to_dict())


@generate_bp.route('/tasks/<int:task_id>/retry', methods=['POST'])
def retry_task(task_id):
    """重试失败的图片生成任务"""
    user = get_current_user()
    if not user:
        return json_ret(13)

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
def delete_task(task_id):
    """删除生成任务记录"""
    user = get_current_user()
    if not user:
        return json_ret(13)

    task = GenerationTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return json_ret(1, '任务不存在')

    db.session.delete(task)
    db.session.commit()

    return json_ret(0, '删除成功')
