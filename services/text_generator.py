#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文案生成服务 - 调用 OpenAI 兼容接口（Ollama / LM Studio / vLLM / 云端均可）

环境变量：
    LLM_BASE_URL   默认 http://127.0.0.1:11434/v1
    LLM_API_KEY    默认 ollama（Ollama 不校验，但字段必填）
    LLM_MODEL      默认 qwen3:8b；若服务端报模型不存在，会自动改用 /models 返回的第一个本地模型
"""
import json
import os
import re
from typing import Dict, List, Optional

import requests


class TextGenerator:
    """OpenAI 兼容协议的文案生成器"""

    #: 文案风格（一行摘要，给前端/日志看）
    STYLES = {
        'grass': '种草推荐，口语化，有代入感，善用短句和感叹',
        'knowledge': '知识科普，条理清晰，先抛结论再解释',
        'story': '故事叙述，有情节有画面感，能引起共鸣',
        'promotion': '促销带货，突出卖点与紧迫感，引导行动',
        'news': '资讯播报，客观简洁，交代清楚时间地点人物',
    }

    #: 每种风格的写作规范（要短要具体，长提示词会让本地小模型上下文溢出、输出被截断）
    STYLE_GUIDES = {
        'grass': {
            'role': '你是写真实使用体验的种草博主，不是广告文案作者。',
            'brief': '第一人称口语化，像跟朋友讲用后感；开头直接给结论或场景，不要客套；'
                     '至少一个具体细节（用了多久、质地手感、前后对比）；可以提一个小缺点；'
                     '结尾一句自然推荐，不写"快来买""链接在评论区"，少用网络热词堆叠。',
        },
        'knowledge': {
            'role': '你是能把专业知识讲给普通人听懂的科普作者。',
            'brief': '开头一句话抛结论，再解释为什么；用生活化类比讲机制，术语出现就随手解释；'
                     '结构为 结论→原因→常见误区→2-3 条可执行做法；给数字或条件，不写"适量""注意"这类空话。',
        },
        'story': {
            'role': '你是会讲短故事的内容作者。你写的是一个故事，不是把卖点包装成故事。',
            'brief': '必须是一个完整小故事：有人物（有名有姓或有明确身份）、有具体时间地点、'
                     '至少一句对话和三处感官细节（气味/声音/手感/天气）；'
                     '要有一个具体的麻烦或转折，再落到结果，情绪有起伏；'
                     '第一人称或第三人称限知视角，按时间顺序推进；结尾落回主题，用一句留白收住。'
                     '禁止商品介绍腔、卖点罗列、口播广告句式，禁止"这个故事告诉我们"式总结。',
        },
        'promotion': {
            'role': '你是转化型带货文案作者，写清卖点也写清"现在买为什么划算"。',
            'brief': '开头一句给利益点；2-3 个卖点各配证据（参数/场景/对比）；'
                     '明确适合谁、怎么买、什么时候买最划算；紧迫感必须真实，不编造活动。',
        },
        'news': {
            'role': '你是资讯编辑，写的是播报稿。',
            'brief': '开头一句话交代时间、地点、主体、事件；先事实后背景，数字与来源具体；'
                     '语气克制不评论，需要观点就标明来源；结尾一句交代影响或后续关注点。',
        },
    }

    def __init__(self, base_url: str = None, api_key: str = None, model: str = None):
        self.base_url = (base_url or os.environ.get('LLM_BASE_URL') or 'http://127.0.0.1:11434/v1').rstrip('/')
        self.api_key = api_key or os.environ.get('LLM_API_KEY') or 'ollama'
        self.model = model or os.environ.get('LLM_MODEL') or 'qwen3:8b'
        # 长文案（1000 字以上）在本地模型上开思考后可能跑几分钟，默认放宽
        self.timeout = int(os.environ.get('LLM_TIMEOUT') or 600)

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
        return self._chat_once(messages, temperature, max_tokens)['content']

    def _chat_once(self, messages: List[Dict], temperature: float, max_tokens: int) -> Dict:
        """单次请求，返回 content / reasoning_content / finish_reason"""
        payload = {
            'model': self.model,
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens,
            'stream': False,
        }

        def _post():
            return requests.post(
                f'{self.base_url}/chat/completions',
                headers={
                    'Authorization': f'Bearer {self.api_key}',
                    'Content-Type': 'application/json',
                },
                json=payload,
                timeout=self.timeout
            )

        resp = _post()

        # 本地模型常出现配置模型名和已 pull 模型不一致；404 时回退到服务端实际可用的第一个模型
        if resp.status_code == 404:
            available = self.list_models()
            if available and self.model not in available:
                self.model = available[0]
                payload['model'] = self.model
                resp = _post()

        if resp.status_code != 200:
            raise RuntimeError(f'LLM 调用失败 HTTP {resp.status_code}: {resp.text[:300]}')

        data = resp.json()
        try:
            choice = data['choices'][0]
        except (KeyError, IndexError):
            raise RuntimeError(f'LLM 返回格式异常: {str(data)[:300]}')

        msg = choice.get('message') or {}
        content = msg.get('content') or ''
        if isinstance(content, list):  # 部分服务返回分段结构
            content = ''.join(p.get('text', '') for p in content if isinstance(p, dict))
        content = self._strip_thinking(content)
        return {
            'content': content,
            'reasoning': msg.get('reasoning_content') or msg.get('reasoning') or '',
            'finish_reason': choice.get('finish_reason') or '',
            'raw': data,
        }

    @staticmethod
    def _strip_thinking(content: str) -> str:
        """部分模型会把思考过程带上，这里只保留最终答案"""
        if not isinstance(content, str):
            return ''
        if '<｜end▁of▁thinking｜>' in content:
            content = content.split('<｜end▁of▁thinking｜>')[-1]
        return content

    # ==================== 文案生成 ====================

    def generate_copy(
        self,
        topic: str,
        style: str = 'grass',
        platform: str = '通用',
        variants: int = 1,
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
        guide = self.STYLE_GUIDES.get(style, {})
        role = guide.get('role') or '你是资深中文内容策划，擅长为短视频与图文平台写稿。'
        brief = guide.get('brief') or ''

        system_prompt = (
            role + ' '
            f'本次投放平台：{platform}。只输出 JSON，不要输出解释、前言或 markdown 代码块。'
        )

        count_text = '1 条' if variants <= 1 else f'{variants} 条（角度必须明显不同）'
        extra_line = f'\n额外要求（优先级最高）：{extra}' if extra else ''

        user_prompt = f"""请围绕下面的主题/素材写 {count_text} 文案。

主题/素材：
{topic}

写作规范：
{brief}
篇幅目标约 {word_limit} 字：正文要写到这个量级再收尾，写得明显偏短视为没写完；不要为凑字数注水，也不必精确卡字数。
标题不超过 20 字，能让人想点开但不要标题党；标签 3-6 个，不带 # 号。{extra_line}

输出格式（严格 JSON，不要其他文字）：
{{
  "items": [
    {{"title": "标题", "content": "正文文案", "tags": ["标签1", "标签2"]}}
  ]
}}"""

        base_messages = [
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': user_prompt},
        ]

        try:
            text, reasoning = self._generate_long_text(base_messages, word_limit, temperature)
            items = self._parse_items(text)
            if not items:
                return {'success': False, 'error': '文案解析失败，请重试', 'items': []}

            # 模型自己收尾但正文明显偏短（不足目标 65%）时，补一次扩写，取更长的结果
            current = len(items[0]['content']) if items else 0
            if word_limit >= 200 and current < word_limit * 0.65:
                longer_text, longer_reasoning = self._expand_text(
                    base_messages, text, current, word_limit, temperature)
                longer_items = self._parse_items(longer_text)
                if longer_items and len(longer_items[0]['content']) > current:
                    items = longer_items
                    text, reasoning = longer_text, longer_reasoning

            return {
                'success': True,
                'items': items,
                'model': self.model,
                'raw': text,             # 模型完整输出（含 JSON 结构）
                'reasoning': reasoning,  # 思考过程
            }
        except Exception as e:
            return {'success': False, 'error': str(e), 'items': []}

    def _expand_text(self, base_messages: List[Dict], current_text: str, current_len: int,
                     word_limit: int, temperature: float) -> tuple:
        """篇幅不足时带着已生成内容再要一版更长的，保留原有情节"""
        messages = list(base_messages) + [
            {'role': 'assistant', 'content': current_text},
            {'role': 'user', 'content': (
                f'上面的文案只有约 {current_len} 字，篇幅不足。请保留已有人物、情节和细节，'
                f'把正文扩写到约 {word_limit} 字，重新输出完整 JSON（title/content/tags），'
                '不要压缩原有内容，也不要新增无关情节。'
            )},
        ]
        return self._generate_long_text(messages, word_limit, temperature)

    def _generate_long_text(self, base_messages: List[Dict], word_limit: int, temperature: float) -> tuple:
        """长文案分段续写：模型因长度截断或内容偏短时，接着上一段继续写，直到 JSON 完整

        - 预算按目标字数推算，给思考过程留出空间（本地思考模型会把 reasoning 也算进 max_tokens）
        - finish_reason=length / JSON 不完整 → 把已生成内容作为 assistant 消息回传，要求「接着写」
        - content 为空但 reasoning 有字 → 思考吃光预算，加大预算重试

        Returns:
            (完整输出文本, 思考过程文本)
        """
        budget = max(2048, min(16384, int(word_limit * 2.2) + 1600))
        messages = list(base_messages)
        text = ''
        reasonings = []

        for _ in range(4):
            resp = self._chat_once(messages, temperature, budget)
            piece = resp.get('content') or ''
            finish = resp.get('finish_reason') or ''
            reasoning = (resp.get('reasoning') or '').strip()
            if reasoning:
                reasonings.append(reasoning)

            if piece.strip():
                text += piece
                if self._is_complete_json(text):
                    break
                if finish != 'length' and len(text) >= word_limit * 0.6:
                    # 模型自己收尾了且篇幅够，按完整输出处理
                    break
                if finish != 'length' and not self._is_complete_json(text) and len(text) >= word_limit * 0.9:
                    # 已经写够字数但不是标准 JSON（写成散文了），不再强行续写
                    break

                instruction = (
                    '请紧接着上面的最后一句继续写，不要重复已写内容，不要重新开头，'
                    '把正文写到收尾、把 JSON 结构补完整。'
                )
                if len(text) < word_limit * 0.6:
                    instruction += f'目前内容还偏短，继续展开细节，写到约 {word_limit} 字。'
                messages = list(base_messages) + [
                    {'role': 'assistant', 'content': text},
                    {'role': 'user', 'content': instruction},
                ]
                budget = min(16384, int(budget * 1.4))
                continue

            # 空内容：思考过程占满了预算，直接加大预算重来，并要求直接给结果
            budget = min(16384, int(budget * 1.6))
            messages = list(base_messages) + [
                {'role': 'user', 'content': '不要输出思考过程或解释，直接输出最终 JSON。'}
            ]

        return text, '\n\n'.join(reasonings)

    @staticmethod
    def _is_complete_json(text: str) -> bool:
        """判断输出是否已是完整可解析的 JSON（续写循环的终止条件）"""
        cleaned = re.sub(r'```(?:json)?|```', '', text or '').strip()
        if not cleaned:
            return False
        try:
            json.loads(cleaned)
            return True
        except json.JSONDecodeError:
            pass
        for match in re.findall(r'\{[\s\S]*\}', cleaned):
            try:
                json.loads(match)
                return True
            except json.JSONDecodeError:
                continue
        return False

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

        # 兜底：本地小模型上下文不够时输出会被截断，JSON 不完整；尽量把正文抠出来，别让用户白等
        item = TextGenerator._salvage_truncated_item(cleaned)
        if item:
            return [item]
        return []

    @staticmethod
    def _salvage_truncated_item(text: str) -> Dict:
        """从残缺 JSON 里抢救 title/content/tags"""
        content = ''
        m = re.search(r'"content"\s*:\s*"((?:[^"\\]|\\.)*)', text, re.S)
        if m:
            content = m.group(1)
        else:
            m = re.search(r'"content"\s*:\s*"(.*)$', text, re.S)
            content = m.group(1).rstrip(' \n\r\t"') if m else ''
        content = content.replace('\\n', '\n').replace('\\"', '"').replace('\\t', '\t')
        content = content.strip()
        if len(content) < 50:
            return {}

        title = ''
        t = re.search(r'"title"\s*:\s*"((?:[^"\\]|\\.)*)"', text, re.S)
        if t:
            title = t.group(1).replace('\\"', '"').strip()
        if not title:
            title = content[:18]

        tags = []
        g = re.search(r'"tags"\s*:\s*\[([\s\S]*?)\]', text)
        if g:
            tags = [x.strip().lstrip('#') for x in re.findall(r'"((?:[^"\\]|\\.)*)"', g.group(1)) if x.strip()]

        return {'title': title, 'content': content, 'tags': tags or ['文案']}


# 全局单例
text_generator = TextGenerator()
