---
类型: 知识
状态: 归档
标签: [STM32, SPL, 标准外设库, SYSTEM, USART, UART, SysTick, SPI, PWM, 位带操作, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 平台实验例程 SYSTEM 五模块源码 + USER 工程模板 + 库内 HAL 笔记对照
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 基础卡：SYSTEM 五模块与 SPL 工程模板（T3 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T3 产物。蒸馏对象为竞赛例程公共底座：`SYSTEM/` 五模块（delay/spi/sys/timer/usart）+ 一个 SPL 工程模板。
> **全部结论为源码静态阅读，未编译、未上板**；有代码行号支撑的结论标注文件与行号，推断项显式标注。
> 材料源（只读）：`H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\智能物联实训硬件平台-实验例程\01_实验1-多网融合节点网关认知与硬件接线\`。

## 1. 结论先行

1. 全部 28 个实验共用同一套 **SPL（标准外设库，STM32F10x_StdPeriph_Driver V3.5.0）** 底座，目录固定为 `CORE / HARDWARE / STM32F10x_FWLib / SYSTEM / USER`。
2. `SYSTEM/` 是厂商（正点原子风格）封装的公共层，五模块职责清晰：`sys`（位带操作 + NVIC 分组）、`delay`（SysTick 延时）、`usart`（5 路串口 + printf 重定向 + MQTT 帧状态机）、`timer`（TIM3 定时标志 + TIM2 PWM）、`spi`（SPI2 读写字节）。
3. 关键链路已闭环：**printf → fputc → USART1**（usart.c:45）、**串口接收超时 → TIM3 中断递减**（usart.c:141 ↔ timer.c:61）、**0~10V 调光 → TIM2 PWM 比较值**（timer.c:115）。
4. 发现 2 处**注释与代码不符**（非逻辑错误，见 §7）：`main.c:83` 注释写 TIM3 为 5ms 中断、实为 100ms；`spi.c:20` 注释写预分频 256、实为 2。

## 2. SPL 工程模板结构

以实验 1 工程为样本（目录为 `01_实验1-多网融合节点网关认知与硬件接线/`）：

| 目录 | 内容 | 证据 |
| --- | --- | --- |
| `CORE/` | `core_cm3.c/h`（CMSIS 内核）+ `startup_stm32f10x_hd.s`（**HD 高密度**启动文件，对应 VET6 512K Flash） | CORE 目录列表 |
| `STM32F10x_FWLib/` | 标准外设库源文件（gpio/usart/tim/adc/spi 等） | 目录列表 |
| `SYSTEM/` | 厂商公共层五模块（本卡主题） | SYSTEM 目录列表 |
| `USER/` | `main.c`、`stm32f10x_it.c`（中断服务入口）、`stm32f10x.h`、`stm32f10x_conf.h`、`system_stm32f10x.c`（时钟初始化）、Keil 工程 `template.uvprojx` | USER 目录列表 |
| `HARDWARE/` | 各实验特异驱动（BEEP/cJSON/DEVICE/DI_DO/EC600M/KEY/LCD/LED/LORA/SENSOR…），归 T4–T7 | 目录列表 |

`stm32f10x_conf.h` 一次性 `#include` 全部外设头文件（line 28–50，adc/bkp/can/…/wwdg），未用宏裁剪（`USE_FULL_ASSERT` 被注释，line 56），说明例程默认**不启用参数断言**。

`main.c` 的启动顺序（line 77–91）即公共层调用链：`delay_init()` → `Usart1_Init(115200)` → `Uart5_Init(9600)` → `TIM2_PWM_Init(999,71)` → `TIM3_Int_Init(999,7199)` → 各 HARDWARE 外设 → `printf(...)`。

## 3. sys — 位带操作与 NVIC 分组

- `sys.c` 仅一件事：`NVIC_PriorityGroupConfig(NVIC_PriorityGroup_2)`（sys.c:5），全工程统一**2 位抢占 + 2 位响应**。
- `sys.h` 定义 CM3 **位带操作**宏（sys.h:13–15），把外设寄存器地址换算到别名区，实现 51 风格单脚读写：

```c
#define BITBAND(addr, bitnum) ((addr & 0xF0000000)+0x2000000+((addr &0xFFFFF)<<5)+(bitnum<<2))
#define BIT_ADDR(addr, bitnum) MEM_ADDR(BITBAND(addr, bitnum))
#define PAout(n)  BIT_ADDR(GPIOA_ODR_Addr,n)   // 输出
#define PAin(n)   BIT_ADDR(GPIOA_IDR_Addr,n)   // 输入
```

- 提供 PA~PG 的 `out/in` 全套宏（sys.h:35–54）。这是后续各 HARDWARE 驱动用 `PAout(0)=1` 这类写法的地基。
- `SYSTEM_SUPPORT_OS` 固定为 `0`（sys.h:7），即本套例程**裸机运行**，不启用 UCOS 分支。

## 4. delay — SysTick 延时

- `delay_init()`（delay.c:92）固定 `SysTick_CLKSourceConfig(SysTick_CLKSource_HCLK_Div8)`，即 SysTick 时钟 = HCLK/8 = **9 MHz**（72MHz 下）；`fac_us = SystemCoreClock/8000000 = 9`，代表 1μs 需 9 个 tick（delay.c:97–98）。
- 裸机分支下 `fac_ms = fac_us*1000`（delay.c:110）。
- `delay_us`/`delay_ms` 用**轮询**方式而非中断：加载 `LOAD`、清 `VAL`、使能，`do{}while` 等 `CTRL` 的 COUNTFLAG（bit16）（delay.c:156–187）。因此延时期间 CPU 忙等，不释放。
- 非 OS 下最大延时受 24 位 `LOAD` 限制：72MHz 时 `delay_ms` 上限约 1864ms（delay.c:172–174 注释）。

## 5. usart — 5 路串口 + printf + MQTT 状态机

`usart.h` 定义 `USART_REC_LEN=200`（usart.h:8）与 `MQTT_RECV_BUF_SIZE=1024`（usart.h:10）。五路串口各有一套 `Init/TxChar/TxData/TxData_hex/TxStr/CLR_Buf`，接收统一走中断。

| 串口 | 引脚 | 用途 | 证据 |
| --- | --- | --- | --- |
| USART1 | PA9(TX)/PA10(RX) | CH340G 调试串口，printf 输出 | usart.c:62–70；`Usart1_Init(115200)` |
| USART2 | PA2(TX)/PA3(RX) | WiFi 或蓝牙（SGM3157 切换） | usart.c:175/181 |
| USART3 | PD8(TX)/PD9(RX)，**FullRemap** | ZigBee/LoRa | usart.c:300/311/317 |
| UART4 | PC10(TX)/PC11(RX) | 4G/NB（EC600M） | usart.c:446/451 |
| UART5 | PC12(TX)/PD2(RX) | RS485（温湿度/电机/继电器共用） | usart.c:627/632 |

关键链路：

1. **printf → USART1**：`fputc` 重定向到 `USART_SendData(USART1, ch)` 并等 `USART_FLAG_TC`（usart.c:45–50）。所有 `printf` 实际从 USART1 出。
2. **接收超时靠 TIM3**：每收到一字节置 `Count_Timer3_value_USARTx_receive_timeout = 2`（usart.c:141，注释标 200ms），由 TIM3 中断递减（timer.c:61–70），实现"串口静默 200ms 判帧结束"。
3. **UART4 内嵌 MQTT 帧状态机**（usart.c:538–599）：三态 `is_mqtt_frame`（0 匹配头 → 1 收 payload → 2 帧完整），头串 `"+QMTRECV:"`（9 字节，usart.c:26–27），以 `\r\n` 判结束。这是实验 11/12/13 4G MQTT 下行的接收骨架，T6/T7 会复用。
4. **接收缓存是裸环形**：`RX_STA` 只递增，超过 `USART_REC_LEN-1` 归 0（usart.c:416），无帧长字段与半包合并，多帧连续时需上层在超时点及时取走。

## 6. timer — TIM3 定时标志 + TIM2 PWM

- `TIM3_Int_Init(arr, psc)`（timer.c:18）：向上计数 + 更新中断。中断服务里 `Count_timer` 累加，满 50 置 `Flag_timer_5S`（timer.c:51–59），同时递减 5 路串口接收超时计数（timer.c:61–70）。
  - 实参 `TIM3_Int_Init(999,7199)`（main.c:83）：72MHz/(7199+1)=10kHz，周期 =(999+1)/10kHz = **100ms**。故 `Flag_timer_5S` 每 50×100ms = **5 秒**置位，与语义一致；`main.c:83` 注释写的"5ms"是**笔误**。
- `TIM2_PWM_Init(arr, psc)`（timer.c:76）：CH1 输出 PWM2 模式，引脚 `PA0`（timer.c:86）。实参 `(999,71)` → 周期 1kHz。
- `Set_VOUT_0_10V(voltage)`（timer.c:115）：`voltage` 0~100 → `TIM_SetCompare1(TIM2, voltage*10)`（0~1000），经外部运放把 PWM 转 0~10V 模拟量，用于可调灯调光。

## 7. spi — SPI2 读写字节

- `SPI2_Init()`（spi.c:2）：主模式、8bit、`CPOL=High/CPHA=2Edge`、软件 NSS、MSB 先行，引脚 **PB13(SCK)/PB14(MISO)/PB15(MOSI)**（spi.c:9），用于 SPI Flash W25Q16 读写。
- `SPI2_ReadWriteByte`（spi.c:41）：等 `TXE` → 发送 → 等 `RXNE` → 收，各带 `retry>200` 超时退出（防死等）。
- **坑**：`spi.c:20` 注释写"波特率预分频值为 256"，但实参是 `SPI_BaudRatePrescaler_2`（2 分频），注释与代码不符。

## 8. SPL 与 HAL 差异对照（面向库内 HAL 笔记）

库内 `02_知识库/01_单片机MCU/` 现有笔记为 **HAL（CubeMX）** 风格（用户自建平台：F103C8T6 + HAL + FreeRTOS，TIM4 作 HAL 时基）。本套竞赛例程为 **SPL** 风格，迁移理解时注意：

| 维度 | SPL（本套例程） | HAL（库内已有） |
| --- | --- | --- |
| 库体系 | STM32F10x_StdPeriph_Driver V3.5.0 | STM32Cube HAL |
| 初始化风格 | 手写结构体逐字段填（`TIM_TimeBaseInitTypeDef`） | CubeMX 生成 `MX_xxx_Init` |
| 时钟使能 | `RCC_APBxPeriphClockCmd(...)` 逐外设 | `__HAL_RCC_xxx_CLK_ENABLE()` |
| GPIO 写脚 | 位带 `PAout(n)=1` | `HAL_GPIO_WritePin` |
| 中断 | 手写 `xxx_IRQHandler` + NVIC 结构体 | `HAL_xxx_IRQHandler` + 回调函数 |
| 串口收发 | `USART_SendData` + 轮询标志 + 自管环形缓冲 | `HAL_UART_Transmit` / `Receive_IT` |
| 延时 | 自实现 SysTick 轮询（本卡 delay） | `HAL_Delay`（SysTick） |
| 时基 | 无强制，例程用 TIM3 自建 | 默认 SysTick，用户用 TIM4 作 HAL 时基 |
| printf | `fputc` 重定向 USART1 | 同样 `fputc` 重定向 UART |

**迁移要点**：SPL 的"外设句柄"是直接操作外设寄存器（`TIM2`、`USART1`），而 HAL 是 `htim2`/`huart1` 句柄结构体 + 回调，移植时先对齐"初始化 → 使能 → 中断源"三步的对应关系，再搬业务逻辑。

## 9. 未验证项

- 全部引脚功能为源码静态推断，未上板量测（如 PA0 是否确为 0~10V 调光输出）。
- `SPI_BaudRatePrescaler_2` 对应 SPI2 实际时钟未实测（取决于 APB1 分频）。
- UART4 MQTT 状态机与 EC600M 实模块的帧格式兼容性未验证（T6 深入）。
- `stm32f10x_conf.h` 注释掉的 `USE_FULL_ASSERT` 是否在个别工程打开，未全量比对 22 个工程。

## 10. 与后续批次的关系

- T4 起各 HARDWARE 驱动卡直接引用本卡的 `delay_us/ms`、位带宏、`TIM3` 超时与 5 路串口接口，不再重复描述公共层。
- 串口接收超时（TIM3 递减）是 T5 RS485 帧解析、T6 无线模块 AT 指令收发、T7 MQTT 下行的共同底座。
