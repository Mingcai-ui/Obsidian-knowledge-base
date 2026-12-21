---
类型: 知识
状态: 归档
标签: [STM32, SPL, RTC, RX8010SJ, I2C, BCD, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 基础实验例程 15-RX8010SJ_RTC读写 源码
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：RX8010SJ RTC 读写（I2C · BCD，T4 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T4 显示存储族产物，覆盖基础实验 **B15 RX8010SJ RTC 读写**。
> 库内无 RTC 卡（外置 I2C RTC），本卡为新增。**全部结论为源码静态阅读，未编译、未上板。**

材料源基路径（只读）：`H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\STM32基础实验资料\STM32基础实验例程\`，下称 `B/`。

## 1. 结论先行

1. RX8010SJ 是**外置 I2C RTC**（与 STM32 内部 BKP 域 RTC 是两回事），挂 **I2C2**（PB10=SCL、PB11=SDA，复用开漏，100kHz），7 位地址 0x32（写 0x64/读 0x65）。
2. 时间/日期寄存器 0x10~0x16 共 7 字节，**BCD 编码**；写时间前须写控制寄存器 0x1F 为 `0x40` 解锁、写完回写 `0x00` 上锁。
3. 星期寄存器是**位掩码**（`0x01<<weekday`），非 0~6 直接存储，读时用 `RTC_Get_Week` 解析；写时用 `RTC_Cal_Week`（基姆拉尔森公式）算周。
4. 本实验 I2C 用**硬件 I2C2 + 事件轮询**（`I2C_CheckEvent` 忙等），非中断、无超时保护。

## 2. 职责

- **RTC 驱动**：I2C 读写 RX8010SJ 的秒/分/时/周/日/月/年寄存器，完成 BCD↔十进制转换、星期计算，供上层读取/设置实时时钟。

## 3. 引脚与地址

| 项 | 值 | 证据 |
| --- | --- | --- |
| I2C 总线 | I2C2 | `RX8010SJ.c:10` |
| SCL / SDA | PB10 / PB11（复用开漏 `GPIO_Mode_AF_OD`） | `RX8010SJ.c:14-17` |
| 从机 7 位地址 | 0x32（写 0x64 / 读 0x65） | `RX8010SJ.h:5-6` |
| I2C 速率 | 100kHz | `RX8010SJ.c:25` |

> 与陀螺仪（ICM 类）共用 I2C2 总线（见 [[08_归档/人工智能大赛/事实卡_比赛节点板引脚与模块_T2草案|事实卡_比赛节点板引脚与模块_T2草案]] §4），代码只初始化 RX8010SJ，未访问陀螺仪。

## 4. 初始化序列

### 4.1 I2C2 硬件初始化（`RX8010SJ.c:5-30`）

```c
RCC_APB1PeriphClockCmd(RCC_APB1Periph_I2C2, ENABLE);
RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOB | RCC_APB2Periph_AFIO, ENABLE);
GPIO_InitStructure.GPIO_Pin  = GPIO_Pin_10 | GPIO_Pin_11;
GPIO_InitStructure.GPIO_Mode = GPIO_Mode_AF_OD;      // 复用开漏（I2C 必须开漏）
GPIO_Init(GPIOB, &GPIO_InitStructure);

I2C_InitStructure.I2C_Mode    = I2C_Mode_I2C;
I2C_InitStructure.I2C_ClockSpeed = 100000;           // 100kHz
I2C_Init(I2C2, &I2C_InitStructure);
I2C_Cmd(I2C2, ENABLE);
```

### 4.2 器件初始化（`RX8010SJ.c:187-190`）

`Dev_RX8010SJ_Init()` 仅调 `I2C2_Init()`，无寄存器配置（RTC 上电即走时）。

### 4.3 写时间流程（`Write_To_RX8010SJ`，`RX8010SJ.c:278-297`）

```c
temp_u8 = 0x40;                                        // 解锁写
BSP_IIC_Send_Data(0x64, RX8010_ADDR_CTRL_REG, &temp_u8, 1);  // 写控制寄存器 0x1F
// 各字段 Bin→BCD：
Time_set.time.Second = RTC_BinToBcd(...Second);        // 秒/分 BCD
Time_set.date.weekday = 0x01 << RTC_Cal_Week(...);     // 星期转位掩码
...
BSP_IIC_Send_Data(0x64, RX8010_ADDR_SECOND, &Time_set.time.Second, 7); // 连续写 7 字节
temp_u8 = 0x00;                                        // 上锁
BSP_IIC_Send_Data(0x64, RX8010_ADDR_CTRL_REG, &temp_u8, 1);
```

## 5. 对外 API（`RX8010SJ.h`）

| 函数 | 签名 | 作用 | 证据 |
| --- | --- | --- | --- |
| `Dev_RX8010SJ_Init()` | `void` | I2C2 初始化 | `RX8010SJ.c:187` |
| `Write_To_RX8010SJ(info)` | `void` | 解锁→BCD→写 7 字节→上锁 | `RX8010SJ.c:278` |
| `Read_From_RX8010SJ()` | `RX8010SJ_Info` | 读 7 字节→BCD 转 Bin | `RX8010SJ.c:305` |
| `RTC_Cal_Week(y,m,d)` | `uint8_t` | 基姆拉尔森公式算星期 | `RX8010SJ.c:235` |
| `RTC_Get_Week(mask)` | `uint8_t` | 位掩码→周序号 | `RX8010SJ.c:258` |
| `BSP_IIC_Send_Data/Read_Data` | `uint8_t` | 硬件 I2C 带内存地址的读写 | `RX8010SJ.c:91/124` |

数据结构 `RX8010SJ_Info`（`RX8010SJ.h:43-60`）：`time{Second,Minute,Hour}` + `date{weekday,day,month,year}`。

## 6. 调用链（`B/15-.../RX8010JS/USER/main.c:24-81`）

`delay_init()` → `Usart1_Init(115200)` → `TIM3_Int_Init(999,7199)` → `LED_Init()` → `LCD_Init()` → `Dev_RX8010SJ_Init()` → 构造 `time_to_set`（10:00:00 2025-10-01）→ `Write_To_RX8010SJ` → 循环 `Read_From_RX8010SJ` → `printf` 打印时间/日期/星期 → LCD 显示 → `delay_ms(1000)`。

## 7. 中断与 DMA

- **无中断、无 DMA**。I2C 用硬件外设但事件用 `I2C_CheckEvent` 忙等轮询（`RX8010SJ.c:36-57` 等），非中断驱动。

## 8. 已知坑

1. **写时间必须解锁控制寄存器**：先写 `0x1F` 为 `0x40` 允许写，写完回写 `0x00`（`RX8010SJ.c:283/296`）。漏解锁会导致时间写不进（读仍正常）。
2. **BCD 编码**：寄存器存的是 BCD 非二进制，读/写必须经 `RTC_BcdToBin/RTC_BinToBcd` 转换（`RX8010SJ.c:198-227`），直接把十进制值写进去会错（如 `10` 应写 `0x10`）。
3. **星期是位掩码**：写 `weekday = 0x01 << 周`（`RX8010SJ.c:289`），读用 `RTC_Get_Week` 逐位找（`RX8010SJ.c:258-270`）。别把 `weekday` 当 0~6 直接读写。
4. **硬件 I2C 忙等无超时**：`while(I2C_GetFlagStatus(...BUSY))` 和 `while(!I2C_CheckEvent(...))` 都没有超时退出（`RX8010SJ.c:36/42` 等），若总线被拉死或器件无响应会**死循环**。生产建议加超时计数 + 总线复位（软件复位 I2C 或重发 STOP）。
5. **年份只存 2 位**：寄存器 0x16 存 0~99（`RX8010SJ.h:41` 取低 8 位），读回需自行加世纪（如 `20%02d`，`main.c:64`）。
6. **外部 RTC 与内部 RTC 勿混**：RX8010SJ 走 I2C2 外置芯片，STM32 内部 RTC（BKP/PC14/PC15 32.768kHz）是另一套，两者接口与寄存器完全不同。

## 9. 可复用边界

- 可复用：`RX8010SJ.c/h` 是完整的外置 RTC 驱动（I2C + BCD + 星期计算），可直接搬到任何需要掉电保持时钟的 SPL 工程。
- 硬件 I2C 的「`I2C_CheckEvent` 轮询」范式是 SPL I2C 通用写法，T5–T7 若访问其它 I2C 器件（如陀螺仪）可复用；但建议先补超时保护（见 §8 坑 4）。
- 与库内无冲突；I2C 总线与陀螺仪共用，若后续访问陀螺仪需在同一 I2C2 上协调地址，勿重复初始化。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| I2C2 引脚/速率/开漏 | `B/15-.../RX8010JS/HARDWARE/RTC/RX8010SJ.c:5-30` |
| 设备地址 0x64/0x65 | `B/15-.../HARDWARE/RTC/RX8010SJ.h:5-6` |
| 寄存器地址表 | `RX8010SJ.h:12-32` |
| BCD 转换 | `RX8010SJ.c:198-227` |
| 星期计算/解析 | `RX8010SJ.c:235-270` |
| 写时间（解锁/上锁） | `RX8010SJ.c:278-297` |
| 读时间 | `RX8010SJ.c:305-318` |
| I2C 读写实现 | `RX8010SJ.c:91-179` |
| main 演示 | `B/15-.../RX8010JS/USER/main.c:24-81` |

## 11. 验证边界

- 寄存器地址、BCD 编码、星期位掩码、解锁/上锁流程均为源码静态 + RX8010SJ 数据手册对照，**未上板**。实际走时精度、掉电保持、I2C 通信稳定性未实测。
- I2C 忙等无超时导致的死循环风险为静态代码审查判断，未构造总线故障实测。
