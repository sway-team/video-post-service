#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库模型定义
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

from utils import load_json_dict, load_json_list

db = SQLAlchemy()


class ModelConfig(db.Model):
    """模型配置：用户自己配置的可用模型（云端 API / 本地服务）"""
    __tablename__ = 'model_configs'

    CATEGORIES = ('text', 'image', 'audio', 'video')

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    category = db.Column(db.String(20), nullable=False, index=True)  # text/image/audio/video
    provider = db.Column(db.String(40), nullable=False)              # 见 services/model_providers.py
    name = db.Column(db.String(100), nullable=False)                 # 展示名，如「本机 Ollama Qwen」
    base_url = db.Column(db.String(300))                             # API 地址
    api_key = db.Column(db.String(500))                              # 云端密钥；本地可留空
    model_name = db.Column(db.String(200))                           # 模型名 / 部署 ID
    extra = db.Column(db.Text)                                       # JSON：工作流、目录等附加参数
    enabled = db.Column(db.Boolean, default=True)
    is_default = db.Column(db.Boolean, default=False)                # 同分类默认模型
    sort_order = db.Column(db.Integer, default=0)
    note = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def extra_dict(self):
        return load_json_dict(self.extra)

    def to_dict(self):
        data = to_dict_from_db(self)
        data['api_key'] = '****' if self.api_key else ''
        data['api_key_set'] = bool(self.api_key)
        data.update({
            'category_name': {'text': '文本生成', 'image': '图片生成',
                              'audio': '音频生成', 'video': '视频生成'}.get(self.category, self.category),
            'extra': self.extra_dict(),
        })
        return data


def to_dict_from_db(instance):
    """通用的SQLAlchemy模型转字典方法"""
    if not instance:
        return None
    
    # 获取模型的所有列
    columns = {}
    for column in instance.__table__.columns:
        value = getattr(instance, column.name, None)
        # 处理日期时间类型
        if hasattr(value, 'isoformat'):
            columns[column.name] = value.isoformat()
        else:
            columns[column.name] = value
    
    return columns


class User(db.Model):
    """用户表"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(20), unique=True, nullable=True)
    password_hash = db.Column(db.String(256))
    nickname = db.Column(db.String(100))
    avatar = db.Column(db.String(500))
    wechat_openid = db.Column(db.String(100), unique=True, nullable=True)
    user_type = db.Column(db.String(20), default='personal')  # personal/organization
    role = db.Column(db.String(20), default='user')  # user/admin
    token_balance = db.Column(db.Integer, default=0)  # 可用 token 余额
    token_used = db.Column(db.Integer, default=0)  # 累计消耗
    membership_level = db.Column(db.String(20), default='free')  # free/monthly/yearly
    membership_expire_at = db.Column(db.DateTime, nullable=True)
    last_login_at = db.Column(db.DateTime, nullable=True)
    storage_quota = db.Column(db.BigInteger, default=10737418240)  # 10GB默认存储空间
    storage_used = db.Column(db.BigInteger, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    medias = db.relationship('Media', backref='user', lazy='dynamic')
    platform_accounts = db.relationship('PlatformAccount', backref='user', lazy='dynamic')
    tasks = db.relationship('DistributeTask', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return (self.role or 'user') == 'admin'

    @property
    def membership_active(self):
        """会员是否在有效期内"""
        if (self.membership_level or 'free') == 'free':
            return False
        if not self.membership_expire_at:
            return False
        return self.membership_expire_at > datetime.utcnow()
    
    def to_dict(self):
        data = to_dict_from_db(self)
        # 移除密码字段
        data.pop('password_hash', None)
        data['is_admin'] = self.is_admin
        data['membership_active'] = self.membership_active
        return data


class TokenLog(db.Model):
    """token 流水表：充值/消耗/赠送/退款都记一条

    kind: grant / consume / refund / adjust
    """
    __tablename__ = 'token_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Integer, nullable=False)  # 正数增加，负数消耗
    balance_after = db.Column(db.Integer, default=0)
    reason = db.Column(db.String(200))
    ref_type = db.Column(db.String(40))  # text / image / audio / script / order
    ref_id = db.Column(db.Integer)
    operator_id = db.Column(db.Integer)  # 管理员操作时记录操作人
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return to_dict_from_db(self)


class MembershipOrder(db.Model):
    """会员订单表（SaaS 上线后接支付用，目前管理员手工开通也走这里）"""
    __tablename__ = 'membership_orders'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    order_no = db.Column(db.String(64), unique=True)
    plan = db.Column(db.String(20), nullable=False)  # monthly / yearly / token_pack
    amount_cny = db.Column(db.Numeric(10, 2), default=0)
    tokens = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='pending')  # pending/paid/cancelled
    paid_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return to_dict_from_db(self)


class Media(db.Model):
    """多媒体素材表 - 支持视频、图片、音频（需要文件URL的类型）"""
    __tablename__ = 'medias'

    __mimemap__ = {
        'mp4': 'video/mp4',
        'mov': 'video/quicktime',
        'avi': 'video/x-msvideo',
        'mkv': 'video/x-matroska',
        'flv': 'video/x-flv',
        'wmv': 'video/x-ms-wmv',
        'jpg': 'image/jpeg',
        'jpeg': 'image/jpeg',
        'png': 'image/png',
        'gif': 'image/gif',
        'webp': 'image/webp',
        'bmp': 'image/bmp',
        'svg': 'image/svg+xml',
        'webm': 'video/webm',
        'mp3': 'audio/mpeg',
        'wav': 'audio/wav',
        'ogg': 'audio/ogg',
        'aac': 'audio/aac',
        'flac': 'audio/flac',
        'm4a': 'audio/mp4',
    }

    @staticmethod
    def get_mime_map(key):
        return Media.__mimemap__.get(key, 'application/octet-stream')
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    folder_id = db.Column(db.Integer, db.ForeignKey('media_folders.id'), nullable=True)  # 所属文件夹
    
    # 素材类型：video/image/audio
    media_type = db.Column(db.String(20), nullable=False, default='video')
    
    # 基本信息
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    # 文件信息（统一存储在 OSS）
    oss_url = db.Column(db.String(1000), nullable=True)  # OSS访问URL
    oss_key = db.Column(db.String(500), nullable=True)  # OSS存储key
    file_size = db.Column(db.BigInteger)
    file_ext = db.Column(db.String(20))  # 文件扩展名：mp4, jpg, mp3等    
    # 视频/音频特有字段
    duration = db.Column(db.Integer)  # 时长（秒）
    width = db.Column(db.Integer)  # 宽度（图片/视频）
    height = db.Column(db.Integer)  # 高度（图片/视频）
    
    # 封面（统一使用 OSS URL）
    cover_url = db.Column(db.String(1000), nullable=True)
    
    # 标签和状态
    tags = db.Column(db.Text)  # JSON格式存储标签列表
    status = db.Column(db.String(20), default='draft')  # draft/published/archived
    source_type = db.Column(db.String(20), default='manual')  # manual/ai/import 来源类型
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    tasks = db.relationship('DistributeTask', backref='media', lazy='dynamic')
    
    def to_dict(self):
        import json
        # 优先使用 OSS URL，否则使用 API 端点
        file_url = self.oss_url if self.oss_url else f'/api/medias/{self.id}/file'
        mime_type = Media.get_mime_map(self.file_ext)


        data = to_dict_from_db(self)
        data.update({
            'file_url':file_url,
            'mime_type':mime_type,
            'media_type_name': self.get_media_type_name(),
            'tags': load_json_list(self.tags)
        })

        return data
    
    def get_media_type_name(self):
        names = {
            'video': '视频',
            'image': '图片',
            'audio': '音频'
        }
        return names.get(self.media_type, self.media_type)


class MediaFolder(db.Model):
    """素材分类文件夹 - 统一管理所有类型的素材"""
    __tablename__ = 'media_folders'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    # 文件夹所属素材类型（可选，为空表示支持所有类型）
    media_type = db.Column(db.String(20), nullable=True, default=None)  # video/image/audio/text/all

    name = db.Column(db.String(100), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey('media_folders.id'), nullable=True)
    color = db.Column(db.String(20), default='#3b82f6')
    icon = db.Column(db.String(50), default='ri-folder-line')  # 文件夹图标
    sort_order = db.Column(db.Integer, default=0)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    medias = db.relationship('Media', backref='folder', lazy='dynamic')
    children = db.relationship('MediaFolder', backref=db.backref('parent', remote_side=[id]), lazy='dynamic')

    def to_dict(self):
        # 计算不同类型的素材数量
        media_count = self.medias.count()

        data = to_dict_from_db(self)
        data.update({
            'media_type': self.media_type or 'all',
            'media_count': media_count
        })

        return data


# 保留Video和VideoFolder作为别名，兼容旧代码
Video = Media
VideoFolder = MediaFolder


class TextMedia(db.Model):
    """文本素材表 - 独立存储文本内容"""
    __tablename__ = 'text_medias'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    folder_id = db.Column(db.Integer, db.ForeignKey('text_media_folders.id'), nullable=True)  # 所属文件夹
    
    # 基本信息
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    # 文本内容
    content = db.Column(db.Text, nullable=False)  # 文本正文内容
    content_type = db.Column(db.String(20), default='plain')  # plain/markdown/html
    
    # 标签和状态
    tags = db.Column(db.Text)  # JSON格式存储标签列表
    word_count = db.Column(db.Integer, default=0)  # 字数统计
    status = db.Column(db.String(20), default='draft')  # draft/published/archived
    source_type = db.Column(db.String(20), default='manual')  # manual/ai/import 来源类型

    # AI 生成留痕：原始提示词、思考过程、生成参数（JSON）
    ai_prompt = db.Column(db.Text)     # 用户最初填写的提示词（主题/素材 + 额外要求），可修改，重新生成用它
    ai_reasoning = db.Column(db.Text)  # 模型思考过程（reasoning_content）
    ai_meta = db.Column(db.Text)       # JSON: topic/extra/style/platform/word_limit/model_id/model_name
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    user = db.relationship('User', backref=db.backref('text_medias', lazy='dynamic'))
    
    def to_dict(self):
        import json
        data = to_dict_from_db(self)
        data.update({
            'folder_name': self.folder.name if self.folder else None,
            'tags': load_json_list(self.tags)
        })

        return data


class TextMediaFolder(db.Model):
    """文本素材分类文件夹"""
    __tablename__ = 'text_media_folders'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    name = db.Column(db.String(100), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey('text_media_folders.id'), nullable=True)
    color = db.Column(db.String(20), default='#f59e0b')
    icon = db.Column(db.String(50), default='ri-folder-line')
    sort_order = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    text_medias = db.relationship('TextMedia', backref='folder', lazy='dynamic')
    children = db.relationship('TextMediaFolder', backref=db.backref('parent', remote_side=[id]), lazy='dynamic')
    
    def to_dict(self):
        data = to_dict_from_db(self)
        data.update({
            'text_count': self.text_medias.count(),
        })
        return data

class Draft(db.Model):
    """草稿表"""
    __tablename__ = 'drafts'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    draft_type = db.Column(db.String(20), default='video')  # video/distribute
    
    # 素材草稿数据
    title = db.Column(db.String(200))
    description = db.Column(db.Text)
    tags = db.Column(db.Text)  # JSON格式
    cover_image = db.Column(db.String(500))
    media_file_path = db.Column(db.String(500))  # 已上传的素材临时路径
    
    # 分发草稿数据
    media_id = db.Column(db.Integer, db.ForeignKey('medias.id'), nullable=True)
    platforms = db.Column(db.Text)  # JSON格式的平台配置
    scheduled_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        import json
        data = to_dict_from_db(self)
        data.update({
            'tags': load_json_list(self.tags),
            'platforms': load_json_list(self.platforms)
        })
        return data


class UploadSession(db.Model):
    """上传会话表（用于断点续传和进度追踪）"""
    __tablename__ = 'upload_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    file_name = db.Column(db.String(255), nullable=False)
    file_size = db.Column(db.BigInteger, nullable=False)
    file_hash = db.Column(db.String(64))  # MD5哈希
    chunk_size = db.Column(db.Integer, default=5*1024*1024)  # 5MB每块
    total_chunks = db.Column(db.Integer)
    uploaded_chunks = db.Column(db.Text, default='[]')  # JSON数组，已上传的块
    temp_file_path = db.Column(db.String(500))
    status = db.Column(db.String(20), default='uploading')  # uploading/completed/cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        import json
        data = to_dict_from_db(self)
        data.update({
            'uploaded_chunks': json.loads(self.uploaded_chunks) if self.uploaded_chunks else [],
            'progress': len(json.loads(self.uploaded_chunks) if self.uploaded_chunks else []) / self.total_chunks * 100 if self.total_chunks else 0
        })
        return data

# ==================== 文本转音频相关模型 ====================

class Script(db.Model):
    """AI生成的剧本"""
    __tablename__ = 'scripts'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    text_media_id = db.Column(db.Integer, db.ForeignKey('text_medias.id'))  # 来源文本
    
    # 基本信息
    title = db.Column(db.String(200))
    script_type = db.Column(db.String(20))  # story/book_review/news/knowledge
    original_content = db.Column(db.Text)  # 原始文本
    script_content = db.Column(db.Text)    # 生成的剧本(JSON格式)
    
    # AI生成信息
    ai_model = db.Column(db.String(50))    # 使用的模型
    prompt_template = db.Column(db.Text)   # 使用的提示词模板
    
    # 状态
    status = db.Column(db.String(20), default='draft')  # draft/ready/producing/completed
    error_message = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    characters = db.relationship('ScriptCharacter', backref='script', lazy='dynamic', cascade='all, delete-orphan')
    audio_tasks = db.relationship('AudioGenerationTask', backref='script_ref', lazy='dynamic')
    
    def to_dict(self):
        import json
        data = to_dict_from_db(self)
        data.update({
            'script_type_name': self.get_script_type_name(),
            'script_content': json.loads(self.script_content) if self.script_content else None,
            'status_text': self.get_status_text(),
            'characters': [c.to_dict() for c in self.characters] if self.characters else []
        })
        return data
    
    def get_script_type_name(self):
        names = {
            'story': '故事剧本',
            'book_review': '书评广播',
            'news': '新闻播报',
            'knowledge': '知识讲解'
        }
        return names.get(self.script_type, self.script_type)
    
    def get_status_text(self):
        texts = {
            'draft': '草稿',
            'ready': '待生成',
            'producing': '生成中',
            'completed': '已完成',
            'failed': '生成失败'
        }
        return texts.get(self.status, self.status)


class ScriptCharacter(db.Model):
    """剧本中的角色/配音配置"""
    __tablename__ = 'script_characters'
    
    id = db.Column(db.Integer, primary_key=True)
    script_id = db.Column(db.Integer, db.ForeignKey('scripts.id'), nullable=False)
    
    character_name = db.Column(db.String(50))   # 角色名称(旁白/主角/配角)
    character_type = db.Column(db.String(20), default='narrator')  # narrator/character
    description = db.Column(db.String(200))     # 角色描述
    voice_id = db.Column(db.String(100))        # 音色ID
    voice_name = db.Column(db.String(100))      # 音色名称
    voice_config = db.Column(db.Text)           # 音色配置(JSON: 语速、音调、情感等)
    
    sort_order = db.Column(db.Integer, default=0)
    
    def to_dict(self):
        import json
        return {
            'id': self.id,
            'script_id': self.script_id,
            'character_name': self.character_name,
            'character_type': self.character_type,
            'description': self.description,
            'voice_id': self.voice_id,
            'voice_name': self.voice_name,
            'voice_config': json.loads(self.voice_config) if self.voice_config else {},
            'sort_order': self.sort_order
        }


class VoiceProfile(db.Model):
    """音色库"""
    __tablename__ = 'voice_profiles'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # NULL表示系统预设
    
    # 音色信息
    voice_id = db.Column(db.String(100), unique=True)  # 音色唯一标识
    name = db.Column(db.String(100))
    description = db.Column(db.Text)
    
    # 分类
    gender = db.Column(db.String(10))      # male/female/neutral
    category = db.Column(db.String(50))    # storytelling/news/audiobook/commercial
    style = db.Column(db.String(50))       # warm/professional/lively/calm
    
    # 试听音频
    sample_audio_url = db.Column(db.String(500))
    
    # 支持的语言
    languages = db.Column(db.Text)  # JSON: ['zh-CN', 'en-US']
    
    # 参数配置模板
    default_config = db.Column(db.Text)  # JSON: {speed: 1.0, pitch: 0, emotion: 'neutral', strength: 0.5}

    # TTS 供应商与 Qwen3-TTS 音色来源
    provider = db.Column(db.String(32), nullable=False, default='edge')  # edge/qwen/openai
    tts_mode = db.Column(db.String(20), nullable=False, default='')       # design/clone/custom
    model_name = db.Column(db.String(120), nullable=False, default='')
    ref_audio_path = db.Column(db.String(500), nullable=False, default='')
    ref_text = db.Column(db.Text, nullable=False, default='')
    instruct = db.Column(db.Text, nullable=False, default='')
    emotion = db.Column(db.String(32), nullable=False, default='neutral')
    strength = db.Column(db.Float, nullable=False, default=0.5)
    sample_media_id = db.Column(db.Integer, nullable=True)

    is_active = db.Column(db.Boolean, default=True)
    is_system = db.Column(db.Boolean, default=False)  # 系统预设音色

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        import json
        data = to_dict_from_db(self)
        config = json.loads(self.default_config) if self.default_config else {}
        data.update({
            'gender_name': self.get_gender_name(),
            'category_name': self.get_category_name(),
            'style_name': self.get_style_name(),
            'languages': json.loads(self.languages) if self.languages else ['zh-CN'],
            'default_config': config,
            'provider': self.provider or 'edge',
            'tts_mode': self.tts_mode or '',
            'model_name': self.model_name or '',
            'ref_audio_path': self.ref_audio_path or '',
            'ref_text': self.ref_text or '',
            'instruct': self.instruct or '',
            'emotion': self.emotion or config.get('emotion', 'neutral'),
            'strength': float(self.strength if self.strength is not None else config.get('strength', 0.5)),
            'sample_media_id': self.sample_media_id,
        })
        return data
    
    def get_gender_name(self):
        names = {'male': '男声', 'female': '女声', 'neutral': '中性'}
        return names.get(self.gender, self.gender)
    
    def get_category_name(self):
        names = {
            'storytelling': '故事讲述',
            'news': '新闻播报',
            'audiobook': '有声书',
            'commercial': '广告配音',
            'education': '教育讲解'
        }
        return names.get(self.category, self.category)
    
    def get_style_name(self):
        names = {
            'warm': '温暖',
            'professional': '专业',
            'lively': '活泼',
            'calm': '沉稳',
            'emotional': '情感丰富',
            'humorous': '幽默'
        }
        return names.get(self.style, self.style)


class AudioGenerationTask(db.Model):
    """音频生成任务"""
    __tablename__ = 'audio_generation_tasks'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    script_id = db.Column(db.Integer, db.ForeignKey('scripts.id'))
    
    # 任务配置
    output_format = db.Column(db.String(10), default='mp3')  # mp3/wav
    add_bgm = db.Column(db.Boolean, default=False)           # 是否添加背景音乐
    bgm_url = db.Column(db.String(500))                      # 背景音乐URL
    bgm_volume = db.Column(db.Float, default=0.3)            # 背景音乐音量
    
    # 任务状态
    status = db.Column(db.String(20), default='pending')     # pending/processing/completed/failed
    progress = db.Column(db.Integer, default=0)              # 进度百分比
    error_message = db.Column(db.Text)
    
    # 输出结果
    output_media_id = db.Column(db.Integer, db.ForeignKey('medias.id'))  # 生成的音频
    output_url = db.Column(db.String(500))                   # 输出音频URL
    duration = db.Column(db.Integer)                         # 音频时长(秒)
    
    # AI服务信息
    provider = db.Column(db.String(20))     # minimax/volcengine/azure/local
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    
    def to_dict(self):
        data = to_dict_from_db(self)
        data.update({
            'script_title': self.script_ref.title if self.script_ref else None,
            'status_text': self.get_status_text(),
        })
        return data
    
    def get_status_text(self):
        texts = {
            'pending': '等待处理',
            'processing': '生成中',
            'completed': '已完成',
            'failed': '生成失败'
        }
        return texts.get(self.status, self.status)


class GenerationTask(db.Model):
    """统一生成任务表 - 文案/图片/音频/视频"""
    __tablename__ = 'generation_tasks'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    # 任务类型：text/image/audio/video
    task_type = db.Column(db.String(20), nullable=False, default='image')
    # 生成提供方：comfyui/llm/tts
    provider = db.Column(db.String(20))
    title = db.Column(db.String(200))

    # 任务状态
    status = db.Column(db.String(20), default='pending')   # pending/processing/completed/failed
    progress = db.Column(db.Integer, default=0)            # 进度百分比
    error_message = db.Column(db.Text)

    # 请求参数与生成结果
    params = db.Column(db.Text)      # JSON
    result = db.Column(db.Text)      # JSON

    # 输出
    output_media_id = db.Column(db.Integer, db.ForeignKey('medias.id'))
    output_url = db.Column(db.String(1000))
    external_id = db.Column(db.String(100))   # ComfyUI prompt_id 等外部任务标识

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)

    def to_dict(self):
        import json
        data = to_dict_from_db(self)
        data.update({
            'task_type_name': self.get_task_type_name(),
            'status_text': self.get_status_text(),
            'params': json.loads(self.params) if self.params else {},
            'result': json.loads(self.result) if self.result else {},
        })
        return data

    def get_task_type_name(self):
        names = {'text': '文案', 'image': '图片', 'audio': '音频', 'video': '视频'}
        return names.get(self.task_type, self.task_type)

    def get_status_text(self):
        texts = {
            'pending': '排队中',
            'processing': '生成中',
            'completed': '已完成',
            'failed': '生成失败'
        }
        return texts.get(self.status, self.status)


class DistributeTask(db.Model):
    """分发任务表"""
    __tablename__ = 'distribute_tasks'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    media_id = db.Column(db.Integer, db.ForeignKey('medias.id'), nullable=False)
    
    # 分发内容
    title = db.Column(db.String(200))
    description = db.Column(db.Text)
    cover_url = db.Column(db.String(500))  # 封面URL
    tags = db.Column(db.Text)  # JSON格式

    # 一个 video 可按平台拆成多条任务；batch_id 用于归组同一次创建
    platform = db.Column(db.String(50), index=True)  # douyin/xiaohongshu/...
    batch_id = db.Column(db.String(36), index=True)
    platform_account_id = db.Column(db.Integer, db.ForeignKey('platform_accounts.id'), nullable=True)
    platform_item_id = db.Column(db.String(100))
    platform_url = db.Column(db.String(500))
    error_message = db.Column(db.Text)
    attempt_count = db.Column(db.Integer, default=0)
    payload = db.Column(db.Text)  # JSON：平台专属参数、发布页、文件快照等
    source_generation_task_id = db.Column(db.Integer, db.ForeignKey('generation_tasks.id'), nullable=True)

    # 任务状态
    status = db.Column(db.String(20), default='pending')  # pending/processing/submitted/success/failed/cancelled
    scheduled_at = db.Column(db.DateTime)  # 定时发布时间
    published_at = db.Column(db.DateTime)  # 实际发布时间

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    logs = db.relationship('TaskLog', backref='task', lazy='dynamic')
    
    def to_dict(self):
        import json
        media_data = None
        if self.media:
            media_data = self.media.to_dict()
        
        data = to_dict_from_db(self)
        data.update({
            'media': media_data,  # 完整的素材信息
            'media_title': self.media.title if self.media else None,
            'tags': load_json_list(self.tags),
            'payload': load_json_dict(self.payload),
            'platform_name': self.get_platform_name(),
            'status_text': self.get_status_text()
        })
        return data

    
    def get_status_text(self):
        texts = {
            'pending': '待分发',
            'processing': '分发中',
            'submitted': '已提交/审核中',
            'success': '已发布',
            'failed': '发布失败',
            'cancelled': '已取消',
        }
        return texts.get(self.status, self.status)

    def get_platform_name(self):
        names = {
            'weixin': '视频号',
            'douyin': '抖音',
            'xiaohongshu': '小红书',
            'bilibili': 'bilibili',
            'weibo': '新浪微博',
        }
        return names.get(self.platform or '', self.platform or '未选择平台')


class TaskLog(db.Model):
    """任务日志表"""
    __tablename__ = 'task_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('distribute_tasks.id'), nullable=False)
    action = db.Column(db.String(50))  # create/start/success/fail/retry
    message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return to_dict_from_db(self)

class VideoStats(db.Model):
    """视频统计数据表"""
    __tablename__ = 'video_stats'
    
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('distribute_tasks.id'), nullable=False)
    platform = db.Column(db.String(50), nullable=False)
    
    # 统计数据
    view_count = db.Column(db.BigInteger, default=0)
    like_count = db.Column(db.BigInteger, default=0)
    comment_count = db.Column(db.BigInteger, default=0)
    share_count = db.Column(db.BigInteger, default=0)
    favorite_count = db.Column(db.BigInteger, default=0)
    danmu_count = db.Column(db.BigInteger, default=0)  # 弹幕数(bilibili)
    coin_count = db.Column(db.BigInteger, default=0)  # 投币数(bilibili)
    
    # 粉丝数据
    follower_increase = db.Column(db.BigInteger, default=0)
    
    recorded_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return to_dict_from_db(self)



class PlatformAccount(db.Model):
    """平台账号绑定表"""
    __tablename__ = 'platform_accounts'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    platform = db.Column(db.String(50), nullable=False)  # weixin/douyin/xiaohongshu/bilibili/weibo
    account_name = db.Column(db.String(100))
    account_id = db.Column(db.String(100))
    avatar_url = db.Column(db.String(500))  # 头像URL
    fans_count = db.Column(db.Integer, default=0)  # 粉丝数
    follow_count = db.Column(db.Integer, default=0)  # 关注数
    video_count = db.Column(db.Integer, default=0)  # 视频数
    like_count = db.Column(db.Integer, default=0)  # 获赞数
    description = db.Column(db.Text)  # 描述
    raw_data = db.Column(db.Text)  # 原始JSON数据
    status = db.Column(db.String(20), default='active')  # active/expired/binded
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        data = to_dict_from_db(self)
        data.update({
            'platform_name': self.get_platform_name()
        })

        return data
    
    def get_platform_name(self):
        names = {
            'weixin': '视频号',
            'douyin': '抖音',
            'xiaohongshu': '小红书',
            'bilibili': 'bilibili',
            'weibo': '新浪微博',
            'pending': '待选择平台'
        }
        return names.get(self.platform, self.platform)


class PlatformVideo(db.Model):
    """平台视频表 - 存储从平台抓取的真实视频数据"""
    __tablename__ = 'platform_videos'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    platform = db.Column(db.String(50), nullable=False)
    account_id = db.Column(db.String(100))  # 平台账号ID
    
    # 平台视频信息
    item_id = db.Column(db.String(100), nullable=False)  # 平台视频ID
    title = db.Column(db.String(500))
    description = db.Column(db.Text)
    caption = db.Column(db.String(500))  # 标题/说明
    cover_url = db.Column(db.String(500))
    h_cover_url = db.Column(db.String(500))  # 横向封面
    video_url = db.Column(db.String(500))
    audio_url = db.Column(db.String(500))  # 音频URL
    download_url = db.Column(db.String(500))  # 下载URL
    
    # 发布信息
    publish_time = db.Column(db.DateTime)
    duration = db.Column(db.BigInteger)  # 视频时长(毫秒)
    video_type = db.Column(db.String(20), default='video')  # video/image
    
    # 统计数据
    play_count = db.Column(db.BigInteger, default=0)  # 播放量
    like_count = db.Column(db.BigInteger, default=0)
    comment_count = db.Column(db.BigInteger, default=0)
    share_count = db.Column(db.BigInteger, default=0)
    favorite_count = db.Column(db.BigInteger, default=0)
    coin_count = db.Column(db.BigInteger, default=0)  # 投币数(B站)
    
    # 原始数据（JSON格式存储平台返回的原始数据）
    raw_data = db.Column(db.Text)
    
    # 状态
    status = db.Column(db.String(20), default='public')  # private/public
    
    # 数据同步
    synced_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 唯一约束：同一用户同一平台的同一视频
    __table_args__ = (
        db.UniqueConstraint('user_id', 'platform', 'item_id', name='unique_platform_video'),
    )
    
    def to_dict(self):
        data = to_dict_from_db(self)
        data.update({
            'platform_name': self.get_platform_name()
        })

        return data

    def get_platform_name(self):
        names = {
            'weixin': '视频号',
            'douyin': '抖音',
            'xiaohongshu': '小红书',
            'bilibili': 'bilibili',
            'weibo': '新浪微博',
            'pending': '待选择平台'
        }
        return names.get(self.platform, self.platform)

