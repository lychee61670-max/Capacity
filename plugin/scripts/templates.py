#!/usr/bin/env python3
"""
templates.py — Universal project & single-file Markdown templates for Capacity.
Designed for software dev, data/empirical research, team collaboration, long-form
writing, product/design, general minimal projects, and standalone file builders.
"""

from __future__ import annotations

import re

PROJECT_META = [
    {
        "id": "software",
        "title": "软件与 AI 开发",
        "subtitle": "Web、桌面应用、脚本、插件与代码仓库",
        "dirs": ["docs", "src", "tests"],
        "badge": "研发",
    },
    {
        "id": "data",
        "title": "数据分析与实证",
        "subtitle": "量化建模、统计回归、Python/R/Stata/Excel",
        "dirs": ["00-控制面", "data", "scripts", "outputs"],
        "badge": "数据",
    },
    {
        "id": "team",
        "title": "多人协作交付",
        "subtitle": "多文档联动、报告 + PPT + 讲稿与分工对齐",
        "dirs": ["00-控制面", "01-当前交付", "02-原始资料", "99-归档"],
        "badge": "协作",
    },
    {
        "id": "writing",
        "title": "深度写作与论文",
        "subtitle": "学术论文、专题分析与长篇文稿",
        "dirs": ["references", "drafts"],
        "badge": "写作",
    },
    {
        "id": "product",
        "title": "产品策划与设计",
        "subtitle": "PRD、交互流程、视觉规范与多媒体项目",
        "dirs": ["docs", "assets", "exports"],
        "badge": "产品",
    },
    {
        "id": "minimal",
        "title": "通用极简项目",
        "subtitle": "个人项目、灵感记录与轻量任务管理",
        "dirs": [],
        "badge": "通用",
    },
]

SINGLE_META = [
    {
        "id": "single-gemini",
        "title": "补建 GEMINI.md",
        "subtitle": "为当前目录生成专属项目规则，按所选场景预填边界",
    },
    {
        "id": "single-skill",
        "title": "新建 SKILL.md",
        "subtitle": "在 .agents/skills/ 下生成可复用的标准化工作流技能",
    },
    {
        "id": "single-audit",
        "title": "补建验收清单",
        "subtitle": "生成 CHECKLIST.md，用于阶段验收与交付前核查",
    },
]


def _render_software(name: str, goal: str) -> dict[str, str]:
    goal_line = goal or "明确本项目的核心功能边界、交付物与运行环境。"
    return {
        "GEMINI.md": f"""# {name} · 项目规则

本文件在工作目录位于 `{name}/` 及其子目录时生效。

## 1. 开发协作边界
- **先读规格与现状再动手**：修改逻辑前，先阅读 `docs/SPEC.md`、`docs/DECISIONS.md` 与相关源码，避免重复造轮子或破坏既有接口。
- **变更必验证**：修改代码或配置后，必须运行对应的语法检查、单元测试或最小可复现验证；未通过验证前不宣称完成。
- **严禁静默降级**：禁止捕获异常后空返回掩盖错误；不得在源码、示例或日志中硬编码密钥、Token 或个人隐私凭证。
- **小步可回滚**：涉及多文件重构或依赖升级时，先说明影响范围；关键规格调整同步更新 `docs/SPEC.md` 与 `docs/DECISIONS.md`。

## 2. 输出与代码规范
- 保持职责单一与接口边界清晰，优先复用项目内现有工具模块。
- 涉及文件与符号路径时，必须基于真实读取内容引用，不凭记忆补全。
""",
        "docs/SPEC.md": f"""# SPEC · {name}

## 1. 项目定位与目标
- **项目名称**：{name}
- **核心目标**：{goal_line}
- **目标用户 / 运行环境**：[填写运行平台、语言版本或部署目标]

## 2. 功能范围
### In Scope（本次实现）
1. [核心功能 1]
2. [核心功能 2]
3. [核心功能 3]

### Out of Scope（暂不涉及）
- [明确排除的范围，防止需求蔓延]

## 3. 架构与目录规划
| 目录 / 模块 | 职责说明 | 状态 |
|---|---|---|
| `src/` | 核心业务逻辑与入口模块 | `[规划中]` |
| `tests/` | 单元测试与端到端验证脚本 | `[规划中]` |
| `docs/` | 规格说明、架构决策与验收清单 | `[已创建]` |

## 4. 关键接口与数据约定
- **输入 / 配置**：[说明环境变量、CLI 参数或 API 请求体]
- **输出 / 状态**：[说明返回结构、持久化路径或错误码约定]

## 5. 里程碑
- **M1 最小可用原型**：[核心链路跑通 + 基础校验]
- **M2 稳定与验收**：[边界异常处理 + 完整测试 + 文档对齐]
""",
        "docs/DECISIONS.md": f"""# DECISIONS · {name}

> 记录项目演进中的关键架构取舍（ADR），新开窗口可直接了解决策背景。

| 日期 | 决策项 | 备选方案 | 最终选择与代价 |
|---|---|---|---|
| `[YYYY-MM-DD]` | 技术选型与存储方式 | `[方案 A / 方案 B]` | `[例如：零外部依赖实现，换取更高可维护性]` |
""",
        "docs/CHECKLIST.md": f"""# CHECKLIST · {name} 发布前核查

1. 所有核心流程在真实目标环境下端到端运行通过，控制台与日志无未捕获异常。 (Y/N)
2. 输入校验、空值处理、超时与权限拒绝等异常路径均返回明确错误信息。 (Y/N)
3. 代码与配置中不包含硬编码密码、绝对私人路径泄漏或调试残留。 (Y/N)
4. 自动化测试 / 静态语法检查在最后一次修改后全部执行并通过。 (Y/N)
5. `docs/SPEC.md` 与 `docs/DECISIONS.md` 已与当前实现保持同步。 (Y/N)
""",
    }


def _render_data(name: str, goal: str) -> dict[str, str]:
    goal_line = goal or "完成可复现的数据清洗、统计建模与结果核对。"
    return {
        "GEMINI.md": f"""# {name} · 数据与实证规则

本文件在工作目录位于 `{name}/` 及其子目录时生效。

## 1. 数据真实性与可复现红线
- **禁止手算或虚构数值**：所有统计量、回归系数、标准误、p 值与图表必须由 `scripts/` 脚本或明确保留公式的工作簿真实输出，严禁由模型估算补齐。
- **原文与日志一致**：正文或汇报中引用的每一个数字，必须与运行日志及 `00-控制面/01-SPEC.md` 的变量口径 100% 一致。
- **统计与经济含义并重**：汇报定量结果时，除统计显著性外，同步说明样本量、单位口径与现实幅度。

## 2. 因果与模型纪律
- 先明确样本纳入/剔除规则与缺失值处理方式，禁止在未声明的情况下插值填补或静默删样本。
- 回归设定调整后，先同步更新 `00-控制面/01-SPEC.md`，再刷新导出表与正文解读。
""",
        "00-控制面/00-BRIEF.md": f"""# 00-BRIEF · {name}

## 1. 研究与分析目标
- **项目名称**：{name}
- **核心问题**：{goal_line}
- **交付清单**：[可复现清洗/分析脚本、结果表与图、分析报告]

## 2. 硬性约束与禁令
1. **工具与方法边界**：[例如：指定使用 Python / Stata / Excel 公式，禁止使用未核准的替代口径]
2. **数据来源边界**：[列出许可数据源与原始数据留存要求]
3. **篇幅与格式**：[正文页数/字数上限、图表格式、截止时间]
""",
        "00-控制面/01-SPEC.md": f"""# 01-SPEC · {name} 口径与模型规格

## 1. 核心参数设定
| 参数项 | 当前设定 | 状态 |
|---|---|---|
| 样本区间与对象 | `[例如：2015–2024 季度面板]` | `[待确认]` |
| 数据源与下载口径 | `[例如：复权价格 / 官方统计年鉴原表]` | `[待确认]` |
| 年化与单位约定 | `[例如：250 交易日 / 万元 / 百分比]` | `[待确认]` |

## 2. 变量字典
| 变量符号 | 中文含义 | 计算公式 / 定义 | 单位 | 来源 |
|---|---|---|---|---|
| `y` | `[被解释变量]` | `[公式或口径]` | `[单位]` | `[来源]` |
| `x` | `[核心解释变量]` | `[公式或口径]` | `[单位]` | `[来源]` |

## 3. 模型与稳健性路径
- **基准模型**：[设定方程、控制变量、固定效应与聚类层级]
- **稳健性检验**：[替换指标、子样本、安慰剂检验等]
""",
        "00-控制面/02-AUDIT.md": f"""# 02-AUDIT · {name} 交付前核查

1. 原始数据保留完整，清洗与分析脚本从头运行无报错且结果可 100% 复现。 (Y/N)
2. 样本筛选、缺失值处理、单位换算与 `01-SPEC.md` 完全一致。 (Y/N)
3. 导出表格与图表中的系数、标准误、样本量 $N$ 与运行日志逐格核对无误。 (Y/N)
4. 报告正文中的数值引用、显著性表述与图表编号不存在错位或笔误。 (Y/N)
5. 模型局限性与敏感假设已清晰披露，无超出样本证据的绝对化推论。 (Y/N)
""",
    }


def _render_team(name: str, goal: str) -> dict[str, str]:
    goal_line = goal or "保持书面文档、演示文稿、讲稿与数据表的口径和分工完全一致。"
    return {
        "GEMINI.md": f"""# {name} · 多人协作规则

本文件在工作目录位于 `{name}/` 及其子目录时生效。

## 1. 单一事实源与同步纪律
- 所有核心口径、术语约定、页码编排与人员分工统一由 `00-控制面/01-SPEC.md` 维护。
- 发生页数增删、分工调整或数据重算时，**先更新 `01-SPEC.md`**，再单向同步 `01-当前交付/` 内的各份成品。

## 2. 目录与多工具协作
- `01-当前交付/` 只保留当前唯一生效版本，不在文件名中堆叠版本号；作废草稿与历史副本统一移入 `99-归档/`。
- 切换外部模型协助撰稿时，直接附上 `00-控制面/00-BRIEF.md` 与 `01-SPEC.md`。
- 若工作区位于 iCloud 等云同步目录，禁止在同步目录内执行 `git init`。
""",
        "00-控制面/00-BRIEF.md": f"""# 00-BRIEF · {name}

## 1. 项目概览
- **项目名称**：{name}
- **目标定位**：{goal_line}
- **协作规模与分工**：[成员人数、各自负责交付模块]
- **截止节点**：[初稿日期 / 终稿日期 / 汇报日期]

## 2. 不可触碰红线
1. **篇幅与时长限制**：[例如：书面正文上限 / 汇报时间窗口]
2. **形式与工具要求**：[引用格式、简繁体要求、指定软件要求]
3. **事实零编造**：所有数字与文献出处须可核查，缺失项标注 `[待补充]`。
""",
        "00-控制面/01-SPEC.md": f"""# 01-SPEC · {name} 协作规格总表

## 1. 待确认关键事项
| 事项 | 备选方案 / 说明 | 状态 |
|---|---|---|
| 核心选题与边界 | `[待补充]` | `[待确认]` |
| 语体与格式标准 | `[例如：简体/繁体、引用规范]` | `[待确认]` |

## 2. 统一术语与数据口径
- [列出易混淆术语及统一译法/口径，确保报告、PPT、讲稿用词一致]

## 3. 交付物联动映射表
| 章节 / 主题 | 书面报告位置 | 演示文稿页码 | 负责成员 | 预计时长 |
|---|---|---|---|---|
| 1. `[开篇与核心结论]` | `[待定]` | `[第 1–N 页]` | `[待分配]` | `[待定]` |
| 2. `[主体分析与证据]` | `[待定]` | `[待定]` | `[待分配]` | `[待定]` |
| 3. `[结论与局限]` | `[待定]` | `[待定]` | `[待分配]` | `[待定]` |
""",
        "00-控制面/02-AUDIT.md": f"""# 02-AUDIT · {name} 交稿前反扫清单

1. 篇幅页数、汇报时长与指定工具要求 100% 满足 `00-BRIEF.md` 硬线。 (Y/N)
2. 书面报告、PPT、讲稿与数据表中的所有关键数值完全一致。 (Y/N)
3. 讲稿中引用的 PPT 页码与实际 PPT 总页数、接棒切换点严丝合缝。 (Y/N)
4. 已清除所有审稿批注残留、`【成员】` 占位符以及常见错别字。 (Y/N)
5. 参考文献作者、年份、卷期页码已逐条与原始文献核对一致。 (Y/N)
""",
    }


def _render_writing(name: str, goal: str) -> dict[str, str]:
    goal_line = goal or "形成论点锐利、证据可追溯、结构克制的长篇文稿。"
    return {
        "GEMINI.md": f"""# {name} · 深度写作规则

本文件在工作目录位于 `{name}/` 及其子目录时生效。

## 1. 写作工作流
- **先定提纲再成文**：未与用户确认 `SPEC.md` 中的核心论题与结构提纲前，不直接生成整篇长正文。
- **结论先行**：每一节首句直接给出核心判断，对比维度较多时优先用清晰表格归纳。
- **去空话纪律**：禁止使用空洞过渡套话；首次出现核心学术概念时标注准确英文原词。

## 2. 引注与论证底线
- 凡涉及文献观点、原著页码或历史数据，必须先记入 `SOURCES.md` 并核对出处；未核实统一标记 `[需核对出处]`。
- 回应对立观点时采用最强版本重构，并在文末主动说明核心假设或局限性。
""",
        "SPEC.md": f"""# SPEC · {name}

## 1. 核心论题与目标
- **文稿题目**：{name}
- **写作目标**：{goal_line}
- **目标读者与篇幅**：[目标刊物/老师要求、目标字数]

## 2. 论证骨架提纲
1. **核心问题与立论**：[1–2 句话点破核心主张]
2. **概念界定与理论锚点**：[需要厘清的关键概念边界]
3. **正面论证与证据支撑**：[分节论点与对应实证/文献]
4. **最强反驳与回应**：[主要反对意见及回应策略]
5. **边界与局限**：[结论成立的前提条件与最脆弱假设]
""",
        "SOURCES.md": f"""# SOURCES · {name} 文献与证据卡片

| 编号 | 作者与年份 | 文献/原著出处 | 页码 / 章节 | 核心观点或原文摘录（≤40字） | 用途 |
|---|---|---|---|---|---|
| `S1` | `[作者 (年份)]` | `[书名/期刊名]` | `[p. / 第X章]` | `[原文摘录]` | `[支撑第X节]` |
""",
        "RUBRIC.md": f"""# RUBRIC · {name} 审稿验收清单

1. 开篇与各节首句是否直接点明核心判断，无空洞背景铺垫？ (Y/N)
2. 核心概念是否在初次使用时界定了清晰边界并标注对应原词？ (Y/N)
3. 所有数据、原著引文与二手文献观点是否均能在 `SOURCES.md` 查到准确出处？ (Y/N)
4. 是否直面并严谨回应了最有力的反方观点而非攻击稻草人？ (Y/N)
5. 全文是否避开空洞 AI 套话，并在结尾主动剖析了自身论证最薄弱的前提？ (Y/N)
""",
        "DECISIONS.md": f"""# DECISIONS · {name}

- [初始] 建立写作规格与文献卡片结构，待确认结构提纲后开始分节撰稿。
""",
    }


def _render_product(name: str, goal: str) -> dict[str, str]:
    goal_line = goal or "明确产品核心场景、信息架构与视觉交互交付标准。"
    return {
        "GEMINI.md": f"""# {name} · 产品与设计规则

本文件在工作目录位于 `{name}/` 及其子目录时生效。

## 1. 产品与设计协作准则
- **先场景后功能**：新增或调整任何功能前，先对照 `docs/PRD.md` 中的目标用户与优先级评估是否属于范围蔓延。
- **体验与一致性优先**：界面布局、色彩对比度、字体层级与异常态提示遵循 `docs/DESIGN.md` 定义的统一规范，确保深浅主题下均清晰可读。
- **方案变更留痕**：关键需求取舍或交互改版同步更新 `docs/DECISIONS.md`。
""",
        "docs/PRD.md": f"""# PRD · {name}

## 1. 背景与产品目标
- **项目名称**：{name}
- **核心目标**：{goal_line}
- **目标用户与痛点**：[描述谁在什么场景下遇到什么卡点]

## 2. 需求清单与优先级
| 优先级 | 功能模块 | 用户价值与核心流程 | 验收标准 |
|---|---|---|---|
| `P0` | `[核心主流程]` | `[从入口到完成的最短路径]` | `[可量化的完成标准]` |
| `P1` | `[增强体验]` | `[常见高频辅助能力]` | `[交互与容错要求]` |

## 3. 边界与异常态
- **空状态**：[无数据或首次进入时的引导]
- **错误状态**：[网络失败/输入不合规时的明确提示与恢复动作]
""",
        "docs/DESIGN.md": f"""# DESIGN · {name} 视觉与交互规范

## 1. 信息架构
- **导航层级**：[主视图切换结构与页面入口]
- **响应式断点**：[窄屏/侧边栏与宽屏桌面适配规则]

## 2. 视觉与组件原则
- **主题适配**：表面层级与文字对比度跟随宿主或明确区分深浅色语义变量，禁止硬编码低对比度文本。
- **交互反馈**：所有异步操作提供清晰加载状态、成功确认与可撤销路径；危险操作前置二次确认。

## 3. 资产与交付约定
- 图标、截图与导出资源统一放入 `assets/` 与 `exports/`，采用语义化命名。
""",
        "docs/DECISIONS.md": f"""# DECISIONS · {name}

- [初始] 建立 PRD 与设计规范骨架，待明确 P0 范围与验收标准后推进实现。
""",
    }


def _render_minimal(name: str, goal: str) -> dict[str, str]:
    goal_line = goal or "清晰定义当前项目目标、关键约束与迭代记录。"
    return {
        "GEMINI.md": f"""# {name} · 项目规则

本文件仅在工作目录位于 `{name}/` 及其子目录时生效。

## 1. 基础协作约定
- 先阅读同目录下的 `SPEC.md` 确认目标与约束，再展开具体执行。
- 引用事实、文件或运行结果必须基于真实读取与执行记录，缺失信息直接说明。
- 重要方向变更随时补充进 `DECISIONS.md`。
""",
        "SPEC.md": f"""# SPEC · {name}

## 1. 目标与边界
- **项目名称**：{name}
- **当前目标**：{goal_line}

## 2. 待推进事项
- [ ] [事项 1]
- [ ] [事项 2]
- [ ] [事项 3]
""",
        "DECISIONS.md": f"""# DECISIONS · {name}

- [初始] 初始化项目规范与目标文件。
""",
    }


RENDERERS = {
    "software": _render_software,
    "data": _render_data,
    "team": _render_team,
    "writing": _render_writing,
    "product": _render_product,
    "minimal": _render_minimal,
}


def render_single_file(template_id: str, name: str, goal: str = "", variant: str = "minimal") -> dict:
    proj_fn = RENDERERS.get(variant, _render_minimal)
    clean_name = name.strip() or "当前项目"

    if template_id == "single-gemini":
        files_map = proj_fn(clean_name, goal)
        content = files_map["GEMINI.md"]
        return {
            "dirs": [],
            "files": [{"relPath": "GEMINI.md", "content": content}],
        }

    if template_id == "single-audit":
        files_map = proj_fn(clean_name, goal)
        audit_content = (
            files_map.get("00-控制面/02-AUDIT.md")
            or files_map.get("docs/CHECKLIST.md")
            or files_map.get("RUBRIC.md")
            or f"""# CHECKLIST · {clean_name} 验收清单

1. 核心交付物内容与 `SPEC.md` 既定目标 100% 对齐。 (Y/N)
2. 所有数据、引文或命令输出均有真实依据，无占位符或遗留批注。 (Y/N)
3. 在真实运行或预览环境中完成了最终抽查与核对。 (Y/N)
"""
        )
        return {
            "dirs": [],
            "files": [{"relPath": "CHECKLIST.md", "content": audit_content}],
        }

    if template_id == "single-skill":
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", clean_name).strip("-").lower() or "custom-workflow"
        goal_line = goal.strip() or "按标准流程执行特定重复性工作流，保证步骤可复现与输出格式一致。"
        content = f"""---
name: {slug}
description: >-
  当需要执行「{clean_name}」相关多步标准化流程时启用。
---

# {clean_name}

## 适用场景
- {goal_line}

## 执行步骤
1. **收集并核对输入**：读取当前目录 `GEMINI.md` 与 `SPEC.md`（若存在），确认边界条件。
2. **执行核心步骤**：按既定规范分步产出结果，关键中间产物保留清晰记录。
3. **自查与汇报**：对照验收清单逐条核对后汇报结果与待确认事项。

## 安全与质量红线
- 涉及重要规则或既有交付文件改写时，先展示变更预览并征得用户确认。
- 未亲自核实的数据、路径与输出禁止写入结论。
"""
        return {
            "dirs": [f".agents/skills/{slug}"],
            "files": [{"relPath": f".agents/skills/{slug}/SKILL.md", "content": content}],
        }

    raise ValueError(f"Unknown single template: {template_id}")


def list_templates() -> dict:
    project_items = []
    for meta in PROJECT_META:
        rendered = RENDERERS[meta["id"]]("示例项目", "")
        project_items.append({
            **meta,
            "filePaths": list(rendered.keys()),
        })
    return {
        "projects": project_items,
        "singles": SINGLE_META,
        "variants": [{"id": m["id"], "title": m["title"]} for m in PROJECT_META],
    }


def render_template(kind: str, template_id: str, name: str, goal: str = "", variant: str = "minimal") -> dict:
    clean_name = name.strip() or "新项目"
    if kind == "single":
        out = render_single_file(template_id, clean_name, goal, variant=variant)
    else:
        meta = next((m for m in PROJECT_META if m["id"] == template_id), None)
        if not meta:
            raise ValueError(f"Unknown project template: {template_id}")
        files_map = RENDERERS[template_id](clean_name, goal)
        out = {
            "dirs": list(meta["dirs"]),
            "files": [{"relPath": k, "content": v} for k, v in files_map.items()],
        }

    enriched = []
    for f in out["files"]:
        raw = f["content"].encode("utf-8")
        enriched.append({
            "relPath": f["relPath"],
            "bytes": len(raw),
            "lines": len(f["content"].splitlines()),
            "content": f["content"],
        })
    return {
        "dirs": out["dirs"],
        "files": enriched,
    }
