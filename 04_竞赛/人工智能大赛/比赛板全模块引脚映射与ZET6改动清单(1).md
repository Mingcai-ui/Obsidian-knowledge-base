---
类型: 来源
状态: 已完成
标签: [STM32, 原理图, 引脚, 竞赛资料, 底层驱动]
创建: 2026-12-12
适用范围: 待处理
文档角色: 参考
检索策略: 材料处理
最后核验: 2026-12-12
来源: 参考/竞赛硬件资料/竞赛资料/（STM32节点.pdf + SCH_网关_2.pdf，逐页独立重读）
---

# 比赛板全模块引脚映射与 ZET6 改动清单

> **本文独立重读新资料原件写成**，未直接照抄 `引脚对照表-竞赛资料两份原理图`（那篇作参考，本文补全了它漏掉的模块）。
> 数据源：`参考/竞赛硬件资料/竞赛资料/STM32/.../智能节点原理图/STM32节点.pdf`（15 页）、`.../linux/.../SCH_网关_2_2026-12-01.pdf`（18 页）。
> 提取方法：只认 PDF 文字层的「引脚号 + 网络标号」按坐标配对，不靠线条走向猜。
> **用途**：给你「继续用 ZET6 练手、跑通后再换 VET6」做底层规划——每个模块标清「改脚 / 新增 / 复用 / 新板无」，并列出要写的底层驱动。

## 结论先行

1. **芯片层面 ZET6 ⊃ VET6**：VET6（LQFP100）用的每个脚 ZET6（LQFP144）都有，纯换芯片配置不用大改。
2. **但板子接线完全不同**：LED、蜂鸣器、RFID、按键、ADC、串口分工全部换脚。真正要改的是「哪个脚接什么」这一层。
3. **模块比旧笔记多**：这次从图纸扒出 **VET6 节点 16 类模块、Linux 网关 15 类模块**，其中看门狗 TPL5010、运放 TLV9001、SPI 网口、双网口 RTL8201F、USB HUB CH334R、AP3216C、ICM-20608 都是旧笔记漏掉的——**底层清单按本文来，别漏**。

---

## 一、VET6 智能节点：完整引脚映射（100 脚）

U1 = STM32F103VET6。表格为「物理脚号 ↔ 引脚名 ↔ 网络标号」。空格=电源/未接。

| 脚 | 引脚 | 网络/设备 | 脚 | 引脚 | 网络/设备 |
|---|---|---|---|---|---|
| 1 | PE2 | RFID_SDA/CS | 51 | PB12 | FLASH_CS |
| 2 | PE3 | RFID_SCK | 52 | PB13 | FLASH_CLK |
| 3 | PE4 | RFID_MOSI | 53 | PB14 | FLASH_MOSI |
| 4 | PE5 | RFID_MISO | 54 | PB15 | FLASH_MISO |
| 5 | PE6 | RFID_RST | 55 | PD8 | TX3 (LoRa/ZigBee) |
| 6 | VBAT | — | 56 | PD9 | RX3 |
| 7 | PC13 | KEY2 | 57 | PD10 | LCD_PEN |
| 8 | PC14 | OSC32K_IN | 58 | PD11 | LCD_CS2 |
| 9 | PC15 | OSC32K_OUT | 59 | PD12 | LCD_CS1 |
| 10 | VSS | — | 60 | PD13 | LCD_MISO |
| 11 | VDD | — | 61 | PD14 | LCD_BLK |
| 12 | OSC_IN | 8MHz | 62 | PD15 | LCD_DC |
| 13 | OSC_OUT | 8MHz | 63 | PC6 | LCD_RES |
| 14 | NRST | RESET | 64 | PC7 | LCD_MOSI |
| 15 | PC0 | ADC1_IN10 (光照 0~10V) | 65 | PC8 | LCD_CLK |
| 16 | PC1 | ADC1_IN11 (烟雾 4~20mA) | 66 | PC9 | BEEP |
| 17 | PC2 | ADC1_IN12 (ADC 按键) | 67 | PA8 | WD_FEED 看门狗 |
| 18 | PC3 | KEY1 | 68 | PA9 | TX1 (调试) |
| 19 | VSSA | — | 69 | PA10 | RX1 (调试) |
| 20 | VREF- | — | 70 | PA11 | USB_DM |
| 21 | VREF+ | — | 71 | PA12 | USB_DP |
| 22 | VDDA | — | 72 | PA13 | SWDIO/JTMS |
| 23 | PA0 | TIM2_CH1 (V_OUT 0~10V) | 73 | NC | — |
| 24 | PA1 | TIM2_CH2 | 74 | VSS | — |
| 25 | PA2 | TX2 (WiFi/蓝牙) | 75 | VDD | — |
| 26 | PA3 | RX2 | 76 | PA14 | SWCLK/JTCK |
| 27 | VSS | — | 77 | PA15 | JTDI |
| 28 | VDD | — | 78 | PC10 | TX4 (4G/NB) |
| 29 | PA4 | ETH_CS | 79 | PC11 | RX4 |
| 30 | PA5 | ETH_CLK | 80 | PC12 | TX5 (RS485) |
| 31 | PA6 | ETH_MISO | 81 | PD0 | CAN_RX |
| 32 | PA7 | ETH_MOSI | 82 | PD1 | CAN_TX |
| 33 | PC4 | ETH_INT | 83 | PD2 | RX5 (RS485) |
| 34 | PC5 | ETH_RST | 84-88 | PD3~7 | 未接 |
| 35 | PB0 | WIFI/BLE_EN | 89 | PB3 | JTDO |
| 36 | PB1 | ZIGBEE/LORA_EN | 90 | PB4 | JTRST |
| 37 | PB2 | 4G/NB_EN | 91-93 | PB5~7 | 未接 |
| 38 | PE7 | WIFI_RST | 94 | BOOT0 | — |
| 39 | PE8 | BLE_RST | 95 | PB8 | 未接 |
| 40 | PE9 | LORA_RST | 96 | PB9 | 未接 |
| 41 | PE10 | ZIGBEE_RST | 97 | PE0 | 未接 |
| 42 | PE11 | 4G_RST | 98 | PE1 | 陀螺仪/未接 |
| 43 | PE12 | NB_RST | 99 | VSS | — |
| 44 | PE13 | LED1 | 100 | VDD | — |
| 45 | PE14 | LED2 | 46 | PE15 | LED3 |
| 47 | PB10 | I2C2_SCL (陀螺仪/RTC) | 48 | PB11 | I2C2_SDA |

### 串口分工（5 路，带硬件切换）

| 串口 | 脚 | 接什么 | 切换脚 |
|---|---|---|---|
| USART1 | PA9/PA10 | USB 转 TTL（CH340G 调试） | 无 |
| USART2 | PA2/PA3 | WiFi **或** 蓝牙 | PB0 (WIFI/BLE_EN) |
| USART3（全重映射） | PD8/PD9 | LoRa **或** ZigBee | PB1 (ZIGBEE/LORA_EN) |
| UART4 | PC10/PC11 | 4G **或** NB-IoT | PB2 (4G/NB_EN) |
| UART5 | PC12/PD2 | RS485（SP3485） | 无 |

> 切换用 SGM3157 模拟开关，同一路串口同时只能接一个模块。

---

## 二、VET6 节点：全部模块清单（15 页扒全，16 类）

| # | 模块 | 型号 | 页 | 关键网络 → MCU 脚 | 底层驱动要写什么 |
|---|---|---|---|---|---|
| 1 | MCU | STM32F103VET6 | p1 | 见上表 | — |
| 2 | 电源 | LMR33630ADDAR (DC-DC) | p2 | 5V/3.3V/3.8V 电源树 | 无（硬件） |
| 3 | WiFi | ESP-12F (ESP8266) | p3 | WIFI_TX/RX→USART2；RST→PE7；EN→PB0 | AT 指令透传 + 复位 + 通道切换 |
| 4 | 蓝牙 | RC6621A | p3 | BLE_TX/RX→USART2；RST→PE8 | AT 指令 + 主从配置 + 通道切换 |
| 5 | LoRa | 255mesh | p4 | LORA_TX/RX→USART3；RST→PE9 | HEX AT 配置 + 收发 |
| 6 | ZigBee | E18-MS1-PCB | p4 | ZIGBEE_TX/RX→USART3；RST→PE10 | 串口透传 + 组网 + 通道切换 |
| 7 | 4G | U16（92 脚座） | p5 | 4G_RX/TX→UART4；RST→PE11；PWRKEY→脚74 | AT+QMT 系列（EC600M 类）+ SIM + PWRKEY |
| 8 | NB-IoT | U20（SIM 座） | p6 | NB_RX/TX→UART4；RST→PE12 | AT 指令 + SIM + 通道切换 |
| 9 | LCD 触摸屏 | 2.4 寸 8P + 触摸 | p7 | CLK=PC8/MOSI=PC7/MISO=PC6/RES=PC6/DC=PD15/BLK=PD14/CS1=PD12/CS2=PD11/PEN=PD10 | SPI LCD + 触摸中断 |
| 10 | RFID | RC522（接口） | p7 | CS=PE2/SCK=PE3/MOSI=PE4/MISO=PE5/RST=PE6/IRQ | 软 SPI 读卡 + IRQ |
| 11 | Flash | W25Q16JVSSIQ | p8 | CS=PB12/CLK=PB13/MOSI=PB14/MISO=PB15 | SPI Flash 读写擦 |
| 12 | **看门狗** | **TPL5010DDCR** | p9 | WD_FEED→**PA8** | 喂狗 GPIO（旧笔记漏了） |
| 13 | **模拟量调理** | **TLV9001IDBVR×2 + ULC0511CDN** | p10 | 光照→PC0(IN10)、烟雾→PC1(IN11)、V_OUT←PA0(TIM2_CH1) | ADC 采集 + 0~10V 输出（旧笔记漏了） |
| 14 | RS485 / CAN | SSP3485 / TJA1050T/CM | p11 | 485=PC12/PD2；CAN=PD0/PD1 | Modbus RTU + CAN（如用） |
| 15 | **RTC + 陀螺仪** | **RX8010SJ + ICM 类** | p12 | I2C2=PB10/PB11；IRQ1/IRQ2 | RTC 读写 + 陀螺仪 I2C（旧笔记只写 RTC） |
| 16 | **以太网** | **SPI 网口 PHY（W5500 类）** | p13 | CS=PA4/CLK=PA5/MISO=PA6/MOSI=PA7/INT=PC4/RST=PC5 | SPI 以太网（旧笔记只写"ETH"） |
| 17 | USB 转串口 | CH340G | p14 | TX1/RX1↔PA9/PA10；USB_DM/DP↔PA11/12 | 无（硬件） |
| 18 | 蜂鸣器/按键/继电器 | HFD4/5-SR 等 | p15 | BEEP=PC9；KEY1=PC3/KEY2=PC13/ADC键=PC2；继电器 MCU_DIN/DOUT | 蜂鸣器 + 按键 + 继电器 GPIO |

---

## 三、Linux 网关：模块清单（18 页扒全，15 类）

CPU = i.MX6ULL（BGA 120 球）。**这是独立平台（跑 Linux），不是 STM32 工程能直接移植的**，列出来供你规划网关底层。

| 模块 | 型号 | 页 | 网络 | 底层要点 |
|---|---|---|---|---|
| CPU | i.MX6ULL | p1 | 见设备树 | Linux 设备树 + 驱动 |
| 电源 | LMR33630ADDAR | p2 | 电源树 | — |
| 双网口 | **RTL8201F-VB-CG ×2** | p3/p4 | ENET1/2_RXD/TX/CLK/MDIO/MDC | 双网卡驱动 |
| 蓝牙 | RC6621A | p5 | UART | 同节点 |
| LoRa/ZigBee | 255mesh / E18-MS1-PCB | p6 | UART | 同节点 |
| 4G | 模块座 | p7 | UART4 | 同节点 |
| NB-IoT | 模块座 | p8 | UART4 | 同节点 |
| LCD RGB | FPC1 + **SGM3157 电平切换** | p9 | LCD_DATA0~23/VSYNC/HSYNC/PCLK/DE | RGB 并口屏 + 16/24bit 切换 |
| SD 卡 | — | p10 | SD1_CLK/CMD/DATA0~3/CD | SDIO（注意图上标"SDIO 电平切换不建议使用"） |
| 看门狗 | **TPL5010DDCR** | p11 | WD_FEED | 喂狗 |
| 模拟量保护 | BZT52B12/SMF12A/SMF24A | p12 | ADC1_IN1/2/3 | TVS 保护 |
| RS485/CAN | AO3400A 等 | p13 | CAN1/RS485 | 总线驱动 |
| RTC+陀螺仪 | **RX8010SJ + ICM-20608-G** | p14 | I2C1_SCL/SDA | RTC + 六轴 |
| USB 转串口 | CH340G | p15 | USB_TTL | — |
| **USB HUB** | **CH334R** | p16 | USB_HUB2_DP/DM1~4 | 一转四 USB |
| **环境光+接近** | **AP3216C** | p17 | AP_INT, I2C | 光照/接近/红外 |
| 四串口扩展 | CH344Q | p17 | TXD/RXD1~4 | 多串口 |
| LED/按键 | — | p18 | LED1~3/KEY1~2 | GPIO |

---

## 四、对照 ZET6 工程：逐模块「改 / 加 / 复用」

ZET6 工程现状真相源：`ZET6_Project.ioc` + `Core/Inc/main.h` + `board.c` + `uart_app.c`。

| 模块 | ZET6 工程现状 | VET6 比赛板 | 结论 | 动作 |
|---|---|---|---|---|
| 调试串口 | USART2 = PA2/PA3 | USART1 = PA9/PA10 | **改** | UART_Debug 从 huart2→huart1；printf 重定向改 USART1 |
| 4G | USART1(PA9/10) = ML307C | UART4(PC10/11) = EC600M | **改+换协议** | 串口换 huart4；AT+MQTT→AT+QMT，ml307.c 重写 |
| Modbus/RS485 | UART4(PC10/11) @9600 | UART5(PC12/PD2) @9600 | **改** | UART_Modbus 从 huart4→huart5 |
| LoRa | 当前屏蔽(E22) | USART3(PD8/9) 255mesh | **加** | 开 USART3 全重映射；重写 255mesh HEX AT |
| ZigBee | 无 | USART3(PD8/9) E18 | **加** | 与 LoRa 共用 USART3 + PB1 切换 |
| WiFi | 仅 PA8 供电 | USART2(PA2/3) ESP-12F | **加** | 恢复 USART2 作 WiFi；重写 AT（原网络层思路可复用） |
| 蓝牙 | 无 | USART2(PA2/3) RC6621A | **加** | 与 WiFi 共用 + PB0 切换 |
| LED1/2/3 | PC13/PC14/PC15 | **PE13/PE14/PE15** | **改** | main.h 宏改 PE13~15 |
| 蜂鸣器 | PB9 | **PC9** | **改** | BUZZ 宏改 PC9 |
| 按键 | PA1/PA4/PA5/PA6/PA7 (5键) | PC3(KEY1)/PC13(KEY2) + ADC键PC2 | **改+减** | s_inport 改 2 键 + 1 ADC 键 |
| RFID | PC0/PC1/PC4/PC5/PC2 | **PE2/PE3/PE4/PE5/PE6** | **改** | rc522 5 个宏全改；注意 PC0/1 让给 ADC |
| ADC 旋钮 | PA0(IN0)/PC3(IN13) 双旋钮 | PC0(IN10)光照/PC1(IN11)烟雾/PC2(IN12)ADC键 | **改+换用途** | 通道与换算公式全换 |
| 风扇 PWM | TIM8_CH1 = PC6 | 新板无 PWM 风扇（改 RS485 步进电机） | **删/换** | fan.c 停用；改 RS485 步进电机驱动 |
| 调光输出 | 无 | TIM2_CH1 = PA0 (0~10V) | **加** | 新增 TIM2 PWM + 运放控制 |
| 看门狗 | IWDG（软件） | **TPL5010 (PA8 喂狗)** | **加** | 新增硬件喂狗 GPIO（注意 PA8 现是 WIFI_PWR，冲突！） |
| 以太网 | 无 | W5500 类 SPI 网口 | **加** | 新增 SPI 以太网驱动 |
| 陀螺仪/RTC | 无 | PB10/PB11 I2C2 | **加** | 新增 I2C 驱动 |
| Flash | 内部 Flash 存参 | 板载 W25Q16 (PB12~15) | **加** | 可选：外置 Flash 驱动 |
| USB 转串口 | CH340G（已有） | CH340G | **复用** | 硬件一致 |
| CAN | 无 | PD0/PD1 | **加（可选）** | 如需 CAN 再写 |

### ⚠ 两个硬冲突（必须在改之前想清楚）

1. **PA8 冲突**：ZET6 工程里 PA8 = `WIFI_PWR`（WiFi 供电脚，board.h 里登记为输出通道）；新板上 PA8 = `WD_FEED`（看门狗喂狗）。**同一个脚两种用途**——换板时必须二选一，不能两个都接。
2. **PC0/PC1 冲突**：ZET6 工程里 PC0/PC1 = RFID 的 CS/SCK；新板上是光照/烟雾 ADC。RFID 挪到 PE2~PE6 后这两脚才腾出来，改动是成组的，不能只改一半。

---

## 五、底层驱动编写清单（按优先级，别漏）

### 第一梯队：骨架（换板后能复用，先在 ZET6 跑稳）
- [ ] 板级抽象 `board.c`：通道↔引脚映射收敛到一处（已有，换板只改这一层）
- [ ] 非阻塞定时 `Timer_Expired`、DWT 延时（已有，复用）
- [ ] 按键状态机 `Key.c`：逻辑复用，只换引脚表
- [ ] 内部 Flash 存参 `flash_param.c`：复用
- [ ] Modbus RTU `modbus_rtu.c`：协议复用，只换串口通道

### 第二梯队：必改脚位（换板必动，现在先规划）
- [ ] LED / 蜂鸣器 / 按键：main.h 宏 + board.c 映射表
- [ ] RFID：5 个宏（→PE2~6）
- [ ] ADC：通道 0/13 → 10/11/12，换算公式改
- [ ] 调试串口 / 4G / Modbus：uart_app.c 的 huart 映射 + .ioc 重配

### 第三梯队：新增模块（新板才有，按赛题需要写）
- [ ] CFM 切换脚 PB0/PB1/PB2（WiFi-BLE / LoRa-ZigBee / 4G-NB）
- [ ] 255mesh LoRa（HEX AT）
- [ ] E18 ZigBee（透传）
- [ ] ESP-12F WiFi（AT）
- [ ] RC6621A 蓝牙（AT）
- [ ] EC600M 4G（AT+QMT）—— 重写 ml307.c 或新建模块
- [ ] TPL5010 看门狗喂狗（PA8，注意冲突）
- [ ] W25Q16 SPI Flash（可选）
- [ ] W5500 类 SPI 以太网（可选）
- [ ] ICM 陀螺仪 + RX8010SJ RTC（I2C2，可选）
- [ ] RS485 步进电机（换掉风扇 PWM）
- [ ] 0~10V 调光输出（TIM2_CH1 + 运放）

> 网关（i.MX6ULL）另算一套 Linux 驱动，不在 STM32 工程范畴；需要时单独立项。

---

## 六、和旧笔记的关系

- 旧 `引脚对照表-竞赛资料两份原理图`：串口分工、80 脚映射正确，本文沿用并补全到 100 脚。
- 本文**新增/纠正**：VET6 的看门狗 TPL5010（PA8）、运放 TLV9001、SPI 网口、陀螺仪、网关的 RTL8201F 双网口、CH334R、AP3216C、ICM-20608；以及 GPIO 冲突提醒。
- 底层编写**以本文模块清单为准**，按 18 项逐个核对，不要漏。
