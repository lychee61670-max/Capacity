#!/usr/bin/env python3
"""
panel_api.py — JSON Bridge between the Capacity Sidecar Studio UI and md_steward.py.
Zero third-party dependencies (Python 3.9+ stdlib only). Reuses md_steward logic without duplication.
"""

from __future__ import annotations

import argparse
import contextlib
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import md_steward as steward  # noqa: E402
import templates as tpl_lib  # noqa: E402

ANTIGRAVITY_ROOT = Path.home() / "Documents" / "Antigravity"
PINNED_WS_FILE = steward.MD_HISTORY_VAULT / "panel_workspaces.json"
LAST_WS_FILE = steward.MD_HISTORY_VAULT / "panel_last_workspace.json"
MAX_PREVIEW_BYTES = 120_000


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def require_md_path(raw_path: str | None) -> Path:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ApiError("请先选择一个 `.md` 文件路径。", 400)
    p = Path(raw_path).expanduser().resolve()
    if p.suffix.lower() != ".md":
        raise ApiError("安全限制：控制面板仅支持操作 `.md` 文件。", 400)
    return p


def require_dir_path(raw_path: str | None, label: str = "目录") -> Path:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ApiError(f"请先提供有效的{label}路径。", 400)
    p = Path(raw_path).expanduser().resolve()
    if not p.exists() or not p.is_dir():
        raise ApiError(f"{label}不存在或不是文件夹：{p}", 400)
    return p


def require_single_segment_name(raw_name: str | None, label: str = "名称") -> str:
    if not isinstance(raw_name, str):
        raise ApiError(f"请输入有效的{label}。", 400)
    name = raw_name.strip()
    if not name or name in (".", "..") or "/" in name or "\\" in name or "\x00" in name:
        raise ApiError(f"{label}不能为空，且不能包含斜杠 `/` 或 `..`。", 400)
    return name


def parse_unified_diff(diff_text: str) -> tuple[list[dict], int, int]:
    rows = []
    added = 0
    removed = 0
    for line in diff_text.splitlines():
        if line.startswith("--- ") or line.startswith("+++ "):
            rows.append({"kind": "meta", "text": line})
        elif line.startswith("@@"):
            rows.append({"kind": "hunk", "text": line})
        elif line.startswith("+"):
            added += 1
            rows.append({"kind": "add", "text": line})
        elif line.startswith("-"):
            removed += 1
            rows.append({"kind": "del", "text": line})
        else:
            rows.append({"kind": "ctx", "text": line})
    return rows, added, removed


def file_size_status(nbytes: int, nlines: int) -> str:
    if nbytes >= steward.MAX_RULE_BYTES:
        return "over"
    if nbytes >= steward.WARN_RULE_BYTES or nlines > steward.WARN_RULE_LINES:
        return "warn"
    return "ok"


def est_tokens(nbytes: int) -> int:
    return max(1, round(nbytes / 2.2)) if nbytes > 0 else 0


def original_path_from_vault_rel(rel: str) -> Path | None:
    norm = rel.replace("\\", "/")
    if norm == "snapshots/global/GEMINI.md":
        return steward.GLOBAL_GEMINI_MD.expanduser().resolve()
    if norm.startswith("snapshots/fs/"):
        return Path("/" + norm[len("snapshots/fs/"):])
    if norm.startswith("snapshots/win/"):
        tail = norm[len("snapshots/win/"):]
        parts = tail.split("/", 1)
        if len(parts) == 2 and parts[0]:
            drv = parts[0].upper()
            return Path(f"{drv}:/{parts[1]}")
    return None


def is_ignored_dir(name: str) -> bool:
    return name.startswith(".") or name in steward.SKIP_DIRS


def _load_pinned_workspaces() -> list[dict]:
    if not PINNED_WS_FILE.exists():
        return []
    try:
        data = json.loads(PINNED_WS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def action_presets(_payload: dict) -> dict:
    presets = []
    seen_paths: set[str] = set()

    def add_preset(pid: str, label: str, p: Path, pinned: bool = False):
        if not p.exists() or not p.is_dir():
            return
        rp = str(p.resolve())
        if rp in seen_paths:
            return
        seen_paths.add(rp)
        presets.append({
            "id": pid,
            "label": label,
            "path": rp,
            "inIcloud": steward.is_in_icloud(p),
            "pinned": pinned,
        })

    # 1. Discover workspaces inside ~/Documents/Antigravity/
    if ANTIGRAVITY_ROOT.exists() and ANTIGRAVITY_ROOT.is_dir():
        for entry in sorted(ANTIGRAVITY_ROOT.iterdir(), key=lambda x: x.name.lower()):
            if entry.is_dir() and not is_ignored_dir(entry.name):
                add_preset(f"agy_{entry.name}", f"Antigravity / {entry.name}", entry)

    # 2. User-pinned workspaces
    for item in _load_pinned_workspaces():
        raw_p = str(item.get("path") or "").strip()
        if not raw_p:
            continue
        p = Path(raw_p).expanduser()
        lbl = str(item.get("label") or p.name or raw_p).strip()
        add_preset(f"pin_{len(presets)}", f"固定 / {lbl}", p, pinned=True)

    # 3. Fallback for fresh installs with no Antigravity folders yet
    if not presets:
        docs_dir = Path.home() / "Documents"
        if docs_dir.exists() and docs_dir.is_dir():
            add_preset("default_docs", "Documents (文档目录)", docs_dir)
        else:
            add_preset("default_home", "用户主目录", Path.home())

    return {
        "presets": presets,
        "manualRoot": load_manual_workspace(),
        "globalGeminiPath": str(steward.GLOBAL_GEMINI_MD),
        "vaultDir": str(steward.MD_HISTORY_VAULT),
    }


def load_manual_workspace() -> str:
    try:
        path = json.loads(LAST_WS_FILE.read_text(encoding="utf-8"))
        return str(require_dir_path(path, "工作目录")) if path else ""
    except (ApiError, OSError, ValueError):
        return ""


def action_remember_workspace(payload: dict) -> dict:
    path = str(require_dir_path(payload.get("path"), "工作目录"))
    LAST_WS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=LAST_WS_FILE.parent,
                                         prefix=".workspace-", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(path, stream, ensure_ascii=False)
        os.replace(temporary, LAST_WS_FILE)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {"path": path}


def action_pin_workspace(payload: dict) -> dict:
    p = require_dir_path(payload.get("path"), "工作目录")
    rp = str(p)
    label = str(payload.get("label") or p.name or rp).strip()
    steward.MD_HISTORY_VAULT.mkdir(parents=True, exist_ok=True)
    cur = _load_pinned_workspaces()
    if not any(str(Path(x.get("path", "")).expanduser().resolve()) == rp for x in cur if x.get("path")):
        cur.append({"path": rp, "label": label})
        PINNED_WS_FILE.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"pinned": True, "path": rp, "label": label}


SPEC_FILENAMES = {
    "SPEC.md",
    "PRD.md",
    "DESIGN.md",
    "DECISIONS.md",
    "CHECKLIST.md",
    "RUBRIC.md",
    "SOURCES.md",
    "00-BRIEF.md",
    "01-SPEC.md",
    "02-AUDIT.md",
}

CHINESE_NAME_MAP = {
    "GEMINI.md": "项目规则",
    "AGENTS.md": "代理规则",
    "00-BRIEF.md": "任务要求",
    "01-SPEC.md": "核心规格",
    "SPEC.md": "核心规格",
    "02-AUDIT.md": "交付核查",
    "CHECKLIST.md": "验收清单",
    "RUBRIC.md": "评分清单",
    "DECISIONS.md": "决策记录",
    "PRD.md": "需求文档",
    "DESIGN.md": "设计规范",
    "SOURCES.md": "文献来源",
    "README.md": "项目说明",
}


def _extract_skill_zh_name(fpath: Path, content_text: str) -> str:
    for ln in content_text.splitlines()[:25]:
        s = ln.strip()
        if s.startswith("# "):
            h1 = s[2:].strip()
            m = re.match(r"^[\x00-\x7F]+\s*[（(]([^）)]+)[）)]\s*$", h1)
            if m and re.search(r"[\u4e00-\u9fff]", m.group(1)):
                return m.group(1).strip()
            if re.search(r"[\u4e00-\u9fff]", h1):
                return re.sub(r"^(?:SKILL|技能)\s*[：:]\s*", "", h1).strip()
            break
    if fpath.parent.name and fpath.parent.name != "skills":
        return fpath.parent.name
    return fpath.stem


def build_display_name(fpath: Path, role: str, content_text: str = "") -> str:
    if role == "global":
        return "全局规则"
    if role == "skill":
        return _extract_skill_zh_name(fpath, content_text)
    if fpath.name in CHINESE_NAME_MAP:
        return CHINESE_NAME_MAP[fpath.name]
    return fpath.stem or fpath.name


def classify_md(mf: Path, root: Path) -> str:
    if mf.resolve() == steward.GLOBAL_GEMINI_MD.expanduser().resolve():
        return "global"
    if mf.name in ("GEMINI.md", "AGENTS.md"):
        return "gemini"
    if mf.parent.name == "00-控制面":
        return "control"
    if mf.name == "SKILL.md":
        return "skill"
    try:
        rel_parts = mf.relative_to(root).parts
        if any(part in steward.LEGACY_BURIAL_DIRS for part in rel_parts[:-1]):
            if any(h in mf.name for h in steward.RULE_NAME_HINTS):
                return "buried"
    except ValueError:
        pass
    if mf.name in SPEC_FILENAMES:
        return "spec"
    return "doc"


def find_control_dirs_under(course_dir: Path) -> list[Path]:
    found = []
    for r, dirs, _fs in os.walk(course_dir):
        dirs[:] = sorted(d for d in dirs if not is_ignored_dir(d))
        p = Path(r)
        if p.name == "00-控制面":
            found.append(p)
        if len(p.relative_to(course_dir).parts) >= 3:
            dirs[:] = []
    return found


def scan_root_metrics(root: Path) -> dict:
    in_icloud = steward.is_in_icloud(root)
    local_git = steward.find_local_git_root(root)
    has_icloud_git = bool(in_icloud and local_git and steward.is_in_icloud(local_git))

    vault_exists = (steward.MD_HISTORY_VAULT / ".git").exists()
    vault_count = 0
    if vault_exists:
        cnt_res = steward.run_git(steward.MD_HISTORY_VAULT, ["rev-list", "--count", "HEAD"], check=False)
        try:
            vault_count = int(cnt_res.stdout.strip() or "0")
        except ValueError:
            vault_count = 0

    subdirs = []
    for entry in sorted(root.iterdir(), key=lambda x: x.name):
        if entry.is_dir() and not is_ignored_dir(entry.name):
            if entry.name not in steward.LEGACY_BURIAL_DIRS and entry.name not in ("00-控制面", "01-当前交付", "02-原始资料", "99-归档"):
                subdirs.append({
                    "name": entry.name,
                    "path": str(entry.resolve()),
                })

    gemini_files = []
    control_files = []
    buried_rules = []
    skill_count = 0
    total_md_count = 0
    issues = 1 if has_icloud_git else 0

    for mf in steward.iter_md_files(root):
        total_md_count += 1
        role = classify_md(mf, root)
        if role == "skill":
            skill_count += 1
        elif role == "gemini":
            raw = mf.read_bytes()
            txt = raw.decode("utf-8", errors="replace")
            nbytes = len(raw)
            nlines = len(txt.splitlines())
            st = file_size_status(nbytes, nlines)
            leaks = steward.find_leaks(txt) if mf.parent == root else []
            if st == "over" or leaks:
                issues += 1
            gemini_files.append({
                "path": str(mf.resolve()),
                "relPath": mf.relative_to(root).as_posix(),
                "name": mf.name,
                "bytes": nbytes,
                "lines": nlines,
                "capBytes": steward.MAX_RULE_BYTES,
                "pct": min(100, round((nbytes / steward.MAX_RULE_BYTES) * 100, 1)),
                "status": st,
                "leaks": leaks,
            })
        elif role == "control":
            raw = mf.read_bytes()
            txt = raw.decode("utf-8", errors="replace")
            nbytes = len(raw)
            nlines = len(txt.splitlines())
            st = file_size_status(nbytes, nlines)
            if st == "over":
                issues += 1
            rel_parts = mf.relative_to(root).parts
            course = rel_parts[0] if len(rel_parts) >= 2 else root.name
            control_files.append({
                "path": str(mf.resolve()),
                "relPath": mf.relative_to(root).as_posix(),
                "name": mf.name,
                "course": course,
                "bytes": nbytes,
                "lines": nlines,
                "capBytes": steward.MAX_RULE_BYTES,
                "pct": min(100, round((nbytes / steward.MAX_RULE_BYTES) * 100, 1)),
                "status": st,
            })
        elif role == "buried":
            buried_rules.append({
                "path": str(mf.resolve()),
                "relPath": mf.relative_to(root).as_posix(),
                "name": mf.name,
                "bytes": mf.stat().st_size,
            })

    readme_warnings = []
    rule_hints = ("严禁", "绝对不允许", "禁止使用", "必须先")
    for rf in steward.iter_md_files(root, "README.md"):
        if rf.parent == root:
            continue
        txt = rf.read_text(encoding="utf-8", errors="replace")
        if any(h in txt for h in rule_hints):
            issues += 1
            readme_warnings.append(rf.relative_to(root).as_posix())

    courses = []
    for sd in subdirs:
        cpath = Path(sd["path"])
        c_gem = cpath / "GEMINI.md"
        c_ctrls = [cf for cf in control_files if cf["course"] == sd["name"]]
        c_buried = [br for br in buried_rules if br["relPath"].startswith(sd["name"] + "/")]
        c_md_cnt = sum(1 for _ in steward.iter_md_files(cpath))
        ctrl_dirs = find_control_dirs_under(cpath)
        courses.append({
            "name": sd["name"],
            "path": sd["path"],
            "hasGemini": c_gem.exists(),
            "geminiPath": str(c_gem.resolve()) if c_gem.exists() else None,
            "controlDir": str(ctrl_dirs[0].resolve()) if ctrl_dirs else None,
            "controlFiles": c_ctrls,
            "controlCount": len(c_ctrls),
            "buriedRules": c_buried,
            "totalMdCount": c_md_cnt,
            "hasControlPlane": len(c_ctrls) > 0,
        })

    g_path = steward.GLOBAL_GEMINI_MD.expanduser().resolve()
    root_g = (root / "GEMINI.md").resolve()
    global_info = {
        "exists": g_path.exists(),
        "path": str(g_path),
        "bytes": 0,
        "lines": 0,
        "pct": 0,
        "status": "ok",
        "leaks": [],
        "syncMatchesRoot": False,
    }
    if g_path.exists():
        g_raw = g_path.read_bytes()
        g_txt = g_raw.decode("utf-8", errors="replace")
        g_lines = len(g_txt.splitlines())
        g_leaks = steward.find_leaks(g_txt)
        g_st = file_size_status(len(g_raw), g_lines)
        if g_st == "over" or g_leaks:
            issues += 1
        global_info.update({
            "bytes": len(g_raw),
            "lines": g_lines,
            "pct": min(100, round((len(g_raw) / steward.MAX_RULE_BYTES) * 100, 1)),
            "status": g_st,
            "leaks": g_leaks,
            "syncMatchesRoot": root_g.exists() and root_g.read_bytes() == g_raw,
        })

    health = "error" if issues > 0 else ("warn" if buried_rules else "good")
    return {
        "root": str(root),
        "rootName": root.name,
        "inIcloud": in_icloud,
        "hasIcloudGitHazard": has_icloud_git,
        "localGitRoot": str(local_git) if local_git else None,
        "vaultExists": vault_exists,
        "vaultCommitCount": vault_count,
        "subdirs": subdirs,
        "courses": courses,
        "geminiFiles": gemini_files,
        "controlFiles": control_files,
        "buriedRules": buried_rules,
        "readmeWarnings": readme_warnings,
        "globalGemini": global_info,
        "totalMdCount": total_md_count,
        "skillCount": skill_count,
        "summary": {
            "totalRules": len(gemini_files),
            "totalControl": len(control_files),
            "totalMdCount": total_md_count,
            "skillCount": skill_count,
            "buriedCount": len(buried_rules),
            "issueCount": issues,
            "health": health,
        },
    }


def action_overview(payload: dict) -> dict:
    op = str(payload.get("__op") or "").strip()
    if op and op != "overview":
        if op not in ACTIONS:
            raise ApiError(f"Unknown action: {op}", 404)
        return ACTIONS[op](payload)
    root = require_dir_path(payload.get("root"), "工作区目录")
    return scan_root_metrics(root)


def action_doctor(payload: dict) -> dict:
    root = require_dir_path(payload.get("root"), "工作区目录")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        steward.cmd_doctor(argparse.Namespace(root=str(root)))
    metrics = scan_root_metrics(root)

    checks = [
        {
            "id": "size",
            "title": "规则体积与行数（上限 24 KB）",
            "status": "error" if any(x["status"] == "over" for x in metrics["geminiFiles"] + metrics["controlFiles"]) else "ok",
            "detail": f"已扫描 {len(metrics['geminiFiles'])} 份 GEMINI.md 与 {len(metrics['controlFiles'])} 份控制面文件。",
        },
        {
            "id": "leaks",
            "title": "全局 / 根目录学科串台检测",
            "status": "error" if any(x["leaks"] for x in metrics["geminiFiles"]) or metrics["globalGemini"]["leaks"] else "ok",
            "detail": "未发现学科专属词混入通用层。" if not metrics["globalGemini"]["leaks"] else f"含学科词: {', '.join(metrics['globalGemini']['leaks'])}",
        },
        {
            "id": "readme",
            "title": "README.md 误放规则检测",
            "status": "error" if metrics["readmeWarnings"] else "ok",
            "detail": "未发现把行动规则错放进 README.md。" if not metrics["readmeWarnings"] else f"发现 {len(metrics['readmeWarnings'])} 份疑似含规则的 README.md",
        },
        {
            "id": "icloud_git",
            "title": "版本守护与同步安全",
            "status": "error" if metrics["hasIcloudGitHazard"] else "ok",
            "detail": (
                "警告：iCloud 目录内存在 .git，云同步可能损坏索引。"
                if metrics["hasIcloudGitHazard"]
                else (
                    f"正常：iCloud 目录未建 .git，由本地历史仓库独立备份（共 {metrics['vaultCommitCount']} 条记录）。"
                    if metrics["inIcloud"]
                    else f"Capacity 历史仓共有 {metrics['vaultCommitCount']} 条记录。"
                )
            ),
        },
        {
            "id": "buried",
            "title": "归档/过程目录规则检查",
            "status": "warn" if metrics["buriedRules"] else "ok",
            "detail": (
                f"检测到 {len(metrics['buriedRules'])} 份规则文档位于过程或旧版目录中，如需持续生效可复制到控制面。"
                if metrics["buriedRules"]
                else "未发现散落在过程目录中的规则文档。"
            ),
        },
    ]
    return {
        "root": str(root),
        "rawText": buf.getvalue().strip(),
        "checks": checks,
        "summary": metrics["summary"],
    }


def make_search_snippet(text: str, query_lower: str) -> str:
    idx = text.lower().find(query_lower)
    if idx < 0:
        return ""
    start = max(0, idx - 22)
    end = min(len(text), idx + len(query_lower) + 48)
    frag = text[start:end].replace("\n", " ").replace("\r", "").strip()
    if start > 0:
        frag = "…" + frag
    if end < len(text):
        frag = frag + "…"
    return frag


def action_files(payload: dict) -> dict:
    root = require_dir_path(payload.get("root"), "工作区目录")
    query = str(payload.get("query") or "").strip().lower()
    role_filter = str(payload.get("role") or "all").strip().lower()

    candidates: list[tuple[Path, str, str]] = []
    g_path = steward.GLOBAL_GEMINI_MD.expanduser().resolve()
    if g_path.exists() and g_path.is_file():
        candidates.append((g_path, "~/.gemini/config/GEMINI.md", "global"))

    for mf in steward.iter_md_files(root):
        rel = mf.relative_to(root).as_posix()
        candidates.append((mf.resolve(), rel, classify_md(mf, root)))

    items = []
    for fpath, rel, role in candidates:
        if role_filter != "all" and role != role_filter:
            continue
        try:
            with fpath.open("rb") as stream:
                st = os.fstat(stream.fileno())
                raw = stream.read() if query else stream.read(MAX_PREVIEW_BYTES)
        except OSError:
            continue
        nbytes = st.st_size
        txt = raw.decode("utf-8-sig", errors="replace")
        nlines = len(txt.splitlines())
        snippet = ""
        display_name = build_display_name(fpath, role, txt)
        if query:
            in_name = (
                query in fpath.name.lower()
                or query in rel.lower()
                or query in display_name.lower()
            )
            snippet = make_search_snippet(txt, query)
            if not in_name and not snippet:
                continue
        if role == "global":
            group = "__global__"
        else:
            rel_parts = Path(rel).parts
            group = rel_parts[0] if len(rel_parts) >= 2 and not rel_parts[0].startswith(".") else "根目录"

        items.append({
            "path": str(fpath),
            "relPath": rel,
            "name": fpath.name,
            "displayName": display_name,
            "parentKey": str(fpath.parent),
            "group": group,
            "role": role,
            "bytes": nbytes,
            "lines": nlines,
            "capBytes": steward.MAX_RULE_BYTES,
            "pct": min(100, round((nbytes / steward.MAX_RULE_BYTES) * 100, 1)),
            "status": file_size_status(nbytes, nlines),
            "mtime": int(st.st_mtime),
            "snippet": snippet,
            "isRuleLayer": role in ("global", "gemini", "control"),
        })

    title_counts: dict[tuple[str, str], int] = {}
    for it in items:
        tk = (it["parentKey"], it["displayName"])
        title_counts[tk] = title_counts.get(tk, 0) + 1
    for it in items:
        it["duplicateTitle"] = title_counts[(it["parentKey"], it["displayName"])] > 1
        del it["parentKey"]

    role_rank = {"global": 0, "gemini": 1, "control": 2, "spec": 3, "skill": 4, "buried": 5, "doc": 6}
    items.sort(key=lambda x: (role_rank.get(x["role"], 9), x["relPath"]))
    return {
        "root": str(root),
        "total": len(items),
        "items": items,
    }


def read_document_bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def text_revision(raw: bytes | None) -> str:
    return hashlib.sha256(raw).hexdigest() if raw is not None else "missing"


def document_text(raw: bytes | None, *, strict: bool = False) -> str:
    try:
        text = (raw or b"").decode("utf-8-sig", errors="strict" if strict else "replace")
    except UnicodeDecodeError as exc:
        raise ApiError("此文件不是有效的 UTF-8，请在原编辑器打开。", 422) from exc
    return text.replace("\r\n", "\n").replace("\r", "\n")


def encode_document(text: str, original: bytes | None) -> bytes:
    raw = original or b""
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n") - crlf
    cr = raw.count(b"\r") - crlf
    newline = max(((lf, "\n"), (crlf, "\r\n"), (cr, "\r")), key=lambda item: item[0])[1]
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    return normalized.replace("\n", newline).encode(encoding)


def require_revision(expected: object, current: bytes | None) -> None:
    if not isinstance(expected, str) or not expected:
        raise ApiError("缺少文件版本。请重新读取文件并确认差异。", 400)
    if expected != text_revision(current):
        raise ApiError("磁盘上的文件已改变。请重新打开或刷新差异，再合并并确认修改。", 409)


def replace_document(target: Path, current: bytes | None, content: bytes,
                     before_reason: str, after_reason: str) -> dict:
    if current == content:
        return {"applied": False, "revision": text_revision(current), "vaultHash": None}
    if current is not None:
        try:
            steward.snapshot_md(target, before_reason, content=current)
        except Exception as exc:
            raise ApiError("写入前备份失败，文件未改动。请检查 Capacity 历史仓。", 503) from exc

    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".capacity-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if current is not None:
            temporary.chmod(stat.S_IMODE(target.stat().st_mode))
        require_revision(text_revision(current), read_document_bytes(target))
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

    result = {"applied": True, "revision": text_revision(content), "vaultHash": None}
    try:
        result["vaultHash"] = steward.snapshot_md(target, after_reason, content=content)
    except Exception:
        result["warning"] = "文件已写入，当前版本备份失败。请检查 Capacity 历史仓。"
    return result


def action_read(payload: dict) -> dict:
    target = require_md_path(payload.get("filePath"))
    if not target.exists() or not target.is_file():
        raise ApiError(f"找不到文件：{target}", 404)
    raw = target.read_bytes()
    content = document_text(raw, strict=True)
    return {
        "path": str(target),
        "name": target.name,
        "bytes": len(raw),
        "lines": len(content.splitlines()),
        "estTokens": est_tokens(len(raw)),
        "truncated": False,
        "revision": text_revision(raw),
        "content": content,
    }


def action_save(payload: dict) -> dict:
    target = require_md_path(payload.get("filePath"))
    content = payload.get("content")
    if not isinstance(content, str):
        raise ApiError("请提供字符串类型的文件内容。", 400)
    if not target.parent.exists():
        raise ApiError(f"目标文件夹不存在：{target.parent}", 404)

    apply_flag = bool(payload.get("apply"))
    current = read_document_bytes(target)
    require_revision(payload.get("revision"), current)
    cur_text = document_text(current, strict=True)
    encoded = encode_document(content, current)
    new_bytes = len(encoded)
    new_lines = len(content.splitlines())
    identical = cur_text == content

    diff = difflib.unified_diff(
        cur_text.splitlines(keepends=True),
        content.splitlines(keepends=True),
        fromfile=f"{target.name} (保存前)",
        tofile=f"{target.name} (编辑后)",
    )
    raw_diff = "".join(diff)
    diff_rows, added, removed = parse_unified_diff(raw_diff)

    is_general_gemini = (target == steward.GLOBAL_GEMINI_MD.expanduser().resolve())
    leaks = steward.find_leaks(content) if is_general_gemini else []
    over_cap = new_bytes >= steward.MAX_RULE_BYTES

    if not apply_flag:
        return {
            "applied": False,
            "path": str(target),
            "identical": identical,
            "bytes": new_bytes,
            "linesCount": new_lines,
            "estTokens": est_tokens(new_bytes),
            "overCap": over_cap,
            "leaks": leaks,
            "addedCount": added,
            "removedCount": removed,
            "lines": diff_rows,
            "rawDiff": raw_diff,
        }

    if identical:
        return {"applied": False, "path": str(target), "revision": text_revision(current)}
    reason = str(payload.get("reason") or f"post-panel-edit: {target.name}").strip()
    result = replace_document(target, current, encoded, f"pre-panel-edit: {target}", reason)
    return {
        **result,
        "path": str(target),
        "bytes": new_bytes,
        "linesCount": new_lines,
        "estTokens": est_tokens(new_bytes),
    }


def action_resolve_chain(payload: dict) -> dict:
    root = require_dir_path(payload.get("root"), "工作区目录")
    raw_target = payload.get("targetDir") or str(root)
    target_dir = require_dir_path(raw_target, "模拟目录")

    # Selectable dirs under root
    dir_options = [{"label": f"{root.name}/ (根目录)", "path": str(root)}]
    for entry in sorted(root.iterdir(), key=lambda x: x.name):
        if entry.is_dir() and not is_ignored_dir(entry.name) and entry.name not in steward.LEGACY_BURIAL_DIRS:
            dir_options.append({"label": f"{entry.name}/", "path": str(entry.resolve())})
            for cd in find_control_dirs_under(entry):
                parent_rel = cd.parent.relative_to(root).as_posix()
                if parent_rel != entry.name:
                    dir_options.append({"label": f"{parent_rel}/ (含控制面)", "path": str(cd.parent.resolve())})
        if len(dir_options) >= 28:
            break

    # Walk UP from target_dir to stop boundary
    git_root = steward.find_local_git_root(target_dir)
    if git_root and steward.is_in_icloud(git_root):
        git_root = None
    try:
        target_dir.relative_to(root)
        under_root = True
    except ValueError:
        under_root = False
    stop_dir = git_root or (root if under_root else target_dir)

    ancestors: list[Path] = []
    cur = target_dir
    while True:
        ancestors.append(cur)
        if cur == stop_dir or cur.parent == cur:
            break
        cur = cur.parent

    auto_loaded = []
    seen_paths = set()
    for idx, anc in enumerate(ancestors):
        for fname in ("GEMINI.md", "AGENTS.md"):
            cand = (anc / fname).resolve()
            if cand.exists() and cand.is_file() and cand not in seen_paths:
                seen_paths.add(cand)
                raw = cand.read_bytes()
                nbytes = len(raw)
                nlines = len(raw.decode("utf-8", errors="replace").splitlines())
                try:
                    rel = cand.relative_to(root).as_posix()
                except ValueError:
                    rel = cand.name
                scope = "当前目录" if idx == 0 else ("工作区根目录" if anc == root else f"上级目录 ({anc.name})")
                auto_loaded.append({
                    "scope": scope,
                    "path": str(cand),
                    "relPath": rel,
                    "name": cand.name,
                    "bytes": nbytes,
                    "lines": nlines,
                    "estTokens": est_tokens(nbytes),
                    "capPct": min(100, round((nbytes / steward.MAX_RULE_BYTES) * 100, 1)),
                    "status": file_size_status(nbytes, nlines),
                })

    g_path = steward.GLOBAL_GEMINI_MD.expanduser().resolve()
    if g_path.exists() and g_path.is_file() and g_path not in seen_paths:
        seen_paths.add(g_path)
        raw = g_path.read_bytes()
        nbytes = len(raw)
        nlines = len(raw.decode("utf-8", errors="replace").splitlines())
        auto_loaded.append({
            "scope": "电脑全局兜底",
            "path": str(g_path),
            "relPath": "~/.gemini/config/GEMINI.md",
            "name": g_path.name,
            "bytes": nbytes,
            "lines": nlines,
            "estTokens": est_tokens(nbytes),
            "capPct": min(100, round((nbytes / steward.MAX_RULE_BYTES) * 100, 1)),
            "status": file_size_status(nbytes, nlines),
        })

    # Control planes reachable under target_dir (depth <= 2)
    control_plane = []
    for cd in find_control_dirs_under(target_dir):
        for fname in ("00-BRIEF.md", "01-SPEC.md", "02-AUDIT.md"):
            cf = (cd / fname).resolve()
            if cf.exists():
                nbytes = cf.stat().st_size
                try:
                    rel = cf.relative_to(root).as_posix()
                except ValueError:
                    rel = str(cf)
                control_plane.append({
                    "path": str(cf),
                    "relPath": rel,
                    "name": cf.name,
                    "bytes": nbytes,
                    "estTokens": est_tokens(nbytes),
                })

    # Files NOT auto-loaded under target_dir
    ignored = []
    for mf in steward.iter_md_files(target_dir):
        rmf = mf.resolve()
        if rmf in seen_paths or mf.parent.name == "00-控制面":
            continue
        try:
            rel = mf.relative_to(root).as_posix()
        except ValueError:
            rel = mf.name
        role = classify_md(mf, root)
        if mf.name == "README.md":
            ignored.append({"path": str(rmf), "relPath": rel, "reason": "README.md 仅给人看，Antigravity 从不自动当规则加载"})
        elif role == "gemini" and mf.parent != target_dir:
            ignored.append({"path": str(rmf), "relPath": rel, "reason": "位于子文件夹内，系统只向上找不会向下钻；需打开子目录或靠 Hook 路由"})
        elif role == "buried":
            ignored.append({"path": str(rmf), "relPath": rel, "reason": "埋在过程/旧版目录内，新窗口不会读到（建议迁入 00-控制面/）"})

    total_bytes = sum(x["bytes"] for x in auto_loaded)
    total_tokens = sum(x["estTokens"] for x in auto_loaded)
    token_budget = 20_000

    return {
        "root": str(root),
        "targetDir": str(target_dir),
        "dirOptions": dir_options,
        "autoLoaded": auto_loaded,
        "controlPlane": control_plane,
        "ignored": ignored[:12],
        "budget": {
            "totalBytes": total_bytes,
            "totalTokens": total_tokens,
            "tokenBudget": token_budget,
            "pct": min(100, round((total_tokens / token_budget) * 100, 1)),
        },
    }


def action_baton(payload: dict) -> dict:
    root = require_dir_path(payload.get("root"), "工作区目录")
    course_path = require_dir_path(payload.get("coursePath") or str(root), "项目目录")

    sections = [
        "> 【项目上下文与规则摘要】请严格遵循以下规则边界与规格口径，关键缺失项先向我确认后再执行。\n",
    ]
    included = []

    candidates: list[Path] = []
    root_gem = (root / "GEMINI.md").resolve()
    if root_gem.exists():
        candidates.append(root_gem)
    c_gem = (course_path / "GEMINI.md").resolve()
    if c_gem.exists() and c_gem not in candidates:
        candidates.append(c_gem)
    for cd in find_control_dirs_under(course_path):
        for fname in ("00-BRIEF.md", "01-SPEC.md"):
            cf = (cd / fname).resolve()
            if cf.exists() and cf not in candidates:
                candidates.append(cf)
    for fname in ("SPEC.md", "PRD.md", "DESIGN.md"):
        for sub in (course_path / fname, course_path / "docs" / fname):
            rp = sub.resolve()
            if rp.exists() and rp not in candidates:
                candidates.append(rp)

    if not candidates:
        raise ApiError(f"目录 `{course_path.name}` 下暂无 `GEMINI.md` 或规格文档可导出。", 404)

    for p in candidates:
        try:
            rel = p.relative_to(root).as_posix()
        except ValueError:
            rel = p.name
        included.append(rel)
        txt = p.read_text(encoding="utf-8", errors="replace").strip()
        sections.append(f"---\n<!-- FILE: {rel} -->\n{txt}\n")

    combined = "\n".join(sections)
    nbytes = len(combined.encode("utf-8"))
    return {
        "courseName": course_path.name,
        "includedFiles": included,
        "chars": len(combined),
        "bytes": nbytes,
        "estTokens": est_tokens(nbytes),
        "text": combined,
    }


def action_templates(_payload: dict) -> dict:
    return tpl_lib.list_templates()


def action_template_preview(payload: dict) -> dict:
    kind = str(payload.get("kind") or "project").strip()
    template_id = str(payload.get("templateId") or "software").strip()
    name = str(payload.get("name") or "").strip() or "新项目"
    goal = str(payload.get("goal") or "").strip()
    variant = str(payload.get("variant") or "minimal").strip()
    try:
        rendered = tpl_lib.render_template(kind, template_id, name, goal, variant=variant)
    except ValueError as exc:
        raise ApiError(str(exc), 400)
    for f in rendered.get("files", []):
        p = Path(f["relPath"])
        f_role = "skill" if p.name == "SKILL.md" else ("gemini" if p.name == "GEMINI.md" else "spec")
        f["displayName"] = build_display_name(p, f_role, f.get("content", ""))
    return {
        "kind": kind,
        "templateId": template_id,
        "name": name,
        **rendered,
    }


def action_scaffold(payload: dict) -> dict:
    parent_dir = require_dir_path(payload.get("parentDir"), "目标目录")
    kind = str(payload.get("kind") or "project").strip()
    template_id = str(payload.get("templateId") or "software").strip()
    goal = str(payload.get("goal") or "").strip()
    variant = str(payload.get("variant") or "minimal").strip()
    in_place = bool(payload.get("inPlace"))
    selected = payload.get("selectedFiles")
    create_dirs = True if payload.get("createDirs") is None else bool(payload.get("createDirs"))

    if kind == "single":
        raw_name = str(payload.get("name") or "").strip() or parent_dir.name
        if template_id == "single-skill":
            raw_name = require_single_segment_name(payload.get("name"), "技能名称")
        target_dir = parent_dir
        rendered = tpl_lib.render_template("single", template_id, raw_name, goal, variant=variant)
    elif in_place:
        proj_name = str(payload.get("name") or "").strip() or parent_dir.name
        target_dir = parent_dir
        rendered = tpl_lib.render_template("project", template_id, proj_name, goal, variant=variant)
    else:
        proj_name = require_single_segment_name(payload.get("name"), "项目目录名称")
        target_dir = parent_dir / proj_name
        target_dir.mkdir(parents=True, exist_ok=True)
        rendered = tpl_lib.render_template("project", template_id, proj_name, goal, variant=variant)

    created_dirs = []
    if create_dirs:
        for d in rendered["dirs"]:
            dp = target_dir / d
            dp.mkdir(parents=True, exist_ok=True)
            created_dirs.append(d)

    selected_set = set(selected) if isinstance(selected, list) else None
    created = []
    skipped = []
    for f in rendered["files"]:
        rel = f["relPath"]
        if selected_set is not None and rel not in selected_set:
            continue
        fp = (target_dir / rel).resolve()
        fp.parent.mkdir(parents=True, exist_ok=True)
        if fp.exists():
            skipped.append(str(fp))
        else:
            fp.write_text(f["content"], encoding="utf-8")
            steward.snapshot_md(fp, f"scaffold({template_id}): {fp}")
            created.append(str(fp))

    return {
        "targetDir": str(target_dir.resolve()),
        "created": created,
        "skipped": skipped,
        "createdDirs": created_dirs,
    }


def action_migrate_rule(payload: dict) -> dict:
    src = require_md_path(payload.get("sourcePath"))
    if not src.exists() or not src.is_file():
        raise ApiError(f"找不到源文件：{src}", 404)
    target_course = require_dir_path(payload.get("targetCourseDir"), "目标课程目录")

    ctrl_dir = target_course / "00-控制面"
    ctrl_dir.mkdir(parents=True, exist_ok=True)
    dest = ctrl_dir / src.name
    if dest.exists():
        dest = ctrl_dir / f"{src.stem}-迁移版{src.suffix}"
    if dest.exists():
        raise ApiError(f"目标文件已存在：{dest}", 409)

    shutil.copy2(str(src), str(dest))
    v_hash = steward.snapshot_md(dest, f"migrate-rule: {src.name} -> {dest}")
    return {
        "sourcePath": str(src),
        "destPath": str(dest.resolve()),
        "vaultHash": v_hash,
        "originalUntouched": True,
    }


def action_snapshot_all(payload: dict) -> dict:
    root = require_dir_path(payload.get("root"), "工作区目录")
    targets: list[tuple[Path, str]] = []
    g_path = steward.GLOBAL_GEMINI_MD.expanduser().resolve()
    if g_path.exists():
        targets.append((g_path, "~/.gemini/config/GEMINI.md"))
    for mf in steward.iter_md_files(root):
        role = classify_md(mf, root)
        if role in ("gemini", "control"):
            targets.append((mf.resolve(), mf.relative_to(root).as_posix()))

    saved = 0
    unchanged = 0
    commits = []
    for p, rel in targets:
        h = steward.snapshot_md(p, f"batch-snapshot: {rel}")
        if h:
            saved += 1
            commits.append({"relPath": rel, "hash": h})
        else:
            unchanged += 1
    return {
        "checked": len(targets),
        "saved": saved,
        "unchanged": unchanged,
        "commits": commits,
    }


def list_vault_tracked_files() -> dict:
    vault = steward.ensure_vault_repo()
    recent_res = steward.run_git(vault, ["log", "-n25", "--pretty=format:%h\t%ad\t%s", "--date=short"], check=False)
    recent_vault = []
    for line in recent_res.stdout.splitlines():
        parts = line.split("\t", 2)
        if len(parts) == 3:
            recent_vault.append({"hash": parts[0], "date": parts[1], "subject": parts[2]})

    ls_res = steward.run_git(vault, ["ls-files", "-z", "snapshots/"], check=False)
    rels = [r for r in ls_res.stdout.split("\x00") if r.strip()]
    tracked = []
    for rel in sorted(rels):
        orig = original_path_from_vault_rel(rel)
        if not orig:
            continue
        log_res = steward.run_git(vault, ["log", "-n1", "--pretty=format:%h\t%ad", "--date=short", "--", rel], check=False)
        cnt_res = steward.run_git(vault, ["rev-list", "--count", "HEAD", "--", rel], check=False)
        parts = log_res.stdout.strip().split("\t")
        tracked.append({
            "path": str(orig),
            "vaultRel": rel,
            "name": orig.name,
            "existsNow": orig.exists(),
            "lastHash": parts[0] if len(parts) >= 1 else "",
            "lastDate": parts[1] if len(parts) >= 2 else "",
            "commits": int(cnt_res.stdout.strip() or "0"),
        })
    return {"recentVault": recent_vault, "trackedFiles": tracked}


def action_history(payload: dict) -> dict:
    raw_fp = payload.get("filePath")
    limit = int(payload.get("limit") or 20)
    if not raw_fp:
        return list_vault_tracked_files()

    target = require_md_path(raw_fp)
    local_root, vault_root = steward.resolve_history_sources(target)
    commits = []
    seen_hashes = set()

    if vault_root:
        vrel = steward.vault_rel_for_path(target).as_posix()
        res = steward.run_git(vault_root, ["log", f"-n{limit}", "--pretty=format:%h\t%ad\t%s", "--date=short", "--", vrel], check=False)
        for line in res.stdout.splitlines():
            parts = line.split("\t", 2)
            if len(parts) == 3 and parts[0] not in seen_hashes:
                seen_hashes.add(parts[0])
                commits.append({
                    "hash": parts[0],
                    "date": parts[1],
                    "subject": parts[2],
                    "source": "vault",
                })

    if local_root and not steward.is_in_icloud(local_root):
        try:
            rel = target.relative_to(local_root).as_posix()
            res = steward.run_git(local_root, ["log", f"-n{limit}", "--pretty=format:%h\t%ad\t%s", "--date=short", "--", rel], check=False)
            for line in res.stdout.splitlines():
                parts = line.split("\t", 2)
                if len(parts) == 3 and parts[0] not in seen_hashes:
                    seen_hashes.add(parts[0])
                    commits.append({
                        "hash": parts[0],
                        "date": parts[1],
                        "subject": parts[2],
                        "source": "local",
                    })
        except ValueError:
            pass

    return {
        "path": str(target),
        "existsNow": target.exists(),
        "commits": commits,
    }


def action_diff(payload: dict) -> dict:
    target = require_md_path(payload.get("filePath"))
    commit = str(payload.get("commit") or "").strip()
    if not commit:
        raise ApiError("请提供目标历史版本的 commit hash。", 400)
    found = steward.locate_revision(target, commit)
    if not found:
        raise ApiError(f"找不到版本 `{commit}` 对应的 `{target.name}` 记录。", 404)
    repo, _, target_bytes = found
    current = read_document_bytes(target)
    cur_text = document_text(current)
    target_text = document_text(target_bytes)
    identical = current == target_bytes
    diff = difflib.unified_diff(
        cur_text.splitlines(keepends=True),
        target_text.splitlines(keepends=True),
        fromfile=f"{target.name} (当前)",
        tofile=f"{target.name}@{commit}",
    )
    raw_diff = "".join(diff)
    diff_rows, added, removed = parse_unified_diff(raw_diff)
    return {
        "path": str(target),
        "commit": commit,
        "repo": repo.name,
        "identical": identical,
        "revision": text_revision(current),
        "formatOnly": not identical and cur_text == target_text,
        "addedCount": added,
        "removedCount": removed,
        "rawDiff": raw_diff,
        "lines": diff_rows,
        "targetPreview": target_text[:MAX_PREVIEW_BYTES],
    }


def action_snapshot(payload: dict) -> dict:
    target = require_md_path(payload.get("filePath"))
    if not target.exists() or not target.is_file():
        raise ApiError(f"文件不存在：{target}", 404)
    reason = str(payload.get("reason") or f"panel-snapshot: {target.name}").strip()
    c_hash = steward.snapshot_md(target, reason)
    return {
        "path": str(target),
        "commitHash": c_hash,
        "changed": bool(c_hash),
    }


def action_rollback(payload: dict) -> dict:
    target = require_md_path(payload.get("filePath"))
    commit = str(payload.get("commit") or "").strip()
    apply_flag = bool(payload.get("apply"))
    if not commit:
        picked = steward.pick_default_rollback_ref(target)
        if not picked:
            raise ApiError(f"没有找到与当前内容不同的上一历史版本：{target.name}", 404)
        _, _, chosen_ref, target_bytes = picked
    else:
        found = steward.locate_revision(target, commit)
        if not found:
            raise ApiError(f"找不到版本 `{commit}` 对应的 `{target.name}` 记录。", 404)
        _, _, target_bytes = found
        chosen_ref = commit

    current = read_document_bytes(target)
    if apply_flag:
        require_revision(payload.get("revision"), current)
    cur_text = document_text(current)
    target_text = document_text(target_bytes)
    diff = difflib.unified_diff(
        cur_text.splitlines(keepends=True),
        target_text.splitlines(keepends=True),
        fromfile=f"{target.name} (当前)",
        tofile=f"{target.name}@{chosen_ref}",
    )
    raw_diff = "".join(diff)
    diff_rows, added, removed = parse_unified_diff(raw_diff)

    if not apply_flag:
        return {
            "applied": False,
            "path": str(target),
            "commit": chosen_ref,
            "identical": current == target_bytes,
            "revision": text_revision(current),
            "addedCount": added,
            "removedCount": removed,
            "lines": diff_rows,
            "rawDiff": raw_diff,
        }

    target.parent.mkdir(parents=True, exist_ok=True)
    result = replace_document(target, current, target_bytes,
                              f"pre-rollback: {target} (before -> {chosen_ref})",
                              f"rollback: {target} -> {chosen_ref}")
    return {
        **result,
        "path": str(target),
        "commit": chosen_ref,
    }


def action_new_hw(payload: dict) -> dict:
    course_dir = require_dir_path(payload.get("courseDir"), "课程目录")
    hw_name = require_single_segment_name(payload.get("hwName"), "作业目录名")
    title = str(payload.get("title") or "").strip() or hw_name
    mode = str(payload.get("mode") or "group").strip()
    if mode not in ("group", "essay"):
        raise ApiError("mode 必须为 group 或 essay。", 400)
    ctype = steward.infer_course_type(course_dir.name, payload.get("type") or "auto")

    hw_dir = course_dir / hw_name
    hw_dir.mkdir(parents=True, exist_ok=True)
    if mode == "group":
        for sub in ("00-控制面", "01-当前交付", "02-原始资料", "99-归档"):
            (hw_dir / sub).mkdir(exist_ok=True)

    templates = steward.hw_templates(hw_name, title, ctype, mode=mode)
    created = []
    skipped = []
    for rel_name, content in templates.items():
        fpath = hw_dir / rel_name
        fpath.parent.mkdir(parents=True, exist_ok=True)
        if fpath.exists():
            skipped.append(str(fpath.resolve()))
        else:
            fpath.write_text(content, encoding="utf-8")
            steward.snapshot_md(fpath, f"new-hw: {fpath}")
            created.append(str(fpath.resolve()))

    return {
        "hwDir": str(hw_dir.resolve()),
        "mode": mode,
        "created": created,
        "skipped": skipped,
    }


def action_new_course(payload: dict) -> dict:
    root = require_dir_path(payload.get("root"), "根目录")
    course_name = require_single_segment_name(payload.get("courseName"), "课程目录名")
    ctype = steward.infer_course_type(course_name, payload.get("type") or "auto")

    course_dir = root / course_name
    course_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("00-控制面", "01-当前交付", "02-原始资料", "99-归档"):
        (course_dir / sub).mkdir(exist_ok=True)

    gemini = course_dir / "GEMINI.md"
    created = []
    skipped = []
    if gemini.exists():
        skipped.append(str(gemini.resolve()))
    else:
        gemini.write_text(steward.course_template(course_name, ctype), encoding="utf-8")
        steward.snapshot_md(gemini, f"new-course: {gemini}")
        created.append(str(gemini.resolve()))

    return {
        "courseDir": str(course_dir.resolve()),
        "type": ctype,
        "created": created,
        "skipped": skipped,
    }


def action_sync_global(payload: dict) -> dict:
    src = require_md_path(payload.get("sourcePath") or str(steward.default_sync_source()))
    if not src.exists() or not src.is_file():
        raise ApiError(f"找不到源 GEMINI.md：{src}", 404)
    apply_flag = bool(payload.get("apply"))
    src_text = src.read_text(encoding="utf-8")
    leaks = steward.find_leaks(src_text)
    dst = steward.GLOBAL_GEMINI_MD
    dst_text = dst.read_text(encoding="utf-8") if dst.exists() else ""
    identical = src_text == dst_text

    diff = difflib.unified_diff(
        dst_text.splitlines(keepends=True),
        src_text.splitlines(keepends=True),
        fromfile="~/.gemini/config/GEMINI.md (当前全局)",
        tofile=str(src),
    )
    raw_diff = "".join(diff)
    diff_rows, added, removed = parse_unified_diff(raw_diff)

    if not apply_flag or identical:
        return {
            "applied": False,
            "sourcePath": str(src),
            "targetPath": str(dst),
            "identical": identical,
            "leaks": leaks,
            "addedCount": added,
            "removedCount": removed,
            "lines": diff_rows,
            "rawDiff": raw_diff,
        }

    if dst.exists():
        steward.snapshot_md(dst, f"pre-sync-global: {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(src_text, encoding="utf-8")
    v_hash = steward.snapshot_md(dst, f"post-sync-global: {dst} from {src}")
    return {
        "applied": True,
        "sourcePath": str(src),
        "targetPath": str(dst),
        "identical": False,
        "leaks": leaks,
        "vaultHash": v_hash,
    }


def action_reveal(payload: dict) -> dict:
    raw = str(payload.get("targetPath") or "").strip()
    if not raw:
        raise ApiError("请提供要打开的路径。", 400)
    p = Path(raw).expanduser().resolve()
    if not p.exists():
        raise ApiError(f"路径不存在：{p}", 404)
    if sys.platform == "darwin":
        subprocess.run(["open", "-R", str(p)], check=False)
    elif os.name == "nt":
        subprocess.run(["explorer", f"/select,{str(p)}"], check=False)
    else:
        target_dir = p if p.is_dir() else p.parent
        subprocess.run(["xdg-open", str(target_dir)], check=False)
    return {"revealed": str(p)}


ACTIONS = {
    "presets": action_presets,
    "pin-workspace": action_pin_workspace,
    "remember-workspace": action_remember_workspace,
    "overview": action_overview,
    "doctor": action_doctor,
    "files": action_files,
    "read": action_read,
    "save": action_save,
    "resolve-chain": action_resolve_chain,
    "baton": action_baton,
    "templates": action_templates,
    "template-preview": action_template_preview,
    "scaffold": action_scaffold,
    "migrate-rule": action_migrate_rule,
    "snapshot-all": action_snapshot_all,
    "history": action_history,
    "diff": action_diff,
    "snapshot": action_snapshot,
    "rollback": action_rollback,
    "new-hw": action_new_hw,
    "new-course": action_new_course,
    "sync-global": action_sync_global,
    "reveal": action_reveal,
}


def dispatch(action: str, payload: dict) -> tuple[int, dict]:
    fn = ACTIONS.get(action)
    if not fn:
        return 404, {"ok": False, "error": f"Unknown action: {action}"}
    try:
        data = fn(payload or {})
        return 200, {"ok": True, **data}
    except ApiError as err:
        return err.status, {"ok": False, "error": str(err)}
    except Exception as exc:
        return 500, {"ok": False, "error": f"服务器内部异常：{exc}"}


def main():
    parser = argparse.ArgumentParser(description="Capacity Sidecar JSON API Bridge")
    parser.add_argument("--action", default="")
    parser.add_argument("--payload", default="")
    args = parser.parse_args()

    if args.action:
        payload = json.loads(args.payload) if args.payload else {}
        status, result = dispatch(args.action, payload)
    else:
        raw_in = sys.stdin.read().strip()
        req = json.loads(raw_in) if raw_in else {}
        status, result = dispatch(str(req.get("action") or ""), req.get("payload") or {})

    result["status"] = status
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
