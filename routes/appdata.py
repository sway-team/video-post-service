# -*- coding: utf-8 -*-
"""
页面配置 API - 为 AppManager 提供页面配置数据 - 使用 DatabaseService
"""
from flask import Blueprint, abort, request
from routes.auth import get_current_user
from services import json_ret

appdata_bp = Blueprint('appdata', __name__)

pages = {
  'dashboard':{'name':'仪表盘'},
  'database':{'name':'数据库管理'},
  'distribute':{'name':'分发任务'},
  'medias':{'name':'素材库'},
  'scripts':{'name':'剧本库'},
  'voices':{'name':'音色管理'},
  'script-detail':{'name':'剧本详情'},
  'texts':{'name':'文本库'},
  'settings':{'name':'模型设置','data':{
      'hasModels':False
  }},
  'users':{'name':'用户与额度','data':{
      # 首屏占位数据，页面脚本拉完 /admin/overview 后会 reloadById 覆盖
      's':{'users':'-','members':'-','consumed':'-','balance':'-','revenue':'-','content':'-'},
      'hasUsers':False
  }}
}

@appdata_bp.route('/<string:page>', methods=['GET'])
def get_appdata(page):
    """
    获取页面配置数据
    
    返回 AppManager 所需的配置格式：
    {
        "code": 0,
        "data": {
            "page:info": { "user": {...}, "theme": "dark" },
            "page:attr": { ... },
            ...
        }
    }
    """

    if page not in pages.keys():
      return json_ret(1, '页面不存在')
  
    user = get_current_user()
  
    if not user:
        return json_ret(13)
    
    # 构建页面属性（组件配置）
    pageObj = pages.get(page)
    page_data = pageObj.get('data', {})
    pageName = pageObj.get('name', '视频分发工具')

    from services import quota
    page_data['page:info'] = {
        'user': user.to_dict(),
        'quota': quota.summary(user),
    }
    
    # 组装返回数据
    username = user.nickname
  
    data = {
       'header':{
          'title':pageObj['name']
        },
       'sidebar':{
          'pagename':pageName,
          'username': username,
          'avatar': username[0].upper(),
          'href': f'/app/{page}'
        },
        **page_data
    }
    
    return json_ret(0, None, data)


# def _get_page_data(page, user_id):
#     """获取页面数据"""
#     data = {}
    
#     try:
#         if page == 'strategy-list' or page == 'default':
#             # 获取策略列表
#             strategies = db.list('strategies', param={'user_id': user_id})
#             data['strategies'] = {
#                 'list': strategies or [],
#                 'total': len(strategies) if strategies else 0
#             }
        
#         if page == 'stock-pool' or page == 'default':
#             # 获取股票池列表（暂不支持）
#             data['stock_pools'] = {
#                 'list': [],
#                 'total': 0
#             }
        
#         if page == 'condition-editor' or page == 'default':
#             # 获取条件插件列表
#             plugins = db.list('plugins', param={'user_id': user_id})
#             data['plugins'] = {
#                 'list': plugins or [],
#                 'total': len(plugins) if plugins else 0
#             }
            
#             # 获取条件列表
#             conditions = db.list('strategy_conditions', param={'user_id': user_id})
#             data['conditions'] = {
#                 'list': conditions or [],
#                 'total': len(conditions) if conditions else 0
#             }
        
#     except Exception as e:
#         logger.warning(f"获取页面数据失败: {e}")
    
#     return data
