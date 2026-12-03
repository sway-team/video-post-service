#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文本素材路由

- 纯字段直通的部分（list / get / create / update / delete、文件夹 CRUD）走通用 CRUDBlueprint
- 批量删除、移动、统计这类带业务语义的接口保留专用实现
"""
import re

from flask import request

from models import db, TextMedia, TextMediaFolder
from services import json_ret
from routes.auth import require_login
from utils import dump_json_list
from utils.crud import CRUDBlueprint

MEDIA_WRAP = 'text_media'


def count_words(text):
    """统计字数（中文按字，英文按单词）"""
    if not text:
        return 0
    chinese = len(re.findall(r'[\u4e00-\u9fff]', text))
    english = len(re.findall(r'\b[a-zA-Z]+\b', text))
    return chinese + english


# ==================== 文本素材 CRUD ====================

text_medias_bp = CRUDBlueprint(
    'text_medias', __name__,
    model=TextMedia,
    search_fields=['title', 'description', 'content'],
    filter_fields=['status', 'source_type', 'content_type'],
    int_filter_fields=['folder_id'],
    required_fields=['title'],
    wrap_key=MEDIA_WRAP,
    default_values={
        'content': '',
        'content_type': 'plain',
        'status': 'draft',
        'source_type': 'manual',
    },
)


@text_medias_bp.hook('before_create')
def _prepare_create(data, user):
    dump_json_list(data)
    data['word_count'] = count_words(data.get('content') or '')
    return data


@text_medias_bp.hook('before_update')
def _prepare_update(data, record, user):
    dump_json_list(data)
    if 'content' in data:
        data['word_count'] = count_words(data.get('content') or '')
    return data


# ==================== 批量操作 ====================

@text_medias_bp.route('/batch-delete', methods=['POST'])
@require_login
def batch_delete():
    """批量删除文本素材"""
    ids = (request.get_json(silent=True) or {}).get('ids') or []
    if not ids:
        return json_ret(1, '请选择要删除的素材')

    deleted = TextMedia.query.filter(
        TextMedia.id.in_(ids), TextMedia.user_id == request.current_user.id
    ).delete(synchronize_session=False)
    db.session.commit()
    return json_ret(0, f'成功删除{deleted}个素材', {'deleted_count': deleted})


@text_medias_bp.route('/move', methods=['POST'])
@require_login
def move_text_medias():
    """移动文本素材到文件夹"""
    data = request.get_json(silent=True) or {}
    ids = data.get('ids') or []
    folder_id = data.get('folder_id')
    if not ids:
        return json_ret(1, '请选择要移动的素材')

    if folder_id:
        folder = TextMediaFolder.query.filter_by(
            id=folder_id, user_id=request.current_user.id).first()
        if not folder:
            return json_ret(1, '文件夹不存在')

    moved = TextMedia.query.filter(
        TextMedia.id.in_(ids), TextMedia.user_id == request.current_user.id
    ).update({'folder_id': folder_id}, synchronize_session=False)
    db.session.commit()
    return json_ret(0, f'成功移动{moved}个素材', {'moved_count': moved})


# ==================== 统计 ====================

@text_medias_bp.route('/stats', methods=['GET'])
@require_login
def get_stats():
    """文本素材统计"""
    from sqlalchemy import func

    uid = request.current_user.id
    total = TextMedia.query.filter_by(user_id=uid).count()
    draft = TextMedia.query.filter_by(user_id=uid, status='draft').count()
    published = TextMedia.query.filter_by(user_id=uid, status='published').count()
    total_words = db.session.query(func.sum(TextMedia.word_count)).filter_by(user_id=uid).scalar() or 0

    return json_ret(0, '获取成功', {
        'stats': {
            'total': total,
            'draft': draft,
            'published': published,
            'total_words': total_words,
        }
    })


# ==================== 文本文件夹 CRUD ====================

text_media_folders_bp = CRUDBlueprint(
    'text_media_folders', __name__,
    model=TextMediaFolder,
    url_prefix='/api/text-medias/folders',
    required_fields=['name'],
    list_mode='all',
    list_wrap_key='folders',
    wrap_key='folder',
    order_by=TextMediaFolder.sort_order,
    default_values={'color': '#f59e0b', 'sort_order': 0},
)


@text_media_folders_bp.hook('before_delete')
def _release_folder_members(record, user):
    """删文件夹时把里面的文本挪回根目录"""
    TextMedia.query.filter_by(folder_id=record.id, user_id=user.id).update(
        {'folder_id': None}, synchronize_session=False)
    return True
