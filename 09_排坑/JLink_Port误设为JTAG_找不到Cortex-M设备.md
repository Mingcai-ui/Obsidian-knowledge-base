---
类型: 排坑
状态: 已完成
标签: [jlink, JTAG, SWD, stm32, 调试]
创建: 2026-11-23
适用范围: 主题:JLink
文档角色: 知识
检索策略: 默认
最后核验: 未核验
---

# J-Link Port 误设为 JTAG → 找不到 Cortex-M 设备

## 现象
Keil µVision 用 J-Link ARM-OB STM32 烧录 STM32F103C8T6（标准库工程），点下载后弹两个窗：
1. `JLink - Cortex-M Error: No Cortex-M Device found in JTAG chain. Please check the JTAG cable and the connected devices.`
2. `Error: Flash Download failed - Target DLL has been cancelled`

两窗是因果链：第 1 个是根因，点"确定"后 Keil 才弹第 2 个（DLL 被取消）。

## 原因
J-Link 配置里 **Port = JTAG**。JTAG 是 5 线接口（TCK/TMS/TDI/TDO/nRST），而这块板实际只引出 **SWD 两线（SWDIO/SWCLK）**。协议对不上，J-Link 扫 JTAG 链自然扫不到设备。

一开始怀疑 Java 冲突——这是误判。Java（JVM）不占用 J-Link 的 USB 调试通道，与本错误无关。

## 解决
J-Link 配置对话框（Options for Target → Debug → Settings）：
- Port: JTAG → **SW**
- Max: 5 MHz
- Connect: Normal；Reset: Normal；勾选 Reset after Connect

改完 SW Device 框识别出 `0x1BA01477  ARM CoreSight SW-DP`，State: ready，烧录成功。

## 来源
- 现象与解决：用户实测截图（2026-11-23）
- Java 无关的判断：通用经验
- 工程保存的调试器配置：`Project.uvoptx:117,122-123`（ST-LINKIII / SW-DP）

## 未确认
无（改 SW 后识别到 SW-DP 且烧录成功，链路已验证）。
