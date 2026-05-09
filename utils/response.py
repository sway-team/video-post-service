#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一 API 响应模块
提供标准化的 API 响应格式和错误处理
"""
from flask import jsonify
from typing import Any, Optional, Dict, List
from functools import wraps


class APIResponse:
    """统一 API 响应类"""

    # HTTP 状态码
    HTTP_OK = 200
    HTTP_CREATED = 201
    HTTP_NO_CONTENT = 204
    HTTP_BAD_REQUEST = 400
    HTTP_UNAUTHORIZED = 401
    HTTP_FORBIDDEN = 403
    HTTP_NOT_FOUND = 404
    HTTP_CONFLICT = 409
    HTTP_SERVER_ERROR = 500

    # 业务状态码
    CODE_SUCCESS = 0
    CODE_ERROR = -1
    CODE_PARAM_ERROR = 400
    CODE_AUTH_ERROR = 401
    CODE_PERMISSION_ERROR = 403
    CODE_NOT_FOUND = 404
    CODE_SERVER_ERROR = 500

    @staticmethod
    def success(data: Any = None, message: str = "操作成功", meta: Optional[Dict] = None) -> tuple:
        """
        成功响应

        Args:
            data: 响应数据
            message: 成功消息
            meta: 额外的元数据（如分页信息）

        Returns:
            (response, status_code)
        """
        response = {
            "code": APIResponse.CODE_SUCCESS,
            "success": True,
            "message": message,
            "data": data
        }
        if meta:
            response["meta"] = meta

        return jsonify(response), APIResponse.HTTP_OK

    @staticmethod
    def created(data: Any = None, message: str = "创建成功") -> tuple:
        """创建成功响应"""
        response = {
            "code": APIResponse.CODE_SUCCESS,
            "success": True,
            "message": message,
            "data": data
        }
        return jsonify(response), APIResponse.HTTP_CREATED

    @staticmethod
    def paginated(
        data: List,
        page: int,
        page_size: int,
        total: int,
        message: str = "获取成功"
    ) -> tuple:
        """
        分页响应

        Args:
            data: 数据列表
            page: 当前页码
            page_size: 每页大小
            total: 总数
            message: 消息

        Returns:
            (response, status_code)
        """
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0

        response = {
            "code": APIResponse.CODE_SUCCESS,
            "success": True,
            "message": message,
            "data": data,
            "pagination": {
                "page": page,
                "pageSize": page_size,
                "total": total,
                "totalPages": total_pages,
                "hasNext": page < total_pages,
                "hasPrev": page > 1
            }
        }
        return jsonify(response), APIResponse.HTTP_OK

    @staticmethod
    def error(
        message: str,
        code: int = CODE_ERROR,
        status_code: int = HTTP_BAD_REQUEST,
        errors: Optional[List] = None
    ) -> tuple:
        """
        错误响应

        Args:
            message: 错误消息
            code: 业务状态码
            status_code: HTTP 状态码
            errors: 详细的错误列表

        Returns:
            (response, status_code)
        """
        response = {
            "code": code,
            "success": False,
            "message": message
        }
        if errors:
            response["errors"] = errors

        return jsonify(response), status_code

    @staticmethod
    def param_error(message: str = "参数错误", errors: Optional[List] = None) -> tuple:
        """参数错误响应"""
        return APIResponse.error(
            message=message,
            code=APIResponse.CODE_PARAM_ERROR,
            status_code=APIResponse.HTTP_BAD_REQUEST,
            errors=errors
        )

    @staticmethod
    def unauthorized(message: str = "未登录或登录已过期") -> tuple:
        """未授权响应"""
        return APIResponse.error(
            message=message,
            code=APIResponse.CODE_AUTH_ERROR,
            status_code=APIResponse.HTTP_UNAUTHORIZED
        )

    @staticmethod
    def forbidden(message: str = "没有权限") -> tuple:
        """禁止访问响应"""
        return APIResponse.error(
            message=message,
            code=APIResponse.CODE_PERMISSION_ERROR,
            status_code=APIResponse.HTTP_FORBIDDEN
        )

    @staticmethod
    def not_found(resource: str = "资源") -> tuple:
        """资源不存在响应"""
        return APIResponse.error(
            message=f"{resource}不存在",
            code=APIResponse.CODE_NOT_FOUND,
            status_code=APIResponse.HTTP_NOT_FOUND
        )

    @staticmethod
    def server_error(message: str = "服务器内部错误") -> tuple:
        """服务器错误响应"""
        return APIResponse.error(
            message=message,
            code=APIResponse.CODE_SERVER_ERROR,
            status_code=APIResponse.HTTP_SERVER_ERROR
        )


def handle_api_error(f):
    """
    装饰器：统一捕获 API 路由中的异常
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except ValueError as e:
            return APIResponse.param_error(str(e))
        except PermissionError as e:
            return APIResponse.forbidden(str(e))
        except FileNotFoundError as e:
            return APIResponse.not_found(str(e))
        except Exception as e:
            import traceback
            traceback.print_exc()
            return APIResponse.server_error(f"操作失败: {str(e)}")
    return decorated_function


def require_auth(f):
    """
    装饰器：要求用户登录
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from routes.auth import get_current_user
        user = get_current_user()
        if not user:
            return APIResponse.unauthorized()
        return f(*args, **kwargs)
    return decorated_function
