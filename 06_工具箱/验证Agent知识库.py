#!/usr/bin/env python3
"""Agent 知识库静态回归检查。

验证文档角色、检索边界、主档卡拆分和关键事实口径。外部多模型 A/B 不在本脚本范围内。
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def frontmatter(rel: str) -> dict[str, str]:
    text = read(rel)
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    data = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        match = re.match(r"^([^:#]+):\s*(.*)$", line)
        if match:
            data[match.group(1).strip()] = match.group(2).strip().strip("[]")
    return data


def main():
    checks = []

    def check(name, condition, detail=""):
        checks.append((name, bool(condition), detail))

    system_docs = [
        "90_系统/知识库契约.md",
        "90_系统/元数据规范.md",
        "90_系统/检索与任务路由.md",
        "90_系统/冲突裁决规则.md",
        "90_系统/维护与权限.md",
    ]
    check("治理文档齐全", all((ROOT / rel).exists() for rel in system_docs))

    agents_lines = len(read("AGENTS.md").splitlines())
    nav_lines = len(read("AI导航.md").splitlines())
    check("AGENTS 入口精简", agents_lines <= 100, f"{agents_lines} 行")
    check("AI导航 入口精简", nav_lines <= 80, f"{nav_lines} 行")

    modbus = read("01_项目/2026_Modbus边缘采集网关/Modbus边缘采集网关-主档卡.md")
    lora = read("01_项目/2027_低功耗LoRa无线采集节点/低功耗LoRa无线采集节点-主档卡.md")
    forbidden_headings = ["## 工程纪律", "## 阶段计划", "## 面试防御题", "## 弱点", "## 排坑记录", "## 架构冗余答辩"]
    check("主档卡无混合章节", not any(h in modbus or h in lora for h in forbidden_headings))
    check("Modbus 当前事实正确", "P0 已编译、上板并验收通过" in modbus and "P1–P3 尚未完成" in modbus)
    check("LoRa 功耗口径统一", "`<100uA`" in lora and "`<50uA` 是已修正的旧目标" in lora)
    check("LoRa 传感器阶段明确", "P0 计划使用 DHT11" in lora and "P1 换 SHT30/SHT20" in lora)
    check("LoRa 主档无个人方向外溢", "放弃学习 CAN" not in lora and "放弃 Linux" not in lora)

    modbus_rule = read("01_项目/2026_Modbus边缘采集网关/Modbus项目工程约束.md")
    lora_rule = read("01_项目/2027_低功耗LoRa无线采集节点/LoRa项目工程约束.md")
    check("项目纪律有作用域", "只约束 Modbus" in modbus_rule and "只约束低功耗 LoRa" in lora_rule)

    for rel in ["个人画像.md", "求职方向与一年学习规划.md", "嵌入式学习路线.md"]:
        fm = frontmatter(rel)
        check(f"个人文档隔离: {rel}", fm.get("适用范围") == "个人" and fm.get("检索策略") == "个人上下文")
    career = read("求职方向与一年学习规划.md")
    check("求职规划标注历史时效", "2026-11-30 校准" in career and "历史版本" in career)

    index_rows = [line for line in read("Agent索引.md").splitlines() if line.startswith("| [[")]
    check("Agent索引非空", len(index_rows) >= 80, f"{len(index_rows)} 篇")
    check("Agent索引无归档路径", all("`08_归档/" not in row for row in index_rows))
    check("Agent索引无收件箱路径", all("`00_收件箱/" not in row for row in index_rows))

    cmsis_files = [
        "02_知识库/01_单片机MCU/FreeRTOS/CMSIS-RTOS2函数速查表-STM32CubeMX版.md",
        "02_知识库/01_单片机MCU/FreeRTOS/CMSIS-RTOS2_内核与线程.md",
        "02_知识库/01_单片机MCU/FreeRTOS/CMSIS-RTOS2_同步与通信.md",
        "02_知识库/01_单片机MCU/FreeRTOS/CMSIS-RTOS2_API对照与常见坑.md",
    ]
    check("CMSIS 拆分文件齐全", all((ROOT / rel).exists() for rel in cmsis_files))
    fence = chr(96) * 3
    cmsis_fences = sum(read(rel).count(fence) for rel in cmsis_files)
    check("CMSIS 代码块完整保留", cmsis_fences == 36, f"{cmsis_fences} 个围栏")

    stm32_files = [
        "02_知识库/01_单片机MCU/STM32软硬件排查与底层补强.md",
        "02_知识库/01_单片机MCU/STM32_软件排查.md",
        "02_知识库/01_单片机MCU/STM32_硬件排查.md",
        "02_知识库/01_单片机MCU/STM32_底层补强.md",
    ]
    check("STM32 排查拆分文件齐全", all((ROOT / rel).exists() for rel in stm32_files))

    progress_active = list((ROOT / "02_知识库/01_单片机MCU/FreeRTOS").glob("FreeRTOS_学习进度_*.md"))
    progress_archive = list((ROOT / "08_归档/FreeRTOS学习进度").glob("*.md"))
    check("FreeRTOS 进度退出默认检索", not progress_active and len(progress_archive) == 4)
    check("CubeMX 来源已归档", (ROOT / "08_归档/ST官方参考资料/来源_STM32CubeMX版本发布说明.md").exists())
    check("校赛复盘已归档", (ROOT / "08_归档/2026校赛视觉小车/2026校赛_视觉小车.md").exists())

    failed = 0
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"（{detail}）" if detail else ""))
        failed += 0 if ok else 1
    print(f"\n共 {len(checks)} 项，通过 {len(checks) - failed} 项，失败 {failed} 项")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
