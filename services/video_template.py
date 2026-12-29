# -*- coding: utf-8 -*-
"""网页模板 + Canvas 动画的视频工程描述。

当前阶段不直接渲染 MP4，而是生成一个可在浏览器预览的动画工程 JSON；
后续再接 Headless Chromium / ffmpeg 把时间轴导出为视频文件。
"""
import json
from typing import Dict, List, Optional

TEMPLATES = {
    'canvas-basic': {
        'name': '基础卡片动画',
        'description': '标题与字幕卡片依次淡入、位移，适合知识讲解和口播视频',
    },
    'canvas-podcast': {
        'name': '播客分镜动画',
        'description': '按剧本段落轮播旁白与对话字幕，适合播客、有声内容',
    },
    'canvas-title': {
        'name': '片头标题动画',
        'description': '大标题、副标题和进度条动画，适合系列视频片头',
    },
}

DEFAULT_TEMPLATE = 'canvas-basic'

NON_SPEECH_TYPES = {'music', 'bgm', 'sound_effect', 'stage_direction', 'visual', 'note'}


def estimate_duration(text: str) -> float:
    """按中文约 4 字/秒估算段落时长，最少 2 秒。"""
    return max(2.0, len(text or '') / 4.0)


def _scene(segment: Dict, index: int, title: str) -> Dict:
    text = segment.get('content') or segment.get('text') or ''
    character = segment.get('character', '旁白')
    return {
        'id': segment.get('id', index + 1),
        'type': segment.get('type', 'narration'),
        'character': character,
        'text': text,
        'emotion': segment.get('emotion', 'neutral'),
        'speed': segment.get('speed', 1.0),
        'duration': estimate_duration(text),
        'visual': {
            'kind': 'card',
            'title': title if index == 0 else character,
            'subtitle': text,
        },
    }


def build_project(
    script_content: Optional[Dict],
    title: str,
    template: str = DEFAULT_TEMPLATE,
    extra: Optional[Dict] = None,
    audio_media_id: Optional[int] = None,
    image_media_ids: Optional[List[int]] = None,
) -> Dict:
    """把剧本段落转换为 Canvas 动画工程。"""
    extra = extra or {}
    template = template if template in TEMPLATES else DEFAULT_TEMPLATE

    segments = []
    if isinstance(script_content, dict):
        segments = script_content.get('segments', []) or []

    speech_segments = [
        seg for seg in segments
        if isinstance(seg, dict) and seg.get('track') != 'ambient'
        and seg.get('type') not in NON_SPEECH_TYPES
    ]
    scenes = [_scene(seg, i, title) for i, seg in enumerate(speech_segments)]
    if not scenes:
        fallback_text = (script_content or {}).get('title', '') if isinstance(script_content, dict) else ''
        scenes = [{
            'id': 1,
            'type': 'narration',
            'character': '旁白',
            'text': fallback_text or title or '未命名视频',
            'emotion': 'neutral',
            'speed': 1.0,
            'duration': estimate_duration(fallback_text or title),
            'visual': {'kind': 'card', 'title': title or '未命名视频', 'subtitle': fallback_text or title},
        }]

    return {
        'version': 1,
        'template': template,
        'template_name': TEMPLATES[template]['name'],
        'title': title or '未命名视频',
        'canvas': {
            'width': 1080,
            'height': 1920,
            'fps': 30,
            'background': extra.get('background', '#101827'),
            'accent': extra.get('accent', '#7dd3fc'),
        },
        'transition': extra.get('transition', 'fade'),
        'audio_media_id': audio_media_id,
        'images': image_media_ids or [],
        'scenes': scenes,
    }


def project_to_json(project: Dict) -> str:
    return json.dumps(project, ensure_ascii=False)


def render_preview_html(project: Dict) -> str:
    """把动画工程渲染成一个可直接打开的 Canvas 预览页面。"""
    payload = json.dumps(project, ensure_ascii=False).replace('</script>', '<\\/script>')
    return """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ - Canvas 动画预览</title>
<style>
  html,body{margin:0;height:100%;background:#0b1120;color:#e5e7eb;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;}
  body{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;}
  .bar{font-size:13px;color:#94a3b8;letter-spacing:.08em;}
  canvas{max-width:min(92vw,420px);max-height:78vh;border-radius:24px;box-shadow:0 24px 80px rgba(0,0,0,.45);background:#101827;}
</style>
</head>
<body>
<div class="bar">Web Template / Canvas Animation Preview</div>
<canvas id="stage"></canvas>
<div class="bar">__TEMPLATE__ · 共 __SCENES__ 个场景 · 当前为预览，不导出 MP4</div>
<script id="project-data" type="application/json">__PROJECT__</script>
<script>
const project = JSON.parse(document.getElementById('project-data').textContent);
const canvas = document.getElementById('stage');
const ctx = canvas.getContext('2d');
const W = project.canvas.width, H = project.canvas.height;
canvas.width = W; canvas.height = H;
const scenes = project.scenes || [];
const total = scenes.reduce((sum, s) => sum + (s.duration || 2), 0) || 1;
let elapsed = 0, last = performance.now();

function wrapText(text, maxWidth) {
  const lines = [];
  let line = '';
  for (const ch of String(text || '')) {
    const test = line + ch;
    if (ctx.measureText(test).width > maxWidth && line) {
      lines.push(line); line = ch;
    } else line = test;
  }
  if (line) lines.push(line);
  return lines.slice(0, 8);
}

function roundRect(x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function draw(now) {
  const dt = Math.min(0.05, (now - last) / 1000); last = now; elapsed += dt;
  const cycle = elapsed % total;
  let offset = 0, scene = scenes[0], local = 0;
  for (const s of scenes) {
    const d = s.duration || 2;
    if (cycle < offset + d) { scene = s; local = (cycle - offset) / d; break; }
    offset += d;
  }

  const bg = project.canvas.background || '#101827';
  const accent = project.canvas.accent || '#7dd3fc';
  ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
  const grad = ctx.createLinearGradient(0, 0, W, H);
  grad.addColorStop(0, accent + '22'); grad.addColorStop(1, '#020617');
  ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);

  const fade = Math.min(1, local * 5, (1 - local) * 5);
  const yShift = (1 - Math.min(1, local * 5)) * 60;
  ctx.globalAlpha = Math.max(0, fade);

  ctx.textAlign = 'center';
  ctx.fillStyle = accent;
  ctx.font = '600 52px -apple-system, "PingFang SC", sans-serif';
  ctx.fillText(project.title || '未命名视频', W / 2, 190);

  const cardW = W - 140, cardH = 760, cardX = 70, cardY = 430 + yShift;
  ctx.fillStyle = 'rgba(15,23,42,.72)';
  roundRect(cardX, cardY, cardW, cardH, 36); ctx.fill();

  ctx.fillStyle = accent + '33';
  roundRect(cardX + 50, cardY + 50, 260, 86, 43); ctx.fill();
  ctx.fillStyle = '#e0f2fe';
  ctx.font = '500 38px -apple-system, "PingFang SC", sans-serif';
  ctx.fillText(scene.character || '旁白', W / 2, cardY + 108);

  ctx.fillStyle = '#f8fafc';
  ctx.font = '500 44px -apple-system, "PingFang SC", sans-serif';
  const lines = wrapText(scene.text || '', cardW - 120);
  let ty = cardY + 260;
  for (const line of lines) { ctx.fillText(line, W / 2, ty); ty += 72; }

  ctx.fillStyle = 'rgba(148,163,184,.35)';
  roundRect(120, H - 180, W - 240, 18, 9); ctx.fill();
  ctx.fillStyle = accent;
  roundRect(120, H - 180, (W - 240) * (elapsed % total) / total, 18, 9); ctx.fill();

  ctx.globalAlpha = 1;
  requestAnimationFrame(draw);
}
requestAnimationFrame(draw);
</script>
</body>
</html>""".replace('__TITLE__', project.get('title', '未命名视频')) \
    .replace('__TEMPLATE__', project.get('template_name', TEMPLATES[DEFAULT_TEMPLATE]['name'])) \
    .replace('__SCENES__', str(len(project.get('scenes', [])))) \
    .replace('__PROJECT__', payload)
