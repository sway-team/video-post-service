#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户认证路由

账号体系的三个入口：
1. 手机号 + 密码登录/注册（正式使用）
2. 手机号 + 短信验证码登录（验证码走短信服务，本地用测试码）
3. 管理员账号（role=admin）可管理其他用户与额度

注意：已经移除了"host 是 localhost 就自动登录成 1 号用户"的后门，
所有接口都必须带 JWT（header Authorization: Bearer xxx，或文件类请求用 ?token=xxx）。
"""
import os
import re
from datetime import datetime, timedelta

import jwt
from flask import Blueprint, request
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, User
from services import json_ret

auth_bp = Blueprint('auth', __name__)

SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-2024')
TOKEN_EXPIRE_DAYS = int(os.environ.get('TOKEN_EXPIRE_DAYS', '7'))
WELCOME_TOKENS = int(os.environ.get('WELCOME_TOKENS', '500'))
APP_ENV = os.environ.get('APP_ENV', 'dev')
SMS_TEST_CODE = os.environ.get('SMS_TEST_CODE', '123456' if APP_ENV != 'prod' else '')

PHONE_RE = re.compile(r'^1[3-9]\d{9}$')


def generate_token(user_id):
    """生成 JWT"""
    payload = {
        'user_id': user_id,
        'exp': datetime.utcnow() + timedelta(days=TOKEN_EXPIRE_DAYS),
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')


def verify_token(token):
    """校验 JWT，返回 user_id"""
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        return payload.get('user_id')
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


def get_current_user():
    """当前登录用户：优先 header，其次 ?token=（给 img/video/下载这类无法带 header 的请求用）"""
    auth_header = request.headers.get('Authorization', '')
    token = None
    if auth_header.startswith('Bearer '):
        token = auth_header[7:]
    else:
        token = request.args.get('token')

    user_id = verify_token(token)
    if not user_id:
        return None
    return User.query.get(user_id)


# ==================== 装饰器 ====================

def require_login(view):
    """要求登录"""
    from functools import wraps

    @wraps(view)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return json_ret(13)
        request.current_user = user
        return view(*args, **kwargs)
    return wrapper


def require_admin(view):
    """要求管理员身份"""
    from functools import wraps

    @wraps(view)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return json_ret(13)
        if not user.is_admin:
            return json_ret(14, '需要管理员权限')
        request.current_user = user
        return view(*args, **kwargs)
    return wrapper


def _login_payload(user):
    """登录/注册成功后统一返回结构"""
    user.last_login_at = datetime.utcnow()
    db.session.commit()
    return json_ret(0, '登录成功', {
        'token': generate_token(user.id),
        'user': user.to_dict()
    })


def _validate_password(password):
    if not password or len(password) < 6:
        return '密码至少 6 位'
    return None


# ==================== 注册 / 登录 ====================

@auth_bp.route('/register', methods=['POST'])
def register():
    """手机号 + 密码注册（验证码校验和注册一步完成）"""
    data = request.get_json(silent=True) or {}
    phone = (data.get('phone') or '').strip()
    password = data.get('password') or ''
    code = (data.get('code') or '').strip()
    nickname = (data.get('nickname') or '').strip() or (f'用户{phone[-4:]}' if phone else '新用户')

    if not phone:
        return json_ret(10)
    if not PHONE_RE.match(phone):
        return json_ret(1, '手机号格式不正确')
    err = _validate_password(password)
    if err:
        return json_ret(1, err)
    if SMS_TEST_CODE and code != SMS_TEST_CODE:
        return json_ret(16)
    if User.query.filter_by(phone=phone).first():
        return json_ret(6)

    user = User(phone=phone, nickname=nickname, role='user')
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    # 新用户赠送体验额度；第一个注册的用户直接升为管理员（本地部署场景）
    from services import quota
    if WELCOME_TOKENS:
        quota.grant(user, WELCOME_TOKENS, '新用户赠送')
    if not User.query.filter_by(role='admin').first():
        user.role = 'admin'
        db.session.commit()

    return _login_payload(user)


@auth_bp.route('/login', methods=['POST'])
def login():
    """手机号 + 密码登录"""
    data = request.get_json(silent=True) or {}
    phone = (data.get('phone') or '').strip()
    password = data.get('password') or ''

    if not phone or not password:
        return json_ret(3, '手机号和密码不能为空')

    user = User.query.filter_by(phone=phone).first()
    if not user:
        return json_ret(7)
    if not user.password_hash:
        return json_ret(1, '该账号未设置密码，请用验证码登录后在个人中心设置密码')
    if not user.check_password(password):
        return json_ret(7)

    return _login_payload(user)


@auth_bp.route('/login/sms', methods=['POST'])
def login_sms():
    """手机号 + 验证码登录，未注册则自动注册"""
    data = request.get_json(silent=True) or {}
    phone = (data.get('phone') or '').strip()
    code = (data.get('code') or '').strip()

    if not phone or not code:
        return json_ret(3, '手机号和验证码不能为空')
    if not SMS_TEST_CODE:
        return json_ret(16, '短信登录未开通，请使用密码登录')
    if code != SMS_TEST_CODE:
        return json_ret(16)

    user = User.query.filter_by(phone=phone).first()
    if not user:
        user = User(phone=phone, nickname=f'用户{phone[-4:]}', role='user')
        user.set_password('123456')
        db.session.add(user)
        db.session.commit()
        from services import quota
        if WELCOME_TOKENS:
            quota.grant(user, WELCOME_TOKENS, '新用户赠送')
        if not User.query.filter_by(role='admin').first():
            user.role = 'admin'
            db.session.commit()

    return _login_payload(user)


@auth_bp.route('/send-sms', methods=['POST'])
def send_sms():
    """发送短信验证码（本地未接短信服务，只做格式校验）"""
    data = request.get_json(silent=True) or {}
    phone = (data.get('phone') or '').strip()
    if not phone:
        return json_ret(10)
    if not PHONE_RE.match(phone):
        return json_ret(1, '手机号格式不正确')
    if APP_ENV == 'prod':
        return json_ret(1, '短信服务未配置')
    return json_ret(0, '测试环境验证码：%s' % SMS_TEST_CODE, {'test_code': SMS_TEST_CODE})


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """登出：JWT 无状态，前端丢 token 即可"""
    return json_ret(0, '登出成功')


# ==================== 当前用户 ====================

@auth_bp.route('/me', methods=['GET'])
@require_login
def get_me():
    user = request.current_user
    from services import quota
    return json_ret(0, '获取成功', {
        'user': user.to_dict(),
        'quota': quota.summary(user)
    })


@auth_bp.route('/profile', methods=['PUT'])
@require_login
def update_profile():
    """改昵称/头像"""
    user = request.current_user
    data = request.get_json(silent=True) or {}
    if 'nickname' in data:
        nickname = (data.get('nickname') or '').strip()
        if not nickname or len(nickname) > 30:
            return json_ret(1, '昵称需 1-30 个字符')
        user.nickname = nickname
    if 'avatar' in data:
        user.avatar = (data.get('avatar') or '')[:500]
    db.session.commit()
    return json_ret(0, '保存成功', user.to_dict())


@auth_bp.route('/password', methods=['PUT'])
@require_login
def change_password():
    """改密码：老密码校验，sms 注册的账号没有老密码时直接设置"""
    user = request.current_user
    data = request.get_json(silent=True) or {}
    old_password = data.get('old_password') or ''
    new_password = data.get('new_password') or ''

    err = _validate_password(new_password)
    if err:
        return json_ret(1, err)
    if user.password_hash and not user.check_password(old_password):
        return json_ret(7, '原密码不正确')

    user.password_hash = generate_password_hash(new_password)
    db.session.commit()
    return json_ret(0, '密码已更新')
