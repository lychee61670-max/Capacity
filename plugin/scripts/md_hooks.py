#!/usr/bin/env python3
"""
md_hooks.py — Antigravity Plugin Lifecycle Hooks for .md Auto-Routing, Mandatory Confirmation & Git Versioning.
Strictly conforms to agy-customizations/docs/hooks.md stdin/stdout camelCase JSON contracts.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import md_steward as steward  # noqa: E402


def discover_gemini_files(base_dir: Path, max_depth: int = 3) -> list[Path]:
    found: list[Path] = []
    if not base_dir.exists() or not base_dir.is_dir():
        return found
    base_depth = len(base_dir.parts)
    for dirpath, dirnames, filenames in os.walk(base_dir):
        cur = Path(dirpath)
        depth = len(cur.parts) - base_depth
        dirnames[:] = sorted(d for d in dirnames if d not in steward.SKIP_DIRS and not d.startswith("."))
        if "GEMINI.md" in filenames:
            found.append(cur / "GEMINI.md")
        if depth >= max_depth:
            dirnames[:] = []
    return found


def discover_control_planes(base_dir: Path, max_depth: int = 4) -> list[Path]:
    found: list[Path] = []
    if not base_dir.exists() or not base_dir.is_dir():
        return found
    base_depth = len(base_dir.parts)
    for dirpath, dirnames, filenames in os.walk(base_dir):
        cur = Path(dirpath)
        depth = len(cur.parts) - base_depth
        dirnames[:] = sorted(d for d in dirnames if d not in steward.SKIP_DIRS and not d.startswith("."))
        if cur.name == "00-控制面":
            for fname in ("00-BRIEF.md", "01-SPEC.md"):
                if fname in filenames:
                    found.append(cur / fname)
        if depth >= max_depth:
            dirnames[:] = []
    return found


def handle_session_start(payload: dict) -> dict:
    roots: list[Path] = []
    for wp in payload.get("workspacePaths") or []:
        roots.append(Path(wp))
    if not roots and payload.get("cwd"):
        roots.append(Path(payload["cwd"]))

    seen_roots = []
    for r in roots:
        try:
            rr = r.expanduser().resolve()
            if rr not in seen_roots:
                seen_roots.append(rr)
        except Exception:
            pass

    sub_rules: list[str] = []
    control_files: list[str] = []
    large_warnings: list[str] = []
    for root in seen_roots:
        for gf in discover_gemini_files(root, max_depth=3):
            size = gf.stat().st_size
            if size >= steward.WARN_RULE_BYTES:
                large_warnings.append(f"{gf.name} ({size}B / 24KB cap)")
            if gf.parent != root:
                try:
                    rel = str(gf.relative_to(root))
                except ValueError:
                    rel = str(gf)
                sub_rules.append(f"`{rel}`")

        for cf in discover_control_planes(root, max_depth=4):
            size = cf.stat().st_size
            if size >= steward.WARN_RULE_BYTES:
                large_warnings.append(f"{cf.parent.name}/{cf.name} ({size}B / 24KB cap)")
            try:
                rel = str(cf.relative_to(root))
            except ValueError:
                rel = str(cf)
            control_files.append(f"`{rel}`")

    if not sub_rules and not control_files and not large_warnings:
        return {}

    lines = []
    if sub_rules:
        lines.append(
            "【MD 自动路由】检测到以下子学科规则（Antigravity 只向上查找，打开总目录时不会自动加载子目录）："
            + "、".join(sub_rules[:10])
            + "。处理对应目录任务前请先 `read_file` 读取该子目录的 `GEMINI.md`。"
        )
    if control_files:
        lines.append(
            "【控制面自动路由】检测到以下课程控制面："
            + "、".join(control_files[:10])
            + "。处理对应课程作业前请先 `read_file` 读取 `00-BRIEF.md` 与 `01-SPEC.md`。"
        )
    if large_warnings:
        lines.append("⚠️ 规则体积接近 24KB 上限：" + ", ".join(large_warnings) + "，建议提醒用户检查瘦身。")

    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": "\n".join(lines)
                }
            }
        ]
    }


def extract_target_path(tool_call: dict, cwd: str | None) -> Path | None:
    args = tool_call.get("args") or {}
    if not isinstance(args, dict):
        return None
    raw = None
    for key in ("Path", "path", "TargetFile", "file_path", "AbsolutePath", "Target", "File"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            raw = val.strip()
            break
    if not raw:
        return None
    p = Path(raw).expanduser()
    if not p.is_absolute() and cwd:
        p = Path(cwd).expanduser() / p
    return p


def handle_pre_tool(payload: dict) -> dict:
    tool_call = payload.get("toolCall") or {}
    target = extract_target_path(tool_call, payload.get("cwd"))
    if not target or not steward.is_guarded_md(target):
        return {"decision": "allow"}

    if target.is_file():
        try:
            steward.snapshot_md(target, f"pre-edit: {target}")
            backup_note = "修改前版本已存入 Capacity 历史仓。"
        except Exception:
            backup_note = "修改前版本备份失败，可能无法从 Capacity 回撤。"
    else:
        backup_note = "这是新文件，无修改前版本可备份。"

    return {
        "decision": "force_ask",
        "reason": f"即将写入 {target.name}。{backup_note}是否继续？"
    }


def handle_post_tool(payload: dict) -> dict:
    if payload.get("error"):
        return {}
    tool_call = payload.get("toolCall") or {}
    target = extract_target_path(tool_call, payload.get("cwd"))
    if not target or not steward.is_guarded_md(target) or not target.exists():
        return {}

    try:
        steward.snapshot_md(target, f"post-edit: {target}")
    except Exception:
        pass
    return {}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        raw_in = sys.stdin.read().strip()
        payload = json.loads(raw_in) if raw_in else {}
    except Exception:
        payload = {}

    try:
        if mode == "session-start":
            out = handle_session_start(payload)
        elif mode == "pre-tool":
            out = handle_pre_tool(payload)
        elif mode == "post-tool":
            out = handle_post_tool(payload)
        else:
            out = {}
    except Exception:
        out = {"decision": "allow"} if mode == "pre-tool" else {}

    sys.stdout.write(json.dumps(out, ensure_ascii=False))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
