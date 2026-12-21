---
类型: 知识
状态: 归档
标签: [STM32, SPL, EXTI, TIM, 定时器, 中断, NVIC, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 基础实验例程 04-外部中断/06-定时器中断 源码 + 库内 HAL 中断笔记对照
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：EXTI 外部中断与定时器中断（SPL 差异，T4 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T4 定时器看门狗族产物，覆盖基础实验 **B4 外部中断 / B6 定时器中断**。
> 库内已有 [[STM32_定时器中断_Msp与中断链路]]（HAL 侧，讲 MspInit/回调/Start_IT 链路），**本卡只补 SPL 的中断配置与 ISR 组织差异**，不重复 HAL 那套「为什么 Init 不够」的结论。
> 公共层 `delay_us/ms`、NVIC 分组见 [[08_归档/人工智能大赛/基础卡_SYSTEM五模块与SPL工程模板_T3草案|基础卡_SYSTEM五模块与SPL工程模板_T3草案]]，本卡直接引用。
> **全部结论为源码静态阅读，未编译、未上板。**

材料源基路径（只读）：`H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\STM32基础实验资料\STM32基础实验例程\`，下称 `B/`。

## 1. 结论先行

1. **SPL 与 HAL 的中断组织方式根本不同**：SPL 把「时钟 + 外设配置 + 使能中断 + NVIC + 启动」全部塞进一个 `xxx_Init` 函数，且 **ISR 直接写在驱动 `.c` 里**（`EXTI3_IRQHandler` 在 `exti.c`，`TIM3_IRQHandler` 在 `timer.c`），不经过 HAL 的 `IRQHandler → 回调` 分发层。
2. 库内 canonical 强调的「HAL 缺 `Start_IT` 三步才触发」在 SPL 里**不存在**：SPL 用 `TIM_ITConfig(TIM_IT_Update)` 一步使能 DIER，`TIM_Cmd(ENABLE)` 一步启动 CEN，没有 MspInit 层。
3. B4 外部中断：KEY1=PC3→EXTI_Line3（`EXTI3_IRQn`）、KEY2=PC13→EXTI_Line13（`EXTI15_10_IRQn`），**上升沿触发**（因按键是下拉输入，按下跳高）。
4. B6 定时器中断：TIM3 `(arr=4999, psc=7199)` → 10kHz 计数、**500ms 周期**，更新中断翻转 LED1。
5. 发现 1 处实践坑：B4 的 ISR 内用 `delay_ms(10)` 做消抖（`exti.c:50/62`），属中断里长延时的反模式，仅演示可用。

## 2. 职责

- **EXTI 驱动**：把 KEY1/KEY2 从轮询升级为外部中断触发，按键触发后翻转蜂鸣器/LED。
- **定时器驱动**：用 TIM3 更新中断产生 500ms 周期事件，中断里翻转 LED1。

## 3. 引脚

| 信号 | 引脚 | 中断线/通道 | 触发边沿 | 证据 |
| --- | --- | --- | --- | --- |
| KEY1 | PC3 | EXTI_Line3 → `EXTI3_IRQn` | 上升沿（下拉输入按下跳高） | `B/04-外部中断实验/HARDWARE/EXTI/exti.c:19-25` |
| KEY2 | PC13 | EXTI_Line13 → `EXTI15_10_IRQn` | 上升沿 | `exti.c:34-37` |
| LED1 | PE13 | 无（中断里翻转） | — | `B/06-定时器中断实验/HARDWARE/TIMER/timer.c:33` |

> 注意 EXTI_Line13 的 ISR 是 **`EXTI15_10_IRQHandler`**（EXTI10~15 共享同一通道），非 `EXTI13_IRQHandler`。

## 4. 初始化序列（SPL 中断完整链路）

### 4.1 EXTI（`exti.c:9-44`）

```c
KEY_Init();                                        // 先配 PC3/PC13 为下拉输入
RCC_APB2PeriphClockCmd(RCC_APB2Periph_AFIO, ENABLE); // EXTI 必须使能 AFIO 时钟
GPIO_EXTILineConfig(GPIO_PortSourceGPIOC, GPIO_PinSource3); // 映射 PC3 → EXTI3
EXTI_InitTypeStru.EXTI_Line    = EXTI_Line3;
EXTI_InitTypeStru.EXTI_Mode    = EXTI_Mode_Interrupt;
EXTI_InitTypeStru.EXTI_Trigger = EXTI_Trigger_Rising;   // 上升沿
EXTI_Init(&EXTI_InitTypeStru);
NVIC_InitTypeStru.NVIC_IRQChannel = EXTI3_IRQn;
... 抢占优先级 2、响应优先级 3 ...
NVIC_Init(&NVIC_InitTypeStru);
// PC13 同理：GPIO_EXTILineConfig(...,PinSource13)、EXTI_Line13、EXTI15_10_IRQn
```

### 4.2 TIM 定时中断（`timer.c:5-27`）

```c
RCC_APB1PeriphClockCmd(RCC_APB1Periph_TIM3, ENABLE); // TIM3 在 APB1
TIM_TimeBaseInitStru.TIM_Period    = arr;   // 4999
TIM_TimeBaseInitStru.TIM_Prescaler = psc;   // 7199
TIM_TimeBaseInitStru.TIM_CounterMode = TIM_CounterMode_Up;
TIM_TimeBaseInit(TIM3, &TIM_TimeBaseInitStru);
TIM_ITConfig(TIM3, TIM_IT_Update, ENABLE);   // 使能更新中断（对应 HAL 缺的 DIER）
NVIC_Init... TIM3_IRQn, 抢占 0、响应 2 ...
TIM_Cmd(TIM3, ENABLE);                        // 启动计数（对应 HAL 缺的 CEN）
```

周期：`72MHz / (7199+1) = 10kHz`，`(4999+1) / 10kHz = 500ms`。

## 5. 对外 API

| 函数 | 签名 | 作用 | 证据 |
| --- | --- | --- | --- |
| `EXTIX_Init()` | `void` | 配 KEY1/KEY2 的外部中断 + NVIC | `exti.c:9` |
| `EXTI3_IRQHandler()` | `void` | KEY1 中断：消抖后翻转蜂鸣器 | `exti.c:48` |
| `EXTI15_10_IRQHandler()` | `void` | KEY2 中断：消抖后翻转 LED1/2 | `exti.c:60` |
| `TIMER3_Init(arr,psc)` | `void` | 配 TIM3 更新中断 + NVIC + 启动 | `timer.c:5` |
| `TIM3_IRQHandler()` | `void` | 更新中断：翻转 LED1 | `timer.c:29` |

## 6. 调用链

- **B4**（`B/04-外部中断实验/USER/main.c:11-19`）：`delay_init()` → `LED_Init()` → `KEY_Init()` → `BEEP_Init()` → `EXTIX_Init()` → 主循环空转（事件全在 ISR）。
- **B6**（`B/06-定时器中断实验/USER/main.c:8-18`）：`NVIC_PriorityGroupConfig(Group_2)` → `LED_Init()` → `delay_init()` → `TIMER3_Init(4999,7199)` → 主循环用 `delay_ms(200)` 翻转 LED3 作对照。

> 注意：`stm32f10x_it.c` 在本套实验里**只保留异常入口**（NMI/HardFault/SysTick 等空壳，见 `B/04.../USER/stm32f10x_it.c:47-137`），**外设 ISR 一律写在驱动 .c**。这与 HAL（ISR 集中在 it.c 调 `HAL_xxx_IRQHandler`）完全不同。

## 7. 中断与 DMA

| 项 | B4 EXTI | B6 TIM3 | 备注 |
| --- | --- | --- | --- |
| 中断源 | EXTI_Line3 / Line13 | TIM_IT_Update | 上升沿 / 更新事件 |
| NVIC 通道 | EXTI3_IRQn / EXTI15_10_IRQn | TIM3_IRQn | 抢占/响应优先级见 §4 |
| 清标志 | `EXTI_ClearITPendingBit(Line)` | `TIM_ClearITPendingBit(TIM_IT_Update)` | 手写，无 HAL 代清 |
| DMA | 无 | 无 | — |

## 8. 已知坑

1. **EXIT13 用 `EXTI15_10_IRQHandler`**：STM32 的 EXTI10~15 共用一个中断通道，KEY2(PC13) 的中断函数名必须是 `EXTI15_10_IRQHandler`，不是 `EXTI13_IRQHandler`（后者不存在，写了不触发）。
2. **EXTI 忘开 AFIO 时钟**：`GPIO_EXTILineConfig` 前必须 `RCC_APB2PeriphClockCmd(RCC_APB2Periph_AFIO, ENABLE)`（`exti.c:16`），否则 GPIO→EXTI 映射不生效。
3. **中断里 `delay_ms` 消抖是反模式**（`exti.c:50/62`）：`delay_ms` 是 SysTick 轮询忙等，在 ISR 里长延时既阻塞同优先级/低优先级中断，又易因优先级抢占死锁。仅演示可用，生产应改为定时器消抖或状态机。
4. **触发边沿与输入极性强相关**：因 KEY 配了下拉输入（按下跳高），EXTI 才用 `EXTI_Trigger_Rising`；若换成库内 canonical 的上拉输入，必须改 `EXTI_Trigger_Falling`。
5. **SPL 定时器无「Start_IT 两步」概念**：库内 HAL 笔记强调的「不调 `HAL_TIM_Base_Start_IT` 就不触发」是 HAL 特有；SPL 用 `TIM_ITConfig` + `TIM_Cmd` 一次配完，照搬 HAL 思路会重复使能。

## 9. 可复用边界

- 可复用范式：SPL 的「**使能 AFIO/外设时钟 → 结构体 → ITConfig/Cmd → NVIC**」完整中断链路，是 T5–T7 各无线/通信模块中断的基础写法。
- ISR 直接写在驱动 `.c` 的组织方式，全库 SPL 例程统一（非 it.c），迁移时注意别与 HAL 的 it.c 习惯混淆。
- 库内 canonical [[STM32_定时器中断_Msp与中断链路]] 的「业务代码只应出现在回调里」「NVIC 使能在 MspInit」等结论**仅适用于 HAL**，本卡 SPL 体系不适用，两者并列不互相覆盖。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| EXTI 初始化 + AFIO 时钟 | `B/04-外部中断实验/HARDWARE/EXTI/exti.c:9-44` |
| KEY1/KEY2 中断服务 | `exti.c:48-69` |
| 中断里 delay 消抖 | `exti.c:50/62` |
| TIM3 定时中断初始化 | `B/06-定时器中断实验/HARDWARE/TIMER/timer.c:5-27` |
| TIM3 ISR | `timer.c:29-36` |
| it.c 仅异常空壳 | `B/04-外部中断实验/USER/stm32f10x_it.c:47-137` |
| main 启动顺序 | `B/04.../USER/main.c:11-19`、`B/06.../USER/main.c:8-18` |

## 11. 验证边界

- 500ms 周期、上升沿触发、NVIC 优先级均为源码静态推断，**未上板**；EXTI10~15 共享通道行为未实测。
- `stm32f10x_it.c` 是否在个别工程被改写为包含外设 ISR 未全量比对（本卡按 B4/B6 样本判定为「外设 ISR 写在驱动 .c」）。
