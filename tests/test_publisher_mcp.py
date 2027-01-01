#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault('VIDEO_POST_API_TOKEN', 'test-token')

import mcp_server


class FakeApi:
    def __init__(self, config):
        self.config = config

    def list_tasks(self, **kwargs):
        return {'items': [{'id': 1, 'platform': 'douyin', 'status': 'pending'}], 'total': 1}

    def list_videos(self, **kwargs):
        return [{'id': 8, 'title': '测试视频'}]


def test_mcp_initialize_and_tools():
    init = mcp_server.handle_message({
        'jsonrpc': '2.0',
        'id': 1,
        'method': 'initialize',
        'params': {},
    })
    assert init['result']['serverInfo']['name'] == 'video-post-service'

    tools = mcp_server.handle_message({
        'jsonrpc': '2.0',
        'id': 2,
        'method': 'tools/list',
        'params': {},
    })
    names = {tool['name'] for tool in tools['result']['tools']}
    assert {
        'video_list',
        'distribution_preview',
        'distribution_create',
        'publisher_start',
        'publisher_status',
    } <= names


def test_mcp_task_list_tool(monkeypatch):
    monkeypatch.setattr(mcp_server, 'ApiClient', FakeApi)
    response = mcp_server.handle_message({
        'jsonrpc': '2.0',
        'id': 3,
        'method': 'tools/call',
        'params': {'name': 'task_list', 'arguments': {'platform': 'douyin'}},
    })
    result = response['result']
    assert result['isError'] is False
    payload = json.loads(result['content'][0]['text'])
    assert payload['items'][0]['id'] == 1
