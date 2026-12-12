#!/usr/bin/env python3
"""Agent 知识库静态回归检查。

验证文档角色、检索边界、主档卡拆分和关键事实口径。外部多模型 A/B 不在本脚本范围内。
"""

from __future__ import annotations

import re
from datetime import date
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


def valid_iso_date(value: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def current_fact_date(text: str) -> str:
    match = re.search(r"^## 当前事实（截至 (\d{4}-\d{2}-\d{2})）\s*$", text, re.MULTILINE)
    return match.group(1) if match else ""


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
    lora_rel = "02_知识库/01_单片机MCU/2027_低功耗LoRa无线采集节点/低功耗LoRa无线采集节点-主档卡.md"
    lora = read(lora_rel)
    forbidden_headings = ["## 工程纪律", "## 阶段计划", "## 面试防御题", "## 弱点", "## 排坑记录", "## 架构冗余答辩"]
    check("主档卡无混合章节", not any(h in modbus or h in lora for h in forbidden_headings))
    modbus_p0_done = "P0 已编译、上板并验收通过" in modbus
    modbus_pending = bool(re.search(r"P1[–—-]P\d+ 尚未完成", modbus))
    check("Modbus 当前事实与阶段范围一致", modbus_p0_done and modbus_pending)
    check("LoRa 功耗口径统一", "`<100uA`" in lora and "`<50uA` 是已修正的旧目标" in lora)
    check("LoRa 传感器阶段明确", "P0 计划使用 DHT11" in lora and "P1 换 SHT30/SHT20" in lora)
    check("LoRa 主档无个人方向外溢", "放弃学习 CAN" not in lora and "放弃 Linux" not in lora)

    modbus_rule = read("01_项目/2026_Modbus边缘采集网关/Modbus项目工程约束.md")
    lora_rule = read("02_知识库/01_单片机MCU/2027_低功耗LoRa无线采集节点/LoRa项目工程约束.md")
    check("项目纪律有作用域", "只约束 Modbus" in modbus_rule and "只约束低功耗 LoRa" in lora_rule)

    for rel in ["个人画像.md", "求职方向与一年学习规划.md", "嵌入式学习路线.md"]:
        fm = frontmatter(rel)
        check(f"个人文档隔离: {rel}", fm.get("适用范围") == "个人" and fm.get("检索策略") == "个人上下文")
        check(f"个人文档事实截止: {rel}", valid_iso_date(fm.get("事实截止", "")))
    modbus_rel = "01_项目/2026_Modbus边缘采集网关/Modbus边缘采集网关-主档卡.md"
    for label, rel, text in (("Modbus", modbus_rel, modbus), ("LoRa", lora_rel, lora)):
        fact_date = frontmatter(rel).get("事实截止", "")
        heading_date = current_fact_date(text)
        check(f"{label} 主档事实日期一致", valid_iso_date(fact_date) and fact_date == heading_date,
              f"frontmatter={fact_date or '缺失'}，正文={heading_date or '缺失'}")
    career = read("求职方向与一年学习规划.md")
    check("求职规划标注当前时效", bool(re.search(r"\d{4}-\d{2}-\d{2} 校准", career)) and "2027 秋招" in career)
    check("求职规划不冒充项目事实", "当前不能把 MQTT 上云、离线缓存或 LoRa 写成已完成" in career)
    profile = read("个人画像.md")
    route = read("嵌入式学习路线.md")
    check("学业状态已校准", "学分已修满" in profile and "GPA 与 2026-10-16 快照相比没有变化" in profile)
    check("Git 推送失败已记录", "尝试推送失败" in profile and "尝试推送失败" in route)
    check("FreeRTOS 改为项目制学习", "项目实际引入 FreeRTOS" in profile and "项目实际引入时" in route)
    check("CAN/Linux 非长期方向", "CAN 和 Linux 不作为长期学习方向" in route and "不作为长期学习方向" in career)

    index_rows = [line for line in read("Agent索引.md").splitlines() if line.startswith("| [[")]
    check("Agent索引非空", len(index_rows) >= 80, f"{len(index_rows)} 篇")
    check("Agent索引无归档路径", all("`08_归档/" not in row for row in index_rows))
    check("Agent索引无收件箱路径", all("`00_收件箱/" not in row for row in index_rows))
    index_paths = [match.group(1) for row in index_rows if (match := re.search(r"`([^`]+\.md)`", row))]
    check("Agent索引路径全部存在", bool(index_paths) and all((ROOT / rel).exists() for rel in index_paths), f"{len(index_paths)} 个路径")
    check("LoRa 索引使用新路径", lora_rel in index_paths)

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

    oled_active = read("02_知识库/01_单片机MCU/OLED显示_软件I2C驱动.md")
    oled_archive = read("08_归档/可移植模块代码/OLED/OLED_介绍.md")
    oled_pitfall = read("09_排坑/OLED阻塞刷新_主循环钉死致串口批量丢帧.md")
    check("OLED 软件 I2C 场景边界", "软件 I2C" in oled_active and "不适用" in oled_active)
    check("OLED 归档复用边界", "复用边界（先读）" in oled_archive and "软件 I2C" in oled_archive)
    check("OLED 硬件 I2C 数据不外溢", "只适用于本文的硬件 I2C" in oled_pitfall)

    p0_plan = read("08_归档/Modbus项目详情/详档_主站P0执行计划.md")
    check("P0 五步总览完整", "## 五步总览" in p0_plan and "| 0 |" in p0_plan and "| 4 |" in p0_plan and "可推迟到 P1" in p0_plan)
    ore = read("09_排坑/DHT11采样关中断_串口ORE偶发丢帧.md")
    check("ORE 机制表述准确", "RXNE" in ore and "覆盖数据寄存器" in ore and "很容易撞上" in ore)

    agents = read("AGENTS.md")
    check("引用存在性规则入入口", "不得虚构外层指令" in agents and "非历史任务不得读取归档补证" in agents)

    # 2026-12-10 任务闭环与记忆分层：只新增断言，不改变既有 40 项检查。
    loop_rel = "90_系统/协作规范_任务闭环.md"
    memory_rel = "90_系统/记忆与收尾规则.md"
    spec_template_rel = "07_模板/模板_任务规格.md"
    check("任务闭环与记忆规则齐全", all((ROOT / rel).exists() for rel in (loop_rel, memory_rel)))
    check("Spec 模板存在", (ROOT / spec_template_rel).exists())

    loop = read(loop_rel)
    memory = read(memory_rel)
    routing = read("90_系统/检索与任务路由.md")
    contract = read("90_系统/知识库契约.md")
    metadata = read("90_系统/元数据规范.md")
    permissions = read("90_系统/维护与权限.md")
    collaboration = read("90_系统/人机协作规范.md")
    nav = read("AI导航.md")

    check("AGENTS 接入四模式与闭环入口",
          all(term in agents for term in ("Ask", "Plan", "Execute", "Review", "[[协作规范_任务闭环]]", "[[记忆与收尾规则]]")))
    check("AI导航登记闭环与记忆规则",
          "[[协作规范_任务闭环]]" in nav and "[[记忆与收尾规则]]" in nav)
    check("协作总入口连接任务闭环", "[[协作规范_任务闭环]]" in collaboration)
    check("任务闭环包含五闸门和续做边界",
          all(term in loop for term in ("G0", "G1", "G2", "G3", "G4", "用户明确续做", "不得通过扫描全部历史日记")))
    check("Spec 批准不等于代码授权",
          "批准 Spec 不等于批准修改代码" in agents
          and "不自动构成代码修改授权" in contract
          and "也不因写入 Spec 而获得代码、Git、删除或推送授权" in permissions)
    check("活动 Spec 读取例外一致",
          "活动任务 Spec 是收件箱的读取例外" in contract
          and "唯一例外是用户明确续做" in routing
          and "只有用户明确续做" in metadata)
    check("Spec 生命周期与权威文档边界明确",
          "### 3.1 活动 Spec 生命周期" in permissions
          and "不替代主档卡、执行路线、项目待办或维护记录" in permissions)
    check("记忆分层覆盖项目/个人/日志/全局/Qoder",
          all(term in memory for term in ("项目当前事实", "个人能力与学习", "会话工作日志", "WorkBuddy 全局记忆", "Qoder 主题记忆")))
    check("日记仅作线索且不自动同步 Qoder",
          "日记、摘要和 AI 生成的记忆只作检索线索" in memory
          and "不自动复制为 WorkBuddy 全局记忆，也不做双向同步" in memory)
    check("FreeRTOS 旧进度路径不再作为现行硬编码",
          "FreeRTOS_学习进度_2026-10-23.md" not in agents + routing + collaboration
          and "不得虚构该路径" in memory
          and "08_归档/FreeRTOS学习进度/" in memory)

    spec_text = read(spec_template_rel)
    spec_sections = ("目标与非目标", "事实基线与证据", "授权边界", "任务拆解与依赖",
                     "验收标准", "验证计划与记录", "收尾与去向", "批准记录")
    check("Spec 模板必备字段完整", all(section in spec_text for section in spec_sections))

    regression = read("06_工具箱/Agent回归测试.md")
    check("H01-H06 语义回归场景已登记", all(f"H{number:02d}" in regression for number in range(1, 7)))

    failed = 0
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"（{detail}）" if detail else ""))
        failed += 0 if ok else 1
    print(f"\n共 {len(checks)} 项，通过 {len(checks) - failed} 项，失败 {failed} 项")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
