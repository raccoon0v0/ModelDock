# ModelDock · 本地模型管家

[![Version](https://img.shields.io/badge/version-1.1.1-2dd4bf)](https://github.com/raccoon0v0/ModelDock/releases/tag/v1.1.1)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-60a5fa)](https://github.com/raccoon0v0/ModelDock#当前边界)
[![License](https://img.shields.io/badge/license-MIT-f6bc57)](LICENSE)
[![Release](https://img.shields.io/badge/download-v1.1.1%20win64-60a5fa)](https://github.com/raccoon0v0/ModelDock/releases/download/v1.1.1/ModelDock-v1.1.1-win64.zip)

一个轻量、可移植的本地大模型桌面控制台：集中管理多个 GGUF 模型，查看显存与内存，启动、停止、切换本地 `llama.cpp` 服务，实时看日志，并把 OpenAI 兼容接口地址复制到剪贴板。

> **v1.1 起不再依赖这台电脑上原有的 PowerShell 启停脚本，也不再硬编码 `D:\dsh-home`。** 模型通过界面自行添加，软件可直接启动 `llama-server.exe`，也能在别的 Windows 电脑上使用。v1.1.1 进一步加固了全新电脑上的首次启动、快捷方式创建与 Unicode 路径兼容。

## 功能

- **真实设备监控**：每 2 秒读取显存、系统内存、GPU 利用率与温度；读取不到 NVIDIA 数据时自动降级，不影响启停。
- **任意数量模型**：空状态引导 → 添加模型 → 自动生成卡片；支持编辑、移除、参数校验、重复端口检查。
- **原生进程管理**：直接启动 `llama-server`，验证 `/health`，记录 PID、日志与操作耗时；停止时终止进程树并确认资源已释放。
- **单模型运行保护**：一台机器建议一次只跑一个模型；从 A 切到 B 前先确认，再停止旧模型、启动新模型，不会同时抢显存。
- **实时日志**：独立的「模型日志 / 管家操作」弹窗，自动刷新，可打开日志目录或手动刷新。
- **可移植配置**：端口、上下文、GPU 层数、量化文件路径、视觉投影 `mmproj` 和额外参数都可在界面配置。
- **桌面快捷方式**：打包版首次启动自动为当前用户创建 `ModelDock.lnk`；移动文件夹后再次启动会自动修复目标路径。创建过程在后台线程执行，不阻塞主界面；支持中文、空格和 OneDrive 重定向桌面。

![ModelDock 界面](docs/preview.webp)

## 直接使用

1. 从 [GitHub Releases](https://github.com/raccoon0v0/ModelDock/releases/tag/v1.1.1) 下载并解压 `ModelDock-v1.1.1-win64.zip`，保留整个 `ModelDock` 文件夹。
2. 双击其中的 `ModelDock.exe`。首次启动会在桌面创建同名快捷方式；之后也可以从桌面启动。
3. 首次打开是空列表，点击右上角 **＋ 添加模型**。
4. 填入本机的 `llama-server.exe` 与 GGUF 文件，保存后点击卡片上的 **启动模型**。
5. 状态变为 **运行中 / 服务在线** 后即可对话，或点 **复制 API** 给其他客户端使用。

> 发布包只包含界面与运行环境，**不包含模型权重、`llama-server.exe` 或 CUDA 运行库**。请自备与本机显卡/CPU 匹配的 llama.cpp 和 GGUF 文件。未配置模型的电脑也能正常打开软件。

> **关于首次运行提示**：v1.1.1 未使用商业代码签名证书，从浏览器下载后 Windows SmartScreen 可能显示“未知发布者”。确认来源和 SHA-256 后可通过“更多信息 → 仍要运行”启动；这不影响软件功能。

### 添加模型

| 字段 | 说明 |
|---|---|
| 模型名称、简介、描述 | 仅用于界面展示。名称最长 60 字符。 |
| 推理引擎 | `llama-server.exe` 的完整路径；该目录下的配套 DLL 需保持完整。 |
| GGUF 模型文件 | 主权重 `.gguf` 路径。 |
| 视觉投影（可选） | 多模态模型的 `mmproj*.gguf`；纯文本模型留空。 |
| 本地端口 | `1024–65535`，每个模型唯一。推荐 `18434` 起的本机回环端口。 |
| 上下文长度 | `256–2097152` tokens；显存/内存有限时不要盲目设大。 |
| GPU 层数 | `auto` 让引擎自动决定；整数如 `99` 尽量卸载到 GPU；`0` 为仅 CPU。 |
| 接口模型别名 | 默认由名称生成，可手改；允许字母、数字和 `. _ : / -`。这是 API 请求里的 `model` 值。 |
| 附加参数 | 按 shell 规则分词的 llama.cpp 参数。这里放 P 档之外的 KV 缓存、MoE 卸载、思考模式等选项。 |

**开发机实测示例（仅作参考，需对应版本的 llama.cpp 支持这些参数）**

- GLM-4.7-Flash：端口 `18435`，上下文 `65536`，GPU 层数 `99`，附加参数可设  
  `--cache-type-k q8_0 --cache-type-v q8_0 --n-cpu-moe 37 --parallel 1 --reasoning off --flash-attn on --metrics`  
  在 8 GB 显存 + 32 GB 内存的机器上，用 MoE 分层放置平衡了速度与显存。
- Gemma 4 12B（图文）：端口 `18434`，上下文 `65536`，GPU 层数 `auto`，填写 `mmproj` 文件；附加参数可设  
  `--cache-type-k q8_0 --cache-type-v q8_0 --fit on --fit-target 32 --parallel 1 --reasoning off --flash-attn on --no-mmproj-offload --metrics`

ModelDock 自动传入的基础参数为 `-m … --alias … --host 127.0.0.1 --port … --ctx-size … --gpu-layers …`，如配置了视觉投影还会加入 `--mmproj …`。请不要在附加参数里重复传这些同名选项。参数因 llama.cpp 版本与硬件差异较大，以上并非通用最优值。

## 使用说明

- **启动**：界面先进入“正在加载模型”，PID 出现后继续显示资源占用；只有真实 `/health` 返回 `ok` 才判为在线。启动超时、提前退出或端口被占用会显示错误摘要并解锁按钮。
- **停止**：只停止由当前 ModelDock 配置目录记录并验证过的进程（PID 文件 + 可执行路径 + 命令行端口 + 模型路径）。如果同一个端口上是别的程序启动的服务，界面可以显示健康状态，但不会擅自结束它。
- **切换**：A 运行时点击 B 的启动按钮，先弹出确认；确认后先停 A 再启动 B。取消不改变现有服务。
- **全部停止**：右下角按钮会询问确认，成功后才显示已释放。
- **关闭窗口**：不会自动停止模型；这样模型服务可以继续被 DSH 等客户端使用。需要释放资源时请先点停止。
- **移除模型**：只从注册表删除配置，不删除 GGUF、引擎或旧日志；运行中的模型不能编辑或移除。

### 接入 DSH 或其他 OpenAI 兼容客户端

运行中的模型提供 OpenAI 兼容的本地接口：

- Base URL：`http://127.0.0.1:<端口>/v1`
- 健康检查：`http://127.0.0.1:<端口>/health`
- 聊天完成：`POST /v1/chat/completions`
- 请求里的 `model` 使用配置中的“接口模型别名”。

例如，在支持自定义 OpenAI 提供方的客户端中添加本地提供方并填入上述 Base URL 与别名即可。也可以直接用下面的最小请求检查：

```powershell
$body = @{
  model = 'glm-4.7-flash'
  messages = @(@{ role = 'user'; content = '你好' })
  max_tokens = 32
  stream = $false
} | ConvertTo-Json -Depth 5 -Compress
Invoke-RestMethod -Uri 'http://127.0.0.1:18435/v1/chat/completions' -Method Post `
  -ContentType 'application/json' -Body $body
```

DSH 的标准模式首轮会注入很长的系统提示与工具定义。接口健康不等于首轮瞬间返回：小显存机器上首次长上下文预填充仍可能较慢，后续可利用 KV 缓存；上下文长度与 KV 量化设置要留出输出空间。ModelDock 本身不改写 DSH 的模型配置。

## 配置与数据在哪里

打包版按以下顺序选择数据目录：

1. 环境变量 `MODELDOCK_DATA_DIR` 指定的目录；
2. 若 `ModelDock.exe` 所在目录可写，则使用旁边的 `data\` → 整个文件夹拷走时配置一起移动；
3. 否则使用 `%LOCALAPPDATA%\ModelDock\`（例如程序放在只读目录时）。

源码版默认使用项目下的 `data\`。目录结构：

```text
data/
├─ models.json                 # 模型清单、参数与绝对路径
├─ activity.log                # 管家操作记录
├─ desktop-errors.log          # 未捕获异常（如有）
└─ servers/
   └─ <模型内部 id>/
      ├─ server.pid
      └─ logs/
         ├─ server.err.log     # 模型实时日志
         └─ server.out.log
```

`models.json` 是可读的 UTF-8 JSON。配置里保存的是**模型所在电脑上的绝对路径**；搬移软件文件夹只移动界面和配置，不会复制权重。换机器或移动权重后，在界面里编辑对应模型重新选择文件即可。端口、别名和附加参数也随配置保存。

初始发布包内没有用户的模型路径、API Key、聊天记录或 `data` 目录；首次运行会创建全新的空白注册表。

### 快捷方式行为

- 只有打包版（不是源码运行）会在启动后维护当前用户桌面上的 `ModelDock.lnk`，指向当前 exe 并更新图标与工作目录。
- 已有同名快捷方式会被更新；不希望自动创建时，可在启动前设置 `MODELDOCK_NO_SHORTCUT=1`。
- 快捷方式由 Windows 自带的 PowerShell / WScript.Shell 在当前用户桌面创建，不需要管理员权限；创建在后台执行，即使企业策略阻止该操作，软件本身仍可继续使用。
- `MODELDOCK_DESKTOP_DIR` 可显式指定快捷方式目录，用于受管桌面、测试环境或桌面目录重定向。正常使用无需设置。
- 软件不使用开机自启、计划任务、注册表启动项，也不会自动拉起模型。模型服务只监听 `127.0.0.1`。

## v1.1.1 可移植性修复

- **不阻塞启动**：桌面快捷方式改在守护线程中创建，冷启动 PowerShell 较慢或失败时不冻结界面。
- **Unicode 路径**：强制子进程使用 UTF-8 输出，中文用户名、桌面名、程序目录与含空格/单引号的路径都能正确创建、回读与修复 `.lnk`。
- **减少环境依赖**：优先使用 `%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe`，即使 `PATH` 被精简仍可创建快捷方式。
- **首次运行与只读目录**：发布包解压后可于同目录自动创建干净 `data\`；若程序目录只读，会回退到 `%LOCALAPPDATA%\ModelDock`；`MODELDOCK_DATA_DIR` 可显式覆盖。
- **可重复验证**：新增真实 `.lnk` 的 Unicode/移动修复集成测试、版本一致性检查与上述数据目录测试，共 18 项自动化测试。

## 已验证范围（v1.1.0 基线 + v1.1.1 加固）

- 自动化单元/离屏界面测试 **18 项全部通过**：配置读写、版本一致性、空状态、模型增删、重复端口、参数校验、命令行构造、资源读取、日志、模态弹窗和路径推理；以及首次启动数据位置、只读回退、显式目录覆盖、Unicode 桌面 `.lnk` 创建与搬移修复。
- 真实引擎集成测试：便携后端使用独立临时配置直接启动 GLM-4.7-Flash，约 **8.8 秒**就绪；`/v1/chat/completions` 返回 HTTP 200；停止约 **1.2 秒**后进程、PID 与健康状态全部释放。
- 发布版 GUI 端到端验收覆盖：空注册表首次启动、在界面添加 GLM 与 Gemma、编辑、拒绝重复端口、重启保留配置、真实启动/切换/停止、日志、复制 API、桌面快捷方式自动创建和关闭界面保留服务。带空格路径与多模态字段的命令构造由自动化测试覆盖。
- v1.1.1 打包版在隔离目录完成黑盒首次启动：不继承开发用模型配置，无 Python/PyPI 安装步骤，自动创建 `data`，后台自动创建并回读 `.lnk`，搬移到含中文、空格、撇号的新目录后成功修复目标。详见 [验证记录](docs/VERIFICATION.md)。

完整测试记录与已知限制见 [`docs/VERIFICATION.md`](docs/VERIFICATION.md)。

## 源码与开发

```powershell
# 运行测试（无需真实模型，Qt 使用 offscreen）
$env:QT_QPA_PLATFORM = 'offscreen'
python -m unittest discover -s tests -v

# 从源码启动（需要 Python 3.12、PySide6、psutil）
python main.py

# 一键构建发布目录和 zip（PyInstaller 6.x）
powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
```

构建脚本默认 `-Python` 为 `powershell` 的 `python`，可显式指定解释器：`-Python 'D:\dsh-home\python\python.exe'`。产物位于 `release\ModelDock\`，并将 README、许可证、第三方声明一起放入发布目录，最后生成 `release\ModelDock-v1.1.1-win64.zip`。

```text
model-control/
├─ main.py                    # 入口、深色标题栏、异常日志、桌面快捷方式
├─ modeldock/
│  ├─ backend.py              # 可移植注册表、health、进程/资源/日志
│  ├─ shortcut.py             # Windows 桌面快捷方式
│  ├─ theme.py                # 配色、字体、QSS
│  ├─ widgets.py              # 资源表、品牌标、模型卡、状态胶囊
│  ├─ dialogs.py              # 添加/编辑、日志、通用确认弹窗
│  └─ window.py               # 主窗口、后台线程、动态卡片、操作调度
├─ tests/test_control.py      # 单元与离屏 Qt 测试
├─ scripts/build_release.ps1  # PyInstaller 打包 + 发布文档
├─ licenses/                  # 第三方许可原文
├─ THIRD_PARTY_NOTICES.txt
├─ LICENSE                    # 本项目 MIT
└─ docs/                      # 截图与验证记录（不进运行必需路径）
```

## 当前边界

- 支持 Windows 10/11 x64；未提供 macOS/Linux 包或安装向导。
- 发布包未做商业 Authenticode 签名，SmartScreen 可能给出未知发布者提示；企业 SmartScreen 策略是否放行由目标机器管理策略决定。发布包依赖的 Python、Qt/PySide6、psutil 与 Windows 自带组件均在包内或系统中，不需要单独安装 Python、PySide6 或 VC++ 可再发行包。
- 这是本地模型进程管理器，不负责下载模型、自动发现权重、启动 llama.cpp 之外的推理引擎、训练、提示词管理或聊天前端。
- 仅记录 NVIDIA GPU 的使用率/温度；AMD/Intel 或纯 CPU 机器仍可管理模型，只是 GPU 读数可能显示为不可用。
- 不包含托盘图标、最小化到托盘、开机自启、多用户权限隔离或远程管理。请从 Windows 原生桌面会话运行，以保证系统托盘/桌面快捷方式等行为一致。
- 只保证管理带 `--port` 参数且提供 `/health` 的 `llama-server` 兼容版本；其他命令行接口不同的引擎需要适配。
- 模型能否加载、速度、显存占用与兼容性由你的 llama.cpp 构建、硬件和参数决定。软件不会伪造可用状态。

## 许可

本项目源码采用 [MIT License](LICENSE)。随包分发的 PySide6/Qt、psutil、Python 与 PyInstaller 遵循各自许可，详见 [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt) 与 `licenses/`。模型权重及推理引擎由各自权利人授权，不在本仓库发布包内。
