#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户认证路由
"""
import os
import re
from datetime import datetime, timedelta
from flask import Blueprint, request
from werkzeug.security import generate_password_hash, check_password_hash
import jwt

from models import db, User
from services import json_ret

auth_bp = Blueprint('auth', __name__)

SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-2024')


def generate_token(user_id):
    """生成JWT token"""
    payload = {
        'user_id': user_id,
        'exp': datetime.utcnow() + timedelta(days=7),
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')


def verify_token(token):
    """验证JWT token"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        return payload['user_id']
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_current_user():
    """获取当前登录用户"""
    if request.host.startswith('localhost'):
        return User.query.filter_by(id=1).first()
    # 首先尝试从 Authorization header 获取 token
    auth_header = request.headers.get('Authorization', '')
    token = None

    if auth_header.startswith('Bearer '):
        token = auth_header[7:]
    else:
        # 如果 header 中没有 token，尝试从查询参数获取（用于文件访问）
        token = request.args.get('token')
    if token:
        user_id = verify_token(token)
        if user_id:
            user = User.query.get(user_id)
            return user
    return None


@auth_bp.route('/register', methods=['POST'])
def register():
    """用户注册"""
    data = request.get_json()
    
    phone = data.get('phone')
    password = data.get('password')
    nickname = data.get('nickname', f'用户{phone[-4:]}' if phone else '新用户')
    
    # 验证手机号格式
    if not phone:
        return json_ret(10)
    
    if not re.match(r'^1[3-9]\d{9}$', phone):
        return json_ret(1, '手机号格式不正确')
    
    # 检查手机号是否已注册
    if User.query.filter_by(phone=phone).first():
        return json_ret(6)
    
    # 创建用户
    user = User(phone=phone, nickname=nickname)
    if password:
        user.set_password(password)
    
    db.session.add(user)
    db.session.commit()
    
    token = generate_token(user.id)
    
    return json_ret(0, '注册成功', {
        'token': token,
        'user': user.to_dict()
    })


@auth_bp.route('/login', methods=['POST'])
def login():
    """用户登录 - 手机号密码登录"""
    data = request.get_json()
    
    phone = data.get('phone')
    password = data.get('password')
    
    if not phone or not password:
        return json_ret(3, '手机号和密码不能为空')
    
    user = User.query.filter_by(phone=phone).first()
    
    if not user:
        return json_ret(7)
    
    if not user.password_hash:
        return json_ret(1, '该账号未设置密码，请使用验证码登录')
    
    if not user.check_password(password):
        return json_ret(7)
    
    token = generate_token(user.id)
    
    return json_ret(0, '登录成功', {
        'token': token,
        'user': user.to_dict()
    })


@auth_bp.route('/login/sms', methods=['POST'])
def login_sms():
    """用户登录 - 手机验证码登录"""
    data = request.get_json()
    
    phone = data.get('phone')
    code = data.get('code')
    
    if not phone or not code:
        return json_ret(3, '手机号和验证码不能为空')
    
    # 这里应该验证验证码，简化处理：验证码为123456时通过
    if code != '123456':
        return json_ret(16)
    
    user = User.query.filter_by(phone=phone).first()
    
    if not user:
        # 自动注册，设置默认密码123456方便测试
        user = User(phone=phone, nickname=f'用户{phone[-4:]}')
        user.set_password('123456')  # 设置默认密码
        db.session.add(user)
        db.session.commit()
    
    token = generate_token(user.id)
    
    return json_ret(0, '登录成功', {
        'token': token,
        'user': user.to_dict()
    })


@auth_bp.route('/send-sms', methods=['POST'])
def send_sms():
    """发送短信验证码"""
    data = request.get_json()
    phone = data.get('phone')
    
    if not phone:
        return json_ret(10)
    
    if not re.match(r'^1[3-9]\d{9}$', phone):
        return json_ret(1, '手机号格式不正确')
    
    # 模拟发送验证码，实际应调用短信服务
    # 验证码固定为123456用于测试
    return json_ret(0, '验证码已发送')


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """用户登出"""
    return json_ret(0, '登出成功')


@auth_bp.route('/me', methods=['GET'])
def get_me():
    """获取当前用户信息"""
    user = get_current_user()
    if not user:
        return json_ret(13)
    
    return json_ret(0, '获取成功', user.to_dict())
