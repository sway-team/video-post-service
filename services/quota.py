# -*- coding: utf-8 -*-
"""
token 计费：所有"消耗算力"的能力都从这里扣额度。

单价可用环境变量覆盖，方便上线后调价：
    QUOTA_TEXT_UNIT      文案：每篇（每个变体）消耗
    QUOTA_IMAGE_UNIT     图片：每张
    QUOTA_AUDIO_UNIT     音频：每 100 字
    QUOTA_SCRIPT_UNIT    剧本：每部
    QUOTA_VIDEO_UNIT     视频：每条（当前为网页模板 Canvas 动画工程）
"""
import os

from sqlalchemy import func

from models import db, TokenLog


def _unit(key, default):
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


PRICES = {
    'text': lambda: _unit('QUOTA_TEXT_UNIT', 10),
    'image': lambda: _unit('QUOTA_IMAGE_UNIT', 50),
    'audio': lambda: _unit('QUOTA_AUDIO_UNIT', 20),
    'script': lambda: _unit('QUOTA_SCRIPT_UNIT', 30),
    'video': lambda: _unit('QUOTA_VIDEO_UNIT', 200),
}


def price(kind, units=1):
    """估算某次生成要花多少 token"""
    fn = PRICES.get(kind)
    base = fn() if fn else 0
    return base * max(1, int(units or 1))


class InsufficientBalance(Exception):
    def __init__(self, need, balance):
        super().__init__('token 不足')
        self.need = need
        self.balance = balance


def _log(user, kind, amount, reason, ref_type=None, ref_id=None, operator_id=None):
    entry = TokenLog(
        user_id=user.id,
        kind=kind,
        amount=amount,
        balance_after=user.token_balance or 0,
        reason=(reason or '')[:200],
        ref_type=ref_type,
        ref_id=ref_id,
        operator_id=operator_id,
    )
    db.session.add(entry)
    return entry


def consume(user, amount, reason, ref_type=None, ref_id=None):
    """扣额度。成功返回扣完后的余额，不足抛 InsufficientBalance。"""
    amount = max(0, int(amount or 0))
    if amount == 0:
        return user.token_balance or 0
    balance = user.token_balance or 0
    if balance < amount:
        raise InsufficientBalance(amount, balance)
    user.token_balance = balance - amount
    user.token_used = (user.token_used or 0) + amount
    _log(user, 'consume', -amount, reason, ref_type, ref_id)
    db.session.commit()
    return user.token_balance


def grant(user, amount, reason, ref_type=None, ref_id=None, operator_id=None):
    """充值/赠送额度"""
    amount = int(amount or 0)
    if amount == 0:
        return user.token_balance or 0
    user.token_balance = (user.token_balance or 0) + amount
    _log(user, 'grant' if amount > 0 else 'adjust', amount, reason, ref_type, ref_id, operator_id)
    db.session.commit()
    return user.token_balance


def refund(user, amount, reason, ref_type=None, ref_id=None):
    """生成失败时把额度退回去"""
    amount = max(0, int(amount or 0))
    if amount == 0:
        return user.token_balance or 0
    user.token_balance = (user.token_balance or 0) + amount
    user.token_used = max(0, (user.token_used or 0) - amount)
    _log(user, 'refund', amount, reason, ref_type, ref_id)
    db.session.commit()
    return user.token_balance


def summary(user):
    """额度概览，给前端展示"""
    consumed = db.session.query(func.coalesce(func.sum(TokenLog.amount), 0)).filter(
        TokenLog.user_id == user.id, TokenLog.kind == 'consume').scalar() or 0
    return {
        'balance': user.token_balance or 0,
        'used': user.token_used or 0,
        'consumed_total': abs(int(consumed)),
        'membership_level': user.membership_level or 'free',
        'membership_active': user.membership_active,
        'membership_expire_at': user.membership_expire_at.isoformat() if user.membership_expire_at else None,
        'prices': {kind: fn() for kind, fn in PRICES.items()},
    }
