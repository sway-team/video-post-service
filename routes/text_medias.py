#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文本素材管理路由
"""
import os
import json
from datetime import datetime
from flask import Blueprint, request
from services import json_ret
from werkzeug.utils import secure_filename

from models import db, TextMedia, TextMediaFolder
from routes.auth import get_current_user

text_medias_bp = Blueprint('text_medias', __name__)


def count_words(text):
    """统计字数（中英文混合）"""
    if not text:
        return 0
    # 简单统计：中文按字符，英文按单词
    import re
    # 统计中文字符
    chinese = len(re.findall(r'[\u4e00-\u9fff]', text))
    # 统计英文单词
    english = len(re.findall(r'\b[a-zA-Z]+\b', text))
    return chinese + english


# ==================== 文本素材列表和详情 ====================

@text_medias_bp.route('', methods=['GET'])
def list_text_medias():
    """获取文本素材列表"""
    user = get_current_user()

    # 如果未登录，返回空列表用于展示
    if not user:
        return json_ret(0, data={
            'items': [],
            'total': 0,
            'page': 1,
            'per_page': 20,
            'pages': 0
        })

    # 分页参数
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('pageSize', 20, type=int)
    status = request.args.get('status')
    keyword = request.args.get('keyword')
    folder_id = request.args.get('folder_id', type=int)
    content_type = request.args.get('content_type')
    source_type = request.args.get('source_type')

    # 构建查询
    query = TextMedia.query.filter_by(user_id=user.id)

    if status:
        query = query.filter_by(status=status)
    
    if source_type:
        query = query.filter_by(source_type=source_type)

    if keyword:
        query = query.filter(
            (TextMedia.title.contains(keyword)) |
            (TextMedia.content.contains(keyword))
        )

    if folder_id is not None:
        query = query.filter_by(folder_id=folder_id)

    if content_type:
        query = query.filter_by(content_type=content_type)

    # 排序
    query = query.order_by(TextMedia.updated_at.desc())

    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    items = [item.to_dict() for item in pagination.items]

    return json_ret(0, data=items, p=page, size=per_page, total=pagination.total)


@text_medias_bp.route('/<int:text_id>', methods=['GET'])
def get_text_media(text_id):
    """获取文本素材详情"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    text_media = TextMedia.query.filter_by(id=text_id, user_id=user.id).first()
    
    if not text_media:
        return json_ret(1, '文本素材不存在')
    
    return json_ret(0, data={'text_media': text_media.to_dict()})


# ==================== 文本素材创建和更新 ====================

@text_medias_bp.route('', methods=['POST'])
def create_text_media():
    """创建文本素材"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    
    title = data.get('title')
    content = data.get('content', '')
    
    if not title:
        return json_ret(1, '标题不能为空')
    
    word_count = count_words(content)
    
    text_media = TextMedia(
        user_id=user.id,
        folder_id=data.get('folder_id'),
        title=title,
        description=data.get('description', ''),
        content=content,
        content_type=data.get('content_type', 'plain'),
        tags=json.dumps(data.get('tags', [])),
        word_count=word_count,
        status=data.get('status', 'draft'),
        source_type=data.get('source_type', 'manual')
    )
    
    db.session.add(text_media)
    db.session.commit()
    
    return json_ret(0, '文本素材创建成功', data={'text_media': text_media.to_dict()})


@text_medias_bp.route('/<int:text_id>', methods=['PUT'])
def update_text_media(text_id):
    """更新文本素材"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    text_media = TextMedia.query.filter_by(id=text_id, user_id=user.id).first()
    
    if not text_media:
        return json_ret(1, '文本素材不存在')
    
    data = request.get_json()
    
    if 'title' in data:
        text_media.title = data['title']
    if 'description' in data:
        text_media.description = data['description']
    if 'content' in data:
        text_media.content = data['content']
        text_media.word_count = count_words(data['content'])
    if 'content_type' in data:
        text_media.content_type = data['content_type']
    if 'status' in data:
        text_media.status = data['status']
    if 'folder_id' in data:
        text_media.folder_id = data['folder_id']
    if 'tags' in data:
        text_media.tags = json.dumps(data['tags'])
    if 'source_type' in data:
        text_media.source_type = data['source_type']
    
    db.session.commit()
    
    return json_ret(0, '更新成功', data={'text_media': text_media.to_dict()})


@text_medias_bp.route('/<int:text_id>', methods=['DELETE'])
def delete_text_media(text_id):
    """删除文本素材"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    text_media = TextMedia.query.filter_by(id=text_id, user_id=user.id).first()
    
    if not text_media:
        return json_ret(1, '文本素材不存在')
    
    db.session.delete(text_media)
    db.session.commit()
    
    return json_ret(0, '删除成功')


# ==================== 批量操作 ====================

@text_medias_bp.route('/batch-delete', methods=['POST'])
def batch_delete():
    """批量删除文本素材"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    ids = data.get('ids', [])
    
    if not ids:
        return json_ret(1, '请选择要删除的素材')
    
    deleted_count = 0
    for text_id in ids:
        text_media = TextMedia.query.filter_by(id=text_id, user_id=user.id).first()
        if text_media:
            db.session.delete(text_media)
            deleted_count += 1
    
    db.session.commit()
    
    return json_ret(0, f'成功删除{deleted_count}个素材', data={'deleted_count': deleted_count})


@text_medias_bp.route('/move', methods=['POST'])
def move_text_medias():
    """移动文本素材到文件夹"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    ids = data.get('ids', [])
    folder_id = data.get('folder_id')
    
    if not ids:
        return json_ret(1, '请选择要移动的素材')
    
    # 验证文件夹是否存在
    if folder_id:
        folder = TextMediaFolder.query.filter_by(id=folder_id, user_id=user.id).first()
        if not folder:
            return json_ret(1, '文件夹不存在')
    
    # 移动素材
    for text_id in ids:
        text_media = TextMedia.query.filter_by(id=text_id, user_id=user.id).first()
        if text_media:
            text_media.folder_id = folder_id
    
    db.session.commit()
    
    return json_ret(0, f'成功移动{len(ids)}个素材')


# ==================== 文件夹管理 ====================

@text_medias_bp.route('/folders', methods=['GET'])
def list_folders():
    """获取文件夹列表"""
    user = get_current_user()

    # 如果未登录，返回空列表用于展示
    if not user:
        return json_ret(0, data={
            'folders': [],
        })

    folders = TextMediaFolder.query.filter_by(user_id=user.id).order_by(TextMediaFolder.sort_order).all()

    return json_ret(0, data={
        'folders': [f.to_dict() for f in folders],
    })


@text_medias_bp.route('/folders', methods=['POST'])
def create_folder():
    """创建文件夹"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    data = request.get_json()
    name = data.get('name')
    
    if not name:
        return json_ret(1, '文件夹名称不能为空')
    
    folder = TextMediaFolder(
        user_id=user.id,
        name=name,
        parent_id=data.get('parent_id'),
        color=data.get('color', '#f59e0b'),
        icon=data.get('icon'),
        sort_order=data.get('sort_order', 0)
    )
    
    db.session.add(folder)
    db.session.commit()
    
    return json_ret(0, '文件夹创建成功', data={'folder': folder.to_dict()})


@text_medias_bp.route('/folders/<int:folder_id>', methods=['PUT'])
def update_folder(folder_id):
    """更新文件夹"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    folder = TextMediaFolder.query.filter_by(id=folder_id, user_id=user.id).first()
    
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
    
    return json_ret(0, '更新成功', data={'folder': folder.to_dict()})


@text_medias_bp.route('/folders/<int:folder_id>', methods=['DELETE'])
def delete_folder(folder_id):
    """删除文件夹"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    folder = TextMediaFolder.query.filter_by(id=folder_id, user_id=user.id).first()
    
    if not folder:
        return json_ret(1, '文件夹不存在')
    
    # 将文件夹内的素材移动到根目录
    TextMedia.query.filter_by(folder_id=folder_id).update({'folder_id': None})
    
    db.session.delete(folder)
    db.session.commit()
    
    return json_ret(0, '删除成功')


# ==================== 统计 ====================

@text_medias_bp.route('/stats', methods=['GET'])
def get_stats():
    """获取文本素材统计"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    total = TextMedia.query.filter_by(user_id=user.id).count()
    
    # 按状态统计
    draft_count = TextMedia.query.filter_by(user_id=user.id, status='draft').count()
    published_count = TextMedia.query.filter_by(user_id=user.id, status='published').count()
    
    # 总字数
    from sqlalchemy import func
    total_words = db.session.query(func.sum(TextMedia.word_count)).filter_by(user_id=user.id).scalar() or 0
    
    return json_ret(0, data={
        'stats': {
            'total': total,
            'draft': draft_count,
            'published': published_count,
            'total_words': total_words
        }
    })
