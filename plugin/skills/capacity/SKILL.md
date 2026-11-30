---
name: capacity
description: >-
  Use when the user asks to open or manage the Capacity control panel,
  scaffold universal project .md rules and specs, check 24KB rule health,
  sync global GEMINI.md, or inspect Git diff history and rollback .md files.
---

# Capacity（.md 规则控制面与版本回撤管家）

## 何时使用
- 用户想在图形界面集中查看、编辑与回撤项目 `.md` 文件时：引导打开右侧 **Capacity 控制面板**（位于 `sidecars/panel/`）。
- 新建项目或给已有目录补齐规则与规格骨架时：可使用 6 套通用项目模板（软件开发、数据分析、多人协作、深度写作、产品设计、通用极简）或补建 `GEMINI.md` / `SKILL.md` / `CHECKLIST.md`。
- 检查规则文件是否接近 `24 KB` 上限、是否存在跨项目词污染、是否把规则错放进 `README.md` 或过程目录，以及检查云同步目录是否误建 `.git`。
- 同步当前项目 `GEMINI.md` 到全局 `~/.gemini/config/GEMINI.md`，或查看/回撤任意 `.md` 的 Git 修改历史。

## 安全红线
1. **改写任何 `.md` 前必须经用户确认**：`PreToolUse` Hook 会拦截写入请求确认；涉及全局同步（`sync-global`）或版本回撤（`rollback`）时，**必须先不带 `--apply` 展示 Diff 预览**，经确认后再带 `--apply` 执行。
2. **禁止在云同步目录内创建 `.git`**：位于 iCloud Drive（macOS `com~apple~CloudDocs` 或 Windows `iCloudDrive`）的工作区，全部 `.md` 快照由本机独立仓 `~/.gemini/md-history/` 守护。
3. **统一调用插件内置脚本**：`~/.gemini/config/plugins/capacity/scripts/md_steward.py`。

## 常用命令
- **一键体检**：`node ~/.gemini/config/plugins/capacity/scripts/run_py.mjs md_steward.py doctor --root "<工作区路径>"`
- **手动快照**：`node ~/.gemini/config/plugins/capacity/scripts/run_py.mjs md_steward.py snapshot "<.md路径>" --reason "<原因>"`
- **同步全局**：先预览 `sync-global --source "<GEMINI.md路径>"`，用户确认后加 `--apply`
- **查历史与回撤**：`history "<文件>"` → `diff <hash> "<文件>"` → 预览 `rollback "<文件>" [--to <hash>]` → 确认后加 `--apply`
