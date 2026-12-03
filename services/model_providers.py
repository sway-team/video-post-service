# -*- coding: utf-8 -*-
"""
模型供应商目录 + 连通性探测

只描述「怎么连」：协议、默认地址、默认模型、适用分类。
真正的调用复用 services 下已有的 TextGenerator / AudioGenerator / ComfyUIClient。

protocol:
    openai  —— OpenAI 兼容协议（/models、/chat/completions、/images、/audio/speech）
    comfyui —— ComfyUI HTTP API（图片/视频工作流）
"""
import time

import requests

PROTOCOL_OPENAI = 'openai'
PROTOCOL_COMFYUI = 'comfyui'

PROVIDERS = {
    # ---------- 云端 ----------
    'volcengine': {
        'name': '火山引擎（豆包）',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text', 'image', 'video'],
        'base_url': 'https://ark.cn-beijing.volces.com/api/v3',
        'model': 'ep-xxxxxxx（推理接入点 ID）',
        'models': [],
        'api_key_hint': 'ARK_API_KEY，火山方舟控制台获取',
        'note': '模型名填推理接入点 ID；图片/视频走方舟图像与视频接口',
        'doc': 'https://www.volcengine.com/docs/82379',
    },
    'openai': {
        'name': 'OpenAI',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text', 'image', 'audio'],
        'base_url': 'https://api.openai.com/v1',
        'model': 'gpt-4o-mini',
        'models': ['gpt-4o-mini', 'gpt-4o', 'gpt-4.1-mini'],
        'api_key_hint': 'sk-...',
        'note': '需要能访问 api.openai.com 的网络',
        'doc': 'https://platform.openai.com/docs',
    },
    'deepseek': {
        'name': 'DeepSeek',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text'],
        'base_url': 'https://api.deepseek.com/v1',
        'model': 'deepseek-chat',
        'models': ['deepseek-chat', 'deepseek-reasoner'],
        'api_key_hint': 'sk-...',
        'note': '',
        'doc': 'https://api-docs.deepseek.com',
    },
    'dashscope': {
        'name': '阿里通义（百炼）',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text', 'image'],
        'base_url': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        'model': 'qwen-plus',
        'models': ['qwen-plus', 'qwen-max', 'qwen3-8b'],
        'api_key_hint': 'DASHSCOPE_API_KEY',
        'note': '兼容模式走 OpenAI 协议',
        'doc': 'https://help.aliyun.com/zh/model-studio',
    },
    'siliconflow': {
        'name': '硅基流动',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text', 'image', 'audio'],
        'base_url': 'https://api.siliconflow.cn/v1',
        'model': 'Qwen/Qwen2.5-7B-Instruct',
        'models': ['Qwen/Qwen2.5-7B-Instruct', 'deepseek-ai/DeepSeek-V3'],
        'api_key_hint': 'sk-...',
        'note': '有免费额度，图片可用 Kolors',
        'doc': 'https://docs.siliconflow.cn',
    },
    'zhipu': {
        'name': '智谱 GLM',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text'],
        'base_url': 'https://open.bigmodel.cn/api/paas/v4',
        'model': 'glm-4-flash',
        'models': ['glm-4-flash', 'glm-4-plus'],
        'api_key_hint': 'API Key',
        'note': '',
        'doc': 'https://open.bigmodel.cn/dev/api',
    },
    'moonshot': {
        'name': '月之暗面 Kimi',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text'],
        'base_url': 'https://api.moonshot.cn/v1',
        'model': 'moonshot-v1-8k',
        'models': ['moonshot-v1-8k', 'moonshot-v1-32k'],
        'api_key_hint': 'sk-...',
        'note': '',
        'doc': 'https://platform.moonshot.cn/docs',
    },
    # ---------- 本地 ----------
    'ollama': {
        'name': 'Ollama（本机）',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text'],
        'base_url': 'http://127.0.0.1:11434/v1',
        'model': 'qwen3:8b',
        'models': ['qwen3:8b', 'qwen2.5:7b', 'deepseek-r1:7b'],
        'api_key_hint': '本地不校验，填 ollama 即可',
        'note': '需先 ollama serve，并 ollama pull 对应模型',
        'doc': 'https://ollama.com',
    },
    'lmstudio': {
        'name': 'LM Studio（本机）',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text'],
        'base_url': 'http://127.0.0.1:1234/v1',
        'model': 'qwen2.5-7b-instruct',
        'models': [],
        'api_key_hint': '本地不校验，任意填',
        'note': 'LM Studio 里开启 Local Server，模型名在 Server 页复制',
        'doc': 'https://lmstudio.ai/docs',
    },
    'comfyui': {
        'name': 'ComfyUI（本机工作流）',
        'protocol': PROTOCOL_COMFYUI,
        'categories': ['image', 'video'],
        'base_url': 'http://127.0.0.1:8188',
        'model': 'sd_xl_base_1.0.safetensors',
        'models': [],
        'api_key_hint': '无需密钥',
        'note': 'extra 里可填 workflow（工作流 JSON 路径）',
        'doc': 'https://github.com/comfyanonymous/ComfyUI',
    },
    'custom': {
        'name': '自定义（OpenAI 兼容）',
        'protocol': PROTOCOL_OPENAI,
        'categories': ['text', 'image', 'audio', 'video'],
        'base_url': '',
        'model': '',
        'models': [],
        'api_key_hint': '按服务要求填写',
        'note': '任何兼容 /chat/completions 或 /audio/speech 的服务都可以',
        'doc': '',
    },
}

CATEGORY_NAMES = {'text': '文本生成', 'image': '图片生成', 'audio': '音频生成', 'video': '视频生成'}


def get_provider(key):
    return PROVIDERS.get(key)


def get_provider_catalog(category=None):
    items = []
    for key, info in PROVIDERS.items():
        if category and category not in info['categories']:
            continue
        items.append({
            'key': key,
            'name': info['name'],
            'protocol': info['protocol'],
            'categories': info['categories'],
            'base_url': info['base_url'],
            'model': info['model'],
            'models': info['models'],
            'api_key_hint': info['api_key_hint'],
            'note': info['note'],
            'doc': info['doc'],
        })
    return items


def default_name(provider_key, category):
    info = PROVIDERS.get(provider_key)
    if not info:
        return ''
    return '%s · %s' % (info['name'], CATEGORY_NAMES.get(category, category))


def test_connection(config):
    """
    探测配置是否可用。
    返回 {'ok': bool, 'message': str, 'latency_ms': int, 'models': [..]}
    """
    protocol = (PROVIDERS.get(config.provider) or {}).get('protocol', PROTOCOL_OPENAI)
    base_url = (config.base_url or '').rstrip('/')
    if not base_url:
        return {'ok': False, 'message': '缺少 API 地址', 'latency_ms': 0, 'models': []}

    started = time.time()
    try:
        if protocol == PROTOCOL_COMFYUI:
            resp = requests.get(f'{base_url}/system_stats', timeout=8)
            latency = int((time.time() - started) * 1000)
            if resp.status_code == 200:
                return {'ok': True, 'message': 'ComfyUI 已连接', 'latency_ms': latency, 'models': []}
            return {'ok': False, 'message': f'HTTP {resp.status_code}', 'latency_ms': latency, 'models': []}

        headers = {'Authorization': f"Bearer {config.api_key or 'none'}"}
        resp = requests.get(f'{base_url}/models', headers=headers, timeout=8)
        latency = int((time.time() - started) * 1000)
        if resp.status_code == 200:
            try:
                models = [m.get('id') for m in resp.json().get('data', []) if m.get('id')]
            except ValueError:
                models = []
            return {'ok': True, 'message': '连接成功', 'latency_ms': latency, 'models': models}
        return {'ok': False, 'message': f'HTTP {resp.status_code}: {resp.text[:120]}',
                'latency_ms': latency, 'models': []}
    except requests.RequestException as exc:
        return {'ok': False, 'message': f'连接失败：{exc}', 'latency_ms': 0, 'models': []}
