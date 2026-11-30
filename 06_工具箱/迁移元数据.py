#!/usr/bin/env python3
"""为知识库 Markdown 补齐 Agent 治理元数据。

默认只打印计划，使用 --write 才修改文件。脚本可重复执行，不覆盖已有字段。
推断规则见 90_系统/元数据规范.md；无法判断时使用“未核验”，不伪造事实日期。
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".obsidian", ".trae", ".workbuddy"}
REQUIRED = ("适用范围", "文档角色", "检索策略", "最后核验")
BANNER_MARKERS = (
    "> 个人上下文：",
    "> 待处理材料：",
    "> 历史文档：",
    "> 归档参考：",
    "> 维护记录：",
    "> 历史学习记录：",
)


def iter_markdown(root: Path):
    for path in root.rglob("*.md"):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.name in {"AGENTS.md", "README.md"} or path.name.endswith(".excalidraw.md"):
            continue
        if rel.parts[0] == "07_模板":
            continue
        yield rel.as_posix(), path


def split_frontmatter(text: str):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, lines, []
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return lines[1:index], lines, index
    return None, lines, []


def infer(rel: str):
    parts = Path(rel).parts
    name = Path(rel).stem

    if rel in {"个人画像.md", "嵌入式学习路线.md", "求职方向与一年学习规划.md"}:
        role = "个人偏好" if name == "个人画像" else "计划"
        return "个人", role, "个人上下文"
    if rel in {"首页.md", "AI导航.md"}:
        return "全局", "索引", "默认"
    if parts[0] == "00_收件箱":
        role = "计划" if "设计" in name else "清单" if "巡检" in name else "规则" if name == "使用说明" else "参考"
        return "待处理", role, "材料处理"
    if parts[0] == "01_项目":
        project = re.sub(r"^\d{4}_", "", parts[1])
        if "主档卡" in name:
            role = "事实"
        elif "执行路线" in name or "计划" in name:
            role = "计划"
        elif "待解决" in name or "清单" in name:
            role = "清单"
        elif "能力基线" in name or "进度" in name:
            role = "事实"
        else:
            role = "参考"
        return f"项目:{project}", role, "默认"
    if parts[0] == "02_知识库":
        topic = re.sub(r"^\d+_", "", parts[1]) if len(parts) > 1 else "知识库"
        if "学习进度" in name:
            role = "历史"
        elif name.startswith("来源_"):
            role = "参考"
        elif "索引" in name or "总览" in name:
            role = "索引"
        else:
            role = "知识"
        return f"主题:{topic}", role, "默认"
    if parts[0] == "03_开发板芯片":
        topic = parts[1] if len(parts) > 2 else re.split(r"[-_]", name, maxsplit=1)[0]
        role = "参考" if name.startswith("来源_") else "事实"
        return f"主题:{topic}", role, "默认"
    if parts[0] == "04_竞赛":
        if name == "_MOC_竞赛":
            return "主题:竞赛", "索引", "默认"
        if "第八届物联网" in name:
            project = "2026第八届物联网"
        elif "校赛" in name:
            project = "2026校赛视觉小车"
        else:
            project = "广西大学生人工智能设计大赛"
        role = "历史" if "进度" in name else "计划" if "备赛" in name else "参考"
        return f"项目:{project}", role, "默认"
    if parts[0] == "06_工具箱":
        if name in {"工作流_日记流转"}:
            return "全局", "规则", "默认"
        role = "参考" if name.startswith("来源_") else "知识"
        return f"主题:{name.split('_')[0]}", role, "默认"
    if parts[0] == "09_排坑":
        topic = re.split(r"[_\-]", name, maxsplit=1)[0]
        return f"主题:{topic}", "知识", "默认"
    if parts[0] == "08_归档":
        if parts[1] == "Modbus项目详情":
            return "项目:Modbus边缘采集网关", "参考", "显式历史"
        if parts[1] == "Modbus网关进度":
            return "历史", "历史", "显式历史"
        if parts[1] == "ST官方参考资料":
            return "主题:STM32", "参考", "显式历史"
        if parts[1] == "2026校赛视觉小车":
            return "项目:2026校赛视觉小车", "历史", "显式历史"
        if parts[1] == "可移植模块代码":
            return "主题:可移植模块", "参考", "显式历史"
        if parts[1] == "UART空闲中断实验":
            return "主题:UART", "参考", "显式历史"
        if len(parts) == 2:
            return "知识库维护", "历史", "维护任务"
        return "历史", "历史", "显式历史"
    if parts[0] == "90_系统":
        role = "历史" if name == "维护记录" else "规则" if name != "元数据规范" else "规则"
        retrieval = "维护任务" if name == "维护记录" else "默认"
        return "知识库维护" if name == "维护记录" else "全局", role, retrieval
    return "全局", "参考", "默认"


def banner(scope: str, role: str, retrieval: str, rel: str = ""):
    if rel == "00_收件箱/Agent测试提示词.md" or (rel.startswith("00_收件箱/") and role == "参考"):
        return None
    if retrieval == "个人上下文":
        return "> 个人上下文：仅在用户询问个人能力、学习规划或职业方向时使用，不得作为技术事实或全局规则。"
    if retrieval == "材料处理":
        return "> 待处理材料：尚未评审，不得作为当前事实或全局规则。"
    if retrieval == "显式历史" and role == "历史":
        return "> 历史文档：默认不参与普通任务检索；仅在用户要求追溯历史时读取。当前事实以活跃入口为准。"
    if retrieval == "显式历史":
        return "> 归档参考：作为支撑资料按需读取；当前状态以活跃入口为准。"
    if retrieval == "维护任务":
        return "> 维护记录：仅在知识库维护或审计任务中读取。"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="实际写入；默认只打印计划")
    args = parser.parse_args()

    changed = 0
    for rel, path in iter_markdown(ROOT):
        text = path.read_text(encoding="utf-8")
        fm, lines, end = split_frontmatter(text)
        if fm is None:
            print(f"SKIP 无 frontmatter: {rel}")
            continue
        existing = set()
        for line in fm:
            match = re.match(r"^([^:#]+):", line)
            if match:
                existing.add(match.group(1).strip())
        scope, role, retrieval = infer(rel)
        values = {
            "适用范围": scope,
            "文档角色": role,
            "检索策略": retrieval,
            "最后核验": "未核验",
        }
        added_keys = [key for key in REQUIRED if key not in existing]
        additions = [f"{key}: {values[key]}" for key in added_keys]
        note = banner(scope, role, retrieval, rel)
        body = "\n".join(lines[end + 1:])
        needs_banner = bool(note and not any(marker in body for marker in BANNER_MARKERS))
        if not additions and not needs_banner:
            continue

        changed += 1
        print(f"{'WRITE' if args.write else 'PLAN '} {rel}: +{','.join(added_keys) or 'banner'}")
        if not args.write:
            continue

        new_lines = lines[:end] + additions + lines[end:]
        new_text = "\n".join(new_lines)
        if new_text and not new_text.endswith("\n"):
            new_text += "\n"
        if needs_banner:
            # 在 frontmatter 后插入声明，保留正文原样。
            new_lines = new_text.splitlines()
            new_text = "\n".join(new_lines[:end + 1 + len(additions)] + ["", note] + new_lines[end + 1 + len(additions):]) + "\n"
        path.write_text(new_text, encoding="utf-8")

    print(f"\n{'已修改' if args.write else '计划修改'} {changed} 个文件")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
