# OVITO Studio

一个 **OVITO Basic 风格** 的独立桌面应用。界面参照 OVITO Basic，分析、导入导出与渲染全部调用 **MIT 许可的 `ovito` Python 模块 3.16**，不包含 OVITO Pro 的代码，也不绕过任何许可机制。

> 非官方项目。OVITO 是 OVITO GmbH 的商标，本项目与其无隶属关系。

## 功能

- **2×2 视口**：Top / Front / Left / Perspective，轨道旋转、平移、滚轮缩放、视图预设、Zoom all
- **多文件多管线**：每个文件独立保留为一条管线；顶部 Display 下拉选择当前展示/编辑/检查的对象，不再互相替换
- **71 个修改器**：从 `ovito` Python API 反射生成参数面板（枚举、向量、颜色、嵌套可视元素、脚本编辑器）
- **数据检查器**：粒子属性统计、Types、表格与 matplotlib 绘图、CSV 导出、仿真盒、全局属性
- **导入导出**：LAMMPS / XYZ / extXYZ / VASP / GSD / PDB / CFG / CIF / XSF 等；导出 dump / xyz / POSCAR / glTF
- **渲染**：Standard / Tachyon / OSPRay（ANARI 需 NVIDIA 驱动），图像与动画
- **Python 控制台**：直接操作 `ovito` / `scene` / `pipeline` / `data`
- **内置 AI Assistant**：右侧独立吸附面板，支持文本/图片、会话持久化、13 个受限 OVITO 工具与逐项审批

## 运行（源码）

要求 Python 3.10。`requirements.txt` 只要 `PySide6-Essentials`：应用只用 QtCore/QtGui/QtWidgets，装完整 `PySide6` 会多出约 200 MB 永不导入的 Addons。

```bat
py -3.10 -m pip install -r requirements.txt
py -3.10 -m ovito_studio
```

也可以传入一个或多个文件：

```bat
py -3.10 -m ovito_studio testdata\fcc108.xyz testdata\fcc_traj.dump
```

## 打包 EXE

```bat
build_exe.cmd          rem 单文件：dist\OVITOStudio.exe（约 150 MB）
build_exe.cmd onedir   rem 目录版：dist\OVITOStudio\（约 340 MB，整个目录分发）
```

单文件版是一个自包含 exe，分发最省事，但每次启动都要把内容解压到临时目录，首次出窗口约 10 秒；目录版启动约 1 秒，适合长期放在本机使用。

构建脚本**不使用全局解释器**，而是自建隔离环境 `build\venv310`（只装 `ovito` / `numpy` / `matplotlib` / `PySide6-Essentials` / `pyinstaller`）。在全局 site-packages 上打包会把 `ovito.io.ase → ase → scipy → torch`、`ovito.gui._jupyter_widget → ipywidgets → IPython` 这类可选集成链一起收进来，体积会涨到 1.3 GB。

脚本会把 `bridge.mjs` 一并打进包内，收集 `ovito` 的原生库、插件与着色器，并显式排除本应用用不到的 `torch`/`scipy`/`cv2`/`IPython` 等模块。

### 打包后自检

```bat
dist\OVITOStudio.exe --smoke testdata\fcc108.xyz build\smoke
```

不显示界面、不调用 API，依次验证：QApplication、`ovito` 版本、导入算例、管线计算、Tachyon 与 OpenGL 离屏渲染、XYZ 导出。结果写入 `build\smoke\smoke-report.json`（含每步耗时），退出码 0 表示全部通过。

## 发布交付包

```bat
deploy.cmd            rem 单文件版：dist\release\OVITOStudio-<VERSION>-win64.zip
deploy.cmd onedir     rem 目录版：同上
```

`deploy.cmd` 一条命令完成四步：调用 `build_exe.cmd` 构建 → 对**构建产物**跑 `--smoke` 自检（失败即中止，不会产出坏包）→ 按 `VERSION` 暂存 `exe / README.md / LICENSE / USAGE-zh.txt / BUILD-INFO.txt` → 用 `packaging\make_release.py` 打包并生成 `.sha256`。

版本号改 `VERSION` 文件；`BUILD-INFO.txt` 自动记录版本、布局、构建时间和 git commit。交付包里的中文快速上手说明固定在 `packaging\USAGE-zh.txt`（运行/自检/密钥/卸载）。归档内文件名一律用 ASCII，避免不同解压工具的 UTF-8 标志兼容问题。

## 内置 AI Assistant

AI 面板是可选功能，不配置也能正常使用全部本地分析与渲染能力。

### 前置条件

1. **Node.js ≥ 22.19**
2. 一份安装了 Pi SDK 的本地目录：
   ```bat
   git clone <your-pi-sdk-fork>
   cd <your-pi-sdk-fork>
   npm install
   ```
   需要存在 `node_modules\@earendil-works\pi-coding-agent\dist\index.js`。
   在应用设置里填写该目录，或设置环境变量 `OVITO_AGENT_SDK_PATH`。
3. 一个 OpenAI-compatible Chat Completions 端点、模型 ID 和 API Key。

### 配置密钥

应用不会把密钥写入设置、日志或对话。二选一：

```bat
rem 方式 A：环境变量（源码运行与 EXE 都适用）
set OVITO_AGENT_API_KEY=sk-...
dist\OVITOStudio\OVITOStudio.exe

rem 方式 B：可选的 twin 凭据库（本机工具，非必需）
twin unlock
rem 然后在设置中填写凭据条目名，启动时由 twin inject 注入
```

默认端点为 `https://api.openai.com/v1`，默认模型 `gpt-4o-mini`，可在设置中改成任意兼容端点。图片输入取决于所选模型是否真的支持视觉；设置内提供“测试连接 / 测试图片”按钮做真实请求验证。

### 隔离方式

- 不调用平台级 Agent runtime，不加载通用记忆/计划/扩展。
- Node worker 只注册 13 个有 schema 的 OVITO 工具，作为唯一 allowlist；不注册 read/bash/edit/write。
- 只读工具立即执行；修改类工具在对话流内逐项请求允许/拒绝。
- 不暴露任意 Python、shell、文件读写；`PythonScriptModifier` 不可由 Agent 添加或修改。
- 唯一可积累资产是用户手动保存的 `.ovrecipe.json` 操作脚本（JSON 工具步骤，不含源码）。

### 工具

| 只读 | 需逐项确认 |
|---|---|
| `get_scene_summary` `get_particle_summary` `get_property_counts` `get_tables` `list_modifiers` `list_modifiers_catalog` | `add_modifier` `set_modifier_parameter` `toggle_modifier` `move_modifier` `set_frame` `set_view` `fit_view` |

### 本地数据

- 会话：`%LOCALAPPDATA%\OVITO Studio\agent\sessions\*.jsonl`（含图片的会话会明显变大）
- 操作脚本：`%LOCALAPPDATA%\OVITO Studio\recipes\*.ovrecipe.json`
- 可用 `OVITO_STUDIO_AGENT_DATA` 指向其他目录

发送的文字、图片和工具返回的结构化场景数据会发往所配置的 API；本地会话不会自动上传。

## 测试

```bat
set PYTHONPATH=.
py -3.10 -m pytest tests -q
```

`tests\test_agent_ui.py` 为确定性 UI 测试。`tests\agent_*.py` 是真实链路脚本：其中 `agent_bridge_init.py` 只做 SDK 初始化与握手（不调用模型）；`agent_live_*.py` 会发起真实 API 请求，需要自行配置密钥，未配置时会失败而不是回退到假响应。

## 架构

```
ovito_studio/
  core/      场景/管线/帧、参数反射、修改器目录、渲染重入保护
  agent/     bridge.mjs（隔离 Pi worker）、service.py（QProcess/NDJSON）、host_tools.py、recipes.py
  ui/        主窗口、四视口、命令面板、参数编辑器、数据检查器、控制台、AI 面板
```

关键点：

- 修改器参数由 `reflect.py` 读取 pybind11 属性与 docstring 生成，不手写 71 套表单。
- 视口用 `Viewport.render_image()` 离屏渲染（与 OVITO 桌面版同一引擎），再自绘相机交互。
- `guard.py` 在导入/计算/渲染期间暂停画布定时器，避免原生引擎自旋 Qt 事件循环导致重入崩溃。

## 已知限制

- 交互视口是离屏重绘（约 10–60 ms/视口），不是 60fps 的 GPU 实时窗口。
- 远程 SSH 数据与自定义 Python 扩展注册只有 API，没有 UI。
- ANARI 渲染需要 CUDA 显卡与 NVIDIA 驱动。
- AI 只能使用上表 13 个工具，不能执行任意代码或文件操作。

## 许可

本仓库代码以 MIT 许可发布。`ovito` Python 模块为 MIT；OVITO Basic 桌面版仅作为界面参照，未复制其代码。
