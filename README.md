<div align="center">

<img src="plugin/assets/logo.svg" alt="Capacity Logo" width="96" height="96" />

# Capacity

**IBM Carbon 风格的 Antigravity Markdown 规则控制面与 Git 时光机插件**

[![Version](https://img.shields.io/badge/Version-v1.0.0-0F62FE?style=flat-square)](https://github.com/lychee61670-max/Capacity/releases)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS-262626?style=flat-square)](#快速安装)
[![UI](https://img.shields.io/badge/Design-IBM%20Carbon%20v11-0F62FE?style=flat-square)](#设计语言)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero-198038?style=flat-square)](#架构与安全边界)
[![License](https://img.shields.io/badge/License-MIT-393939?style=flat-square)](LICENSE)

</div>

---

## 为什么需要 Capacity

多项目协作与长周期任务里，`GEMINI.md`、`SPEC.md`、`00-BRIEF.md`、`SKILL.md` 很容易散落在各个子目录里：**新开对话找不到生效规则、多模型之间来回复制上下文繁琐、改坏规范文件后难以安全回退、在云同步盘建 `.git` 又极易损坏索引。**

| 常见痛点 | 传统手工做法 | Capacity 的解决方式 |
|---|---|---|
| **文件名晦涩、层级混杂** | 满屏 `00-BRIEF.md` / `01-SPEC.md` / 重名 `SKILL.md` | **中文清单 + 原名编辑双轨**：列表直接读中文职能，点开编辑、保存与导出自动恢复真实英文原名 |
| **开新项目从零搭骨架** | 每次手写规则，容易漏掉边界或验收清单 | **3 步通用向导**：6 套全场景模板 + 3 类单文件补建，支持新建子目录或无覆盖原地套用 |
| **改坏规则难以溯源** | 手动复制 `V1_final_new.md` 导致版本爆炸 | **独立 Git 历史仓 + 自动保护 Hook**：改前弹窗确认，红绿行级 Diff 对比后一键安全回撤 |
| **跨模型切换反复解释** | 手动打开 4 份文档逐个复制拼接 | **一键上下文打包**：自动汇总项目规则与核心规格、估算 token 数量并一键复制给 GPT / Grok |
| **云盘内 `.git` 冲突** | iCloud / 网盘同步损坏 `.git/index` | 检测云盘路径并禁止内部 `git init`，历史统一安全隔离在 `~/.gemini/md-history/` |

---

## 架构与安全边界

整个插件 **零第三方 Python / Node 依赖**，完全基于各自标准库构建：

```mermaid
flowchart LR
    UI["Capacity 侧边栏 (IBM Carbon UI)"] -->|"本地 HTTP / Fetch"| Bridge["Node.js 桥接 (server-core.mjs)"]
    Bridge -->|"run_py / 标准输入输出 JSON"| Py["Python 3 引擎 (panel_api.py)"]
    Hook["Antigravity 生命周期 Hooks"] -->|"PreToolUse / PostToolUse"| PyHooks["md_hooks.py"]
    Py -->|"读写受保护的 .md"| WS["当前项目工作区"]
    Py -->|"强制快照留痕"| Vault["本机隔离历史仓 (~/.gemini/md-history)"]
    PyHooks -->|"改写前拦截确认 + 改后快照"| Vault
```

- 写入 Markdown 的工具触发 `PreToolUse` Hook 时，确认框会显示写入前的备份结果。面板在保存和回撤前预览差异，检测到磁盘版本发生变化时会要求重新确认。
- 历史快照写入 `~/.gemini/md-history/`。项目仓库的暂存和提交由用户管理。
- **不覆盖已有资产**：套用模板到已有目录时，自动跳过已存在文件并明确列出跳过清单。
- **零网络遥测**：所有扫描、Diff 计算与历史提交均在本地完成。

---

## 核心功能

### 1. 单页零标签工作台与双轨命名

- 面板跟随 Antigravity 的工作区。「目录…」可手动切换目录，重新打开面板时会记住上次的手选位置。
- 可按类型和顶层子目录筛选文件。输入时搜索文件名与路径，按 Enter 或点击「搜正文」搜索全文。
- **中文清单 + 原名编辑双轨**：

| 磁盘真实文件名（编辑 / Diff / 导出恢复） | 首页列表显示名称 |
|---|---|
| `GEMINI.md`（全局 / 项目内） | `全局规则` / `项目规则` |
| `AGENTS.md` | `代理规则` |
| `00-BRIEF.md` | `任务要求` |
| `01-SPEC.md` / `SPEC.md` | `核心规格` |
| `02-AUDIT.md` / `CHECKLIST.md` / `RUBRIC.md` | `交付核查` / `验收清单` / `评分清单` |
| `DECISIONS.md` / `PRD.md` / `DESIGN.md` / `SOURCES.md` | `决策记录` / `需求文档` / `设计规范` / `文献来源` |
| `SKILL.md` | 自动提取一级标题中文能力名 |

### 2. 6 类通用项目模板（3 步向导）

| 模板类别 | 适用场景 | 预置骨架文件 |
|---|---|---|
| **软件与 AI 开发** | Web / 桌面端 / 插件 / 脚本仓库 | `GEMINI.md`、`docs/SPEC.md`、`docs/DECISIONS.md`、`docs/CHECKLIST.md` |
| **数据分析与实证** | 量化建模、统计回归、Python / R / Stata | `GEMINI.md`、`00-控制面/{00-BRIEF, 01-SPEC, 02-AUDIT}.md` |
| **多人协作交付** | 多人并行、报告 / PPT / 讲稿联动 | `GEMINI.md`、`00-控制面/{00-BRIEF, 01-SPEC, 02-AUDIT}.md` + 分槽目录 |
| **深度写作与论文** | 学术写作、长篇专题、论证拆解 | `GEMINI.md`、`SPEC.md`、`SOURCES.md`、`RUBRIC.md`、`DECISIONS.md` |
| **产品策划与设计** | PRD、信息架构、交互与设计规范 | `GEMINI.md`、`docs/PRD.md`、`docs/DESIGN.md`、`docs/DECISIONS.md` |
| **通用极简项目** | 个人项目、任务梳理与轻量规范 | `GEMINI.md`、`SPEC.md`、`DECISIONS.md` |

> 同步支持「**套用到已有目录**」模式与 3 类单文件补建（`补建 GEMINI.md`、`新建 SKILL.md`、`补建验收清单`）。

### 3. 设计语言

侧边栏严格遵循 **IBM Carbon Design System (`v11`)**：`0px` 锐利建筑几何、4 阶明度层、`1px` 细线齐边 `StructuredList`、IBM Blue (`#0F62FE`) 主动作栏、语义 Tag 与高对比度 `InlineNotification`，支持跟随 Antigravity 宿主配色或手动切换 Carbon `Gray 100` 深色 / `White` 浅色主题。

---

## 快速安装

### 环境前提

| 平台 | 运行要求 |
|---|---|
| **Windows 10/11** | Antigravity + **Python 3.9+**（安装勾选 `Add Python to PATH`）+ **Git for Windows** |
| **macOS / Linux** | Antigravity + 系统自带 `python3` (3.9+) + `git` |

### Windows 安装（推荐直接下载 Release 包）

1. 前往 [**Releases 页面**](https://github.com/lychee61670-max/Capacity/releases) 下载 `Capacity-v1.0.0-windows.zip`。
2. 右键压缩包选择 **「全部解压缩」**（勿在预览窗口内直接点击运行）。
3. 双击运行 **`install-windows.bat`**（自动复制到 `%USERPROFILE%\.gemini\config\plugins\capacity\` 并校验环境）。
4. 重启或切换到 Antigravity，在插件页开启 **Capacity**，打开右侧控制面板即可。

<details>
<summary>或通过 Git 克隆源码安装（Windows / macOS）</summary>

```bash
# macOS / Linux
git clone https://github.com/lychee61670-max/Capacity.git
cd Capacity
./install-macos.sh
```

```bat
:: Windows (CMD / PowerShell)
git clone https://github.com/lychee61670-max/Capacity.git
cd Capacity
install-windows.bat
```

</details>

---

## 回归测试

在仓库根目录运行以下命令。测试使用临时项目、独立历史仓和模拟的 Antigravity 工作区回调。

```sh
python -B tests/panel_regression.py
node tests/panel_ui_regression.mjs
```

## 目录结构

```text
Capacity/
├── plugin/                     # Antigravity 独立插件本体
│   ├── plugin.json             # 插件清单
│   ├── hooks.json              # SessionStart / PreToolUse / PostToolUse 守护规则
│   ├── assets/logo.svg         # IBM Carbon 风格矢量图标
│   ├── skills/capacity/        # Agent 技能指引
│   ├── scripts/                # run_py.mjs + Python 3.9+ 标准库后端
│   └── sidecars/panel/         # 零依赖 Node.js Sidecar + Carbon 前端
├── install-windows.bat         # Windows 一键安装与环境体检脚本
├── install-macos.sh            # macOS / Linux 一键安装脚本
└── LICENSE                     # MIT
```
