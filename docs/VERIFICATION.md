# ModelDock v1.1.1 验收记录（含 v1.1.0 基线）

验收日期：2026-12-22（Asia/Shanghai）。环境：Windows x64 桌面会话，NVIDIA GPU 8 GB 显存，系统内存 31.6 GB；Python 3.12.9，PySide6/shiboken6 6.12.1，psutil 7.2.2，PyInstaller 6.16.0。v1.1.0 基线实测保留在第 2–4 节，v1.1.1 的可移植性审计、黑盒首启与修复验证见第 5 节及之后。

本文区分**真实发布版 GUI 操作**与**自动化测试**。截图见 [preview.webp](preview.webp)。

## 1. 自动化测试

`D:\dsh-home\python\python.exe -m unittest discover -s tests -v`（`QT_QPA_PLATFORM=offscreen`）：最终源码 **18 项全部通过**（`TEST_EXIT=0`，约 2.9 秒）。

覆盖配置目录选择与读写、模型增删（注册表层）、重复端口与字段校验、命令行构造、资源与日志读取、离屏主窗口、空状态、动态模型卡、添加表单、日志/确认弹窗以及源码运行不写桌面。v1.1.1 另覆盖包版本与注册表版本一致、显式数据目录、打包环境首次写入 exe 同目录 `data`、只读位置回退 `%LOCALAPPDATA%\ModelDock`、真实 Windows `.lnk` 在 Unicode/空格/撇号桌面路径中的创建与搬移修复。没有真实模型的用例不会拉起 llama.cpp。

## 2. 便携后端与真实推理

用独立临时数据目录调用打包后的 `modeldock.backend`：启动真实 `llama-server.exe` 加载 GLM-4.7-Flash，从健康检查、OpenAI 请求到停止验证通过。

| 检查 | 结果 |
|---|---|
| `start()` | 成功，约 8.8 秒就绪；PID 由后端识别为受管进程 |
| 真实 `/v1/chat/completions` | HTTP 200，助手内容为“接入成功” |
| `stop()` | 成功，约 1.2 秒；PID 文件清除、健康检查不再在线 |
| 数据位置 | 完全位于测试临时数据目录，不读取开发机的启动脚本 |

## 3. 打包版 GUI 实测

下列操作在 `release\ModelDock\ModelDock.exe` 的真实桌面窗口完成，由独立进程观察、HTTP 请求与界面状态交叉核对。

### 首次启动与配置

- 无 `data` 目录的全新发布包可正常打开；首次启动显示空状态、添加引导和实时资源面板。
- 启动后自动创建并更新当前用户桌面 `ModelDock.lnk`，目标为当前 exe，工作目录为 exe 所在目录。
- 在界面依次添加 GLM-4.7-Flash 与 Gemma 4 12B：包含路径、端口、上下文、GPU 层数、API 别名、附加参数，Gemma 还填写了视觉投影 `mmproj`。
- 重新读取落盘 `models.json`，两条配置的路径、端口、量化与扩展参数与输入一致；界面自动推断出 `UD-Q4_K_XL` 与 `Q4_0` 等展示信息。
- 打开 GLM 编辑表单，所有字段正确回填；修改并保存后主卡即时更新。测试用的重复端口 18435 被保存校验拒绝，并内联提示占用者名称，未写入第三条记录。

未对正式配置执行删除；移除确认框的交互分支未纳入本次自动化用例。注册表的删除行为有单元测试覆盖。

### 启停、推理、切换和资源

| 操作 | 观察结果 |
|---|---|
| GUI 启动 GLM-4.7-Flash | 状态经“启动中”到“运行中 / 服务在线”；热启动一次约 6.8 秒，重启后首次测试约 7.8 秒；PID、约 6.9 GB GPU 占用与进程内存可见 |
| GLM `/health` | `ok`，监听 `127.0.0.1:18435` |
| GLM 基础推理 | 13 输入 tokens、3 输出 tokens，返回“接入成功”，finish reason 为 stop |
| 复制 API | 剪贴板为 `http://127.0.0.1:18435/v1`，Toast 显示相同地址 |
| 日志弹窗 | “模型日志”实时显示真实加载、请求、计时行；“管家操作”显示启动/停止耗时 |
| GLM 运行中 | 该卡的编辑、移除按钮禁用；另一张已停止模型卡仍可操作 |
| 点击启动 Gemma | 弹出切换确认；取消后 GLM 保持在线 |
| 确认切换 | 界面先显示 GLM 停止中、Gemma 启动中，随后仅 Gemma 在线；本次约 7.9 秒，PID 与约 7.1 GB GPU 占用可见 |
| 单独停止 Gemma | 约 2.1 秒完成；资源采样刷新后 GPU 占用降回空闲水平 |
| 全部停止 | 弹出确认并列出运行中的模型；确认后约 1.7 秒完成，显存/内存读数回落 |
| 关闭再打开 | GLM 运行时关闭窗口，模型进程及 `/health` 保持；从桌面快捷方式重开，配置仍为两卡并自动识别原 GLM PID、显示在线 |

以上为 8 GB 显存的开发机实测值，不作为其他硬件或参数下的性能承诺。Gemma 切换后的界面与日志已确认在线，未另行发送多模态请求。

## 4. 发布包检查

构建脚本使用 PyInstaller onedir + windowed 生成发布目录并排除 `data`；发布包附带 README、MIT 许可、第三方声明、许可原文、预览图和本记录。压缩包以 CRC 全量检查通过，清单中不含 `data/`、`models.json`、用户日志、模型权重或引擎二进制。最终大小与 SHA-256 由构建输出给出，并写入 GitHub Release 发布说明；上传后由 GitHub 记录的 asset digest 复核。

## 5. v1.1.1 可移植性审计与修复

审计目标是让没有开发环境、没有既有配置、使用非 ASCII 用户目录的 Windows 10/11 x64 机器也能直接解压运行。v1.1.0 的主要跨机关联是快捷方式：启动路径同步等待 PowerShell、未显式固定 UTF-8 输出、未优先使用系统自带 PowerShell；界面还可能先于快捷方式完成而卡顿。v1.1.1 将快捷方式登记移至后台守护线程，强制 UTF-8 并给输出路径加显式覆盖，数据目录已有可移植回退。

新增/修订的自动化覆盖：

- 包版本 `modeldock.__version__` 与落盘配置 `APP_VERSION` 一致，均为 `1.1.1`。
- `MODELDOCK_DATA_DIR` 显式覆盖优先。
- 模拟 frozen 首次运行在 exe 同目录创建独立 `data`，不引用开发机绝对路径。
- 模拟程序位置只读（写探测抛 `PermissionError`）时回退到可控的 `%LOCALAPPDATA%\ModelDock`。
- 在真实 Windows 上用 `WScript.Shell` 创建、读取、搬移并修复快捷方式；目录名含中文、空格与单引号，验证 `TargetPath`、`WorkingDirectory`、`IconLocation`、`Description` 均正确。
- 最终 18 项测试全部 `ok`；Qt offscreen 下的“字体目录缺失”提示只与无显示插件缺字体有关，不影响桌面版实测。

## 6. v1.1.1 发布包黑盒验收

测试先以候选包完整执行，候选包含上述后台快捷方式实现、数据目录修复与全部 GUI/后端代码；随后修正包版本一致性、更新测试与本记录并重建最终包。最终包重新做了 CRC、清单、文档版本检查，并解压到新的 Unicode 隔离路径在精简 PATH 下冷启动复核：进程响应正常，自动创建 `app_version="1.1.1"` 的空模型注册表，中文/空格/撇号桌面中的 `.lnk` 目标与工作目录精确匹配。以下路径为受控隔离目录，验收后清理，不属于交付物。

### 6.1 无配置首次启动

- 包先经 Python `zipfile.testzip()` 全量 CRC 检查：通过；共 209 个文件条目；条目清单不含 `data/`、`models.json`、任何本机模型配置或活动日志。
- 解压到含中文、空格、撇号的路径：`D:\dsh-home\cache\modeldock-portability-smoke\首次 解压\ModelDock\ModelDock.exe`。直接从该 exe 启动，不经过开发脚本、不继承模型目录、不安装 Python/PySide6。
- 进程启动时间 `19:31:50.481`；约 3–4 秒内窗口已可响应、标题为 `ModelDock · 本地模型管家`、界面显示 `v1.1.1` / 空状态“还没有配置本地模型”。`data` 创建时间 `19:31:53`，快捷方式与操作日志写入时间 `19:31:54`。
- 程序自动创建 `data\models.json`：`schema_version=2`、`app_version="1.1.1"`、`models=[]`；未出现开发机模型、PID 或路径。
- 日志 UTF-8 中文无乱码：`[桌面快捷方式] 桌面快捷方式已创建：…\桌面 中文 O'Brien\ModelDock.lnk`。
- 用 `WScript.Shell.CreateShortcut` 独立回读 `.lnk`：`TargetPath` 精确指向隔离 exe；`WorkingDirectory` 为隔离程序目录；`Description` 为 `ModelDock - 本地 AI 模型管家`；图标指向 exe；目标文件存在。

### 6.2 中文桌面、搬移与自愈

- 将整个隔离程序目录搬至 `D:\dsh-home\cache\modeldock-portability-smoke\搬移后 O'Brien\应用 目录\ModelDock`；搬移后旧目标不存在，而桌面 `.lnk` 仍指向旧位置，确认形成了需要修复的真实失效场景。
- 从新路径重启，5 秒内进程响应；桌面 `.lnk` 被后台自动更新到新 exe，`WorkingDirectory` 同步为新程序目录，目标存在且 `PointsToNew=True`。
- 新目录随附的日志正确追加“桌面快捷方式已更新”；首启日志与搬移日志中的中文、空格、撇号均保留。`data` 随程序目录移动，旧 PID 不生效，重新启动为新 PID。

### 6.3 精简环境与快捷方式重建

- 关闭程序，删除测试桌面 `.lnk`，将启动器进程的 `PATH` 限制为 `C:\WINDOWS\System32;C:\WINDOWS`，并移除 `MODELDOCK_DATA_DIR` / `MODELDOCK_NO_SHORTCUT` 等开发覆盖，仅保留显式 `MODELDOCK_DESKTOP_DIR` 让测试不污染真实桌面。
- 再度直接启动隔离 exe：进程 PID 32864 在约 5 秒检查时响应正常，`ModelDock.lnk` 被重新创建，独立回读 `TargetPath` 与新 exe 完全相等，日志新增“桌面快捷方式已创建”。
- 这说明 GUI 启动、数据初始化、快捷方式维护不依赖开发机 PATH 中的 Python、项目虚拟环境或额外运行库安装；运行所需 VCRUNTIME/UCRT 与 Qt/MSVC 运行库由发布包随附。

### 6.4 结论与边界

- 便携启动、零配置建库、中文路径、空格/撇号转义、目录搬移后的快捷方式修复，以及精简 PATH 下自动创建快捷方式，均有真实发布版进程与 Windows Shell 回读证据。
- 测试环境为 Windows 11 x64。未在真实第二台独立计算机、无管理员企业策略终端或商业杀毒沙箱中做远程实测；“其他电脑可运行”由去除本机配置、隔离路径与精简环境测试支持，不代表对任意企业安全策略的兼容承诺。
- 最终发布包未做商业 Authenticode 签名，Windows 可能提示未知发布者；SmartScreen 是否出现与放行由目标机系统策略决定。本软件不写注册表启动项、不注册系统服务、不要求管理员权限。
