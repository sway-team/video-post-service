#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
视频分发工具 - API 接口测试
测试流程：
1. 新建一个测试用户
2. 通过这个用户完成所有测试
3. 最后删除这个用户相关的所有数据
"""

import requests
import json
import sys
import time
from typing import Dict, Any, Optional

# 配置
BASE_URL = "http://localhost:5078"
API_BASE = f"{BASE_URL}/api"

class APITester:
    def __init__(self):
        self.session = requests.Session()
        self.token = None
        self.user_id = None
        self.test_phone = None
        self.test_results = []
        
    def log(self, method: str, path: str, status: int, ok: bool, msg: str = ""):
        symbol = "✓" if ok else "✗"
        self.test_results.append({
            "method": method,
            "path": path,
            "status": status,
            "ok": ok,
            "msg": msg
        })
        print(f"  [{symbol}] {method:6} {path:45} {status:3} {msg}")
    
    def request(self, method: str, path: str, data: Dict = None, 
                params: Dict = None, need_auth: bool = True, retry: int = 3) -> Dict[str, Any]:
        """发送请求（带重试机制）"""
        url = f"{API_BASE}{path}"
        headers = {"Content-Type": "application/json"}
        
        if need_auth and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        
        last_error = None
        for attempt in range(retry):
            try:
                if method == "GET":
                    resp = self.session.get(url, params=params, headers=headers, timeout=10)
                elif method == "POST":
                    resp = self.session.post(url, json=data, headers=headers, timeout=120)
                elif method == "PUT":
                    resp = self.session.put(url, json=data, headers=headers, timeout=10)
                elif method == "DELETE":
                    resp = self.session.delete(url, headers=headers, timeout=10)
                else:
                    return {"code": -1, "msg": f"Unknown method: {method}"}
                
                try:
                    return resp.json()
                except:
                    return {"code": resp.status_code, "msg": resp.text[:200]}
                    
            except Exception as e:
                last_error = str(e)
                if attempt < retry - 1:
                    time.sleep(0.5)  # 重试前等待
                    
        return {"code": -1, "msg": last_error or "Request failed"}

    def assert_ok(self, result: Dict, method: str, path: str) -> bool:
        """检查返回结果"""
        if "code" in result:
            ok = result.get("code") == 0
            self.log(method, path, result.get("code"), ok, result.get("msg", ""))
            return ok
        else:
            self.log(method, path, 200, False, result)
            return False

    # ==================== 初始化：创建测试用户 ====================
    def setup_user(self):
        """创建测试用户并登录"""
        print("\n" + "="*70)
        print("🔧 初始化：创建测试用户")
        print("="*70)
        
        # 生成唯一手机号
        self.test_phone = f"138{int(time.time()) % 100000000:08d}"
        print(f"  📱 测试手机号: {self.test_phone}")
        
        # 注册
        result = self.request("POST", "/auth/register", {
            "phone": self.test_phone,
            "password": "test123456",
            "nickname": "API测试用户"
        }, need_auth=False)
        
        if result.get("code") == 0:
            print(f"  ✓ 用户注册成功")
        elif "已注册" in result.get("msg", ""):
            print(f"  ⚠ 用户已存在，尝试登录")
        else:
            print(f"  ✗ 注册失败: {result.get('msg')}")
        
        # 短信验证码登录
        result = self.request("POST", "/auth/login/sms", {
            "phone": self.test_phone,
            "code": "123456"
        }, need_auth=False)
        
        if result.get("code") == 0:
            self.token = result.get("data", {}).get("token")
            self.user_id = result.get("data", {}).get("user", {}).get("id")
            print(f"  ✓ 登录成功，Token获取成功")
            print(f"  ✓ 用户ID: {self.user_id}")
        else:
            print(f"  ✗ 登录失败: {result.get('msg')}")
            sys.exit(1)

    # ==================== 清理：删除测试用户数据 ====================
    def cleanup_user(self):
        """删除测试用户的所有数据"""
        print("\n" + "="*70)
        print("🧹 清理：删除测试用户数据")
        print("="*70)
        
        # 通过数据库 API 删除用户数据
        tables_to_clean = [
            "task_logs",
            "distribute_tasks", 
            "media_folders",
            "medias",
            "text_media_folders",
            "text_medias",
            "scripts",
            "audio_tasks"
        ]
        
        for table in tables_to_clean:
            result = self.request("POST", "/database/query", {
                "sql": f"DELETE FROM {table} WHERE user_id = {self.user_id}"
            })
            if result.get("code") == 0:
                deleted = result.get("data", {}).get("rowcount", 0)
                print(f"  ✓ 清空表 {table}: {deleted} 条")
            else:
                print(f"  - 表 {table}: {result.get('msg', '跳过')}")
        
        # 删除用户
        result = self.request("POST", "/database/query", {
            "sql": f"DELETE FROM users WHERE id = {self.user_id}"
        })
        if result.get("code") == 0:
            print(f"  ✓ 删除用户 {self.test_phone} (ID: {self.user_id})")
        else:
            print(f"  ✗ 删除用户失败: {result.get('msg')}")

    # ==================== 认证相关 ====================
    def test_auth(self):
        """测试认证接口"""
        print("\n" + "="*70)
        print("1. 认证模块 (auth)")
        print("="*70)
        
        # 1.1 获取当前用户
        result = self.request("GET", "/auth/me")
        self.assert_ok(result, "GET", "/auth/me")
        
        # 1.2 登出
        result = self.request("POST", "/auth/logout")
        self.assert_ok(result, "POST", "/auth/logout")
        
        # 重新登录
        result = self.request("POST", "/auth/login/sms", {
            "phone": self.test_phone,
            "code": "123456"
        }, need_auth=False)
        if result.get("code") == 0:
            self.token = result.get("data", {}).get("token")

    # ==================== 素材相关 ====================
    def test_medias(self):
        """测试素材接口"""
        print("\n" + "="*70)
        print("2. 素材模块 (medias)")
        print("="*70)
        
        # 2.1 获取素材列表
        result = self.request("GET", "/medias")
        self.assert_ok(result, "GET", "/medias")
        
        # 2.2 获取素材文件夹
        result = self.request("GET", "/medias/folders")
        self.assert_ok(result, "GET", "/medias/folders")
        
        # 2.3 创建文件夹
        result = self.request("POST", "/medias/folders", {
            "name": "测试文件夹"
        })
        folder_ok = self.assert_ok(result, "POST", "/medias/folders")
        folder_id = result.get("data", {}).get("id", 1) if result.get("code") == 0 else 1
        
        # 2.4 更新文件夹
        result = self.request("PUT", f"/medias/folders/{folder_id}", {
            "name": "新文件夹名"
        })
        self.assert_ok(result, "PUT", f"/medias/folders/{folder_id}")

    # ==================== 文本素材相关 ====================
    def test_text_medias(self):
        """测试文本素材接口"""
        print("\n" + "="*70)
        print("3. 文本素材模块 (text_medias)")
        print("="*70)
        
        # 3.1 获取文本列表
        result = self.request("GET", "/text-medias")
        self.assert_ok(result, "GET", "/text-medias")
        
        # 3.2 创建文本素材
        result = self.request("POST", "/text-medias", {
            "title": "测试文本",
            "content": "这是测试内容",
            "tags": "测试,标签",
            "source_type": "manual"
        })
        text_ok = self.assert_ok(result, "POST", "/text-medias")
        # 从嵌套的 text_media 对象中获取 ID
        text_data = result.get("data", {}).get("text_media", {})
        text_id = text_data.get("id", 1) if result.get("code") == 0 else 1
        
        # 3.3 获取文本详情
        result = self.request("GET", f"/text-medias/{text_id}")
        self.assert_ok(result, "GET", f"/text-medias/{text_id}")
        
        # 3.4 更新文本素材
        if text_ok:
            result = self.request("PUT", f"/text-medias/{text_id}", {
                "title": "更新后的标题",
                "content": "更新后的内容"
            })
            self.assert_ok(result, "PUT", f"/text-medias/{text_id}")
        
        # 3.5 获取文本文件夹
        result = self.request("GET", "/text-medias/folders")
        self.assert_ok(result, "GET", "/text-medias/folders")
        
        # 3.6 创建文本文件夹
        result = self.request("POST", "/text-medias/folders", {
            "name": "文本文件夹"
        })
        self.assert_ok(result, "POST", "/text-medias/folders")
        
        # 3.7 获取文本统计
        result = self.request("GET", "/text-medias/stats")
        self.assert_ok(result, "GET", "/text-medias/stats")

    # ==================== 剧本相关 ====================
    def test_scripts(self):
        """测试剧本接口"""
        print("\n" + "="*70)
        print("4. 剧本模块 (scripts)")
        print("="*70)
        
        # 4.1 获取剧本列表
        result = self.request("GET", "/scripts")
        self.assert_ok(result, "GET", "/scripts")
        
        # 4.2 创建剧本
        result = self.request("POST", "/scripts/create", {
            "title": "测试剧本",
            "text_media_id": 1,
            "script_type": "story",
            "num_characters": 2
        })
        script_ok = self.assert_ok(result, "POST", "/scripts/create")
        # 从返回数据中获取 ID
        script_data = result.get("data", {})
        if isinstance(script_data, dict):
            script_id = script_data.get("id", 1)
        else:
            script_id = 1
        
        # 4.3 获取剧本详情
        result = self.request("GET", f"/scripts/{script_id}")
        self.assert_ok(result, "GET", f"/scripts/{script_id}")
        
        # 4.4 AI生成剧本
        result = self.request("POST", "/scripts/generate", {
            "text_content": "这是一个测试故事",
            "script_type": "story",
            "num_characters": 3,
            "use_ai": False  # 不用AI生成
        })
        self.assert_ok(result, "POST", "/scripts/generate")
        
        # 4.5 更新剧本
        if script_ok:
            result = self.request("PUT", f"/scripts/{script_id}", {
                "title": "更新后的剧本"
            })
            self.assert_ok(result, "PUT", f"/scripts/{script_id}")
        
        # 4.6 获取剧本角色列表
        result = self.request("GET", f"/scripts/{script_id}/characters")
        self.assert_ok(result, "GET", f"/scripts/{script_id}/characters")
        
        # 4.7 添加角色（注意：后端字段是 character_name）
        char_name = f"角色{int(time.time()) % 1000}"
        result = self.request("POST", f"/scripts/{script_id}/characters", {
            "character_name": char_name,
            "description": "主角"
        })
        self.assert_ok(result, "POST", f"/scripts/{script_id}/characters")
        
        # 4.8 获取音色列表
        result = self.request("GET", "/scripts/voices")
        self.assert_ok(result, "GET", "/scripts/voices")
        
        # 4.9 初始化音色库
        result = self.request("POST", "/scripts/voices/init")
        self.assert_ok(result, "POST", "/scripts/voices/init")
        
        # 4.10 获取音频任务列表
        result = self.request("GET", "/scripts/audio-tasks")
        self.assert_ok(result, "GET", "/scripts/audio-tasks")
        
        # 4.11 获取剧本类型
        result = self.request("GET", "/scripts/types")
        self.assert_ok(result, "GET", "/scripts/types")

    # ==================== 任务相关 ====================
    def test_tasks(self):
        """测试任务接口"""
        print("\n" + "="*70)
        print("5. 任务模块 (tasks)")
        print("="*70)
        
        # 5.1 获取任务列表
        result = self.request("GET", "/tasks")
        self.assert_ok(result, "GET", "/tasks")
        
        # 5.2 创建任务（预期失败，因为没有上传实际媒体文件）
        result = self.request("POST", "/tasks", {
            "title": "测试任务"
        })
        # 预期返回 code=1（需要素材），这是正常的业务逻辑校验
        if result.get("code") == 1 and "素材" in result.get("msg", ""):
            print(f"  [✓] POST   /tasks                              {result.get('code')} (预期: 需要素材)")
            self.test_results.append({
                "method": "POST", "path": "/tasks", "status": result.get("code"), 
                "ok": True, "msg": "(预期: 需要素材)"
            })
        else:
            self.assert_ok(result, "POST", "/tasks")
        
        # 5.3 获取任务统计
        result = self.request("GET", "/tasks/stats")
        self.assert_ok(result, "GET", "/tasks/stats")

    # ==================== 统计相关 ====================
    def test_stats(self):
        """测试统计接口"""
        print("\n" + "="*70)
        print("6. 统计模块 (stats)")
        print("="*70)
        
        # 6.1 获取概览
        result = self.request("GET", "/stats/overview")
        self.assert_ok(result, "GET", "/stats/overview")
        
        # 6.2 获取平台统计
        result = self.request("GET", "/stats/platform")
        self.assert_ok(result, "GET", "/stats/platform")
        
        # 6.3 获取视频列表
        result = self.request("GET", "/stats/videos")
        self.assert_ok(result, "GET", "/stats/videos")
        
        # 6.4 获取趋势数据
        result = self.request("GET", "/stats/trend")
        self.assert_ok(result, "GET", "/stats/trend")

    # ==================== 数据库相关 ====================
    def test_database(self):
        """测试数据库接口"""
        print("\n" + "="*70)
        print("7. 数据库模块 (database)")
        print("="*70)
        
        # 7.1 获取统计
        result = self.request("GET", "/database/stats")
        self.assert_ok(result, "GET", "/database/stats")
        
        # 7.2 获取表列表
        result = self.request("GET", "/database/tables")
        self.assert_ok(result, "GET", "/database/tables")
        
        # 7.3 执行查询
        result = self.request("POST", "/database/query", {
            "sql": "SELECT COUNT(*) as cnt FROM users"
        })
        self.assert_ok(result, "POST", "/database/query")

    # ==================== 插件相关 ====================
    def test_plugin(self):
        """测试插件接口"""
        print("\n" + "="*70)
        print("8. 插件模块 (plugin)")
        print("="*70)
        
        # 8.1 获取待处理任务
        result = self.request("GET", "/plugin/tasks/sync")
        self.assert_ok(result, "GET", "/plugin/tasks/sync")

    # ==================== 运行所有测试 ====================
    def run_all(self):
        """运行所有测试"""
        print("\n" + "#"*70)
        print("# 视频分发工具 - API 接口测试")
        print("#"*70)
        
        try:
            # 1. 初始化：创建测试用户
            self.setup_user()
            
            # 2. 执行所有测试
            self.test_auth()
            self.test_medias()
            self.test_text_medias()
            self.test_scripts()
            self.test_tasks()
            self.test_stats()
            self.test_database()
            self.test_plugin()
            
            # 3. 清理：删除测试用户数据
            self.cleanup_user()
            
        except Exception as e:
            print(f"\n测试执行出错: {e}")
            import traceback
            traceback.print_exc()
        
        # 打印汇总
        print("\n" + "="*70)
        print("测试汇总")
        print("="*70)
        
        total = len(self.test_results)
        passed = sum(1 for r in self.test_results if r["ok"])
        failed = total - passed
        
        print(f"测试用户: {self.test_phone}")
        print(f"用户ID: {self.user_id}")
        print(f"总计: {total}")
        print(f"通过: {passed} ✓")
        print(f"失败: {failed} ✗")
        
        if failed > 0:
            print("\n失败的测试:")
            for r in self.test_results:
                if not r["ok"]:
                    print(f"  [{r['method']}] {r['path']} - {r['msg']}")
        
        return failed == 0

if __name__ == "__main__":
    tester = APITester()
    success = tester.run_all()
    print("\n" + "="*70)
    if success:
        print("✅ 所有测试通过！测试数据已清理完毕。")
    else:
        print("⚠️ 部分测试失败，请检查日志。")
    print("="*70)
    sys.exit(0 if success else 1)
