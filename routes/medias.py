#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多媒体素材管理路由 - 支持视频、图片、音频

- list / get / create / update / delete、文件夹 CRUD 走通用 CRUDBlueprint
- 上传、文件读取、批量删除、移动、统计保留专用实现（涉及 OSS 与文件系统）
"""
import glob
import os

from flask import redirect, request, send_file

from models import db, Media, MediaFolder
from routes.auth import require_login
from services import json_ret
from utils import dump_json_list
from utils.crud import CRUDAbort, CRUDBlueprint
from utils.oss import UPLOAD_FOLDER, oss_uploader

# 多媒体类型配置（视频、图片、音频）
MEDIA_CONFIGS = {
    'video': {
        'ext': {'mp4', 'mov', 'avi', 'mkv', 'flv', 'wmv', 'webm'},
        'max_size': 500 * 1024 * 1024  # 500MB
    },
    'image': {
        'ext': {'jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp', 'svg'},
        'max_size': 20 * 1024 * 1024  # 20MB
    },
    'audio': {
        'ext': {'mp3', 'wav', 'ogg', 'aac', 'flac', 'm4a'},
        'max_size': 100 * 1024 * 1024  # 100MB
    }
}


def get_media_type(ext):
    """根据文件扩展名判断素材类型"""
    for media_type, config in MEDIA_CONFIGS.items():
        if ext in config['ext']:
            return media_type
    return None


def _remove_oss_assets(media):
    """删除素材在 OSS 上的原文件与封面"""
    if not oss_uploader.enabled:
        return
    if media.oss_key:
        oss_uploader.delete_file(media.oss_key)
    if media.cover_url:
        cover_key = media.cover_url.split('/')[-1]
        oss_uploader.delete_file(f'covers/{cover_key}')




# ==================== 素材 CRUD ====================

medias_bp = CRUDBlueprint(
    'medias', __name__,
    model=Media,
    search_fields=['title', 'description'],
    filter_fields=['media_type', 'status'],
    int_filter_fields=['folder_id'],
    required_fields=['title'],
    default_values={'media_type': 'video', 'status': 'draft', 'description': ''},
    order_by=Media.created_at.desc(),
)


@medias_bp.hook('before_create')
def _validate_media_type(data, user):
    media_type = data.get('media_type') or 'video'
    if media_type not in MEDIA_CONFIGS:
        raise CRUDAbort(1, '不支持的素材类型')
    dump_json_list(data)
    return data


@medias_bp.hook('before_update')
def _prepare_media_update(data, record, user):
    return dump_json_list(data)


@medias_bp.hook('before_delete')
def _cleanup_media_files(record, user):
    _remove_oss_assets(record)
    return True


# ==================== 素材文件读取 ====================

@medias_bp.route('/<int:media_id>/file', methods=['GET'])
@require_login
def get_media_file(media_id):
    """获取素材文件 - OSS 文件直接重定向，本地文件回退读取"""
    media = Media.query.filter_by(id=media_id, user_id=request.current_user.id).first()
    if not media:
        return json_ret(1, '素材不存在')

    if media.oss_url:
        return redirect(media.oss_url)

    # 本地回退：uploads/<user_id>/<media_type>/<media_id>.<ext>
    pattern = os.path.join(UPLOAD_FOLDER, str(media.user_id), media.media_type, f'{media.id}.*')
    matches = glob.glob(pattern)
    if matches:
        return send_file(matches[0], mimetype=media.get_mime_map(media.file_ext))
    return json_ret(1, '文件不存在')


# ==================== 文件上传 ====================

@medias_bp.route('/upload', methods=['POST'])
@require_login
def upload_media():
    """上传素材文件"""
    user = request.current_user

    if 'file' not in request.files:
        return json_ret(3, '没有上传文件')

    file = request.files['file']
    if file.filename == '':
        return json_ret(3, '没有选择文件')

    parts = file.filename.rsplit('.', 1)
    if len(parts) != 2:
        return json_ret(1, '不支持的文件格式')
    title = parts[0].replace('.', '_')
    ext = parts[1].lower()

    media_type = get_media_type(ext)
    if not media_type:
        return json_ret(1, '不支持的文件格式')

    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)

    max_size = MEDIA_CONFIGS[media_type]['max_size']
    if file_size > max_size:
        if max_size >= 1024 * 1024:
            size_str = f"{max_size / (1024 * 1024):.0f}MB"
        else:
            size_str = f"{max_size / 1024:.0f}KB"
        return json_ret(1, f'文件大小超过限制（最大{size_str}）')

    folder_id = request.form.get('folder_id') or None
    if folder_id:
        try:
            folder_id = int(folder_id)
        except (TypeError, ValueError):
            folder_id = None
    description = request.form.get('description', '')
    tags = request.form.get('tags', '[]')
    status = request.form.get('status', 'ready')

    if not oss_uploader.enabled:
        return json_ret(1, '上传失败: OSS 未配置')

    oss_result = oss_uploader.upload_with_thumbnail(file, user.id, media_type)
    if not oss_result or not oss_result.get('success'):
        return json_ret(1, f'上传失败:{oss_result}')

    media = Media(
        user_id=user.id,
        folder_id=folder_id,
        media_type=media_type,
        title=title,
        description=description,
        oss_url=oss_result.get('url'),
        oss_key=oss_result.get('key'),
        file_size=file_size,
        file_ext=ext,
        duration=oss_result.get('duration'),
        width=oss_result.get('width'),
        height=oss_result.get('height'),
        cover_url=oss_result.get('cover_url'),
        tags=tags,
        status=status
    )

    try:
        db.session.add(media)
        db.session.commit()
        return json_ret(0, '上传成功', media.to_dict())
    except Exception as exc:
        db.session.rollback()
        return json_ret(1, f'数据库保存失败: {exc}')


# ==================== 批量操作 ====================

@medias_bp.route('/batch-delete', methods=['POST'])
@require_login
def batch_delete():
    """批量删除素材"""
    media_ids = (request.get_json(silent=True) or {}).get('media_ids') or []
    if not media_ids:
        return json_ret(3, '请选择要删除的素材')

    records = Media.query.filter(
        Media.id.in_(media_ids), Media.user_id == request.current_user.id).all()
    for media in records:
        _remove_oss_assets(media)
        db.session.delete(media)
    db.session.commit()

    return json_ret(0, f'成功删除{len(records)}个素材', {'deleted_count': len(records)})


@medias_bp.route('/move', methods=['POST'])
@require_login
def move_medias():
    """移动素材到文件夹"""
    data = request.get_json(silent=True) or {}
    media_ids = data.get('media_ids') or []
    folder_id = data.get('folder_id')
    if not media_ids:
        return json_ret(3, '请选择要移动的素材')

    if folder_id:
        folder = MediaFolder.query.filter_by(
            id=folder_id, user_id=request.current_user.id).first()
        if not folder:
            return json_ret(1, '文件夹不存在')

    moved = Media.query.filter(
        Media.id.in_(media_ids), Media.user_id == request.current_user.id
    ).update({'folder_id': folder_id}, synchronize_session=False)
    db.session.commit()
    return json_ret(0, f'成功移动{moved}个素材', {'moved_count': moved})


# ==================== 素材文件夹 CRUD ====================

media_folders_bp = CRUDBlueprint(
    'media_folders', __name__,
    model=MediaFolder,
    url_prefix='/api/medias/folders',
    required_fields=['name'],
    list_mode='all',
    list_wrap_key='folders',
    order_by=MediaFolder.sort_order,
    default_values={'color': '#3b82f6', 'sort_order': 0},
)


@media_folders_bp.hook('after_list')
def _folder_list_payload(data, user):
    """前端除文件夹外还要总素材数"""
    data['totalCount'] = Media.query.filter_by(user_id=user.id).count()
    return data


@media_folders_bp.hook('before_delete')
def _release_folder_members(record, user):
    Media.query.filter_by(folder_id=record.id, user_id=user.id).update(
        {'folder_id': None}, synchronize_session=False)
    return True


# ==================== 统计 ====================

@medias_bp.route('/stats', methods=['GET'])
@require_login
def get_stats():
    """获取素材统计"""
    uid = request.current_user.id
    stats = {
        media_type: Media.query.filter_by(user_id=uid, media_type=media_type).count()
        for media_type in MEDIA_CONFIGS
    }
    stats['total'] = sum(stats.values())
    return json_ret(0, '获取成功', stats)

