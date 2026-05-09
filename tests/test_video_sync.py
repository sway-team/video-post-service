#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
视频同步接口测试用例
"""

import requests
import json

# 测试数据
test_data = {
    "platform": "douyin",
    "videos": [
        {
            "account_id": "test_account_12345",
            "audio_url": "https://example.com/test/audio.mp3",
            "caption": "#测试 #测试数据 #示例",
            "comment_count": 10,
            "cover_url": "https://example.com/test/cover.jpg",
            "description": "这是一个测试视频的描述。 #测试 #测试数据 #示例",
            "download_url": "https://example.com/test/video.mp4",
            "duration": 30.0,
            "favorite_count": 25,
            "h_cover_url": "https://example.com/test/cover_hd.jpg",
            "item_id": "test_video_12345",
            "like_count": 100,
            "platform": "douyin",
            "play_count": 1000,
            "publish_time": 1700000000,
            "raw_data": {"test": "data"},
            "share_count": 5,
            "share_url": "https://www.douyin.com/video/test_video_12345",
            "title": "测试视频标题"
        }
    ]
}

def test_video_sync():
    """测试视频同步接口"""
    
    # API 端点
    url = "http://localhost:5078/api/plugin/video/sync"
    
    # 请求头
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer your_token_here"  # 需要替换为实际token
    }
    
    try:
        print("发送请求到:", url)
        print("请求数据:", json.dumps(test_data, ensure_ascii=False, indent=2))
        
        # 发送POST请求
        response = requests.post(url, json=test_data, headers=headers)
        
        print(f"响应状态码: {response.status_code}")
        print(f"响应内容: {response.text}")
        
        # 解析响应
        if response.status_code == 200:
            result = response.json()
            if result.get('code') == 0:
                print("✅ 同步成功!")
                print(f"响应数据: {json.dumps(result, ensure_ascii=False, indent=2)}")
            else:
                print(f"❌ 同步失败: {result.get('message', '未知错误')}")
        else:
            print(f"❌ 请求失败: HTTP {response.status_code}")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ 请求异常: {e}")
    except json.JSONDecodeError as e:
        print(f"❌ JSON解析异常: {e}")
    except Exception as e:
        print(f"❌ 未知异常: {e}")

if __name__ == "__main__":
    test_video_sync()
