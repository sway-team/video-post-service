# -*- coding: utf-8 -*-
"""
管理端接口（/api/admin）：用户、额度、会员、订单、平台概览。

本地部署时，管理员就是注册的第一个账号；上云后同一套接口服务运营后台。
所有接口都要求 role=admin。
"""
from datetime import datetime, timedelta

from flask import Blueprint, request
from sqlalchemy import func

from models import db, User, TokenLog, MembershipOrder, Media, TextMedia, DistributeTask
from routes.auth import require_admin
from services import json_ret
from services import quota

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/overview', methods=['GET'])
@require_admin
def overview():
    """平台概览：用户数、消耗、订单、内容量"""
    total_consumed = db.session.query(func.coalesce(func.sum(TokenLog.amount), 0)).filter(
        TokenLog.kind == 'consume').scalar() or 0
    paid_orders = MembershipOrder.query.filter_by(status='paid').all()
    return json_ret(0, '获取成功', {
        'users': User.query.count(),
        'admins': User.query.filter_by(role='admin').count(),
        'members': User.query.filter(User.membership_level != 'free').count(),
        'token_consumed': abs(int(total_consumed)),
        'token_balance_total': int(db.session.query(func.coalesce(func.sum(User.token_balance), 0)).scalar() or 0),
        'orders_paid': len(paid_orders),
        'revenue_cny': float(sum(float(o.amount_cny or 0) for o in paid_orders)),
        'medias': Media.query.count(),
        'texts': TextMedia.query.count(),
        'tasks': DistributeTask.query.count(),
    })


@admin_bp.route('/users', methods=['GET'])
@require_admin
def list_users():
    """用户列表，支持 keyword / role / membership 过滤"""
    page = int(request.args.get('p') or request.args.get('page') or 1)
    size = min(100, int(request.args.get('size') or 20))
    keyword = (request.args.get('keyword') or '').strip()

    query = User.query
    if keyword:
        query = query.filter(db.or_(User.phone.like('%' + keyword + '%'), User.nickname.like('%' + keyword + '%')))
    role = request.args.get('role')
    if role:
        query = query.filter(User.role == role)

    pager = query.order_by(User.id.desc()).paginate(page=page, per_page=size, error_out=False)
    return json_ret(0, '获取成功', [u.to_dict() for u in pager.items],
                   p=page, size=size, total=pager.total)


@admin_bp.route('/users/<int:user_id>', methods=['GET'])
@require_admin
def user_detail(user_id):
    user = User.query.get(user_id)
    if not user:
        return json_ret(1, '用户不存在')
    logs = TokenLog.query.filter_by(user_id=user_id).order_by(TokenLog.id.desc()).limit(20).all()
    return json_ret(0, '获取成功', {
        'user': user.to_dict(),
        'quota': quota.summary(user),
        'logs': [l.to_dict() for l in logs],
    })


@admin_bp.route('/users/<int:user_id>/tokens', methods=['POST'])
@require_admin
def adjust_tokens(user_id):
    """给用户加减 token（正数充值，负数扣减）"""
    user = User.query.get(user_id)
    if not user:
        return json_ret(1, '用户不存在')
    data = request.get_json(silent=True) or {}
    try:
        amount = int(data.get('amount'))
    except (TypeError, ValueError):
        return json_ret(3, 'amount 需要是整数')
    reason = (data.get('reason') or '管理员调整').strip()

    operator = request.current_user
    if amount < 0 and (user.token_balance or 0) < abs(amount):
        return json_ret(1, '扣减额度超过用户当前余额')
    balance = quota.grant(user, amount, reason, ref_type='admin', operator_id=operator.id)
    return json_ret(0, '调整成功', {'balance': balance})


@admin_bp.route('/users/<int:user_id>/role', methods=['POST'])
@require_admin
def set_role(user_id):
    """设置角色 user/admin"""
    user = User.query.get(user_id)
    if not user:
        return json_ret(1, '用户不存在')
    data = request.get_json(silent=True) or {}
    role = (data.get('role') or '').strip()
    if role not in ('user', 'admin'):
        return json_ret(3, 'role 只能是 user 或 admin')
    if user.is_admin and role == 'user' and User.query.filter_by(role='admin').count() <= 1:
        return json_ret(1, '至少要保留一个管理员账号')
    user.role = role
    db.session.commit()
    return json_ret(0, '已更新', user.to_dict())


@admin_bp.route('/users/<int:user_id>/membership', methods=['POST'])
@require_admin
def set_membership(user_id):
    """手工开通会员（本地阶段替代支付回调）"""
    user = User.query.get(user_id)
    if not user:
        return json_ret(1, '用户不存在')
    data = request.get_json(silent=True) or {}
    plan = (data.get('plan') or '').strip()
    days = {'monthly': 30, 'yearly': 365}.get(plan)
    tokens = int(data.get('tokens') or 0)
    if not days:
        return json_ret(3, 'plan 只能是 monthly / yearly')
    if tokens:
        return json_ret(3, '赠送 token 请用 /tokens 接口')

    user.membership_level = plan
    base = user.membership_expire_at if user.membership_expire_at and user.membership_expire_at > datetime.utcnow() else datetime.utcnow()
    user.membership_expire_at = base + timedelta(days=days)

    order = MembershipOrder(
        user_id=user.id,
        order_no='ADM%s%04d' % (datetime.now().strftime('%y%m%d%H%M%S'), user.id),
        plan=plan,
        amount_cny=0,
        tokens=0,
        status='paid',
        paid_at=datetime.utcnow(),
    )
    db.session.add(order)
    db.session.commit()
    return json_ret(0, '会员已开通', user.to_dict())


@admin_bp.route('/token-logs', methods=['GET'])
@require_admin
def token_logs():
    """token 流水（可按 user_id 过滤）"""
    page = int(request.args.get('p') or 1)
    size = min(100, int(request.args.get('size') or 20))
    query = TokenLog.query
    user_id = request.args.get('user_id')
    if user_id:
        query = query.filter(TokenLog.user_id == int(user_id))
    pager = query.order_by(TokenLog.id.desc()).paginate(page=page, per_page=size, error_out=False)
    return json_ret(0, '获取成功', [l.to_dict() for l in pager.items],
                   p=page, size=size, total=pager.total)


@admin_bp.route('/orders', methods=['GET'])
@require_admin
def list_orders():
    page = int(request.args.get('p') or 1)
    size = min(100, int(request.args.get('size') or 20))
    pager = MembershipOrder.query.order_by(MembershipOrder.id.desc()).paginate(
        page=page, per_page=size, error_out=False)
    return json_ret(0, '获取成功', [o.to_dict() for o in pager.items],
                   p=page, size=size, total=pager.total)
