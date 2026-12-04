#!/usr/bin/env python3
"""
知识库健康检查（断链 / frontmatter / 同名冲突 / 内容质量 / 资产与标签）

用法（在知识库根目录）：
    python 06_工具箱/知识库检查.py

契约依据：90_系统/知识库契约.md、90_系统/元数据规范.md
【1】断链与 Agent 索引路径，计入退出码；【2】frontmatter 与治理元数据，计入退出码；【3】同名冲突，计入退出码；【4】内容质量与【5】资产引用、标签一致性为建议项，只提示不计入退出码。
"""
import datetime
import os
import re
import sys
from collections import defaultdict
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", ".workbuddy", ".trae", ".obsidian"}
TYPES = {"项目", "知识", "板卡", "来源", "排坑", "竞赛", "课程", "工具", "代码", "索引", "个人档案", "进度", "清单"}
STATES = {"进行中", "已完成", "归档"}
ROLES = {"规则", "索引", "事实", "知识", "计划", "清单", "参考", "历史", "个人偏好", "模板"}
RETRIEVAL = {"默认", "个人上下文", "显式历史", "材料处理", "维护任务"}
SCOPE_PREFIXES = ("全局", "项目:", "主题:", "个人", "历史", "待处理", "知识库维护")
LINK_EXTS = {".md", ".c", ".h", ".png", ".jpg", ".jpeg", ".xlsx", ".kmodel", ".pdf", ".svg"}

# 模板 / 入口文件不参与 frontmatter 检查
FM_EXEMPT = {"AGENTS.md", "README.md", "知识库上手指南_给师弟.md"}
FM_EXEMPT_PREFIX = ("07_模板/", "07_模板\\", ".trae/")

LINK_RE = re.compile(r"\[\[([^\]\|#]+)")
EMPTY_LINK_RE = re.compile(r"\[\[\s*\]\]")
MARKDOWN_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
ASSET_TEXT_RE = re.compile(r"(?<![A-Za-z0-9_./-])assets/[^\s<>\"'`\[\]()|]+")
INSPECTION_REPORT_RE = re.compile(r"^00_收件箱/巡检_\d{4}-\d{2}-\d{2}\.md$")
FENCE_RE = re.compile(r"^\s*```")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
FM_KEY_RE = re.compile(r"^([\u4e00-\u9fa5A-Za-z_]+):")

# 【4】内容质量：对话腔关键词（笔记必须脱离对话上下文可独立阅读）
CHAT_WORDS = ["如上所述", "上文", "刚才", "前面提到", "我们之前", "你提到",
              "对话中", "聊天记录", "希望对你有帮助"]
# 进行中超过该天数视为停滞，周归档时应关闭或拆分
STALE_DAYS = 60
# 永久维护的活文档不参与停滞检查（索引/规则文件）
STALE_EXEMPT = {"首页.md", "00_收件箱/使用说明.md"}
# 知识 / 排坑类正文少于该非空行数视为空壳
STUB_LINES = 10
# 内容质量检查跳过模板与已归档内容
QUALITY_SKIP_PREFIX = ("07_模板/", "08_归档/")


def iter_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            ext = os.path.splitext(name)[1].lower()
            if ext in LINK_EXTS:
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, ROOT).replace("\\", "/")
                yield rel, name, ext


def strip_code(text):
    """去掉围栏代码块与行内反引号，只保留会被 Obsidian 解析成链接的正文"""
    out = []
    in_fence = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        out.append(INLINE_CODE_RE.sub("", line))
    return "\n".join(out)


def parse_frontmatter(raw):
    """返回 (frontmatter 字典, 正文起始行号)。无 frontmatter 时返回 ({}, 0)。"""
    lines = raw.splitlines()
    fm = {}
    if not lines or lines[0].strip() != "---":
        return fm, 0
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return fm, i + 1
        m = FM_KEY_RE.match(line)
        if m:
            fm[m.group(1)] = line.split(":", 1)[1].strip()
    return fm, 0


def normalize_asset_target(target, source_rel):
    """把双链或 Markdown 链接目标归一化为 assets/ 下的库内路径。"""
    target = unquote(target.strip().split("#", 1)[0].split("?", 1)[0]).replace("\\", "/")
    if not target or "://" in target or target.startswith("//"):
        return ""
    if target.startswith("assets/"):
        return os.path.normpath(target).replace("\\", "/")
    if target.startswith("/"):
        return ""
    resolved = os.path.normpath(os.path.join(os.path.dirname(source_rel), target)).replace("\\", "/")
    return resolved if resolved.startswith("assets/") else ""


def main():
    print(f"知识库：{ROOT}\n")

    names = set()
    md_files = []
    clash = defaultdict(list)
    for rel, name, ext in iter_files():
        stem = os.path.splitext(name)[0]
        names.add(stem)
        if ext == ".md":
            md_files.append(rel)
            clash[name].append(rel)

    # ---------- 1. 断链 ----------
    print("【1】断链检查")
    broken = 0
    for rel in md_files:
        with open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore") as fh:
            body = strip_code(fh.read())
        for target in sorted(set(LINK_RE.findall(body))):
            stem = os.path.splitext(os.path.basename(target.strip()))[0]
            if stem and stem not in names:
                print(f"  x {rel} -> [[{target}]]")
                broken += 1
        empty_links = len(EMPTY_LINK_RE.findall(body))
        if empty_links:
            print(f"  x {rel} -> {empty_links} 处空双链 [[]]")
            broken += empty_links
    index_file = os.path.join(ROOT, "Agent索引.md")
    if os.path.exists(index_file):
        with open(index_file, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                match = re.search(r"`([^`]+\.md)`", line)
                if match and not os.path.exists(os.path.join(ROOT, match.group(1))):
                    print(f"  x Agent索引.md -> 路径不存在 {match.group(1)}")
                    broken += 1
    print("  OK 无断链" if broken == 0 else f"  共 {broken} 处断链")
    print()

    # ---------- 2. frontmatter ----------
    print("【2】frontmatter 合规")
    bad = 0
    for rel in md_files:
        base = os.path.basename(rel)
        if base in FM_EXEMPT or base.endswith(".excalidraw.md") or rel.startswith(FM_EXEMPT_PREFIX):
            continue
        with open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore") as fh:
            lines = fh.read().splitlines()
        if not lines or lines[0].strip() != "---":
            print(f"  x {rel} -> 缺 frontmatter")
            bad += 1
            continue
        fm = {}
        for line in lines[1:]:
            if line.strip() == "---":
                break
            m = FM_KEY_RE.match(line)
            if m:
                fm[m.group(1)] = line.split(":", 1)[1].strip().strip("[]")
        for key in ("类型", "状态", "标签", "创建", "适用范围", "文档角色", "检索策略", "最后核验"):
            if key not in fm:
                print(f"  x {rel} -> 缺 {key}")
                bad += 1
        if fm.get("类型") and fm["类型"] not in TYPES:
            print(f"  x {rel} -> 类型「{fm['类型']}」不合法")
            bad += 1
        if fm.get("状态") and fm["状态"] not in STATES:
            print(f"  x {rel} -> 状态「{fm['状态']}」不合法")
            bad += 1
        scope = fm.get("适用范围", "")
        if scope and not scope.startswith(SCOPE_PREFIXES):
            print(f"  x {rel} -> 适用范围「{scope}」不合法")
            bad += 1
        if fm.get("文档角色") and fm["文档角色"] not in ROLES:
            print(f"  x {rel} -> 文档角色「{fm['文档角色']}」不合法")
            bad += 1
        if fm.get("检索策略") and fm["检索策略"] not in RETRIEVAL:
            print(f"  x {rel} -> 检索策略「{fm['检索策略']}」不合法")
            bad += 1
        verified = fm.get("最后核验", "")
        if verified and verified != "未核验":
            try:
                datetime.datetime.strptime(verified, "%Y-%m-%d")
            except ValueError:
                print(f"  x {rel} -> 最后核验「{verified}」不是 YYYY-MM-DD 或 未核验")
                bad += 1
        fact_date = fm.get("事实截止", "")
        if fact_date and fact_date != "未核验":
            try:
                datetime.datetime.strptime(fact_date, "%Y-%m-%d")
            except ValueError:
                print(f"  x {rel} -> 事实截止「{fact_date}」不是 YYYY-MM-DD 或 未核验")
                bad += 1
        if rel.startswith("00_收件箱/") and fm.get("检索策略") != "材料处理":
            print(f"  x {rel} -> 收件箱文档检索策略必须为 材料处理")
            bad += 1
        if rel.startswith("08_归档/") and fm.get("检索策略") not in {"显式历史", "默认", "维护任务", "个人上下文"}:
            print(f"  x {rel} -> 归档文档检索策略必须为 显式历史、默认、维护任务 或 个人上下文")
            bad += 1
        if fm.get("适用范围") == "个人" and fm.get("检索策略") != "个人上下文":
            print(f"  x {rel} -> 个人文档检索策略必须为 个人上下文")
            bad += 1
        created = fm.get("创建", "")
        if created:
            try:
                datetime.datetime.strptime(created, "%Y-%m-%d")
            except ValueError:
                print(f"  x {rel} -> 创建「{created}」不是 YYYY-MM-DD")
                bad += 1
        legacy = {"type", "status", "trust_level", "platform", "mcu", "package", "created"} & set(fm)
        if legacy:
            print(f"  x {rel} -> 残留英文键 {sorted(legacy)}")
            bad += 1
    print("  OK 全部合规" if bad == 0 else f"  共 {bad} 处问题")
    print()

    # ---------- 3. 同名冲突 ----------
    print("【3】同名文件冲突（[[短链]] 会歧义）")
    dups = {k: v for k, v in clash.items() if len(v) > 1 and k != "README.md"}
    if not dups:
        print("  OK 无冲突")
    else:
        for k, v in sorted(dups.items()):
            print(f"  x {k}: " + " | ".join(v))
    print()
    # ---------- 4. 内容质量（建议项，不计入退出码） ----------
    print("【4】内容质量（建议项）")
    warn = 0
    today = datetime.date.today()
    for rel in md_files:
        if rel.startswith(QUALITY_SKIP_PREFIX):
            continue
        with open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore") as fh:
            raw = fh.read()
        fm, body_start = parse_frontmatter(raw)

        hits = set()
        for line in strip_code(raw).splitlines():
            if "禁止" in line or "不许" in line:  # 红线规则引用这些词作示例，不算对话腔
                continue
            hits.update(w for w in CHAT_WORDS if w in line)
        if hits:
            print(f"  ! {rel} -> 对话腔残留 {sorted(hits)}")
            warn += 1
        if fm.get("标签") == "[]":
            print(f"  ! {rel} -> 空标签")
            warn += 1
        if fm.get("状态") == "归档" and not rel.startswith("08_归档/"):
            print(f"  ! {rel} -> 状态为归档但仍在活跃目录")
            warn += 1
        if fm.get("检索策略") == "默认" and fm.get("文档角色") in {"历史", "个人偏好"}:
            print(f"  ! {rel} -> 历史/个人文档不应默认检索")
            warn += 1
        if len(raw.encode("utf-8")) > 24 * 1024 and rel != "Agent索引.md" and not rel.startswith("00_收件箱/"):
            print(f"  ! {rel} -> 文档超过 24KB，建议按主题拆分")
            warn += 1
        verified = fm.get("最后核验", "")
        if fm.get("状态") == "进行中" and verified and verified != "未核验" and rel not in STALE_EXEMPT and fm.get("文档角色") not in {"规则", "索引", "模板"}:
            try:
                checked = datetime.datetime.strptime(verified, "%Y-%m-%d").date()
                age = (today - checked).days
                if age > STALE_DAYS:
                    print(f"  ! {rel} -> 最后核验已 {age} 天，周维护时复核")
                    warn += 1
            except ValueError:
                pass
        if fm.get("类型") in ("知识", "排坑"):
            body_lines = sum(1 for line in raw.splitlines()[body_start:] if line.strip())
            if body_lines < STUB_LINES:
                print(f"  ! {rel} -> 正文仅 {body_lines} 行，疑似空壳")
                warn += 1
    print("  OK 无腐化迹象" if warn == 0 else f"  共 {warn} 处建议（不计入退出码）")
    print()

    # ---------- 5. 资产引用与标签一致性（建议项，不计入退出码） ----------
    print("【5】资产引用与标签一致性（建议项）")
    extra_warn = 0
    assets_root = os.path.join(ROOT, "assets")
    asset_files = []
    if os.path.isdir(assets_root):
        for dirpath, dirnames, filenames in os.walk(assets_root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                if name == ".gitkeep":
                    continue
                full = os.path.join(dirpath, name)
                asset_files.append(os.path.relpath(full, ROOT).replace("\\", "/"))

    asset_refs = defaultdict(set)
    asset_text_refs = defaultdict(set)
    tag_cases = defaultdict(lambda: defaultdict(int))
    for rel in md_files:
        if rel.startswith(QUALITY_SKIP_PREFIX) or INSPECTION_REPORT_RE.match(rel):
            continue
        with open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore") as fh:
            raw = fh.read()
        body = strip_code(raw)
        for target in LINK_RE.findall(body):
            normalized = normalize_asset_target(target, rel)
            if normalized:
                asset_refs[normalized].add(rel)
            elif "/" not in target.strip():
                for asset in asset_files:
                    if os.path.basename(asset) == os.path.basename(target.strip()):
                        asset_refs[asset].add(rel)
        for target in MARKDOWN_LINK_RE.findall(body):
            normalized = normalize_asset_target(target, rel)
            if normalized:
                asset_refs[normalized].add(rel)
        for target in ASSET_TEXT_RE.findall(raw):
            normalized = os.path.normpath(target.rstrip(".,;:!?，。；：！？）】")).replace("\\", "/")
            if os.path.isfile(os.path.join(ROOT, normalized)):
                asset_text_refs[normalized].add(rel)
            else:
                print(f"  ! {rel} -> 资产文本路径不存在 {normalized}")
                extra_warn += 1

        fm, _ = parse_frontmatter(raw)
        for tag in fm.get("标签", "").strip("[]").split(","):
            tag = tag.strip()
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", tag):
                tag_cases[tag.casefold()][tag] += 1

    for asset in sorted(asset_files):
        if asset_refs.get(asset):
            continue
        if asset_text_refs.get(asset):
            print(f"  ! {asset} -> 仅路径文本登记，未被文档链接或嵌入")
        else:
            print(f"  ! {asset} -> 活跃文档零引用")
        extra_warn += 1

    for folded, variants in sorted(tag_cases.items()):
        if len(variants) > 1:
            detail = " / ".join(f"{tag}×{count}" for tag, count in sorted(variants.items()))
            print(f"  ! 标签大小写分裂 {folded}: {detail}")
            extra_warn += 1

    print("  OK 无资产或标签问题" if extra_warn == 0 else f"  共 {extra_warn} 处建议（不计入退出码）")
    print()
    print("检查完成。")
    return 1 if (broken or bad or dups) else 0


if __name__ == "__main__":
    sys.exit(main())
