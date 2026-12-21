---
类型: 知识
状态: 归档
标签: [STM32, SPL, ADC, 模拟采集, 光照, 烟雾, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 基础实验例程 08-ADC采集 + 平台实验例程 实验3-模拟量采集 源码
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：ADC 采集与模拟量换算（T4 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T4 模拟采集族产物，**合并**基础实验 **B8 ADC 采集** 与平台实验 **P3 模拟量采集（0-10V 光照 + 4-20mA 烟雾）**。
> 库内无 ADC 采集笔记，本卡为新增。公共层 `delay_us/ms`、printf 重定向见 [[08_归档/人工智能大赛/基础卡_SYSTEM五模块与SPL工程模板_T3草案|基础卡_SYSTEM五模块与SPL工程模板_T3草案]]。
> **全部结论为源码静态阅读，未编译、未上板。**

材料源基路径（只读）：基础实验 `H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\STM32基础实验资料\STM32基础实验例程\`（下称 `B/`）；平台实验 `H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\智能物联实训硬件平台-实验例程\`（下称 `P/`）。

## 1. 结论先行

1. 两实验共用同一套 SPL ADC 范式：**独立模式 + 单次转换 + 软件触发 + 右对齐 + 校准 + 多次平均**；差异只在**通道与换算**（B8 单通道 PC2 演示；P3 双通道 PC0/PC1 带量纲换算）。
2. 关键公共配置：`RCC_ADCCLKConfig(RCC_PCLK2_Div6)` → ADC 时钟 = 72MHz/6 = **12MHz**（F103 ADC 上限 14MHz 内）；采样时间 **239.5 周期**（最慢档，抗噪）。
3. P3 是「**原始 ADC → 引脚电压 → 物理量**」三级换算的完整范例：光照 `lux = vol×3×(200000/10)`，烟雾 `ppm = (I−4mA)×10000/(20−4)`。
4. 引脚/换算参数与原理图严格对应：光照 PC0/IN10（20k/10k 分压 1/3）、烟雾 PC1/IN11（采样电阻 10Ω+150Ω=160Ω），已在 [[08_归档/人工智能大赛/事实卡_比赛节点板引脚与模块_T2草案|事实卡_比赛节点板引脚与模块_T2草案]] §5 双证据复核。

## 2. 职责

- **B8 ADC 驱动**：单通道（PC2/IN12）软件触发采集，多次平均，串口打印电压。
- **P3 采集驱动**：双通道（PC0 光照 / PC1 烟雾）采集，完成「电压→光照度(Lux)」「电流→烟雾浓度(ppm)」的量纲换算，串口 + LCD 双输出。

## 3. 引脚与通道

| 实验 | 引脚 | ADC 通道 | 前端电路 | 物理量 | 证据 |
| --- | --- | --- | --- | --- | --- |
| B8 ADC | PC2 | ADC1_IN12 | （演示用，直连电位器/信号） | 电压 V | `B/08-ADC采集实验/HARDWARE/ADC/adc.c:4-14` |
| P3 光照 | PC0 | ADC1_IN10 | VIN1 0~10V 经 20k/10k 分压(1/3) | 0~200000 Lux | `P/03.../HARDWARE/ADC_SENSOR/adc_sensor.h:7-13` |
| P3 烟雾 | PC1 | ADC1_IN11 | AIN1 4~20mA 经 160Ω 采样电阻 | 0~10000 ppm | `adc_sensor.h:8-18` |

## 4. 初始化序列

### 4.1 B8（`adc.c:5-34`）与 P3（`adc_sensor.c:9-38`）同构

```c
RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOC | RCC_APB2Periph_ADC1, ENABLE);
GPIO_InitStruct.GPIO_Mode = GPIO_Mode_AIN;         // 模拟输入（无上下拉）
GPIO_InitStruct.GPIO_Pin  = <PC0/PC1/PC2>;
GPIO_Init(GPIOC, &GPIO_InitStruct);

ADC_DeInit(ADC1);                                   // 复位 ADC（P3 未显式 DeInit，B8 有）
RCC_ADCCLKConfig(RCC_PCLK2_Div6);                   // 12MHz ADC 时钟

ADC_InitStruct.ADC_Mode               = ADC_Mode_Independent;   // 独立单 ADC
ADC_InitStruct.ADC_ScanConvMode       = DISABLE;               // 非扫描（单通道）
ADC_InitStruct.ADC_ContinuousConvMode = DISABLE;               // 单次转换
ADC_InitStruct.ADC_ExternalTrigConv   = ADC_ExternalTrigConv_None; // 软件触发
ADC_InitStruct.ADC_DataAlign          = ADC_DataAlign_Right;   // 右对齐
ADC_InitStruct.ADC_NbrOfChannel       = 1;
ADC_Init(ADC1, &ADC_InitStruct);

ADC_Cmd(ADC1, ENABLE);
ADC_ResetCalibration(ADC1);                          // 复位校准
while(ADC_GetResetCalibrationStatus(ADC1));          // 等待
ADC_StartCalibration(ADC1);                          // 开始校准
while(ADC_GetCalibrationStatus(ADC1));               // 等待校准完成（P3 判 !=RESET 语义相同）
```

## 5. 对外 API

| 函数 | 签名 | 作用 | 证据 |
| --- | --- | --- | --- |
| `Adc_Init()` | `void` | B8：ADC1 + PC2 初始化+校准 | `B/08.../adc.c:5` |
| `Get_Adc()` | `u16` | B8：单次软件触发采集 | `adc.c:37` |
| `Get_Adc_Average(times)` | `u16` | B8：多次平均 | `adc.c:46` |
| `ADC_Sensor_Init()` | `void` | P3：ADC1 + PC0/PC1 初始化+校准 | `P/03.../adc_sensor.c:9` |
| `Get_ADC_Lux_Raw()` / `Get_ADC_Smoke_Raw()` | `uint16_t` | P3：单通道 8 次平均原始值 | `adc_sensor.c:67/75` |
| `Illuminance_From_Raw(raw)` | `unsigned int` | P3：ADC→Lux 换算 | `adc_sensor.c:87` |
| `Smoke_From_Raw(raw)` | `unsigned int` | P3：ADC→ppm 换算 | `adc_sensor.c:107` |
| `Get_Illuminance_Lux()` / `Get_Smoke_PPM()` | `unsigned int` | P3：采样并换算的封装 | `adc_sensor.c:124/132` |

单次采集核心（B8 `adc.c:39-42`，P3 `adc_sensor.c:53-58` 同构）：

```c
ADC_RegularChannelConfig(ADC1, ADC_Channel_x, 1, ADC_SampleTime_239Cycles5);
ADC_SoftwareStartConvCmd(ADC1, ENABLE);
while(ADC_GetFlagStatus(ADC1, ADC_FLAG_EOC) == RESET);   // 等转换完成
return ADC_GetConversionValue(ADC1);
```

## 6. 调用链

- **B8**（`B/08-ADC采集实验/USER/main.c:14-22`）：`Adc_Init()` → 循环 `Get_Adc_Average(10)` → `temp=adcx*3.3/4096` → `printf` 原始值与电压 → `delay_ms(1000)`。
- **P3**（`P/03.../USER/main.c:40-64`）：循环读 `Get_ADC_Lux_Raw()/Get_ADC_Smoke_Raw()` → 调 `Illuminance_From_Raw/Smoke_From_Raw` 换算 → `printf` 三级（原始 ADC/引脚电压/物理量）+ `LCD_ShowString` 显示 → 每 2s 一轮。

## 7. 中断与 DMA

- 两实验均**无中断、无 DMA**，纯轮询软件触发（`ADC_SoftwareStartConvCmd` + 忙等 EOC）。
- 未用扫描模式/连续模式/DMA 搬运，是最简单通道 ADC 范式。

## 8. 已知坑

1. **必须自校准**：F103 ADC 上电后要 `ResetCalibration → StartCalibration` 各等待完成，否则读数有固定偏置。B8 `adc.c:30-33` 与 P3 `adc_sensor.c:33-37` 都做了。
2. **采样时间取最慢档**：两实验都选 `ADC_SampleTime_239Cycles5`（12MHz 下约 20μs），是为了高阻抗信号（分压/采样电阻后）稳定，换低阻源可适当减小采样时间提速。
3. **ADC 时钟须 ≤14MHz**：`RCC_PCLK2_Div6` 得 12MHz，符合手册上限；若改 PCLK2_Div4（18MHz）会超频导致精度下降。
4. **P3 换算依赖前端分压/采样电阻**：光照 `×3` 还原 VIN1 依赖 20k/10k 分压，烟雾 `÷160Ω` 依赖 10Ω+150Ω 采样电阻。换板或改前端电阻必须同步改 `adc_sensor.h` 的 `SMOKE_SAMPLE_RES` 与换算系数，否则量纲全错。
5. **多次平均用 `delay_ms(5)` 间隔**（B8 `adc.c:53`、P3 无延时直接连续采样）：B8 的 `Get_Adc_Average` 在两次采样间加 5ms 延时，牺牲速度换稳定性；P3 的 `Get_Adc_Channel_Avg` 不加延时连续 8 次。两版取舍不同，移植时按需选。
6. **烟雾是 4~20mA 电流环**：换算 `ppm=(ma−4)/16×10000` 已扣 4mA 零点，读代码时勿把 `ma` 直接当浓度。

## 9. 可复用边界

- 可复用范式：SPL 的「**ADC 独立单次 + 软件触发 + 校准 + 平均**」是全部模拟采集的通用底座，T5/T7 的 ADC 相关实验直接套用。
- P3 的 `Illuminance_From_Raw/Smoke_From_Raw` 把「采样」与「换算」解耦（先打原始值再换算），是可复用结构，建议后续 ADC 卡沿用。
- 量程换算参数（`adc_sensor.h:24-28`）与前端硬件强绑定，属竞赛板专用，换板必改。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| B8 ADC 初始化 + 校准 | `B/08-ADC采集实验/HARDWARE/ADC/adc.c:5-34` |
| B8 单次采集 + 平均 | `adc.c:37-56` |
| B8 电压换算打印 | `B/08-ADC采集实验/USER/main.c:16-21` |
| P3 双通道初始化 + 校准 | `P/03_实验3.../HARDWARE/ADC_SENSOR/adc_sensor.c:9-38` |
| P3 光照/烟雾换算 | `adc_sensor.c:87-119` |
| P3 量程参数 | `adc_sensor.h:24-28` |
| P3 三级打印 + LCD | `P/03_实验3.../USER/main.c:40-64` |

## 11. 验证边界

- 12MHz ADC 时钟、239.5 周期采样、换算系数（分压 1/3、采样电阻 160Ω）均为源码静态 + 原理图对照，**未上板**。实际 Lux/ppm 精度未用标准源标定。
- B8 演示通道 PC2 前端信号源未在代码/指导书确认（本卡只登记 PC2/IN12 配置，信号源待上板确认）。
