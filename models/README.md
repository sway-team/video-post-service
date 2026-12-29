# 本地模型目录

## Qwen3-TTS

项目默认从 `models/qwen3-tts/` 读取 Qwen3-TTS MLX 权重；如果该目录为空，会兜底读取 `~/Library/Application Support/QwenVoice/models`。

预期目录结构：

```text
models/qwen3-tts/
├── Qwen3-TTS-12Hz-1.7B-Base-8bit/       # clone：参考音频克隆
├── Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit/ # custom：已注册固定音色
└── Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit/ # design：文字描述设计音色
```

也可以通过环境变量 `QWEN_TTS_MODELS_DIR` 指向其他模型目录。`QWEN_TTS_PYTHON` 可指定带 `mlx` / `mlx-audio` 依赖的 Python 解释器；留空时优先复用本机 QwenVoice App 自带运行时，但不会调用 QwenVoice 的桌面服务或 `server.py`。
