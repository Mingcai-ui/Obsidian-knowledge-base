---
类型: 知识
状态: 归档
标签: [STM32, SPL, IWDG, WWDG, 看门狗, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 基础实验例程 09-IWDG/10-WWDG 源码
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：独立看门狗与窗口看门狗（T4 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T4 定时器看门狗族产物，覆盖基础实验 **B9 IWDG 独立看门狗 / B10 WWDG 窗口看门狗**。
> 库内无看门狗笔记，本卡为新增。公共层 `delay_us/ms`、位带宏见 [[08_归档/人工智能大赛/基础卡_SYSTEM五模块与SPL工程模板_T3草案|基础卡_SYSTEM五模块与SPL工程模板_T3草案]]。
> **全部结论为源码静态阅读，未编译、未上板。**

材料源基路径（只读）：`H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\STM32基础实验资料\STM32基础实验例程\`，下称 `B/`。

## 1. 结论先行

1. **两种看门狗机制不同**：IWDG 用**独立 LSI 时钟**（系统崩溃也能复位、一旦开启无法软件关闭），WWDG 用**主时钟 PCLK1** 且带**窗口**（喂狗时机必须在窗口内，过早也会复位）。
2. B9 IWDG 参数 `(prer=4, rlr=625)` → LSI 40kHz / 64 = 625Hz，625 拍 = **约 1s 超时**（LSI 精度低，实际 30~60kHz，超时时间有偏差）。
3. B10 WWDG 参数 `(tr=0x7F, wr=0x5F, 8 分频)` → 约 **58ms 超时周期**，其中前约 29ms 为「禁止喂狗窗口」（计数器 > 0x5F 时喂狗会复位）；用更新中断在安全区间自动喂狗。
4. 本卡发现 1 处注释错误：B10 `spi.c` 无关，但 WWDG 头文件注释 tr/wr 范围「0x7F~0x40」与库 `WWDG_SetWindowValue` 语义一致，无误；真正的注意点是**喂狗时机**。

## 2. 职责

- **IWDG 驱动**：独立看门狗，程序跑飞（不喂狗）约 1s 后复位 MCU，演示按键喂狗。
- **WWDG 驱动**：窗口看门狗，只在「计数降到窗口值之后、复位之前」允许喂狗，演示提前中断喂狗 + LED 指示。

## 3. 引脚

- IWDG：无外部引脚（内部 LSI）。
- WWDG：无外部引脚（内部 PCLK1）。中断 `WWDG_IRQn`，抢占优先级 1、响应优先级 1（`wwdg.c:21-22`）。
- 演示用 LED3（PE13 组内）作上电/运行指示。

## 4. 初始化序列

### 4.1 IWDG（`iwdg.c:3-14`）

```c
void IWDG_Init(u8 prer, u16 rlr)
{
    IWDG_WriteAccessCmd(IWDG_WriteAccess_Enable);  // 解锁写 PR/RLR（必须先做）
    IWDG_SetPrescaler(prer);                       // prer=4 → 64 分频
    IWDG_SetReload(rlr);                           // rlr=625
    IWDG_ReloadCounter();                          // 喂一次，装载初值
    IWDG_Enable();                                 // 启动后无法软件关闭
}
```

超时计算：`LSI≈40kHz / 64 = 625Hz`，`625 / 625 = 1s`。

### 4.2 WWDG（`wwdg.c:7-24`）

```c
void WWDG_Init(u8 tr, u8 wr, u32 prer)
{
    WWDG_CNT = tr;                              // 保存 tr 用于中断里重装
    RCC_APB1PeriphClockCmd(RCC_APB1Periph_WWDG, ENABLE);
    WWDG_SetPrescaler(prer);                    // 8 分频
    WWDG_SetWindowValue(wr);                    // 窗口值 wr=0x5F
    WWDG_Enable(tr);                            // 计数初值 tr=0x7F
    WWDG_ClearFlag();                           // 清提前唤醒标志
    WWDG_EnableIT();                            // 使能提前唤醒中断（EWI）
    NVIC_Init... WWDG_IRQn, 抢占 1、响应 1 ...
}
```

超时计算：`PCLK1=36MHz / 4096 / 8 ≈ 1098.6Hz`，计数 `0x7F→0x3F` 共 64 拍 ≈ **58ms**；窗口 `0x5F` 之上（前 32 拍 ≈ 29ms）喂狗会复位。

## 5. 对外 API

| 函数 | 签名 | 作用 | 证据 |
| --- | --- | --- | --- |
| `IWDG_Init(prer,rlr)` | `void` | 配置并启动独立看门狗 | `iwdg.c:3` |
| `IWDG_ReloadCounter()` | 库函数 | 喂狗（重装计数器） | `B/09-IWDG实验/USER/main.c:26` |
| `WWDG_Init(tr,wr,prer)` | `void` | 配置窗口看门狗 + 提前中断 | `wwdg.c:7` |
| `WWDG_IRQHandler()` | `void` | 提前唤醒中断：重装计数 + 翻转 LED1 | `wwdg.c:27` |

## 6. 调用链

- **B9**（`B/09-IWDG实验/USER/main.c:21-27`）：初始化后 `delay_ms(200)` 点灯 → `IWDG_Init(4,625)` → 主循环 `if(KEY_Scan(0)==KEY1_PRES) IWDG_ReloadCounter()`。不按 KEY1 则约 1s 后复位。
- **B10**（`B/10-WWDG实验/USER/main.c:13-18`）：`WWDG_Init(0x7F,0x5F,8分频)` → 主循环只置 `LED3=1`。喂狗动作**全在 `WWDG_IRQHandler`**（计数降到窗口安全区自动重装），主循环不喂狗。

## 7. 中断与 DMA

| 项 | B9 IWDG | B10 WWDG |
| --- | --- | --- |
| 中断 | 无（复位机制，非中断喂狗） | `WWDG_IRQn` 提前唤醒中断 EWI |
| 喂狗方式 | 主循环按键触发 `IWDG_ReloadCounter` | 中断里 `WWDG_SetCounter(WWDG_CNT)` |
| 清标志 | 无 | `WWDG_ClearFlag()`（`wwdg.c:30`） |
| DMA | 无 | 无 |

## 8. 已知坑

1. **IWDG 一旦启动不可软件关闭**：`IWDG_Enable()` 后只能靠复位/断电停，调试时若 1s 内不喂狗会反复复位，接 SWD 调试易被复位打断。
2. **IWDG 用 LSI 时钟精度差**：LSI 标称 40kHz，实际 30~60kHz 漂移，`IWDG_Init(4,625)` 的「1s」只是标称值，实际超时可能明显偏差，不能当精确计时用。
3. **写 IWDG 前必须解锁**：`IWDG_WriteAccessCmd(Enable)` 后才能 `SetPrescaler/SetReload`，漏掉会写不进去（库内部有写保护）。
4. **WWDG 喂狗有「过早复位」陷阱**：必须在计数降到窗口值（0x5F）**之后**喂狗，太早（计数器还 > 0x5F）喂狗会立即复位。这是 WWDG 区别于 IWDG 的核心，理解「窗口」两字即此意。
5. **WWDG 提前中断喂狗时机**：`WWDG_IRQHandler` 用 `WWDG_SetCounter(WWDG_CNT)` 重装后必须 `WWDG_ClearFlag()`，否则中断标志不清会反复进中断。
6. **tr 范围**：WWDG 计数器是 7 位（T[6:0]），`tr` 只能取 `0x7F~0x40`，`wr` 须小于 `tr`（`wwdg.h:5-7` 注释），越界配置行为未定义。

## 9. 可复用边界

- 可复用：IWDG/WWDG 两套「配置 → 使能 → 喂狗」范式，可直接并入任何 SPL 裸机工程做异常恢复。
- 场景选择：**IWDG** 适合「防程序跑死/主时钟失效」（独立时钟，能兜底系统时钟故障）；**WWDG** 适合「精确超时 + 强制喂狗节奏」的场景（有窗口约束和提前中断）。
- 竞赛板另有**硬件看门狗 TPL5010**（PA8 喂狗，见 [[08_归档/人工智能大赛/事实卡_比赛节点板引脚与模块_T2草案|事实卡_比赛节点板引脚与模块_T2草案]] §4），与芯片内 IWDG/WWDG 是两层独立机制，不混用。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| IWDG 初始化序列 | `B/09-IWDG实验/HARDWARE/IWDG/iwdg.c:3-14` |
| IWDG 按键喂狗 | `B/09-IWDG实验/USER/main.c:21-27` |
| WWDG 初始化 + 中断使能 | `B/10-WWDG实验/HARDWARE/WWDG/wwdg.c:7-24` |
| WWDG 中断喂狗 | `wwdg.c:27-32` |
| WWDG 参数范围注释 | `B/10-WWDG实验/HARDWARE/WWDG/wwdg.h:5-7` |
| WWDG 主循环不喂狗 | `B/10-WWDG实验/USER/main.c:15-18` |

## 11. 验证边界

- 1s / 58ms 超时、LSI 精度、窗口禁止区、提前中断喂狗均为源码静态推断 + 手册公式计算，**未上板**。实际复位时间未用示波器/实测验证。
- LSI 标称 40kHz、WWDG 时钟链 PCLK1/4096/8 为数据手册公式，未实测。
