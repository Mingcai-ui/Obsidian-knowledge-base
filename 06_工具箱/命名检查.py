#!/usr/bin/env python3
"""
C 代码命名检查（C命名规范的机器兜底）

用法：
    python 06_工具箱/命名检查.py <代码目录或文件>...
    例：python 06_工具箱/命名检查.py H:/Projects/CubeIDE/Modbus_RS485_PC/Core/APP
    可选 --strict：WARN 也计入退出码。

词表（唯一事实源）：02_知识库/04_编程语言/C命名规范_词表.json
规则依据：C命名规范_规则.md R1~R10；豁免策略：C命名规范_存量策略.md

检查项（与规则的对应）：
  C1  禁词（R2/R3）：作用域感知。文件作用域/结构体成员 = 长寿命名，
      禁裸 buf/cnt/len；函数参数/函数体局部 = 短寿命名，通用短词放行。
      全域禁词（data/tmp/cfg/rt/idx/bc/exc...）任何位置都报。
      另查 s_ 前缀变量：s_ + 禁词/裸缩写（s_cfg/s_rt/s_idx/s_pc/s_tx）报 ERROR。
  C2  单字母标识符（R4）：i/j/k 除外。预处理器行（宏参数）跳过。
  C3  函数名风格（R1）：Pascal/camel/全大写混入 snake_case 报 ERROR；
      豁免前缀（HAL_/OLED_...）跳过；遗留接口降 INFO。
  C4  static 缺 s_ 前缀（R5）：WARN，存量迁移项，不卡退出码。
  C5  _ms 时刻语义（R8）：s_*_ms / s_*deadline 提示人工复核，INFO。

语义类规则（R6 动词开头 / R7 bool / R9 计数区分 / R10 拼写）脚本不判定，
靠命名表 + 自检表（见 C命名规范_工作流.md）。

退出码：0 = 无 ERROR；1 = 有 ERROR（--strict 时含 WARN）；2 = 参数/词表错误。
已知局限：按行识别函数定义（跨行函数头可能漏检）；文件作用域初始化块内的
标识符按短寿命处理；不做完整 C 语法解析。
"""
import argparse
import bisect
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEXICON_PATH = os.path.join(ROOT, "02_知识库", "04_编程语言", "C命名规范_词表.json")
C_EXTS = {".c", ".h"}

# 数字（含 0xFFu / 5u / 1.0f 后缀）优先于标识符匹配，避免把 u/f 当单字母
TOKEN_RE = re.compile(
    r"(?P<num>0[xX][0-9a-fA-F]+[uUlL]*|\d+(?:\.\d+)?[uUlLfF]*)"
    r"|(?P<id>[A-Za-z_]\w*)"
    r"|(?P<open>\{)|(?P<close>\})|(?P<semi>;)|(?P<paren>[()])"
)
FUNC_DEF_RE = re.compile(
    r"^\s*(?:static\s+|inline\s+|extern\s+)*(?:const\s+)?"
    r"(?:unsigned\s+|signed\s+)?[A-Za-z_]\w*(?:\s*\*+\s*|\s+)+"
    r"([A-Za-z_]\w*)\s*\("
)
STATIC_VAR_RE = re.compile(
    r"^\s*static\s+[^()]*?([A-Za-z_]\w*)\s*(?:\[[^\]]*\])*\s*(?:=|;|$)"
)
S_MS_RE = re.compile(r"^s_.+_ms$")
S_DEADLINE_RE = re.compile(r"^s_\w*deadline$")


def load_lexicon():
    try:
        with open(LEXICON_PATH, encoding="utf-8") as f:
            lex = json.load(f)
    except (OSError, ValueError) as e:
        print(f"词表读取失败：{LEXICON_PATH}\n{e}")
        sys.exit(2)
    for key in ("banned_everywhere", "banned_longlived", "loop_index_ok",
                "exempt_files", "exempt_prefixes", "legacy_identifiers", "skip_dirs"):
        if key not in lex:
            print(f"词表缺少键：{key}")
            sys.exit(2)
    return lex


def read_text(path):
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def strip_comments_strings(text):
    """注释与字符串/字符字面量内容替换为空格，保留换行与字符位置（行号不变）。"""
    out = []
    i, n = 0, len(text)
    state = None  # None | line | block | str | chr
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state is None:
            if ch == "/" and nxt == "/":
                state = "line"; out.append("  "); i += 2; continue
            if ch == "/" and nxt == "*":
                state = "block"; out.append("  "); i += 2; continue
            if ch == '"':
                state = "str"; out.append(" "); i += 1; continue
            if ch == "'":
                state = "chr"; out.append(" "); i += 1; continue
            out.append(ch); i += 1
        elif state == "line":
            if ch == "\n":
                state = None; out.append("\n")
            else:
                out.append(" ")
            i += 1
        elif state == "block":
            if ch == "*" and nxt == "/":
                state = None; out.append("  "); i += 2; continue
            out.append("\n" if ch == "\n" else " "); i += 1
        else:  # str / chr
            quote = '"' if state == "str" else "'"
            if ch == "\\":
                out.append("  "); i += 2; continue
            if ch == quote:
                state = None; out.append(" "); i += 1; continue
            out.append("\n" if ch == "\n" else " "); i += 1
    return "".join(out)


def collect_files(paths, lex):
    """收集待检查文件。目录级豁免：skip_dirs（构建/快照）与 test_dirs（测试替身）；
    文件级豁免：exempt_files（按 basename）与 vendor_dirs（按路径片段，第三方库）。"""
    files, skipped = [], []
    skip_dirs = set(lex["skip_dirs"]) | set(lex.get("test_dirs", []))
    vendor_dirs = set(lex.get("vendor_dirs", []))
    exempt_files = set(lex["exempt_files"])
    for p in paths:
        if os.path.isfile(p):
            if os.path.splitext(p)[1].lower() in C_EXTS:
                files.append(p)
        elif os.path.isdir(p):
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = [d for d in dirnames if d not in skip_dirs]
                for name in sorted(filenames):
                    if os.path.splitext(name)[1].lower() in C_EXTS:
                        files.append(os.path.join(dirpath, name))
        else:
            print(f"路径不存在：{p}")
            sys.exit(2)
    result = []
    for f in files:
        parts = set(os.path.normpath(f).split(os.sep))
        if os.path.basename(f) in exempt_files or (parts & vendor_dirs):
            skipped.append(f)
        else:
            result.append(f)
    return result, skipped


def line_info(stripped):
    """每行的 (是否预处理器行, 行首花括号深度)。宏续行也算预处理器行。"""
    lines = stripped.split("\n")
    infos = []
    depth = 0
    pp_cont = False
    for line in lines:
        is_pp = line.lstrip().startswith("#") or pp_cont
        infos.append((is_pp, depth))
        depth += line.count("{") - line.count("}")
        pp_cont = is_pp and line.rstrip().endswith("\\")
    return infos


def check_file(path, lex):
    findings = {}          # key -> [首现行号, level, code, message, 出现次数]
    banned_all = set(lex["banned_everywhere"])
    banned_long = set(lex["banned_longlived"])
    legacy = set(lex["legacy_identifiers"])
    expansions = lex.get("concept_expansions", {})
    ijk = set(lex["loop_index_ok"])
    whitelist = set(lex.get("abbrev_whitelist", []))
    generated = tuple(lex.get("generated_patterns", []))

    def add(line, level, code, msg, dedup=None):
        # 同名问题聚合：只报首现行号 + 出现次数，避免逐行刷屏
        key = (code, dedup if dedup is not None else (line, msg))
        if key in findings:
            findings[key][4] += 1
        else:
            findings[key] = [line, level, code, msg, 1]

    stripped = strip_comments_strings(read_text(path))
    infos = line_info(stripped)
    nl_offsets = [m.start() for m in re.finditer(r"\n", stripped)]

    def line_no(pos):
        return bisect.bisect_right(nl_offsets, pos) + 1

    # ---- 逐 token 扫描：C1 / C1b(s_) / C2 / C5，带作用域跟踪 ----
    depth = 0
    paren_depth = 0
    scopes = []            # 每层花括号的种类：struct/enum/func/block
    stmt = []              # 自上一个 ; { } 以来的 token，用于判定下一层花括号种类

    for m in TOKEN_RE.finditer(stripped):
        kind = m.lastgroup
        text = m.group()
        if kind == "open":
            s = " ".join(stmt)
            if re.search(r"\b(struct|union)\b", s):
                scopes.append("struct")
            elif re.search(r"\benum\b", s):
                scopes.append("enum")
            elif "(" in s and ")" in s:
                scopes.append("func")
            else:
                scopes.append("block")
            depth += 1
            stmt = []
            continue
        if kind == "close":
            if scopes:
                scopes.pop()
            depth = max(0, depth - 1)
            stmt = []
            continue
        if kind == "semi":
            stmt = []
            continue
        if kind == "paren":
            paren_depth += 1 if text == "(" else -1
            paren_depth = max(0, paren_depth)
            stmt.append(text)
            continue

        stmt.append(text)
        if kind != "id":
            continue

        ln = line_no(m.start())
        is_pp = infos[ln - 1][0] if ln - 1 < len(infos) else False
        scope = scopes[-1] if scopes else "file"
        # 长寿命名 = 文件作用域（非参数括号内）或 结构体/枚举成员
        longlived = (depth == 0 and paren_depth == 0) or scope in ("struct", "enum")

        if text in legacy:
            add(ln, "INFO", "C1", f"遗留标识符 {text}（触及时改名，见存量策略）", dedup=text)
            continue
        if is_pp:
            continue

        # C1b：s_ + 禁词/裸缩写
        if text.startswith("s_") and len(text) > 2:
            rest = text[2:]
            if rest in banned_all or rest in banned_long or rest in whitelist:
                sug = expansions.get(rest, "完整领域词")
                add(ln, "ERROR", "C1",
                    f"{text}：s_ 后是禁词/裸缩写，应为 s_ + 完整领域词（{rest} → {sug}）",
                    dedup=text)
                continue

        # C1：禁词
        if text in banned_all:
            sug = expansions.get(text)
            msg = f"全域禁词 {text}" + (f" → 展开为 {sug}" if sug else " → 换完整领域词")
            add(ln, "ERROR", "C1", msg, dedup=text)
            continue
        if text in banned_long and longlived:
            add(ln, "ERROR", "C1",
                f"长寿命名裸用泛化词 {text}（static/成员/函数名/类型/宏必须带领域限定，如 frame_{text}）",
                dedup=text)
            continue

        # C2：单字母
        if len(text) == 1 and text.isalpha() and text not in ijk:
            add(ln, "ERROR", "C2", f"单字母标识符 {text}（仅循环下标 i/j/k 合法）→ 换完整领域词",
                dedup=text)
            continue

        # C5：时刻语义提示
        if S_MS_RE.match(text):
            add(ln, "INFO", "C5",
                f"{text}：_ms 结尾，人工确认是时长还是时刻（时刻应 _until_ms/_deadline_ms，R8）",
                dedup=text)
        elif S_DEADLINE_RE.match(text):
            add(ln, "INFO", "C5", f"{text}：deadline 缺单位后缀（应 _deadline_ms，R8）", dedup=text)

    # ---- 逐行扫描：C3 函数名风格 / C4 static 前缀 ----
    for idx, line in enumerate(stripped.split("\n")):
        is_pp, start_depth = infos[idx]
        if is_pp or start_depth != 0:
            continue
        ln = idx + 1
        m = FUNC_DEF_RE.match(line)
        if m:
            name = m.group(1)
            if name in legacy or (generated and name.endswith(generated)):
                add(ln, "INFO", "C3", f"遗留或生成函数 {name}（触及时改名并同步调用方）", dedup=name)
            elif not any(name.startswith(p) for p in lex["exempt_prefixes"]):
                if name.isupper():
                    add(ln, "ERROR", "C3", f"函数名全大写 {name}（形似宏）→ snake_case", dedup=name)
                elif re.search(r"[A-Z]", name):
                    add(ln, "ERROR", "C3",
                        f"函数名非 snake_case：{name}（Pascal/camel 混入）→ 模块前缀 + snake_case",
                        dedup=name)
        m = STATIC_VAR_RE.match(line)
        if m:
            name = m.group(1)
            if not name.startswith("s_"):
                add(ln, "WARN", "C4",
                    f"static 变量 {name} 缺 s_ 前缀（R5 迁移项：改到本文件时顺手加）", dedup=name)

    result = sorted(findings.values(), key=lambda f: (f[0], f[2]))
    return result


def main():
    ap = argparse.ArgumentParser(description="C 代码命名检查（词表驱动，见 C命名规范_总览.md）")
    ap.add_argument("paths", nargs="+", help="代码目录或 .c/.h 文件")
    ap.add_argument("--strict", action="store_true", help="WARN 也计入退出码")
    args = ap.parse_args()

    lex = load_lexicon()
    files, skipped = collect_files(args.paths, lex)
    if not files:
        print("没有可检查的 .c/.h 文件（豁免文件除外）。")
        sys.exit(2)

    print("命名检查")
    print(f"词表：{LEXICON_PATH}")
    print(f"目标：{len(files)} 个文件（驱动风格豁免跳过 {len(skipped)} 个）")

    counts = {"ERROR": 0, "WARN": 0, "INFO": 0}
    for path in files:
        findings = check_file(path, lex)
        if not findings:
            continue
        print(f"\n{path}")
        for ln, level, code, msg, count in findings:
            counts[level] += count
            times = f"（×{count}）" if count > 1 else ""
            print(f"  {level:5s} L{ln:<4d} {code} {msg}{times}")

    print(f"\n汇总：ERROR {counts['ERROR']} / WARN {counts['WARN']} / INFO {counts['INFO']}"
          f"（检查 {len(files)} 文件，豁免 {len(skipped)} 文件）")
    bad = counts["ERROR"] + (counts["WARN"] if args.strict else 0)
    if bad:
        print("结果：未通过 —— ERROR 清零或走词表豁免（改 C命名规范_词表.json，不改脚本）")
        sys.exit(1)
    print("结果：通过")
    sys.exit(0)


if __name__ == "__main__":
    main()
