# 服务层模块
# -*- coding: utf-8 -*-
"""
核心模块
"""

def json_ret(code, msg=None, data="", **kwargs):
    if msg is None:
        msg = error_text.get(code, '未知错误')
    if data is None:
        data = ""
    result = {"code": code, "data": data, "msg": msg}
    # 支持额外的字段如 pagination, meta
    result.update(kwargs)
    return result

error_text = {
    0: '操作成功',
    1: '参数错误',
    2: '数据保存失败，请重试',
    3: '缺少必要的参数',
    5: '两次输入密码不一致，请检查',
    6: '该手机号已注册，请直接登录',
    7: '错误的手机号和密码',
    8: '不识别的图片格式',
    9: '已有相同标题的文章存在',
    10: '请正确填写手机号',
    11: '上次发送的验证码尚未过期',
    12: '已存在相同数据',
    13: '未登录',
    14: '未授权',
    15: '数据配置错误，请联系管理员',
    16: '验证码错误',
    17: '接口错误，请稍后再试',
    18: 'token 额度不足，请充值或开通会员',
    19: '资源不存在或无权访问'
}