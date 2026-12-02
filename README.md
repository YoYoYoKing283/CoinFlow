# CoinFlow

CoinFlow 是一个 Android 手机任务工具。它用 ADB 连接手机，用 scrcpy 投屏，并通过 OCR 识别任务页面和奖励。当前支持汽水音乐、抖音极速版和快手极速版。

- 在 Windows 控制台选择设备、查看投屏并运行任务。
- 查看任务进度和金币变动。日志和 SQLite 收益记录默认保存在本机 `logs/`。
- 可选用本地 Ollama 辅助识别异常页面。在本地 `.env` 设置 `DROIDFLEET_MODEL` 和 `DROIDFLEET_OLLAMA_URL`。

## 快速使用

1. 安装 Python 3、ADB 和 scrcpy，确保命令可以在终端运行。手机开启 USB 调试或无线调试，并通过 `adb devices` 确认已连接。
2. Windows 下安装构建依赖 `python -m pip install pillow pyinstaller`，运行 `scripts/build_gui.cmd`，然后打开项目根目录的 `CoinFlow.exe`。也可以运行 `python scripts/droidfleet_gui.py` 直接启动控制台。
3. 运行脚本统一放在 `scripts/`。命令行入口为 `scripts/soda.py`、`scripts/douyin_rewards.py` 和 `scripts/kuaishou_rewards.py`。在对应命令后加 `--help` 查看用法。

无线调试配对完成后，若设备列表仍为空，在控制台点「无线连接」，输入手机「无线调试」主页面显示的调试端口。经 EasyTier 等虚拟网络连接时，使用手机在该网络中的 IP 地址和上述端口。配对弹窗里的临时端口只用于 `adb pair`。无线调试重新开启后，请以主页面的当前端口为准。

## OCR 配置

在项目根目录的 `.env` 中设置以下选项。默认使用系统 OCR，Windows 使用中文 OCR，macOS 使用 Vision。三个应用共用这组配置。

```dotenv
DROIDFLEET_OCR_BACKEND=system
DROIDFLEET_OCR_URL=http://127.0.0.1:11434/api/chat
DROIDFLEET_OCR_MODEL=qwen3-vl:4b-instruct
```

把 `DROIDFLEET_OCR_BACKEND` 改为 `ollama` 即可使用指定的本机或私有局域网 Ollama 视觉模型。模型需要支持图片输入、结构化输出和文字坐标。修改后重新启动任务。OCR 配置独立于异常页面分析配置。
