#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文案生成服务 - 调用 OpenAI 兼容接口（Ollama / LM Studio / vLLM / 云端均可）

环境变量：
    LLM_BASE_URL   默认 http://127.0.0.1:11434/v1
    LLM_API_KEY    默认 ollama（Ollama 不校验，但字段必填）
    LLM_MODEL      默认 qwen3.5:9b
"""
import json
import os
import re
from typing import Dict, List, Optional

import requests


class TextGenerator:
    """OpenAI 兼容协议的文案生成器"""

    #: 文案风格
    STYLES = {
        'grass': '种草推荐，口语化，有代入感，善用短句和感叹',
        'knowledge': '知识科普，条理清晰，先抛结论再解释',
        'story': '故事叙述，有情节有画面感，能引起共鸣',
        'promotion': '促销带货，突出卖点与紧迫感，引导行动',
        'news': '资讯播报，客观简洁，交代清楚时间地点人物',
    }

    def __init__(self, base_url: str = None, api_key: str = None, model: str = None):
        self.base_url = (base_url or os.environ.get('LLM_BASE_URL') or 'http://127.0.0.1:11434/v1').rstrip('/')
        self.api_key = api_key or os.environ.get('LLM_API_KEY') or 'ollama'
        self.model = model or os.environ.get('LLM_MODEL') or 'qwen3.5:9b'
        self.timeout = int(os.environ.get('LLM_TIMEOUT') or 180)

    # ==================== 基础能力 ====================

    def list_models(self) -> List[str]:
        """列出可用模型"""
        try:
            resp = requests.get(
                f'{self.base_url}/models',
                headers={'Authorization': f'Bearer {self.api_key}'},
                timeout=10
            )
            if resp.status_code != 200:
                return []
            return [m.get('id') for m in resp.json().get('data', []) if m.get('id')]
        except requests.RequestException:
            return []

    def is_available(self) -> bool:
        return bool(self.list_models())

    def chat(
        self,
        messages: List[Dict],
        temperature: float = 0.7,
        max_tokens: int = 4096
    ) -> str:
        """调用 /chat/completions，返回文本内容"""
        payload = {
            'model': self.model,
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens,
            'stream': False,
        }
        resp = requests.post(
            f'{self.base_url}/chat/completions',
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json',
            },
            json=payload,
            timeout=self.timeout
        )
        if resp.status_code != 200:
            raise RuntimeError(f'LLM 调用失败 HTTP {resp.status_code}: {resp.text[:300]}')

        data = resp.json()
        try:
            content = data['choices'][0]['message']['content']
        except (KeyError, IndexError):
            raise RuntimeError(f'LLM 返回格式异常: {str(data)[:300]}')

        # 部分模型会把思考过程带上，这里只保留最终答案
        if isinstance(content, str) and '<｜end▁of▁thinking｜>' in content:
            content = content.split('<｜end▁of▁thinking｜>')[-1]
        return content

    # ==================== 文案生成 ====================

    def generate_copy(
        self,
        topic: str,
        style: str = 'grass',
        platform: str = '通用',
        variants: int = 3,
        extra: str = None,
        temperature: float = 0.8,
        word_limit: int = 300
    ) -> Dict:
        """
        根据主题生成短视频/图文文案

        Args:
            topic: 主题或原始素材
            style: 风格 key，见 STYLES
            platform: 目标平台（抖音/视频号/小红书/通用）
            variants: 生成条数
            extra: 额外要求
            word_limit: 单条字数上限

        Returns:
            {'success': bool, 'items': [{'title', 'content', 'tags'}], 'model': str, 'error': str}
        """
        style_desc = self.STYLES.get(style, style)

        system_prompt = (
            '你是一位资深短视频文案策划，擅长为不同平台撰写高完播率的文案。'
            f'风格要求：{style_desc}。'
            f'投放平台：{platform}。'
            '严格输出 JSON，不要输出任何解释文字。'
        )

        user_prompt = f"""请围绕以下主题生成 {variants} 条不同角度的文案。

主题/素材：
{topic}

要求：
1. 每条文案控制在 {word_limit} 字以内，节奏明快，前 3 秒抓人
2. 标题不超过 20 字
3. 标签 3-6 个，不带 # 号
4. 各条之间角度要有明显差异，避免同质化
{'5. 额外要求：' + extra if extra else ''}

输出格式（严格 JSON）：
{{
  "items": [
    {{"title": "标题", "content": "正文文案", "tags": ["标签1", "标签2"]}}
  ]
}}"""

        try:
            content = self.chat(
                messages=[
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': user_prompt},
                ],
                temperature=temperature
            )
            items = self._parse_items(content)
            if not items:
                return {'success': False, 'error': '文案解析失败，请重试', 'items': []}
            return {'success': True, 'items': items, 'model': self.model}
        except Exception as e:
            return {'success': False, 'error': str(e), 'items': []}

    @staticmethod
    def _parse_items(content: str) -> List[Dict]:
        """从模型输出中提取 items 列表"""
        candidates = []

        # 去掉 markdown 代码块
        cleaned = re.sub(r'```(?:json)?|```', '', content or '').strip()

        try:
            candidates.append(json.loads(cleaned))
        except json.JSONDecodeError:
            for match in re.findall(r'\{[\s\S]*\}', cleaned):
                try:
                    candidates.append(json.loads(match))
                except json.JSONDecodeError:
                    continue

        for data in candidates:
            if isinstance(data, dict) and isinstance(data.get('items'), list):
                items = []
                for item in data['items']:
                    if not isinstance(item, dict):
                        continue
                    items.append({
                        'title': str(item.get('title', '')).strip(),
                        'content': str(item.get('content', '')).strip(),
                        'tags': [str(t).strip().lstrip('#') for t in (item.get('tags') or []) if str(t).strip()],
                    })
                if items:
                    return items
        return []


# 全局单例
text_generator = TextGenerator()
