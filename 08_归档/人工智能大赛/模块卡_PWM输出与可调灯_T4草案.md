---
类型: 知识
状态: 归档
标签: [STM32, SPL, PWM, TIM, 定时器, 调光, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 基础实验例程 07-PWM输出 + 平台实验例程 实验5-PWM可调灯 源码
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：PWM 输出与可调灯（T4 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T4 定时器看门狗族产物，**合并**基础实验 **B7 PWM 输出（TIM1 呼吸灯）** 与平台实验 **P5 PWM 可调灯（TIM2 调光）**。
> 库内无独立 PWM 卡；SPL 定时器时基/公共层 `TIM2_PWM_Init` 已见 [[08_归档/人工智能大赛/基础卡_SYSTEM五模块与SPL工程模板_T3草案|基础卡_SYSTEM五模块与SPL工程模板_T3草案]] §6，本卡聚焦 PWM 输出配置与两实验差异。
> **全部结论为源码静态阅读，未编译、未上板。**

材料源基路径（只读）：基础实验 `H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\STM32基础实验资料\STM32基础实验例程\`（下称 `B/`）；平台实验 `H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\智能物联实训硬件平台-实验例程\`（下称 `P/`）。

## 1. 结论先行

1. 两实验的 PWM 输出配置高度同构，核心差异在**定时器类型**：B7 用**高级定时器 TIM1**（须 `TIM_CtrlPWMOutputs` 开 MOE 主输出），P5 用**通用定时器 TIM2**（无 MOE 步骤）。
2. 引脚/频率不同：B7 = TIM1_CH3 → **PE13（全重映射）**、80kHz 呼吸灯；P5 = TIM2_CH1 → **PA0**、1kHz 调光（经运放转 0~10V）。
3. 两实验均用 **PWM2 模式**（CNT<CCR 时输出无效电平），因此 P5 的亮度与比较值**成反比**：`CCR = 1000 − 亮度×10`。
4. 发现 1 处语义笔误：B7 把输出极性写成了 `TIM_OCNPolarity_High`（应为 `TIM_OCPolarity_High`，两者枚举值同为 0 故功能无影响）。

## 2. 职责

- **B7 PWM 驱动**：TIM1 CH3 输出可调占空比的 PWM，实现 LED 呼吸灯（占空比 0→300 来回）。
- **P5 调光驱动**：TIM2 CH1 输出 1kHz PWM，配合 ADC 按键 UP/DOWN 按 ±5% 步进调亮度（0~100%），比较值换算 `CCR=1000−亮度×10`。

## 3. 引脚

| 实验 | 定时器/通道 | 引脚 | 重映射 | 频率 | 证据 |
| --- | --- | --- | --- | --- | --- |
| B7 PWM | TIM1 CH3 | PE13 | `GPIO_FullRemap_TIM1` | 80kHz | `B/07-PWM输出实验/HARDWARE/PWM/pwm.c:11-19` |
| P5 调光 | TIM2 CH1 | PA0 | 无（默认） | 1kHz | `P/05_实验5.../USER/main.c:38` + 基础卡 timer.c:76-89 |

> B7 的 PE13 与基础实验 LED1（PE13）复用：做 PWM 呼吸灯时该脚即 PWM 输出，不再是普通 GPIO 点灯。

## 4. 初始化序列

### 4.1 B7 TIM1 PWM（`pwm.c:5-37`）

```c
RCC_APB2PeriphClockCmd(RCC_APB2Periph_TIM1, ENABLE);
RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOE | RCC_APB2Periph_AFIO, ENABLE);
GPIO_InitTypeStructer.GPIO_Mode = GPIO_Mode_AF_PP;   // 复用推挽
GPIO_InitTypeStructer.GPIO_Pin  = GPIO_Pin_13;
GPIO_Init(GPIOE, &GPIO_InitTypeStructer);
GPIO_PinRemapConfig(GPIO_FullRemap_TIM1, ENABLE);    // 全重映射 → CH3=PE13

TIM_TimeBaseInitStru.TIM_Period    = 899;   // 72MHz/(0+1)/(899+1)=80kHz
TIM_TimeBaseInitStru.TIM_Prescaler = 0;
TIM_TimeBaseInit(TIM1, &TIM_TimeBaseInitStru);

TIM_OCInitStru.TIM_OCMode      = TIM_OCMode_PWM2;
TIM_OCInitStru.TIM_OCPolarity  = TIM_OCNPolarity_High;  // ⚠ 应为 TIM_OCPolarity_High（笔误，值同0）
TIM_OCInitStru.TIM_OutputState = TIM_OutputState_Enable;
TIM_OC3Init(TIM1, &TIM_OCInitStru);          // 通道3

TIM_CtrlPWMOutputs(TIM1, ENABLE);            // 高级定时器：开 MOE 主输出（必须有）
TIM_OC3PreloadConfig(TIM1, TIM_OCPreload_Enable);
TIM_ARRPreloadConfig(TIM1, ENABLE);
TIM_Cmd(TIM1, ENABLE);
```

### 4.2 P5 TIM2 PWM（公共层 `TIM2_PWM_Init(999,71)`，见基础卡 §6）

`TIM2_PWM_Init` 已在公共层建卡（`timer.c:76`）：TIM2 CH1/PA0、PWM2 模式、`(999,71)` → `72MHz/(71+1)/(999+1) = 1kHz`。P5 `main.c:39` 再 `TIM_SetCompare1(TIM2, 1000)` 设初始亮度 0%。

## 5. 对外 API

| 函数 | 签名 | 作用 | 证据 |
| --- | --- | --- | --- |
| `TIMER1_PWM_Init()` | `void` | TIM1 CH3/PE13 80kHz PWM 初始化 | `pwm.c:5` |
| `TIM_SetCompare3(TIM1,ccr)` | 库函数 | B7 设 CH3 占空比 | `B/07.../USER/main.c:22` |
| `TIM2_PWM_Init(arr,psc)` | `void` | 公共层 TIM2 CH1 PWM 初始化 | 基础卡 timer.c:76 |
| `TIM_SetCompare1(TIM2,ccr)` | 库函数 | P5 设 CH1 占空比 | `P/05.../main.c:39/128` |
| `PWM_Light_Adjust(key)` | `void` | P5 按键调光：`CCR=1000−亮度×10` | `P/05.../HARDWARE/ADC_KEY/adc_key.c:120` |

## 6. 调用链

- **B7**（`B/07-PWM输出实验/USER/main.c:14-23`）：主循环 `led1pwmccr` 0→300 递增再递减，`TIM_SetCompare3(TIM1, led1pwmccr)` 产生呼吸效果。
- **P5**（`P/05.../USER/main.c:54-68`）：主循环 `ADC_Key_Scan()` 返回按键 → `PWM_Light_Adjust(key)` 改亮度并写 CCR → LCD/printf 刷新。ADC 按键细节见 [[模块卡_ADC按键识别_T4草案]]。

## 7. 中断与 DMA

- 两实验均**无中断、无 DMA**，PWM 由定时器硬件自动输出，占空比靠软件写 CCR。
- B7 未配置 TIM1 任何中断（更新中断也未用）。

## 8. 已知坑

1. **高级定时器必须开 MOE**：TIM1 做 PWM 输出必须 `TIM_CtrlPWMOutputs(TIM1, ENABLE)`（`pwm.c:31`），否则主输出无波形。通用定时器 TIM2 无此要求——这是 B7 与 P5 最易踩的差异。
2. **输出极性枚举笔误**：`pwm.c:27` 用 `TIM_OCNPolarity_High`（这是互补通道 CN 的枚举），正确应为 `TIM_OCPolarity_High`。两者枚举值同为 0，功能无影响，但属语义错误，读代码时易误判成互补输出。
3. **PWM2 模式亮度反比**：PWM2 模式在 CNT≥CCR 时输出有效电平，故 P5 亮度越高 CCR 越小（`CCR=1000−亮度×10`）。若误用 PWM1 或照抄 `CCR=亮度×10`，调光方向会反转。
4. **PE13 复用冲突**：B7 用全重映射把 TIM1_CH3 挪到 PE13，与基础实验 LED1 同脚。做 PWM 实验时 LED1 不再是 GPIO 输出，普通 `LED1=0/1` 操作失效。
5. **80kHz 属偏高频率**：B7 呼吸灯用 80kHz（`PERIOD=899, PSC=0`），远超 LED 感知需要（几 kHz 即可），属演示参数，非最优；P5 的 1kHz 更常规。

## 9. 可复用边界

- 可复用范式：SPL 的「**GPIO 复用推挽 → PinRemap（如需）→ TimeBase → OCInit → （高级定时器加 MOE）→ Cmd**」完整 PWM 配置，可直接套用到其它定时器/通道。
- 公共层 `TIM2_PWM_Init` + `Set_VOUT_0_10V`（基础卡 §6）已是可调灯底座，T5–T7 若涉及调光直接复用。
- 与库内 HAL 侧无 PWM 卡冲突；如需 HAL 版 PWM 后续再建，本卡为 SPL 侧唯一来源。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| TIM1 PWM 初始化（PE13 全重映射、80kHz） | `B/07-PWM输出实验/HARDWARE/PWM/pwm.c:5-37` |
| MOE 主输出使能 | `pwm.c:31` |
| 极性笔误 | `pwm.c:27` |
| 呼吸灯逻辑 | `B/07-PWM输出实验/USER/main.c:14-23` |
| P5 调光初始化 + 初始 CCR | `P/05_实验5.../USER/main.c:37-39` |
| 调光换算 CCR=1000−亮度×10 | `P/05_实验5.../HARDWARE/ADC_KEY/adc_key.c:120-149` |

## 11. 验证边界

- 80kHz/1kHz 频率、PWM2 极性、MOE 必要性、CCR 反比均为源码静态推断，**未上板**。PA0 是否确为 0~10V 调光输出、PE13 是否确为呼吸灯未实测。
- B7 的 `TIM_OCNPolarity_High` 与 `TIM_OCPolarity_High` 枚举值相同是依据 SPL V3.5 头文件推断，未实测波形极性。
