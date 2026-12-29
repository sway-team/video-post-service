---
name: audio-tts
description: 在本地 video-post-service 项目中把旁白、台词、播客或短视频文案合成本地音频文件；当 AI 需要选择已有音色、设置情绪/语速并返回可交付音频文件路径时使用。支持本机 edge-tts、OpenAI 兼容 TTS、本机 Qwen3-TTS 设计/克隆音色。
---

# 本地 TTS 音频生成

## 何时使用

- 需要把一段文本生成 MP3/WAV 音频文件，而不是只返回在线播放链接。
- 需要复用剧本库音色列表里的 `voice_id`，或指定 edge / OpenAI 兼容 TTS 音色。
- 需要给后续 MCP 工具、工作流或视频流水线提供一个确定性、可传参、返回本地文件的音频生成入口。

不适用：

- 线上服务器音频合成；本 Skill 只操作本机 `video-post-service` 项目。
- 需要上传、发布或第三方平台分发；这里只生成本地文件。

## 运行方式

必须使用项目依赖所在的 `/opt/anaconda3/bin/python`，不要用系统默认 Python。

```bash
/opt/anaconda3/bin/python <skill-root>/scripts/generate_audio.py --list-voices
```

生成音频：

```bash
/opt/anaconda3/bin/python <skill-root>/scripts/generate_audio.py \
  --text "大家好，今天我们聊聊 AI 怎么帮普通人省时间。" \
  --voice-id "qwen-design-xxxxxxxx" \
  --emotion warm \
  --strength 0.6 \
  --speed 1.0 \
  --title "AI力学课旁白"
```

从文本文件读取：

```bash
/opt/anaconda3/bin/python <skill-root>/scripts/generate_audio.py \
  --text-file "/path/to/script.txt" \
  --voice "zh-CN-YunyangNeural" \
  --provider edge \
  --speed 1.05 \
  --output-dir "/path/to/output"
```

## 参数

| 参数 | 说明 | 默认 |
| --- | --- | --- |
| `--text` | 要合成的文本；与 `--text-file` 二选一 | 空 |
| `--text-file` | UTF-8 文本文件路径 | 空 |
| `--voice-id` | 音色库中的 `voice_id`，优先使用已有 Qwen/Edge/自定义音色 | 空 |
| `--voice` | edge 或 OpenAI 兼容 TTS 的音色 ID | 环境变量 / 默认值 |
| `--provider` | `auto` / `edge` / `openai` / `qwen` | `auto` |
| `--model` | 供应商模型名；Qwen 可为 `design` / `clone` / `custom` | 空 |
| `--emotion` | 情绪：`neutral`、`warm`、`friendly`、`professional`、`calm`、`excited`、`emotional` | `neutral` |
| `--strength` | 情绪强度 0.0-1.0 | `0.5` |
| `--speed` | 语速，常见 0.7-1.4 | `1.0` |
| `--format` | `mp3` / `wav` / `opus` / `aac` / `flac`；Qwen 固定输出 WAV | `mp3` |
| `--title` | 标题，用于文件名和结果描述 | 空 |
| `--output-dir` | 输出目录；默认 `uploads/audio-tts` | 项目内默认目录 |
| `--output-file` | 精确输出文件路径，优先级高于输出目录 | 空 |
| `--voice-config-json` | 额外音色配置 JSON，可覆盖 instruct、参考音频、参考文本等 | 空 |
| `--list-voices` | 列出当前可用音色后退出 | 关 |

## 返回结果

成功时 stdout 为 JSON：

```json
{
  "success": true,
  "file": "/absolute/path/to/audio.mp3",
  "relative_file": "uploads/audio-tts/20261223-110000-audio-ab12cd34.mp3",
  "size": 123456,
  "format": "mp3",
  "content_type": "audio/mpeg",
  "provider": "edge",
  "voice_id": "",
  "voice": "zh-CN-YunyangNeural",
  "emotion": "neutral",
  "strength": 0.5,
  "speed": 1.0,
  "text_length": 24,
  "duration_estimate": 6.0
}
```

失败时：

```json
{
  "success": false,
  "error": "RuntimeError: 音频合成失败：未返回音频数据..."
}
```

脚本退出码：成功 `0`，失败 `1`。

## 实现边界

- 该 Skill 直接调用项目内现有 `TTSService` / `AudioGenerator`，不走 Flask 登录态和额度扣费；只建议本机可信环境使用。
- Qwen3-TTS 的情绪、强度和语速主要通过 instruct/音色提示词传递，不是独立的后处理变速、变调参数。
- 如果后续要接 Claude Desktop、Cursor 或其他外部 MCP 客户端，可把本脚本作为 MCP `generate_audio` 工具的执行后端：MCP 层只负责收参、调用 CLI、解析 JSON 并返回 `file` 字段。
