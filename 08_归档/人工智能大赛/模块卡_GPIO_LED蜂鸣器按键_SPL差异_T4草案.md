---
类型: 知识
状态: 归档
标签: [STM32, SPL, GPIO, LED, 蜂鸣器, 按键, 位带操作, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 基础实验例程 01-LED/02-蜂鸣器/03-按键 源码 + 库内 HAL 笔记对照
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：GPIO 输出与按键（SPL 差异，T4 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T4 GPIO 族产物，覆盖基础实验 **B1 LED 流水灯 / B2 蜂鸣器 / B3 按键输入**。
> 库内已有 [[STM32_GPIO输出_LED与蜂鸣器]]（HAL 非阻塞驱动模式）与 [[STM32_按键消抖_状态机]]（HAL 三态状态机），**本卡只补 SPL 实现差异与竞赛板引脚事实，不重复 canonical 的原理/设计**。
> 公共层 `delay_us/ms`、位带宏、`sys.h` 已见 [[08_归档/人工智能大赛/基础卡_SYSTEM五模块与SPL工程模板_T3草案|基础卡_SYSTEM五模块与SPL工程模板_T3草案]]，本卡直接引用。
> **全部结论为源码静态阅读，未编译、未上板。**

材料源基路径（只读）：`H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\STM32基础实验资料\STM32基础实验例程\`，下称 `B/`。

## 1. 结论先行

1. 三实验均用 **SPL 手写结构体** + **位带操作**读写引脚，与库内 HAL 笔记是两套体系，但「低电平点亮 LED」「软件消抖」等原理不变。
2. 引脚事实（本基础实验板）：**LED1/2/3 = PE13/14/15（低电平亮）**；**蜂鸣器 = PC9（高电平响）**；**按键 KEY1/KEY2 = PC3/PC13（下拉输入，按下为高电平）**。
3. 与库内 canonical 的实质差异有三处：**时钟使能方式**、**位带写脚 vs HAL_GPIO_WritePin**、**按键消抖从「三态状态机 + 非阻塞」退化为「阻塞 delay_ms(10)」且输入极性与上拉相反**。
4. 发现 1 处跨实验冲突：基础实验蜂鸣器用 **PC9**（与原理图一致），而平台实验 `beep.h` 用 **PB9**（即事实卡 K1 冲突），本卡只登记不裁决。

## 2. 职责

- **LED 驱动**：点亮/熄灭三颗灯（黄/绿/红），提供位带宏 `LED1~LED3` 供业务直接赋值。
- **蜂鸣器驱动**：鸣响/静音，提供位带宏 `BEEP`。
- **按键驱动**：轮询扫描两个独立按键，返回按键编码，内部做阻塞式软件消抖，支持连按模式。

## 3. 引脚

| 设备 | 端口脚 | 模式 | 有效电平 | 证据 |
| --- | --- | --- | --- | --- |
| LED1（黄） | PE13 | 推挽输出 | 低亮（`LED1=0`） | `B/01-LED实验/HARDWARE/LED/led.h:5`、`led.c:13` |
| LED2（翠绿） | PE14 | 推挽输出 | 低亮 | `led.h:6`、`led.c:14` |
| LED3（红） | PE15 | 推挽输出 | 低亮 | `led.h:7`、`led.c:15` |
| 蜂鸣器 BEEP | PC9 | 推挽输出 | 高响（`BEEP=1`） | `B/02-蜂鸣器实验/HARDWARE/BEEP/beep.h:5`、`beep.c:10/14` |
| KEY1 | PC3 | 下拉输入 IPD | 按下高（`KEY1==1`） | `B/03-按键控制实验/HARDWARE/KEY/key.h:5`、`key.c:12-13` |
| KEY2 | PC13 | 下拉输入 IPD | 按下高 | `key.h:6`、`key.c:12-13` |

> 与库内 canonical 的引脚不同（库内 LED=PA0/PA1、蜂鸣器=PA2、按键=PA3/PA4），属不同板，勿混用。

## 4. 初始化序列

SPL 三步：**使能时钟 → 填 `GPIO_InitTypeDef` → `GPIO_Init`**，与 HAL 的 CubeMX 生成 `MX_GPIO_Init` 是两套。

```c
// LED（led.c:4-16）
RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOE, ENABLE);   // 先使能 GPIOE 时钟
GPIO_InitTypeStr.GPIO_Mode  = GPIO_Mode_Out_PP;          // 推挽输出
GPIO_InitTypeStr.GPIO_Pin   = GPIO_Pin_13|GPIO_Pin_14|GPIO_Pin_15;
GPIO_InitTypeStr.GPIO_Speed = GPIO_Speed_50MHz;
GPIO_Init(GPIOE, &GPIO_InitTypeStr);
LED1=1; LED2=1; LED3=1;   // 默认熄灭（低电平亮，故初始化拉高）

// 蜂鸣器（beep.c:4-15）
RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOC, ENABLE);   // 使能 GPIOC
... GPIO_Pin_9, GPIO_Mode_Out_PP, 50MHz ...
BEEP = 0;   // 默认静音（高电平响，故初始化拉低）

// 按键（key.c:6-15）
RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOC, ENABLE);
GPIO_InitStructure.GPIO_Pin  = GPIO_Pin_3|GPIO_Pin_13;
GPIO_InitStructure.GPIO_Mode = GPIO_Mode_IPD;            // 下拉输入（注意：不是上拉）
GPIO_Init(GPIOC, &GPIO_InitStructure);
```

`main()` 启动顺序（如 03 按键实验 `main.c:11-15`）：`delay_init()` → `LED_Init()` → `KEY_Init()` → `BEEP_Init()` → 业务循环。

## 5. 对外 API

| 函数 / 宏 | 签名 | 作用 | 证据 |
| --- | --- | --- | --- |
| `LED_Init()` | `void` | 初始化 PE13-15 为推挽输出并熄灭 | `led.c:4` |
| `LED1/LED2/LED3` | 位带宏 | 写/读 PE13/14/15 | `led.h:5-7` |
| `BEEP_Init()` | `void` | 初始化 PC9 并静音 | `beep.c:4` |
| `BEEP` | 位带宏 | 写/读 PC9 | `beep.h:5` |
| `KEY_Init()` | `void` | 初始化 PC3/PC13 为下拉输入 | `key.c:6` |
| `KEY_Scan(mode)` | `u8` | 轮询返回按键编码；`mode=1` 支持连按 | `key.c:23` |

位带宏来自 `sys.h`（`PEout(n)`/`PCin(n)` 等），原理见 [[08_归档/人工智能大赛/基础卡_SYSTEM五模块与SPL工程模板_T3草案|基础卡_SYSTEM五模块与SPL工程模板_T3草案]] §3，本卡不重复。

## 6. 调用链

- **LED 流水灯**（`B/01-LED实验/USER/main.c:10-36`）：主循环按位带宏直接翻转 + `delay_ms(500)` 实现轮播（**阻塞式**，与库内 `LED_Blink_Handler` 非阻塞模式不同）。
- **蜂鸣器**（`B/02-蜂鸣器实验/USER/main.c:10-17`）：`BEEP=1; delay_ms(500); BEEP=0; delay_ms(1000);` 响 0.5s 停 1s。
- **按键**（`B/03-按键控制实验/USER/main.c:18-31`）：`KEY_Scan(0)` → `switch(key)` 分发；KEY1 翻转蜂鸣器，KEY2 翻转 LED1/2。

## 7. 中断与 DMA

- 三实验均为**纯轮询，无中断、无 DMA**。按键走 `KEY_Scan` 轮询（阻塞消抖），不接 EXTI。
- 后续 B4 外部中断实验才引入 EXTI（见 [[模块卡_EXTI与定时器中断_SPL差异_T4草案]]）。

## 8. 已知坑

1. **按键输入极性相反**：本实验 KEY 用 `GPIO_Mode_IPD` 下拉输入，按下为**高电平**（`KEY1==1`），与库内 canonical 的「上拉输入、按下低电平」相反。移植库内按键状态机时须反转判断，否则按键永远无效。
2. **阻塞式消抖**：`KEY_Scan` 内 `delay_ms(10)` 阻塞 CPU（`key.c:29`），只适合裸机单任务轮询；库内 canonical 的三态状态机非阻塞方案更优，若主循环还有其它实时任务，建议按 canonical 改造。
3. **蜂鸣器引脚跨实验冲突（K1 关联）**：基础实验 `beep.h:5` 为 `PCout(9)`（与原理图一致）；但平台实验 `beep.h` 为 `PB9`，与原理图 PC9=BEEP 冲突（见 [[08_归档/人工智能大赛/事实卡_比赛节点板引脚与模块_T2草案|事实卡_比赛节点板引脚与模块_T2草案]] §7 K1）。硬件真相未上板裁决。
4. **`main.c` 内 `LED3=0` 先点红灯**（03/09 实验 `main.c:15`）是「上电状态提示」约定，非初始化逻辑，业务移植时别照抄。

## 9. 可复用边界

- 可直接复用的 SPL 范式：**「使能时钟 → 结构体 → Init」** 三步 + 位带宏写脚，是全部基础实验的通用写法。
- **不建议复用的部分**：阻塞式 `KEY_Scan` 消抖（见 §8 坑 2）；本卡引脚（PE13-15/PC9/PC3/PC13）是竞赛基础板专用，换板需改宏。
- 与库内 canonical 的分工：原理、非阻塞设计、寄存器细节见 [[STM32_GPIO输出_LED与蜂鸣器]] / [[STM32_按键消抖_状态机]]，本卡只维护「SPL 落地 + 竞赛板引脚 + 差异坑」。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| LED 引脚 PE13-15、低亮 | `B/01-LED实验/HARDWARE/LED/led.h:5-7`、`led.c:9-15` |
| LED 初始化三步 | `led.c:6-12` |
| LED 流水灯逻辑 | `B/01-LED实验/USER/main.c:12-35` |
| 蜂鸣器 PC9、高响 | `B/02-蜂鸣器实验/HARDWARE/BEEP/beep.h:5`、`beep.c:10/14` |
| 蜂鸣器响停逻辑 | `B/02-蜂鸣器实验/USER/main.c:12-16` |
| 按键 PC3/PC13、下拉输入 | `B/03-按键控制实验/HARDWARE/KEY/key.h:5-6`、`key.c:12-13` |
| 按键阻塞消抖 | `key.c:23-35` |
| 按键分发逻辑 | `B/03-按键控制实验/USER/main.c:18-31` |

## 11. 验证边界

- 全部引脚/电平/消抖参数为源码静态推断，**未上板**。蜂鸣器 PC9 高电平有效、LED 低电平有效、按键下拉输入均未实测量测。
- K1 蜂鸣器硬件真相（PC9 还是 PB9）未裁决，需视觉走线或上板验证。
