#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多媒体素材管理路由 - 支持视频、图片、音频
"""
import os
import glob
import json
from datetime import datetime
from flask import Blueprint, request, current_app
from werkzeug.utils import secure_filename

from models import db, Media, MediaFolder, UploadSession
from routes.auth import get_current_user
from utils.oss import oss_uploader
from services import json_ret

medias_bp = Blueprint('medias', __name__)

# 多媒体类型配置（视频、图片、音频）
MEDIA_CONFIGS = {
    'video': {
        'ext': {'mp4', 'mov', 'avi', 'mkv', 'flv', 'wmv', 'webm'},
        'max_size': 500 * 1024 * 1024 # 500MB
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

# ==================== 素材列表和详情 ====================

@medias_bp.route('', methods=['GET'])
def list_medias():
    """获取素材列表"""
    user = get_current_user()

    if not user:
        return json_ret(0, '获取成功', [])

    p = request.args.get('p', 1, type=int)
    size = request.args.get('size', 20, type=int)
    media_type = request.args.get('media_type')
    status = request.args.get('status')
    keyword = request.args.get('keyword') or request.args.get('search')
    folder_id = request.args.get('folder_id', type=int)

    query = Media.query.filter_by(user_id=user.id)

    if media_type:
        query = query.filter_by(media_type=media_type)
    if status:
        query = query.filter_by(status=status)
    if keyword:
        query = query.filter(Media.title.contains(keyword))
    if folder_id is not None:
        query = query.filter_by(folder_id=folder_id)

    query = query.order_by(Media.created_at.desc())
    pagination = query.paginate(page=p, per_page=size, error_out=False)

    medias = [media.to_dict() for media in pagination.items]

    return json_ret(0, '获取成功',
        data=medias,
        p=p,
        size=size,
        total=pagination.total
    )


@medias_bp.route('/<int:media_id>', methods=['GET'])
def get_media_detail(media_id):
    """获取素材详情"""
    user = get_current_user()

    if not user:
        return json_ret(13)

    media = Media.query.filter_by(id=media_id, user_id=user.id).first()

    if not media:
        return json_ret(1, '素材不存在')

    return json_ret(0, '获取成功', media.to_dict())


@medias_bp.route('/<int:media_id>/file', methods=['GET'])
def get_media_file(media_id):
    """获取素材文件 - OSS文件直接重定向，本地文件回退读取"""
    user = get_current_user()
    if not user:
        return json_ret(13)

    media = Media.query.filter_by(id=media_id, user_id=user.id).first()

    if not media:
        return json_ret(1, '素材不存在')

    # OSS 文件直接重定向
    if media.oss_url:
        from flask import redirect
        return redirect(media.oss_url)

    # 本地回退：uploads/<user_id>/<media_type>/<media_id>.<ext>
    from flask import send_file
    from utils.oss import UPLOAD_FOLDER
    pattern = os.path.join(UPLOAD_FOLDER, str(media.user_id), media.media_type, f'{media.id}.*')
    matches = glob.glob(pattern)
    if matches:
        return send_file(matches[0], mimetype=media.get_mime_map(media.file_ext))

    return json_ret(1, '文件不存在')


# ==================== 素材创建和更新 ====================

@medias_bp.route('', methods=['POST'])
def create_media():
    """创建素材记录"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    title = data.get('title')
    media_type = data.get('media_type', 'video')
    
    if not title:
        return json_ret(3, '标题不能为空')
    
    if media_type not in MEDIA_CONFIGS:
        return json_ret(1, '不支持的素材类型')
    
    media = Media(
        user_id=user.id,
        folder_id=data.get('folder_id'),
        media_type=media_type,
        title=title,
        description=data.get('description', ''),
        oss_url=data.get('oss_url'),
        oss_key=data.get('oss_key'),
        file_size=data.get('file_size', 0),
        file_ext=data.get('file_ext'),
        duration=data.get('duration'),
        width=data.get('width'),
        height=data.get('height'),
        cover_url=data.get('cover_url'),
        tags=json.dumps(data.get('tags', [])),
        status=data.get('status', 'draft')
    )
    
    db.session.add(media)
    db.session.commit()
    
    return json_ret(0, '素材创建成功', media.to_dict())


@medias_bp.route('/<int:media_id>', methods=['PUT'])
def update_media(media_id):
    """更新素材信息"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    media = Media.query.filter_by(id=media_id, user_id=user.id).first()
    
    if not media:
        return json_ret(1, '素材不存在')
    
    data = request.get_json()
    
    updatable_fields = [
        'title', 'description', 'cover_url',
        'oss_url', 'oss_key', 'file_size', 'file_ext',
        'duration', 'width', 'height', 'status', 'folder_id'
    ]
    
    for field in updatable_fields:
        if field in data:
            setattr(media, field, data[field])
    
    if 'tags' in data:
        media.tags = json.dumps(data['tags'])
    
    db.session.commit()
    
    return json_ret(0, '更新成功', media.to_dict())


@medias_bp.route('/<int:media_id>', methods=['DELETE'])
def delete_media(media_id):
    """删除素材"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    media = Media.query.filter_by(id=media_id, user_id=user.id).first()
    
    if not media:
        return json_ret(1, '素材不存在')
    
    if media.oss_key and oss_uploader.enabled:
        oss_uploader.delete_file(media.oss_key)
    
    # 删除封面
    if media.cover_url and oss_uploader.enabled:
        cover_key = media.cover_url.split('/')[-1]
        oss_uploader.delete_file(f'covers/{cover_key}')
    
    db.session.delete(media)
    db.session.commit()
    
    return json_ret(0, '删除成功')


# ==================== 文件上传 ====================

@medias_bp.route('/upload', methods=['POST'])
def upload_media():
    """上传素材文件"""
    user = get_current_user()
    if not user:
        return json_ret(13)

    userId = user.id

    if 'file' not in request.files:
        return json_ret(3, '没有上传文件')

    file = request.files['file']

    if file.filename == '':
        return json_ret(3, '没有选择文件')

    fileName = file.filename.rsplit('.', 1)
    title = fileName[0].replace('.', '_')
    ext = fileName[1].lower()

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

    folder_id = request.form.get('folder_id', 0)
    description = request.form.get('description', '')
    tags = json.dumps(request.form.get('tags', []))
    status = request.form.get('status', 'ready')

    oss_result = None
    if oss_uploader.enabled:
        oss_result = oss_uploader.upload_with_thumbnail(file, userId, media_type)

    if oss_result and oss_result.get('success'):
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
        except Exception as e:
            db.session.rollback()
            return json_ret(1, f'数据库保存失败: {str(e)}')        
    else:
        return json_ret(1, f'上传失败:{oss_result}')


# ==================== 批量操作 ====================

@medias_bp.route('/batch-delete', methods=['POST'])
def batch_delete():
    """批量删除素材"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    media_ids = data.get('media_ids', [])
    
    if not media_ids:
        return json_ret(3, '请选择要删除的素材')
    
    deleted_count = 0
    for media_id in media_ids:
        media = Media.query.filter_by(id=media_id, user_id=user.id).first()
        if media:
            # 删除 OSS 文件
            if media.oss_key and oss_uploader.enabled:
                oss_uploader.delete_file(media.oss_key)
            # 删除封面
            if media.cover_url and oss_uploader.enabled:
                cover_key = media.cover_url.split('/')[-1]
                oss_uploader.delete_file(f'covers/{cover_key}')
            db.session.delete(media)
            deleted_count += 1
    
    db.session.commit()
    
    return json_ret(0, f'成功删除{deleted_count}个素材', {'deleted_count': deleted_count})


@medias_bp.route('/move', methods=['POST'])
def move_medias():
    """移动素材到文件夹"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    media_ids = data.get('media_ids', [])
    folder_id = data.get('folder_id')
    
    if not media_ids:
        return json_ret(3, '请选择要移动的素材')
    
    if folder_id:
        folder = MediaFolder.query.filter_by(id=folder_id, user_id=user.id).first()
        if not folder:
            return json_ret(1, '文件夹不存在')
    
    for media_id in media_ids:
        media = Media.query.filter_by(id=media_id, user_id=user.id).first()
        if media:
            media.folder_id = folder_id
    
    db.session.commit()
    
    return json_ret(0, f'成功移动{len(media_ids)}个素材')


# ==================== 文件夹管理 ====================

@medias_bp.route('/folders', methods=['GET'])
def list_folders():
    """获取文件夹列表"""
    user = get_current_user()

    if not user:
        return json_ret(0, '获取成功', [])

    folders = MediaFolder.query.filter_by(user_id=user.id).order_by(MediaFolder.sort_order).all()
    totalCount = Media.query.filter_by(user_id=user.id).count()
    folders = [folder.to_dict() for folder in folders]
    return json_ret(0, '获取成功', {'folders': folders, 'totalCount': totalCount})


@medias_bp.route('/folders', methods=['POST'])
def create_folder():
    """创建文件夹"""
    user = get_current_user()
    if not user:
        return json_ret(13)

    data = request.get_json()
    name = data.get('name')

    if not name:
        return json_ret(3, '文件夹名称不能为空')

    media_type = data.get('media_type', None)

    folder = MediaFolder(
        user_id=user.id,
        media_type=media_type,
        name=name,
        parent_id=data.get('parent_id'),
        color=data.get('color', '#3b82f6'),
        icon=data.get('icon'),
        sort_order=data.get('sort_order', 0)
    )

    db.session.add(folder)
    db.session.commit()

    return json_ret(0, '文件夹创建成功', folder.to_dict())


@medias_bp.route('/folders/<int:folder_id>', methods=['PUT'])
def update_folder(folder_id):
    """更新文件夹"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    folder = MediaFolder.query.filter_by(id=folder_id, user_id=user.id).first()
    
    if not folder:
        return json_ret(1, '文件夹不存在')
    
    data = request.get_json()
    
    if 'name' in data:
        folder.name = data['name']
    if 'color' in data:
        folder.color = data['color']
    if 'icon' in data:
        folder.icon = data['icon']
    if 'sort_order' in data:
        folder.sort_order = data['sort_order']
    
    db.session.commit()
    
    return json_ret(0, '更新成功', folder.to_dict())


@medias_bp.route('/folders/<int:folder_id>', methods=['DELETE'])
def delete_folder(folder_id):
    """删除文件夹"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    folder = MediaFolder.query.filter_by(id=folder_id, user_id=user.id).first()
    
    if not folder:
        return json_ret(1, '文件夹不存在')
    
    Media.query.filter_by(folder_id=folder_id).update({'folder_id': None})
    
    db.session.delete(folder)
    db.session.commit()
    
    return json_ret(0, '删除成功')


# ==================== 统计 ====================

@medias_bp.route('/stats', methods=['GET'])
def get_stats():
    """获取素材统计"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    stats = {}
    for media_type in MEDIA_CONFIGS.keys():
        count = Media.query.filter_by(user_id=user.id, media_type=media_type).count()
        stats[media_type] = count
    
    stats['total'] = sum(stats.values())
    
    return json_ret(0, '获取成功', stats)
