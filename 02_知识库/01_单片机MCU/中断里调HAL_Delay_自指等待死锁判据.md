---
类型: 知识
状态: 已完成
标签: [stm32, 中断, HAL, systick, 死锁, 优先级]
创建: 2026-11-16
适用范围: 主题:01_单片机MCU
文档角色: 知识
检索策略: 默认
最后核验: 未核验
---

# 中断里调 HAL_Delay：自指等待死锁判据

> 来源：2026-11-13/11-14 Modbus_RS485_PC 框架层自测与讲解（HAL 机制为库源码语义；死锁排布分析基于本工程 SysTick_Handler）。
> 原始记录：[[详档_Modbus工程重构与C机制#static、HAL_Delay 与临界区]]、[[详档_Modbus工程重构与C机制#M1/M2 frame 层行为不变量]]（均已归档）

## 1. 不是「慢」，是自指等待

`HAL_Delay()` 内部是 `while (HAL_GetTick() - tickstart < Delay) {}`，等的是 `uwTick` 递增；`uwTick` 只在 `HAL_IncTick()` 里 +1，而 `HAL_IncTick()` 由 SysTick 中断调用。

在 SysTick 中断里（如本工程的 `tick_handle()` 回调链）调 `HAL_Delay`，等的是一个**只会在自己返回之后才推进**的计数器；SysTick 同优先级又不能抢占自己——**没有出口，整机死锁**。表象：LED 卡死、串口无响应、只能复位。

## 2. 判据：优先级，而不是「在中断里」

两种排布都死锁，但理由不同：

| SysTick_Handler 排布 | 在等什么 |
|---|---|
| `tick_handle(); HAL_IncTick();` | 等自己这次中断还没执行的 `HAL_IncTick` |
| `HAL_IncTick(); tick_handle();` | `tickstart` 已是 +1 后的值，要等**下一次** SysTick 中断 |

本质同一：**在中断里等一个只能由中断推进的计数器**。真正的判据：

> **调用者优先级 ≥ SysTick 优先级（数值上 ≤）即死锁。**

推论：

| 调用位置 | 结果 |
|---|---|
| USART 中断（优先级低于 SysTick）里调 `HAL_Delay` | 不死锁（SysTick 可抢占），但拖长中断，仍是坏实践 |
| 主循环里调 | 完全正常 |
| SysTick 回调（`tick_handle`）里调 | 死锁 |

## 3. 认知价值

判断「能不能在中断里调某函数」，不能只看「它在中断里」，要看**它等待的资源由谁推进**——若推进者就是当前中断自身（或同优先级不可抢占者），必死。

结论能记，判据才能迁移：只记「tick_handle 里不能 HAL_Delay」，换成 USART 中断场景就会套错。

## 相关

- [[C_跨中断共享变量_volatile_static与标志位三问]]
- [[临界区与时序保护区_关中断的时长代价]]
- [[STM32_定时器中断_Msp与中断链路]]
- [[C函数指针_注册表模式与声明陷阱]]（tick 注册表的回调运行在 SysTick 里）
