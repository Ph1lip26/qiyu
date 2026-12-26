# 栖语 Qiyu

为 Apple 芯片 Mac 做的中文本地聊天应用。打开对话，拖入一份文档，或在回答过程中继续输入下一条问题。默认用 MLX 在本机运行千问 3.5 4B。

[下载 macOS 版](https://github.com/Ph1lip26/qiyu/releases/latest) · [反馈问题](https://github.com/Ph1lip26/qiyu/issues)

![栖语首页预览](docs/home.png)

## 第一次使用

适用于 Apple Silicon，构建目标为 macOS 15 及以上。已在 macOS 27 的 M5、16 GB 机型验证。需要 arm64 版 [Python 3.12](https://www.python.org/downloads/macos/) 和可访问 PyPI、Hugging Face 的网络。建议准备 6 GB 以上可用磁盘空间。

1. 在 Releases 下载 `Qiyu-1.2.0-macOS-arm64.zip`，解压后保留文件夹内各文件的位置。可对照随附的 SHA256SUMS 验证下载。
2. 安装 Python 3.12 后双击「安装运行环境.command」。脚本在当前用户目录新建 Python 虚拟环境，安装依赖并下载校验默认模型（约 3.06 GB）。如网络中断，可重新运行。遇到同名文件校验不符会停止。
3. 等到显示「校验完成」，把「栖语.app」拖入「应用程序」并打开。首次提问时才加载模型。默认模型安装完成后可离线对话。

本版使用本机临时签名，未经 Apple 公证。macOS 可能拦截从网络下载的应用或脚本。请先核实来源和文件内容，熟悉开发工具的用户也可以按下方说明在本地编译。

## 对话和内存

- 回车发送，Shift + 回车换行。回答时回车可顺序排队，最多 5 条。队列支持撤回。停止、出错、输出到达上限或重启后需要手动继续。
- 千问可开启「复核」，由同一模型拟答后再核对原题。它会增加等待时间，仍可能给出错误答案。上下文过长时自动改为直接回答。
- 点击右上角查看本轮资源或立即释放模型。默认空闲 5 分钟卸载，也可选「回答后立即释放」，队列处理完后生效。MLX 显示值只统计引擎用量，系统进程占用会更高。
- 可导入 TXT、Markdown、代码、带文字层的 PDF 和 DOCX。单个文件不超过 8 MB，PDF 最多读取前 100 页，无 OCR。单条文字与附件合计上限 14000 字。内置模型按最近 31 条消息和 8192 个输入 token 限制上下文，单次最多输出 1536 token。

## 切换模型

默认只安装 [千问 3.5 4B 4bit](https://huggingface.co/mlx-community/Qwen3.5-4B-4bit)。如需比较，可在解压目录的终端内任选一条执行，完成后重启应用，点击顶部模型名切换。

```sh
./安装运行环境.command gemma-4-e4b-it-4bit
./安装运行环境.command Qwen3.5-4B-6bit
```

[Gemma 4 E4B](https://huggingface.co/mlx-community/gemma-4-e4b-it-4bit) 和 [千问 3.5 4B 6bit](https://huggingface.co/mlx-community/Qwen3.5-4B-6bit) 分别需要约 5.2 GB、4.1 GB 下载。权重由上游提供，适用各自的使用条款。应用仅提供文本对话。

## 数据位置

对话、附件提取文字、待发队列和设置保存在当前用户的 `~/Library/Application Support/QiyuLocal/history.json`，没有额外加密。运行环境和模型位于同目录下的 `runtime`。备份或分享文件时注意排除私人内容。

内置推理使用本地 Python 子进程，不启动监听端口。也可在设置里手动连接 LM Studio、Ollama 等提供的本机 OpenAI 兼容接口。此时对话上下文会交给所选服务，是否转发到云端及内存释放策略由该服务决定。

## 从源码构建

安装 Apple 的命令行开发工具，在项目根目录执行以下命令。首次使用还需按上文安装模型环境。

```sh
./build
open ./build-output/栖语.app
```

Swift 负责窗口、文件和进程管理，WebKit 渲染本地界面，Resources/worker.py 负责推理。前端测试使用 Node.js、playwright-core 和本机 Chromium，设置 CHROMIUM 为浏览器可执行文件后运行 `node --test tests/queue.cjs`。内置 `--ui-test` 使用独立临时历史，需要已安装默认模型。

Markdown 渲染使用 [markdown-it 14.1.1](https://github.com/markdown-it/markdown-it)，见 [MIT 许可](Resources/markdown-license.txt)。仓库和应用包均不包含模型权重。
