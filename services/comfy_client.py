#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ComfyUI 客户端 - 通过原生 HTTP/WebSocket 接口驱动 ComfyUI 生成图片/视频/音频

接口约定（ComfyUI 原生）：
- POST /prompt            提交 API 格式工作流
- GET  /history/{id}      查询执行结果
- GET  /view             下载输出文件
- POST /upload/image      上传输入图片
- GET  /object_info       节点元信息
- WS   /ws?clientId=      进度事件

工作流必须是 ComfyUI 中「导出 -> Save (API Format)」得到的 API 格式 JSON。
"""
import copy
import json
import os
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

import requests

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ComfyUIError(Exception):
    """ComfyUI 调用异常"""


class ComfyUIClient:
    """ComfyUI HTTP 客户端"""

    #: 可注入参数的节点类型
    SAMPLER_TYPES = ('KSampler', 'KSamplerAdvanced', 'SamplerCustomAdvanced')
    LATENT_TYPES = ('EmptySD3LatentImage', 'EmptyLatentImage', 'EmptyFlux2LatentImage')

    def __init__(self, base_url: str = None, timeout: int = None):
        self.base_url = (base_url or os.environ.get('COMFY_BASE_URL') or 'http://127.0.0.1:8188').rstrip('/')
        self.timeout = int(timeout or os.environ.get('COMFY_TIMEOUT') or 900)
        self.client_id = uuid.uuid4().hex

    # ==================== 基础请求 ====================

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def is_available(self) -> bool:
        """检测 ComfyUI 是否可用"""
        try:
            resp = requests.get(self._url('/system_stats'), timeout=5)
            return resp.status_code == 200
        except requests.RequestException:
            return False

    def get_system_stats(self) -> Optional[Dict]:
        """获取 ComfyUI 系统信息"""
        try:
            resp = requests.get(self._url('/system_stats'), timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException:
            return None

    def list_models(self, folder: str) -> List[str]:
        """列出某个模型目录下的可用模型，如 checkpoints / diffusion_models"""
        try:
            resp = requests.get(self._url(f'/models/{folder}'), timeout=10)
            if resp.status_code != 200:
                return []
            return resp.json()
        except requests.RequestException:
            return []

    # ==================== 工作流处理 ====================

    @staticmethod
    def load_workflow(path: str) -> Dict:
        """加载工作流模板文件（支持相对项目根目录的路径）"""
        if not os.path.isabs(path):
            path = os.path.join(PROJECT_ROOT, path)
        if not os.path.isfile(path):
            raise ComfyUIError(f'工作流文件不存在: {path}')
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)

    @staticmethod
    def _find_text_node(workflow: Dict, link: Any) -> Optional[str]:
        """从一条连接出发，向下找到第一个带 text 输入的节点（跳过 FluxGuidance 等中间节点）"""
        if not (isinstance(link, list) and len(link) == 2):
            return None
        node_id = str(link[0])
        node = workflow.get(node_id)
        if not node:
            return None
        inputs = node.get('inputs', {})
        if 'text' in inputs:
            return node_id
        for value in inputs.values():
            found = ComfyUIClient._find_text_node(workflow, value)
            if found:
                return found
        return None

    @classmethod
    def build_workflow(cls, template: Dict, params: Dict) -> Dict:
        """
        使用通用规则把参数注入工作流模板

        支持参数：prompt / negative_prompt / width / height / batch_size /
                 seed / steps / cfg / guidance / sampler_name / scheduler / denoise /
                 filename_prefix / unet_name / vae_name
        """
        workflow = copy.deepcopy(template)
        params = params or {}

        for node in workflow.values():
            class_type = node.get('class_type', '')
            inputs = node.setdefault('inputs', {})

            # 采样器
            if class_type in cls.SAMPLER_TYPES:
                if params.get('seed') is not None:
                    inputs['seed'] = int(params['seed'])
                for key in ('steps', 'cfg', 'sampler_name', 'scheduler', 'denoise'):
                    if params.get(key) is not None:
                        inputs[key] = params[key]
                # 提示词
                positive_node = cls._find_text_node(workflow, inputs.get('positive'))
                if positive_node and params.get('prompt'):
                    workflow[positive_node]['inputs']['text'] = params['prompt']
                negative_node = cls._find_text_node(workflow, inputs.get('negative'))
                if negative_node and params.get('negative_prompt') is not None:
                    workflow[negative_node]['inputs']['text'] = params['negative_prompt']

            # 潜空间尺寸
            elif class_type in cls.LATENT_TYPES:
                for key in ('width', 'height', 'batch_size'):
                    if params.get(key) is not None:
                        inputs[key] = int(params[key])

            # Flux 引导强度
            elif class_type == 'FluxGuidance':
                if params.get('guidance') is not None:
                    inputs['guidance'] = float(params['guidance'])

            # 输出前缀
            elif class_type in ('SaveImage', 'SaveAudio', 'VHS_VideoCombine'):
                if params.get('filename_prefix'):
                    inputs['filename_prefix'] = params['filename_prefix']

            # 模型文件名替换
            elif class_type == 'UNETLoader' and params.get('unet_name'):
                inputs['unet_name'] = params['unet_name']
            elif class_type == 'VAELoader' and params.get('vae_name'):
                inputs['vae_name'] = params['vae_name']

        return workflow

    # ==================== 任务提交与等待 ====================

    def queue_prompt(self, workflow: Dict) -> str:
        """提交工作流，返回 prompt_id"""
        payload = {'prompt': workflow, 'client_id': self.client_id}
        try:
            resp = requests.post(self._url('/prompt'), json=payload, timeout=30)
        except requests.RequestException as e:
            raise ComfyUIError(f'无法连接 ComfyUI: {e}')

        if resp.status_code != 200:
            # ComfyUI 会把节点校验错误放在响应体里
            raise ComfyUIError(f'提交失败 HTTP {resp.status_code}: {resp.text[:500]}')

        data = resp.json()
        if data.get('node_errors'):
            raise ComfyUIError(f'工作流校验失败: {json.dumps(data["node_errors"], ensure_ascii=False)[:500]}')

        prompt_id = data.get('prompt_id')
        if not prompt_id:
            raise ComfyUIError(f'提交失败: {data}')
        return prompt_id

    def get_history(self, prompt_id: str) -> Optional[Dict]:
        """查询任务执行历史，未完成返回 None"""
        try:
            resp = requests.get(self._url(f'/history/{prompt_id}'), timeout=15)
            if resp.status_code != 200:
                return None
            data = resp.json()
            return data.get(prompt_id)
        except requests.RequestException:
            return None

    def _watch_progress(self, state: Dict, stop: threading.Event):
        """
        通过 WebSocket 监听执行进度，写入 state（失败静默降级为轮询）

        state = {'value': int, 'max': int, 'updated': bool}
        """
        try:
            import websocket  # websocket-client
        except ImportError:
            return
        ws_url = self.base_url.replace('https://', 'wss://').replace('http://', 'ws://')
        try:
            ws = websocket.WebSocket()
            ws.connect(f'{ws_url}/ws?clientId={self.client_id}', timeout=5)
        except Exception:
            return
        try:
            while not stop.is_set():
                try:
                    ws.settimeout(1.0)
                    message = ws.recv()
                except Exception:
                    continue
                if not isinstance(message, str):
                    continue
                try:
                    event = json.loads(message)
                except json.JSONDecodeError:
                    continue
                if event.get('type') == 'progress':
                    data = event.get('data', {})
                    state['value'] = int(data.get('value', 0))
                    state['max'] = int(data.get('max', 0))
                    state['updated'] = True
        finally:
            try:
                ws.close()
            except Exception:
                pass

    def wait_for_completion(self, prompt_id: str, on_progress: Callable[[int, int], None] = None) -> Dict:
        """
        阻塞等待任务完成，返回 history 记录

        on_progress(value, max) 为进度回调，来自 WebSocket progress 事件
        """
        stop = threading.Event()
        progress_state = {'value': 0, 'max': 0, 'updated': False}
        watcher = None
        if on_progress:
            watcher = threading.Thread(
                target=self._watch_progress, args=(progress_state, stop), daemon=True
            )
            watcher.start()

        deadline = time.time() + self.timeout
        try:
            while time.time() < deadline:
                # 进度回调统一在主线程触发，避免跨线程操作数据库
                if on_progress and progress_state['updated']:
                    progress_state['updated'] = False
                    on_progress(progress_state['value'], progress_state['max'])

                history = self.get_history(prompt_id)
                if history:
                    status = history.get('status', {})
                    if status.get('status_str') == 'error' or status.get('completed') is False:
                        messages = status.get('messages', [])
                        raise ComfyUIError(f'执行失败: {json.dumps(messages, ensure_ascii=False)[:500]}')
                    return history
                time.sleep(1.0)
        finally:
            stop.set()

        raise ComfyUIError(f'任务超时（{self.timeout}s）: {prompt_id}')

    # ==================== 输出下载 ====================

    def download_output(self, item: Dict) -> bytes:
        """下载一个输出文件，item 形如 {filename, subfolder, type}"""
        params = {
            'filename': item.get('filename'),
            'subfolder': item.get('subfolder', ''),
            'type': item.get('type', 'output'),
        }
        resp = requests.get(self._url('/view'), params=params, timeout=120)
        if resp.status_code != 200:
            raise ComfyUIError(f'下载输出失败 HTTP {resp.status_code}: {params}')
        return resp.content

    @staticmethod
    def collect_outputs(history: Dict) -> List[Dict]:
        """从 history 中提取所有输出文件描述"""
        outputs = []
        for node_output in (history.get('outputs') or {}).values():
            for key in ('images', 'gifs', 'audio', 'videos', 'files'):
                for item in node_output.get(key, []) or []:
                    if isinstance(item, dict) and item.get('filename'):
                        entry = dict(item)
                        entry.setdefault('output_type', key)
                        outputs.append(entry)
        return outputs

    def upload_image(self, data: bytes, filename: str, subfolder: str = '') -> Dict:
        """上传输入图片（供图生图/视频工作流使用）"""
        files = {'image': (filename, data, 'application/octet-stream')}
        form = {'overwrite': 'true'}
        if subfolder:
            form['subfolder'] = subfolder
        resp = requests.post(self._url('/upload/image'), files=files, data=form, timeout=120)
        if resp.status_code != 200:
            raise ComfyUIError(f'上传图片失败 HTTP {resp.status_code}: {resp.text[:200]}')
        return resp.json()

    # ==================== 一站式执行 ====================

    def run_workflow(
        self,
        workflow: Dict,
        on_progress: Callable[[int, int], None] = None
    ) -> List[Dict]:
        """
        提交工作流 -> 等待完成 -> 下载产物

        Returns:
            [{'filename':..., 'output_type':..., 'data': bytes}, ...]
        """
        prompt_id = self.queue_prompt(workflow)
        history = self.wait_for_completion(prompt_id, on_progress=on_progress)

        results = []
        for item in self.collect_outputs(history):
            entry = {
                'filename': item['filename'],
                'subfolder': item.get('subfolder', ''),
                'output_type': item.get('output_type', 'images'),
                'prompt_id': prompt_id,
                'data': self.download_output(item),
            }
            results.append(entry)

        if not results:
            raise ComfyUIError('任务完成但没有产生任何输出文件')
        return results


# 全局单例
comfy_client = ComfyUIClient()
