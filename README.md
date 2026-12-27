# 栖语 Qiyu

为 Apple 芯片 Mac 做的中文本地聊天应用。打开对话，拖入一份文档，或在回答过程中继续输入下一条问题。默认用 MLX 在本机运行千问 3.5 4B。

[下载 macOS 版](https://github.com/Ph1lip26/qiyu/releases/latest) · [反馈问题](https://github.com/Ph1lip26/qiyu/issues)

## 2.0 工作台

普通对话默认在本机推理。通过顶栏「工作台」选择任务，联网和 Orca 每次单独确认。内置模型可用以下功能。

| 任务 | 操作与范围 |
| --- | --- |
| 自主查阅 | 选择项目文件夹，生成计划并执行最多五轮只读检索或阅读。展开处理记录查看来源。 |
| 全文与语义检索 | 本机扫描最多 1500 个文本、合计 24 MiB。语义模式由本地模型扩词并筛选候选片段，可能漏检。 |
| 创建或修改 | 项目顶层可新建文件。修改已有短文本时先预览差异，再备份并回读。请选专用目录，避免放入凭证。 |
| 技能与记忆 | 保存文字工作流和当前范围的长期记忆，仅供查阅与拟稿使用。临时会话不载入项目记忆。 |
| Python | 逐次确认运行展示的代码或单文件测试快照，限 8 秒。依赖 macOS 本机隔离接口，禁止联网与写文件。请只执行自行审阅的代码。 |
| 联网搜索 | 向 Bing 发送关键词，无结果时尝试中文维基百科。本机模型归纳搜索节选并列出来源。结果可能失实，请打开原始出处核对。 |
| 读取公开网页 | 输入最终 HTTPS 网址，提取静态网页正文并在本地归纳。不带登录态，不跟随跳转。部分代理、动态页面及内网地址不支持。 |
| 智能分流与 Orca | 本地模型建议简单任务留在本机，复杂任务进入发送预览。也可直接选择 Orca 文本派单。只传确认的任务文字，不自动附带聊天历史、技能、附件和记忆。 |

网络服务和执行池可能记录请求、消耗额度。不要提交敏感信息。搜索与网页内容属于未经验证的外部资料。模型不能自行批准外发、写入或运行。

## 可选集成

普通对话、联网搜索及项目目录不依赖个人知识库或 Orca。要启用额外集成，可在 `~/Library/Application Support/QiyuLocal/integration.json` 中设置需要的字段，替换示例绝对路径，退出后重新打开。文件须归当前用户所有，不能允许组或其他用户写入。

```json
{
  "vault": "/path/to/vault",
  "backup": "/path/to/backups/notes",
  "dispatch": "/path/to/trusted/dispatch"
}
```

- 知识库面板只处理 `处理文件`、`输出文件` 下已有的普通 Markdown，单篇最多 512 KiB。可联读 1–5 篇，单篇变更需确认。保存并关闭编辑中的笔记后再操作。未配置备份路径时保存在应用支持目录的 Backups/notes 下，项目备份放在该备份目录的同级 qiyu-projects 中。
- Orca 需要用户另行准备兼容的文本执行池。仅安装同名应用不会自动启用。只配置自己信任且拥有的可执行文件 dispatch，程序将以当前用户权限运行。入口从标准输入读取文本，成功时首行返回“派单记录 ”和同级 jobs 下的绝对工单路径，后续返回正文。工单 receipt.json 须含 status=returned、role=text，answer.txt 须与正文一致。退出码 42 表示执行池耗尽。栖语不自带账号、令牌或执行池，不自动切换付费渠道。

## 第一次使用

适用于 Apple Silicon，构建目标为 macOS 15 及以上。已在 macOS 27 的 M5、16 GB 机型验证。需要 arm64 版 [Python 3.12](https://www.python.org/downloads/macos/) 和可访问 PyPI、Hugging Face 的网络。建议准备 6 GB 以上可用磁盘空间。

1. 在 Releases 下载 `Qiyu-2.0.0-macOS-arm64.zip`，解压后保留文件夹内各文件的位置。可对照随附的 SHA256SUMS 验证下载。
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

对话、附件提取文字、待发队列、文字技能、记忆和设置保存在当前用户的 `~/Library/Application Support/QiyuLocal/history.json`，没有额外加密。运行环境和模型位于同目录下的 `runtime`。备份或分享文件时注意排除私人内容。

内置推理使用本地 Python 子进程，不启动监听端口。也可在设置里手动连接 LM Studio、Ollama 等提供的本机 OpenAI 兼容接口。此时对话上下文会交给所选服务，是否转发到云端及内存释放策略由该服务决定。

## 从源码构建

安装 Apple 的命令行开发工具，在项目根目录执行以下命令。首次使用还需按上文安装模型环境。

```sh
./build
open ./build-output/栖语.app
```

Swift 负责窗口、文件和进程管理，WebKit 渲染本地界面，Resources/worker.py 负责推理。前端测试使用 Node.js、playwright-core 和本机 Chromium，设置 CHROMIUM 为浏览器可执行文件后运行 `node --test tests/queue.cjs`。内置 `--ui-test` 使用独立临时历史，需要已安装默认模型。

Markdown 渲染使用 [markdown-it 14.1.1](https://github.com/markdown-it/markdown-it)，见 [MIT 许可](Resources/markdown-license.txt)。数学排版使用 [KaTeX](https://katex.org/)，见 [许可](Resources/katex-license.txt)。仓库和应用包均不包含模型权重。

在 macOS 上运行离线单元测试可使用 `PYTHONPATH=Resources python3.12 -B -m unittest discover -s tests`。
