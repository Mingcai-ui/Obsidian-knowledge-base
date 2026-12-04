#!/usr/bin/env python3
"""生成 Agent索引.md：只收录检索策略为“默认”的活跃文档。

--check 只对比、不写入；退出码 0 表示一致，1 表示需要重建。
"""

from __future__ import annotations

import argparse
import difflib
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "Agent索引.md"
SKIP_DIRS = {".git", ".obsidian", ".trae", ".workbuddy"}
BANNER_PREFIXES = (
    "> 个人上下文：",
    "> 待处理材料：",
    "> 历史文档：",
    "> 归档参考：",
    "> 维护记录：",
)


def parse_frontmatter(text: str):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, 0
    data = {}
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return data, index + 1
        match = re.match(r"^([^:#]+):\s*(.*)$", lines[index])
        if match:
            data[match.group(1).strip()] = match.group(2).strip().strip("[]")
    return {}, 0


def summary(lines, start):
    for raw in lines[start:]:
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("```") or line.startswith("---"):
            continue
        if line.startswith(BANNER_PREFIXES):
            continue
        if line.startswith(">"):
            line = line.lstrip("> ").strip()
        line = re.sub(r"\[\[([^]|]+)(?:\|[^]]+)?\]\]", r"\1", line)
        line = line.replace("`", "").replace("**", "")
        return line[:90]
    return ""


def main():
    parser = argparse.ArgumentParser(description="生成或检查 Agent索引.md")
    parser.add_argument("--check", action="store_true", help="只对比生成结果，不写入文件")
    args = parser.parse_args()

    existing_fm = {}
    if OUTPUT.exists():
        existing_fm, _ = parse_frontmatter(OUTPUT.read_text(encoding="utf-8"))
    created = existing_fm.get("创建", date.today().isoformat())
    verified = existing_fm.get("最后核验", "未核验")

    rows = []
    for path in ROOT.rglob("*.md"):
        rel = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in {"Agent索引.md", "AGENTS.md", "README.md"}:
            continue
        if rel.parts[0] in {"00_收件箱", "07_模板", "08_归档"}:
            continue
        text = path.read_text(encoding="utf-8")
        fm, body_start = parse_frontmatter(text)
        if fm.get("检索策略") != "默认":
            continue
        if fm.get("状态") == "归档" or fm.get("文档角色") in {"历史", "个人偏好"}:
            continue
        rows.append({
            "path": rel.as_posix(),
            "title": path.stem,
            "type": fm.get("类型", ""),
            "scope": fm.get("适用范围", ""),
            "role": fm.get("文档角色", ""),
            "status": fm.get("状态", ""),
            "fact_date": fm.get("事实截止", ""),
            "verified": fm.get("最后核验", ""),
            "summary": summary(text.splitlines(), body_start),
        })

    rows.sort(key=lambda row: row["path"])
    lines = [
        "---",
        "类型: 索引",
        "状态: 进行中",
        "标签: [Agent, 索引, 检索]",
        f"创建: {created}",
        "适用范围: 全局",
        "文档角色: 索引",
        "检索策略: 默认",
        f"最后核验: {verified}",
        "---",
        "",
        "# Agent 索引",
        "",
        "> 本索引只收录 `检索策略: 默认` 的活跃文档。收件箱、归档、个人文档默认不进入普通检索。",
        "> 生成命令：`python 06_工具箱/生成Agent索引.py`。",
        "",
        f"当前收录：**{len(rows)} 篇**。",
        "",
        "| 文档 | 路径 | 类型 | 适用范围 | 角色 | 状态 | 事实截止 | 最后核验 | 摘要 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        title = row["title"].replace("|", "\\|")
        path = row["path"].replace("|", "\\|")
        summary_text = row["summary"].replace("|", "\\|")
        lines.append(
            f"| [[{title}]] | `{path}` | {row['type']} | {row['scope']} | {row['role']} | {row['status']} | {row['fact_date']} | {row['verified']} | {summary_text} |"
        )
    lines.extend([
        "",
        "## 默认排除",
        "",
        "- `00_收件箱/`：仅材料处理模式。",
        "- `08_归档/`：仅显式历史模式；当前状态以活跃入口为准。",
        "- 个人文档：仅个人上下文模式。",
        "- `.workbuddy/`、`.obsidian/`、`.trae/`、`.git/`：不进入 Agent 文本检索。",
        "",
    ])
    output_text = "\n".join(lines)
    if args.check:
        if not OUTPUT.exists():
            print(f"需要生成 {OUTPUT.name}：{len(rows)} 篇默认检索文档")
            return 1
        current_text = OUTPUT.read_text(encoding="utf-8")
        if current_text == output_text:
            print(f"一致：{OUTPUT.name}，{len(rows)} 篇默认检索文档")
            return 0
        print(f"需要重建 {OUTPUT.name}：{len(rows)} 篇默认检索文档")
        diff = difflib.unified_diff(current_text.splitlines(), output_text.splitlines(),
                                    fromfile="当前索引", tofile="生成结果", lineterm="")
        for line in diff:
            print(line)
        return 1

    OUTPUT.write_text(output_text, encoding="utf-8")
    print(f"已生成 {OUTPUT.name}：{len(rows)} 篇默认检索文档")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
