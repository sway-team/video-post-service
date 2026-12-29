# -*- coding: utf-8 -*-
"""生成素材的统一落库：OSS 可用时上传云端，否则回退本地 uploads 目录。"""
import io
import os
import tempfile
import time

from models import db, Media
from utils.oss import UPLOAD_FOLDER, oss_uploader


def media_extra(kind: str, data: bytes, ext: str = 'mp3'):
    """计算图片宽高/音频时长等附加信息。"""
    info = {}
    try:
        if kind == 'image':
            from PIL import Image
            with Image.open(io.BytesIO(data)) as img:
                info['width'], info['height'] = img.width, img.height
        elif kind == 'audio':
            fd, tmp = tempfile.mkstemp(suffix=f'.{ext.lstrip(".")}')
            os.close(fd)
            with open(tmp, 'wb') as f:
                f.write(data)
            try:
                info.update({k: v for k, v in oss_uploader.get_media_info(tmp, 'audio').items() if v})
            finally:
                os.remove(tmp)
    except Exception:
        pass
    return info


def save_local_file(user_id: int, media_id: int, media_type: str, ext: str, data: bytes):
    """OSS 不可用时保存到本地 uploads 目录，供 /api/medias/<id>/file 读取。"""
    folder = os.path.join(UPLOAD_FOLDER, str(user_id), media_type)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, f'{media_id}.{ext}'), 'wb') as f:
        f.write(data)


def store_generated_media(user_id: int, data: bytes, media_type: str, title: str,
                          ext: str, content_type: str, description: str = None) -> dict:
    """把生成结果写入素材库，返回 Media.to_dict()。"""
    ext = ext.lstrip('.').lower()
    info = media_extra(media_type, data, ext)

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
            content_type=content_type,
        )
        if oss_result.get('success'):
            media.oss_url = oss_result.get('url')
            media.oss_key = oss_result.get('key')
            if media_type == 'image':
                media.cover_url = oss_result.get('url')

    db.session.add(media)
    db.session.commit()

    if not media.oss_url:
        save_local_file(user_id, media.id, media_type, ext, data)

    return media.to_dict()
