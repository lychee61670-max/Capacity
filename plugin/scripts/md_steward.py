#!/usr/bin/env python3
"""
md_steward.py — Antigravity Plugin Script for .md Auto-Placement, Health Audit & Global Git Rollback.
Path-agnostic local MVP (zero third-party dependencies, Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import difflib
import os
import re
import subprocess
import sys
from pathlib import Path

GLOBAL_CONFIG_DIR = Path.home() / ".gemini" / "config"
GLOBAL_GEMINI_MD = GLOBAL_CONFIG_DIR / "GEMINI.md"
MD_HISTORY_VAULT = Path.home() / ".gemini" / "md-history"
BRAIN_DIR = Path.home() / ".gemini" / "antigravity" / "brain"
FALLBACK_WORKSPACE = Path.cwd()
ICLOUD_MARKER = "Library/Mobile Documents/com~apple~CloudDocs"
ICLOUD_MARKERS = (ICLOUD_MARKER, "iCloudDrive")

MAX_RULE_BYTES = 24_000
WARN_RULE_BYTES = 20_000
WARN_RULE_LINES = 100

DISCIPLINE_LEAK_WORDS = [
    "DID",
    "Stata",
    "工具变量",
    "平行趋势",
    "坏控制",
    "三线表",
    "康德",
    "Ak.",
    "功利主义",
    "绝对命令",
]

SKIP_DIRS = {
    ".git",
    ".obsidian",
    "node_modules",
    "__pycache__",
    ".md_backups",
    "context-studio",
    "dist",
    "build",
    "venv",
}
ALLOWED_DOT_DIRS = {".agents", ".gemini"}
LEGACY_BURIAL_DIRS = {"过程", "待命", "Old", "OLD", "备份"}
RULE_NAME_HINTS = ("规范", "要求", "BRIEF", "SPEC", "RUBRIC")


def is_in_icloud(target_path: Path) -> bool:
    try:
        resolved = str(target_path.expanduser().resolve())
    except Exception:
        resolved = str(target_path)
    norm = resolved.replace("\\", "/")
    return any(m in norm for m in ICLOUD_MARKERS)


def default_sync_source() -> Path:
    cwd_g = Path.cwd() / "GEMINI.md"
    if cwd_g.exists():
        return cwd_g
    if (FALLBACK_WORKSPACE / "GEMINI.md").exists():
        return FALLBACK_WORKSPACE / "GEMINI.md"
    return cwd_g


def run_git(repo_dir: Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", "-C", str(repo_dir), *args],
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=check,
    )


def _ensure_repo_identity(repo_dir: Path) -> None:
    name_res = run_git(repo_dir, ["config", "user.name"], check=False)
    if not name_res.stdout.strip():
        run_git(repo_dir, ["config", "user.name", "Capacity"], check=False)
    mail_res = run_git(repo_dir, ["config", "user.email"], check=False)
    if not mail_res.stdout.strip():
        run_git(repo_dir, ["config", "user.email", "capacity@local"], check=False)


def ensure_vault_repo() -> Path:
    MD_HISTORY_VAULT.mkdir(parents=True, exist_ok=True)
    (MD_HISTORY_VAULT / "snapshots").mkdir(parents=True, exist_ok=True)
    if not (MD_HISTORY_VAULT / ".git").exists():
        run_git(MD_HISTORY_VAULT, ["init", "-b", "main"])
        _ensure_repo_identity(MD_HISTORY_VAULT)
        readme = MD_HISTORY_VAULT / "README.md"
        if not readme.exists():
            readme.write_text("# Global MD History Vault\n", encoding="utf-8")
        run_git(MD_HISTORY_VAULT, ["add", "README.md"])
        run_git(MD_HISTORY_VAULT, ["commit", "-m", "init: global md-history vault"], check=False)
    else:
        _ensure_repo_identity(MD_HISTORY_VAULT)
    return MD_HISTORY_VAULT


def vault_rel_for_path(target_path: Path) -> Path:
    resolved = target_path.expanduser().resolve()
    if resolved == GLOBAL_GEMINI_MD.resolve():
        return Path("snapshots/global/GEMINI.md")
    if resolved.drive:
        drv = re.sub(r"[^a-zA-Z0-9_-]+", "_", resolved.drive.rstrip(":")).strip("_").lower() or "drive"
        rel_tail = resolved.relative_to(resolved.anchor)
        return Path("snapshots/win") / drv / rel_tail
    no_leading = str(resolved).lstrip("/")
    return Path("snapshots/fs") / no_leading


def is_guarded_md(target_path: Path) -> bool:
    if target_path.suffix.lower() != ".md":
        return False
    resolved = target_path.expanduser().resolve()
    for excluded in (BRAIN_DIR.resolve(), MD_HISTORY_VAULT.resolve()):
        try:
            resolved.relative_to(excluded)
            return False
        except ValueError:
            pass
    return True


def snapshot_md(target_path: Path, reason: str) -> str | None:
    """Save current bytes of target_path into ~/.gemini/md-history/ if changed."""
    resolved = target_path.expanduser().resolve()
    if not resolved.exists() or not resolved.is_file():
        return None
    vault = ensure_vault_repo()
    rel = vault_rel_for_path(resolved).as_posix()
    dest = vault / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    new_bytes = resolved.read_bytes()
    if dest.exists() and dest.read_bytes() == new_bytes:
        return None
    dest.write_bytes(new_bytes)
    run_git(vault, ["add", "--", rel])
    diff_chk = run_git(vault, ["diff", "--cached", "--quiet", "--", rel], check=False)
    if diff_chk.returncode == 0:
        return None
    run_git(vault, ["commit", "-m", reason, "--", rel])
    head = run_git(vault, ["rev-parse", "--short", "HEAD"], check=False)
    return head.stdout.strip()


def find_local_git_root(target_path: Path) -> Path | None:
    cur = target_path.expanduser().resolve()
    if cur.is_file() or not cur.exists():
        cur = cur.parent
    while True:
        if (cur / ".git").exists():
            return cur
        if cur.parent == cur:
            return None
        cur = cur.parent


def commit_in_local_repo(paths: list[Path], message: str) -> str | None:
    if not paths:
        return None
    repo_root = find_local_git_root(paths[0])
    if not repo_root or is_in_icloud(repo_root):
        return None
    rels = []
    for p in paths:
        rp = p.expanduser().resolve()
        try:
            rels.append(rp.relative_to(repo_root).as_posix())
        except ValueError:
            continue
    if not rels:
        return None
    run_git(repo_root, ["add", "--", *rels])
    diff_chk = run_git(repo_root, ["diff", "--cached", "--quiet", "--", *rels], check=False)
    if diff_chk.returncode == 0:
        return None
    run_git(repo_root, ["commit", "-m", message, "--", *rels])
    head = run_git(repo_root, ["rev-parse", "--short", "HEAD"], check=False)
    return head.stdout.strip()


def infer_course_type(name: str, explicit: str | None = None) -> str:
    if explicit and explicit != "auto":
        return explicit
    lower = name.lower()
    if any(k in lower for k in ["经济", "计量", "金融", "econ", "finance", "did"]):
        return "econ"
    if any(k in lower for k in ["哲学", "伦理", "康德", "phil", "ethics"]):
        return "phil"
    return "general"


def course_template(course_name: str, ctype: str) -> str:
    if ctype == "econ":
        return f"""# {course_name} · 学科专属规则（Layer 2）

本文件仅在工作目录位于 `{course_name}/` 及其子目录时生效。

## 1. 因果识别优先（Identification First）
- **严防相关当因果**：汇报实证结论前，主动排查遗漏变量、双向因果、测量误差与样本选择偏误。
- **警惕坏控制变量（Bad Controls）**：禁止不加说明地放入受政策冲击影响的结果变量。

## 2. 双维显著性与真实脚本数据
- 汇报回归结果时，同时换算**统计显著性**与**经济显著性**（如占样本均值的比例）。
- 所有回归系数、标准误、样本量 $N$ 必须来自 Python / Stata / R 脚本真实运行输出，严禁模型心算。
"""
    if ctype == "phil":
        return f"""# {course_name} · 学科专属规则（Layer 2）

本文件仅在工作目录位于 `{course_name}/` 及其子目录时生效。

## 1. 学科范式隔离红线
- **严禁经济学降维**：讨论规范伦理学或政治哲学问题时，绝不允许把道德义务或正义原则偷换成成本-收益计算或边际效用。

## 2. 论证拆解与原著锚定
- 核心主张需拆解为「前提 (P1/P2) → 推论 (C)」，并主动标出隐含前提。
- 回应对立学派时采用钢人论证（Steelmanning）；引用原著必须附章节或标准页码，未核实标注 `[需核对原文页码]`。
"""
    return f"""# {course_name} · 学科专属规则（Layer 2）

本文件仅在工作目录位于 `{course_name}/` 及其子目录时生效。

## 1. 核心规范
- 保持概念边界清晰，优先使用结构化对比，不堆砌空洞套话。
- 涉及文献与数据时，必须附带可核对的出处或页码；找不到依据直接声明 `[需人工核实]`。
"""


def group_hw_templates(hw_name: str, topic: str) -> dict[str, str]:
    title = topic or hw_name
    brief = f"""# 00-BRIEF · {title}

> 本文件只写老师课堂要求、硬性篇幅/时长限制与工具禁令；切到 GPT 或 Grok 时请连同 `01-SPEC.md` 一起发给对方。

## 1. 基本信息与评分权重
- **课程 / 项目**：{title}
- **分组与截止**：`[待小组确认]`

## 2. 一票否决硬红线
1. **篇幅 / 时长红线**：`[例如：正文 ≤ 5 页 / 汇报 20–30 分钟]`
2. **工具与方法禁令**：`[例如：严禁 Python 代算，必须保留 Excel 公式与规划求解]`
3. **零编造原则**：所有数字、图表与文献出处必须来自真实运行结果或原始文件，缺失直接标注 `[待补充]`。

## 3. 必含结构要点
- `[待按课程大纲填入]`
"""
    spec = f"""# 01-SPEC · {title} 单一事实源（SSOT）

> **单向派生原则**：凡涉及核心参数、术语口径、页码编排或成员分工调整，必须**先更新本文件并经确认**，再同步 `01-当前交付/` 下的报告、PPT 与讲稿。

## 一、待小组确认参数
| 参数项 | 设定 / 选项 | 状态 |
|---|---|---|
| 选题 / 样本边界 | `[待定]` | `[待小组确认]` |
| 核心方法与口径 | `[待定]` | `[待小组确认]` |
| 成员分工人数 | `[待定]` | `[待小组确认]` |

## 二、已锁定术语与数据口径
- `[待补充统一术语、单位与计算公式口径]`

## 三、交付物联动总表（报告 × PPT × 讲稿）
| 板块主题 | 书面报告页码/章节 | 汇报 PPT 页码 | 负责讲者 |
|---|---|---|---|
| 1. `[板块一]` | `[待定]` | `[待定]` | `[待小组确认]` |
"""
    audit = f"""# 02-AUDIT · {title} 交稿前反扫清单（Yes / No）

> **验收铁律**：每条必须先给出真实核对位置（报告页码 / PPT 页码 / 工作表名称），再判 `[PASS]` 或 `[FAIL]`。

1. **硬性红线达标**：正文页数/字数、口头时长与工具要求是否 100% 符合 `00-BRIEF.md`？ (Y/N)
2. **四件套数字一致**：数据表、图表、书面报告、PPT 与讲稿中的所有数字与结论是否完全对齐？ (Y/N)
3. **页码与分工同步**：讲稿中引用的 PPT 页码与实际 PPT 页数、组员接棒位置是否一致？ (Y/N)
4. **残渣与错别字清零**：是否已清除草稿批注、`【成员】` 占位符以及系统性错字（如“显着”）？ (Y/N)
5. **引用与口径核对**：参考文献卷期页、术语规范与单位口径是否逐条核对无误？ (Y/N)
"""
    return {
        "00-控制面/00-BRIEF.md": brief,
        "00-控制面/01-SPEC.md": spec,
        "00-控制面/02-AUDIT.md": audit,
    }


def hw_templates(hw_name: str, topic: str, ctype: str, mode: str = "group") -> dict[str, str]:
    title = topic or hw_name
    if mode == "group":
        return group_hw_templates(hw_name, title)
    if ctype == "econ":
        spec = f"""# SPEC：{title}

## 1. 研究问题与识别设计
- **核心问题**：[待确认]
- **识别方法**：[例如：多期 DID / 工具变量 IV / RDD]
- **固定效应与聚类层级**：[待确认]

## 2. 硬性交付物清单
1. 可复现数据清洗与回归脚本（保存真实运行日志）
2. 基准回归与稳健性检验三线表
3. 正文分析（数值与脚本日志 100% 一致）
"""
        rubric = f"""# RUBRIC：{title}（Yes/No 验收清单）

> 盲审铁律：每条必须先逐字摘录正文或脚本日志中的真实证据，再判 `[PASS]` 或 `[FAIL]`。

1. 是否明确界定了处理组、对照组与时间窗口？ (Y/N)
2. 是否讨论了核心识别假设（如平行趋势或排他性约束）？ (Y/N)
3. 控制变量中是否排除了受政策影响的坏控制变量？ (Y/N)
4. 正文引用的所有系数、标准误与样本量 $N$ 是否与脚本日志 100% 一致？ (Y/N)
5. 汇报回归结果时是否同时给出了经济显著性换算？ (Y/N)
6. 全文引用文献是否都有真实出处，无编造页码或作者？ (Y/N)
"""
    elif ctype == "phil":
        spec = f"""# SPEC：{title}

## 1. 核心论题（Thesis Statement）
- **初步立场**：[待确认，≤100 字]

## 2. 论证主轴
1. 核心概念界定与原文出处
2. 正面推演（P1 + P2 → C）
3. 对立学派最强版本（Steelman）反驳与回应

## 3. 硬性红线
- 绝不使用经济学成本收益或边际效用逻辑替代规范论证。
- 原著引文必须标注标准章节/页码。
"""
        rubric = f"""# RUBRIC：{title}（Yes/No 验收清单）

> 盲审铁律：每条必须先逐字摘录正文中的原句或缺失处，再判 `[PASS]` 或 `[FAIL]`。

1. 全文是否在开篇明确界定了核心哲学术语及其原著语境？ (Y/N)
2. 核心辩护是否清晰呈现了前提与推论关系？ (Y/N)
3. 是否用钢人论证重构了最强反方观点（而非打稻草人）？ (Y/N)
4. 全文是否严格遵守禁用成本-收益经济学降维红线？ (Y/N)
5. 所有原著引文是否附带标准页码或明确标记 `[需核对原文页码]`？ (Y/N)
6. 是否主动指出了本论证最脆弱的 1 个隐含前提？ (Y/N)
"""
    else:
        spec = f"""# SPEC：{title}

## 1. 核心目标与边界
- **核心问题**：[待确认]
- **读者与格式要求**：[待确认]

## 2. 交付物清单
1. ≤150 字核心骨架提纲
2. 完整正文与核验后的引用清单
"""
        rubric = f"""# RUBRIC：{title}（Yes/No 验收清单）

1. 首段是否直接给出了核心结论而非空洞背景铺垫？ (Y/N)
2. 超过 3 个对比维度时是否使用了结构化表格？ (Y/N)
3. 引用的事实、数据与文献是否全部附带真实出处？ (Y/N)
4. 是否避开了「综上所述、不可否认、双刃剑」等空洞 AI 套话？ (Y/N)
5. 结尾是否主动补充了最脆弱的 1 个假设或局限？ (Y/N)
"""
    decisions = f"""# DECISIONS：{title}

> 记录写这份作业过程中拍板改过的关键决定，防止新开窗口后遗忘。

- [初始状态] 创建作业目录与 SPEC / RUBRIC，等待确认骨架提纲后再写正文。
"""
    return {"SPEC.md": spec, "RUBRIC.md": rubric, "DECISIONS.md": decisions}


def cmd_new_course(args):
    root = Path(args.root).expanduser().resolve()
    course_dir = root / args.course_name
    course_dir.mkdir(parents=True, exist_ok=True)
    (course_dir / "原始资料").mkdir(exist_ok=True)
    (course_dir / "资料要点").mkdir(exist_ok=True)

    ctype = infer_course_type(args.course_name, args.type)
    gemini = course_dir / "GEMINI.md"
    created = []
    if gemini.exists():
        print(f"SKIP (already exists): {gemini}")
    else:
        gemini.write_text(course_template(args.course_name, ctype), encoding="utf-8")
        created.append(gemini)
        print(f"CREATED: {gemini}")
        snapshot_md(gemini, f"new-course: {gemini}")

    if created:
        commit_hash = commit_in_local_repo(created, f"chore: new course {args.course_name}")
        if commit_hash:
            print(f"GIT COMMIT (local): {commit_hash}")
    print(f"Course ready at: {course_dir}")


def cmd_new_hw(args):
    course_dir = Path(args.course_dir).expanduser().resolve()
    if not course_dir.exists():
        print(f"ERROR: course directory does not exist: {course_dir}", file=sys.stderr)
        sys.exit(1)
    hw_dir = course_dir / args.hw_name
    hw_dir.mkdir(parents=True, exist_ok=True)
    mode = getattr(args, "mode", "group")
    if mode == "group":
        for sub in ("00-控制面", "01-当前交付", "02-原始资料", "99-归档"):
            (hw_dir / sub).mkdir(exist_ok=True)

    ctype = infer_course_type(course_dir.name, args.type)
    templates = hw_templates(args.hw_name, args.title or args.hw_name, ctype, mode=mode)

    created = []
    for rel_name, content in templates.items():
        fpath = hw_dir / rel_name
        fpath.parent.mkdir(parents=True, exist_ok=True)
        if fpath.exists():
            print(f"SKIP (already exists): {fpath}")
        else:
            fpath.write_text(content, encoding="utf-8")
            created.append(fpath)
            print(f"CREATED: {fpath}")
            snapshot_md(fpath, f"new-hw: {fpath}")

    if created:
        commit_hash = commit_in_local_repo(created, f"chore: new homework {course_dir.name}/{args.hw_name}")
        if commit_hash:
            print(f"GIT COMMIT (local): {commit_hash}")
    print(f"Homework ready at: {hw_dir} (mode={mode})")


def cmd_snapshot(args):
    target = Path(args.file_path).expanduser().resolve()
    if not target.exists() or not target.is_file():
        print(f"ERROR: file not found: {target}", file=sys.stderr)
        sys.exit(1)
    reason = args.reason or f"manual-snapshot: {target}"
    c_hash = snapshot_md(target, reason)
    if c_hash:
        print(f"SNAPSHOT SAVED: {target} (vault commit: {c_hash})")
    else:
        print(f"SNAPSHOT UNCHANGED: {target} (already matches latest vault snapshot)")


def iter_md_files(root: Path, filename: str | None = None):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in SKIP_DIRS and (not d.startswith(".") or d in ALLOWED_DOT_DIRS)
        )
        for fn in sorted(filenames):
            if filename and fn != filename:
                continue
            if not fn.lower().endswith(".md"):
                continue
            yield Path(dirpath) / fn


def find_leaks(text: str) -> list[str]:
    cleaned = re.sub(r"（例如[^）]*）|\(e\.g\.[^)]*\)", "", text)
    return [w for w in DISCIPLINE_LEAK_WORDS if w in cleaned]


def cmd_doctor(args):
    root = Path(args.root).expanduser().resolve()
    print(f"=== Capacity Doctor ({root}) ===")

    gemini_files = list(iter_md_files(root, "GEMINI.md"))
    if GLOBAL_GEMINI_MD.exists():
        gemini_files.append(GLOBAL_GEMINI_MD)

    issues = 0
    print("\n1. GEMINI.md 体积与行数检查 (官方上限 24,000 bytes):")
    for gf in gemini_files:
        raw = gf.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        nbytes = len(raw)
        nlines = len(text.splitlines())
        status = "OK"
        if nbytes >= MAX_RULE_BYTES:
            status = "OVER_CAP"
            issues += 1
        elif nbytes >= WARN_RULE_BYTES or nlines > WARN_RULE_LINES:
            status = "WARN_LARGE"
        print(f"  [{status}] {gf} — {nbytes} bytes / {nlines} lines")

    print("\n2. 全局与根目录跨学科词污染检查:")
    for gf in [root / "GEMINI.md", GLOBAL_GEMINI_MD]:
        if gf.exists():
            leaks = find_leaks(gf.read_text(encoding="utf-8", errors="replace"))
            if leaks:
                issues += 1
                print(f"  [WARN] {gf} 含学科词: {', '.join(leaks)}")
            else:
                print(f"  [OK] {gf} 纯净无学科词")
        else:
            print(f"  [INFO] 不存在: {gf}")

    print("\n3. README.md 误放规则检查:")
    readme_hits = 0
    rule_hints = ("严禁", "绝对不允许", "禁止使用", "必须先")
    for rf in iter_md_files(root, "README.md"):
        txt = rf.read_text(encoding="utf-8", errors="replace")
        if rf.parent == root:
            continue
        if any(h in txt for h in rule_hints):
            readme_hits += 1
            issues += 1
            print(f"  [WARN] {rf} 看似含行动规则，建议迁入同目录 GEMINI.md")
    if readme_hits == 0:
        print("  [OK] 未发现误放在作业 README.md 中的规则")

    print("\n4. 全局配置同步差异 (./GEMINI.md vs ~/.gemini/config/GEMINI.md):")
    root_g = root / "GEMINI.md"
    if root_g.exists() and GLOBAL_GEMINI_MD.exists():
        if root_g.read_bytes() == GLOBAL_GEMINI_MD.read_bytes():
            print("  [OK] 两者完全一致")
        else:
            print("  [INFO] 两份文件存在差异（可用 sync-global 预览差异）")
    elif root_g.exists() and not GLOBAL_GEMINI_MD.exists():
        print("  [INFO] 全局 ~/.gemini/config/GEMINI.md 尚未创建（可用 sync-global --apply 同步）")

    print("\n5. Git 版本守护状态:")
    local_git = find_local_git_root(root)
    if is_in_icloud(root):
        if local_git and is_in_icloud(local_git):
            issues += 1
            print(f"  [WARN] 检测到 iCloud Drive 内存在 .git ({local_git})，云同步易损坏 Git 索引；建议改由本机 ~/.gemini/md-history 独立守护。")
        else:
            print("  [OK] 当前目录位于 iCloud Drive，未在同步目录内建 .git（由本机 ~/.gemini/md-history 独立守护 .md）")
    elif local_git:
        st = run_git(local_git, ["status", "--short"], check=False)
        dirty = len([l for l in st.stdout.splitlines() if l.strip()])
        print(f"  [OK] 工作区 Git: {local_git} (未提交变更条目: {dirty})")
    else:
        print(f"  [INFO] {root} 尚未初始化 Git（全局 ~/.gemini/md-history 仍会兜底记录 .md 快照）")

    if (MD_HISTORY_VAULT / ".git").exists():
        cnt = run_git(MD_HISTORY_VAULT, ["rev-list", "--count", "HEAD"], check=False).stdout.strip()
        print(f"  [OK] 全局 MD 历史仓: {MD_HISTORY_VAULT} (提交总数: {cnt})")
    else:
        print(f"  [INFO] 全局 MD 历史仓将在首次修改 .md 时自动创建: {MD_HISTORY_VAULT}")

    print("\n6. 控制面 00-控制面/*.md 与过程目录埋藏规则扫描:")
    ctrl_files = [p for p in iter_md_files(root) if p.parent.name == "00-控制面"]
    if not ctrl_files:
        print("  [INFO] 暂未发现 00-控制面/*.md")
    else:
        for cf in ctrl_files:
            raw = cf.read_bytes()
            nbytes = len(raw)
            nlines = len(raw.decode("utf-8", errors="replace").splitlines())
            status = "OK"
            if nbytes >= MAX_RULE_BYTES:
                status = "OVER_CAP"
                issues += 1
            elif nbytes >= WARN_RULE_BYTES or nlines > WARN_RULE_LINES:
                status = "WARN_LARGE"
            print(f"  [{status}] {cf.relative_to(root)} — {nbytes} bytes / {nlines} lines")

    buried: list[str] = []
    for mf in iter_md_files(root):
        rel_parts = mf.relative_to(root).parts
        if any(part in LEGACY_BURIAL_DIRS for part in rel_parts[:-1]):
            if any(h in mf.name for h in RULE_NAME_HINTS):
                buried.append(str(mf.relative_to(root)))
    if buried:
        print(f"  [INFO] 检测到可能埋在过程/旧版目录里的规则类 .md（{len(buried)} 份），如课程仍在进行建议迁入 00-控制面/:")
        for b in buried[:10]:
            print(f"    - {b}")
    else:
        print("  [OK] 未发现埋在过程目录中的规则类 .md")

    print(f"\n体检完成：共发现 {issues} 项需关注问题。")


def cmd_sync_global(args):
    src = Path(args.source).expanduser().resolve()
    if not src.exists():
        print(f"ERROR: source not found: {src}", file=sys.stderr)
        sys.exit(1)
    src_text = src.read_text(encoding="utf-8")
    leaks = find_leaks(src_text)
    if leaks:
        print(f"⚠️ 警告：源文件 {src} 含学科词 {', '.join(leaks)}，同步到全局可能污染其他项目！")

    dst = GLOBAL_GEMINI_MD
    dst_text = dst.read_text(encoding="utf-8") if dst.exists() else ""
    if src_text == dst_text:
        print("OK: ~/.gemini/config/GEMINI.md 已与源文件完全一致，无需更新。")
        return

    diff = difflib.unified_diff(
        dst_text.splitlines(keepends=True),
        src_text.splitlines(keepends=True),
        fromfile=str(dst),
        tofile=str(src),
    )
    print("".join(diff))

    if not args.apply:
        print("\n[预览模式] 未写入。加上 --apply 参数才会真正同步。")
        return

    if dst.exists():
        snapshot_md(dst, f"pre-sync-global: {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(src_text, encoding="utf-8")
    c_hash = snapshot_md(dst, f"post-sync-global: {dst} from {src}")
    print(f"SYNCED: {dst} (vault commit: {c_hash or 'unchanged'})")


def resolve_history_sources(target: Path) -> tuple[Path | None, Path | None]:
    resolved = target.expanduser().resolve()
    local_root = find_local_git_root(resolved)
    vault_root = MD_HISTORY_VAULT if (MD_HISTORY_VAULT / ".git").exists() else None
    return local_root, vault_root


def cmd_history(args):
    if not args.file_path:
        vault = ensure_vault_repo()
        res = run_git(vault, ["log", f"-n{args.limit}", "--pretty=format:%h  %ad  %s", "--date=short"], check=False)
        print("=== 全局 MD 历史仓最近记录 (~/.gemini/md-history) ===")
        print(res.stdout.strip() or "(暂无记录)")
        return

    target = Path(args.file_path).expanduser().resolve()
    local_root, vault_root = resolve_history_sources(target)
    shown = False
    if local_root:
        try:
            rel = target.relative_to(local_root).as_posix()
            res = run_git(local_root, ["log", f"-n{args.limit}", "--pretty=format:%h  %ad  %s", "--date=short", "--", rel], check=False)
            if res.stdout.strip():
                print(f"=== 本地工作区 Git 历史 ({rel}) ===")
                print(res.stdout.strip())
                shown = True
        except ValueError:
            pass
    if vault_root:
        vrel = vault_rel_for_path(target).as_posix()
        res = run_git(vault_root, ["log", f"-n{args.limit}", "--pretty=format:%h  %ad  %s", "--date=short", "--", vrel], check=False)
        if res.stdout.strip():
            print(f"\n=== 全局 MD 历史仓 ({vrel}) ===")
            print(res.stdout.strip())
            shown = True
    if not shown:
        print(f"暂无 {target} 的 Git 版本记录。")


def locate_revision(target: Path, ref: str) -> tuple[Path, str, str] | None:
    resolved = target.expanduser().resolve()
    local_root, vault_root = resolve_history_sources(resolved)
    candidates: list[tuple[Path, str]] = []
    if local_root:
        try:
            candidates.append((local_root, resolved.relative_to(local_root).as_posix()))
        except ValueError:
            pass
    if vault_root:
        candidates.append((vault_root, vault_rel_for_path(resolved).as_posix()))

    for repo, rel in candidates:
        res = run_git(repo, ["show", f"{ref}:{rel}"], check=False)
        if res.returncode == 0:
            return repo, rel, res.stdout
    return None


def pick_default_rollback_ref(target: Path) -> tuple[Path, str, str, str] | None:
    resolved = target.expanduser().resolve()
    cur_text = resolved.read_text(encoding="utf-8") if resolved.exists() else ""
    local_root, vault_root = resolve_history_sources(resolved)
    candidates: list[tuple[Path, str]] = []
    if local_root:
        try:
            candidates.append((local_root, resolved.relative_to(local_root).as_posix()))
        except ValueError:
            pass
    if vault_root:
        candidates.append((vault_root, vault_rel_for_path(resolved).as_posix()))

    for repo, rel in candidates:
        log_res = run_git(repo, ["log", "-n10", "--pretty=format:%h", "--", rel], check=False)
        for h in [x.strip() for x in log_res.stdout.splitlines() if x.strip()]:
            show_res = run_git(repo, ["show", f"{h}:{rel}"], check=False)
            if show_res.returncode == 0 and show_res.stdout != cur_text:
                return repo, rel, h, show_res.stdout
    return None


def cmd_diff(args):
    target = Path(args.file_path).expanduser().resolve()
    found = locate_revision(target, args.commit)
    if not found:
        print(f"ERROR: 找不到提交 {args.commit} 对应的 {target} 记录。", file=sys.stderr)
        sys.exit(1)
    _, _, old_text = found
    cur_text = target.read_text(encoding="utf-8") if target.exists() else ""
    diff = difflib.unified_diff(
        old_text.splitlines(keepends=True),
        cur_text.splitlines(keepends=True),
        fromfile=f"{target}@{args.commit}",
        tofile=f"{target} (current)",
    )
    out = "".join(diff)
    print(out or "(当前文件与该历史版本完全一致)")


def cmd_rollback(args):
    target = Path(args.file_path).expanduser().resolve()
    if args.to:
        found = locate_revision(target, args.to)
        if not found:
            print(f"ERROR: 找不到版本 {args.to} 对应的 {target}。", file=sys.stderr)
            sys.exit(1)
        repo, rel, target_text = found
        chosen_ref = args.to
    else:
        picked = pick_default_rollback_ref(target)
        if not picked:
            print(f"ERROR: 没有找到与当前内容不同的上一历史版本：{target}", file=sys.stderr)
            sys.exit(1)
        repo, rel, chosen_ref, target_text = picked

    cur_text = target.read_text(encoding="utf-8") if target.exists() else ""
    diff = difflib.unified_diff(
        cur_text.splitlines(keepends=True),
        target_text.splitlines(keepends=True),
        fromfile=f"{target} (current)",
        tofile=f"{target}@{chosen_ref}",
    )
    print(f"=== 回撤预览 ({target} -> {chosen_ref} in {repo.name}) ===")
    print("".join(diff) or "(内容无变化)")

    if not args.apply:
        print("\n[预览模式] 未修改任何文件。确认回撤请加上 --apply 参数。")
        return

    if target.exists():
        snapshot_md(target, f"pre-rollback: {target} (before -> {chosen_ref})")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(target_text, encoding="utf-8")
    v_hash = snapshot_md(target, f"rollback: {target} -> {chosen_ref}")
    l_hash = commit_in_local_repo([target], f"rollback: {rel} -> {chosen_ref}")
    print(f"ROLLED BACK: {target} -> {chosen_ref} (vault={v_hash or 'same'}, local={l_hash or 'n/a'})")


def build_parser():
    p = argparse.ArgumentParser(description="Antigravity .md 自动放置、体检与全局 Git 回撤工具")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_nc = sub.add_parser("new-course", help="新建课程目录、学科 GEMINI.md 与资料夹")
    p_nc.add_argument("course_name", help="课程目录名，如 03-金融学")
    p_nc.add_argument("--type", choices=["auto", "econ", "phil", "general"], default="auto")
    p_nc.add_argument("--root", default=str(Path.cwd()))
    p_nc.set_defaults(func=cmd_new_course)

    p_nh = sub.add_parser("new-hw", help="在学科目录下新建作业控制面与标准槽位")
    p_nh.add_argument("course_dir", help="学科目录路径")
    p_nh.add_argument("hw_name", help="作业文件夹名称")
    p_nh.add_argument("--title", default="")
    p_nh.add_argument("--type", choices=["auto", "econ", "phil", "general"], default="auto")
    p_nh.add_argument("--mode", choices=["group", "essay"], default="group", help="group=00-控制面三件套+3槽位(默认); essay=旧版三件套")
    p_nh.set_defaults(func=cmd_new_hw)

    p_snap = sub.add_parser("snapshot", help="将指定 .md 立即存入 ~/.gemini/md-history/ 全局快照仓")
    p_snap.add_argument("file_path", help="目标 .md 文件路径")
    p_snap.add_argument("--reason", default="", help="本次快照说明")
    p_snap.set_defaults(func=cmd_snapshot)

    p_doc = sub.add_parser("doctor", help="检查 24KB 上限、学科污染、README 误放与 Git 状态")
    p_doc.add_argument("--root", default=str(Path.cwd()))
    p_doc.set_defaults(func=cmd_doctor)

    p_sg = sub.add_parser("sync-global", help="对比并同步全局 ~/.gemini/config/GEMINI.md")
    p_sg.add_argument("--source", default=str(default_sync_source()))
    p_sg.add_argument("--apply", action="store_true", help="确认写入并记录历史")
    p_sg.set_defaults(func=cmd_sync_global)

    p_hist = sub.add_parser("history", help="查看单个 .md 或全局历史仓的 Git 记录")
    p_hist.add_argument("file_path", nargs="?", default=None)
    p_hist.add_argument("-n", "--limit", type=int, default=12)
    p_hist.set_defaults(func=cmd_history)

    p_diff = sub.add_parser("diff", help="对比指定历史提交与当前 .md 内容")
    p_diff.add_argument("commit", help="Git 提交 hash")
    p_diff.add_argument("file_path", help="目标 .md 文件路径")
    p_diff.set_defaults(func=cmd_diff)

    p_rb = sub.add_parser("rollback", help="回撤指定 .md 到历史版本（默认仅预览）")
    p_rb.add_argument("file_path", help="目标 .md 文件路径")
    p_rb.add_argument("--to", default=None, help="目标提交 hash（省略则自动找上一不同版本）")
    p_rb.add_argument("--apply", action="store_true", help="实际执行回撤并提交")
    p_rb.set_defaults(func=cmd_rollback)

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
