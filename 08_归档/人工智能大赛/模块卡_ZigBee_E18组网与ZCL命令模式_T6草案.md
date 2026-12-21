---
类型: 知识
状态: 归档
标签: [STM32, SPL, ZigBee, 组网, 协议帧, 中断, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 平台实验例程 实验9-1/9-2（zigbee.c/h、main、usart.c）+ 实验指导书实验9 + STM32节点原理图 p4
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：E18 ZigBee 组网与 ZCL 透传（T6 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T6 产物，对应平台实验 **P9 实验9**（9-1 串口1-ZigBee透传 + 9-2 组网通信）。
> 本卡主题：**私有二进制命令帧（`0x55 + len + payload + XOR8`）+ 组网配置（角色/PANID/配网窗口）+ ZCL 命令模式数传 + 按键菜单**。
> 与 LoRa 共用 USART3 与 PB1，**两模块不能同时在线**，事实见 [[模块卡_LoRa_255Mesh_参数配置与双向收发_T6草案]] §3，本卡只讲切换动作。
> **未编译、未上板**；帧格式与命令码来自源码与指导书，未经模块实测。

材料源基路径（只读）：`P/09_实验9-ZIGBEE组网通信/`（9-1、9-2）。

## 1. 结论先行

1. **协议是"帧头 + 长度 + payload + 异或校验"的自定义二进制帧**，帧头恒为 `0x55`，`buf[1]` 是 payload 字节数，payload 首两字节固定 `CmdType + CmdCode`，末字节为前段异或（`zigbee.c:14-19`、`45-53`）。与 LoRa 的 ASCII `ATWR/ATRD` 是**两套完全不同的协议**，虽然硬件通道相同。
2. **`CmdType >= 0x80` 是"模块主动上报"，`< 0x80` 是"本机命令应答"**。`0x80` 为系统通知、`0x82` 为 ZCL 透传上报数据——这两个是"下行数据入口"，但 `zigbee_receive_process()` **只打印日志，不解析业务 payload**（`zigbee.c:346-374`），所以实验层的"数传"没有落地到变量。
3. **组网是"先读状态再决定路径"**：读状态得 `net_status==0x00`（已组网）就**只开配网窗口，跳过角色与 PANID 配置**；否则走"设角色 → 设 PANID → 开配网"（`zigbee.c:222-...`）。这意味着**要改 PANID 必须先退网**，否则静默沿用旧网。
4. **单条命令最坏阻塞 20×200ms = 4s**（`ZIGBEE_MAX_RETRY=20`、`ZIGBEE_TIMEOUT_MS=200`，`zigbee.c:7-8`）。一次上电配置（读状态 + 设角色 + 设 PANID + 开配网）最坏可到十几秒，界面在此期间无响应。
5. **通道切换必须软件做**：PB1 高=ZigBee、低=LoRa（`zigbee.h:8-10`、`551-567`）。9-1/9-2 都在初始化里显式 `UART_Switch_To_Zigbee()`；而 **LoRa 工程从不切 PB1**——反向不成立，详见 LoRa 卡 §8。
6. 本实验的上层交互是**按键菜单**：9-2 用 EXTI 的 KEY1(PC3)/KEY2(PC13) + ADC 按键选择"读状态/组网/停配网/退网/进透传"，是一套完整的"无串口助手也能操作"的现场流程。

## 2. 职责

| 文件 | 职责 |
| --- | --- |
| `zigbee.c` | 命令表（读状态/开配网/关配网/软重启/进透传）、XOR8 校验、发送并等应答（过滤异步帧）、状态应答解析、组网编排、ZCL 命令模式发送、透传进出 |
| `zigbee.h` | PB1/PE10 引脚宏、USART3 间接层、`ZIGBEE_INFO` 结构体（网络状态/角色/MAC/信道/PANID/短地址）、API 声明 |
| `9-2 USER/main.c` | 角色宏（COORD/ROUTER/END/SLEEP_END）、PANID 宏（`0x1234`）、按键事件标志、LCD 局部刷新缓存 |
| `9-1 USER/main.c` | 自带一份精简版 `ZIGBEE_IO_Init/Restart/Switch`（**不含协议栈**），只做通道切换 + 复位 + 透传 |

## 3. 引脚与接口

| 项 | 值 | 证据 |
| --- | --- | --- |
| 与 MCU 接口 | USART3 **全重映射** PD8(TX)/PD9(RX)，115200 8N1 | T2 事实卡 §2 第 69 脚；`9-2/USER/main.c:53` |
| 通道切换 | PB1 `ZIGBEE_LORA_EN`：**高=ZigBee，低=LoRa** | `zigbee.h:8-10`；`zigbee.c:551-567` |
| 复位 | PE10 `ZIGBEE_RST`：推挽，**高=复位脉冲、常态低** | `zigbee.h:13-15`；`zigbee.c:516-549` |
| 模块型号 | E18-MS1-PCB（图纸 p4，另有 P2 调试口 SWIM） | T2 事实卡 §2 第 106 行 |
| 缓冲规模 | `USART_REC_LEN`＝200（USART3 接收），发送缓冲 `ZIGBEE_TX_BUF_MAX`＝256 | `zigbee.c:9` |
| 角色/PANID | `ZIGBEE_DEV_TYPE` 默认 **ROUTER**；`ZIGBEE_PANID`＝`0x1234` | `9-2/USER/main.c:17-23` |
| 超时/重试 | 200ms × 20 次 | `zigbee.c:7-8` |

## 4. 初始化序列

**9-2（组网实验）**：`delay_init` → `Usart1_Init(115200)` → `Usart3_Init(115200)` → `LCD_Init` → `TIM3_Int_Init(999,7199)` → `ADC1_Init`（ADC 按键）→ `KEY1_EXTI_Init`(PC3) / `KEY2_EXTI_Init`(PC13) → `ZIGBEE_IO_Init()`（PB1 输出并**置高**＝选 ZigBee；PE10 输出并**置低**＝不复位）→ `UART_Switch_To_Zigbee()` → `Zigbee_Module_Restart()`（低 20ms → 高 20ms → 低）→ 3×1000ms 等待启动 → `Zigbee_ExitTransMode()`（发 `+++` 切命令模式）→ `Zigbee_ReadModuleStatus()` 上电读一次。证据 `9-2/USER/main.c:46-80`；`zigbee.c:516-549`、`476-505`。

**9-1（透传实验）**：`Usart1_Init` → `Usart3_Init` → `LCD_Init` → `TIM3_Int_Init` → `ZIGBEE_IO_Init()` → `UART_Switch_To_Zigbee()` → `Zigbee_Module_Restart()` → 主循环空转（透传由 USART2/3 中断对穿）。证据 `9-1/USER/main.c:40-58`。

**组网编排（`ZIGBEE_Module_Init_Network`）**：
1. 发 `55 03 00 00 00` 读状态 → 解析 `net_status`。
2. 若 `0x00`（已组网）：直接“开配网”`55 03 00 02 02`（180s），**不改角色/PANID**。
3. 否则：`Zigbee_SetDeviceType(dev_type)` → 组 PANID 帧（`0x00,0x08,panid_H,panid_L` + XOR）→ 发并等 `0x00 0x08` 应答 → 开配网。
4. 每步失败有独立错误码（-1 读状态 / -2 角色 / -3 PANID / -4 配网）。

证据 `zigbee.c:222-312`。

## 5. 对外 API

| 函数 | 作用 | 帧 / 行为 | 证据 |
| --- | --- | --- | --- |
| `ZIGBEE_IO_Init()` | PB1/PE10 方向与初值 | PB1=1（ZigBee）、PE10=0 | `zigbee.c:516-537` |
| `Zigbee_Module_Restart()` | 硬复位 | 低 20 → 高 20 → 低 | `zigbee.c:538-549` |
| `UART_Switch_To_Zigbee()/To_LoRa()` | 通道切换 | PB1 置 1 / 清 0，各 `delay_ms(10)` | `zigbee.c:551-567` |
| `Zigbee_ReadModuleStatus()` | 读全部状态 | 发 `55 03 00 00 00`，等 `0x00 0x00` | `zigbee.c:375-395` |
| `Zigbee_OpenPermitJoin()` | 开配网 180s | 发 `55 03 00 02 02` | `zigbee.c:396-424` |
| `Zigbee_CloseNet()` | 关配网 | 发 `55 03 00 03 03` | `zigbee.c:425-443` |
| `Zigbee_LeaveNetwork()` | 退网 | 见源码 | `zigbee.c:444-475` |
| `Zigbee_EnterTransMode()/ExitTransMode()` | 进/出透传 | 进：带参帧；出：裸 `"+++"` + 500ms | `zigbee.c:476-505` |
| `Zigbee_SetDeviceType(t)` | 设角色 0/1/2/3 | 见源码 | `zigbee.c:182-221` |
| `Zigbee_SendData_CommandMode(dst,data,len)` | ZCL 命令模式数传 | 见 §6 | `zigbee.c:313-345` |
| `zigbee_receive_process(buf)` | 收帧统一入口 | **仅打印**，不解析业务 | `zigbee.c:346-374` |
| `Zigbee_SendCmd_WaitAck(...)`（static） | 发送 + 校验应答 | 丢弃 `0x80` 异步帧，非预期应答也解析后继续等 | `zigbee.c:108-180` |

## 6. 调用链

**配置期**：`main` → `ZIGBEE_Module_Init_Network(0x1234, ROUTER)` → `SendCmd_WaitAck` 循环：清缓冲 → 置标志 0 → `print_hex_buf` 打印待发帧 → `USART3TxData_hex` →（50ms）→ 200ms 内轮询 `Flag_Zigbee_Usart_Receive` → 若 `buf[0]==0x55`：取 `payload=&buf[2]`，`type==0x80` 直接丢；`type/code` 匹配则拷 payload 返回 0；否则打印"非预期应答"后**继续等**。

**数据期（命令模式）**：`Zigbee_SendData_CommandMode(dst, data, len)` → 组 payload：`0x02(TYPE_ZCL_SEND)` `0x0F(ZCL_CMD)` `0x00(EP_idx+sendMode)` `dst_L dst_H` `0x01(dstEP)` `0x00(seq)` `0x00(direction)` `0x08 0xFC(cluster 0xFC08)` `0x00 0x20(manu)` `0x00(ack mode)` `0x00(extData)` + 用户数据 → XOR8 → `0x55 + len + payload` → 等 `0x02 0x0F` 应答。

**接收期**：`USART3_IRQHandler`（逐字节入 `USART3_RX_BUF` + 置 `Flag_Usart3_Receive` + 超时置 2）→ 主循环判 `Flag && !Count_Timer3_value_USART3_receive_timeout` → `zigbee_receive_process()`。**注意：9-2 的主循环数据分支实际由按键触发配置，自动上报只打日志。**

## 7. 中断与 DMA

- 无 DMA、无 IDLE；USART3 RXNE 逐字节 + 标志 + TIM3 200ms 超时计数（`9-2/SYSTEM/usart/usart.c:404-426` 区段，`Count_Timer3_value_USART3_receive_timeout = 2`）。
- 另有两路 EXTI：PC3（KEY1）、PC13（KEY2），中断只置标志；ADC 按键（PC? 由 `adc_key` 模块扫描）走轮询。
- **判帧靠超时而非长度**：协议头里有长度域，但接收端**没有按 `buf[1]` 截断**，只要 200ms 内没新字节就把整段缓冲当一帧交给解析，故 `SendCmd_WaitAck` 里必须再查 `buf[0]==0x55` 兜底。

## 8. 已知坑

1. **自动上报只打印、不落地**（`zigbee.c:346-374`）：`0x82` 分支只有一句 `printf("ZIGBEE:收到ZCL透传上报数据")`，payload 里的温湿度/控制量没有被解析成变量，也没有回调钩子。**想用它做实际数传，必须自己在该函数里加解析——这是本实验与"能用的产品"之间唯一缺的一块。**
2. **"已组网就跳过配置"是个双刃剑**（`zigbee.c:236-...`）：模块出厂若已带旧 PANID，上电读状态为 `0x00`，则新 PANID 永远不会写入，现象是"配置全 OK 但就是不通"；正确做法是先 `Zigbee_LeaveNetwork()` 再组网。
3. **`Zigbee_SendData_CommandMode` 等的是自己的发送确认**（`expect 0x02,0x0F`），**不是对端收到**的确认。因此"发送成功"只代表本机模块收下了这帧，空口丢了也返回 0。
4. **单命令 4s 阻塞 + 组网多步串联**：`SendCmd_WaitAck` 内 `delay_ms(1)` × 200 × 20；组网最坏 4 命令 ≈ 16s，期间 LCD 不刷、按键不响应。上电首次配置时"屏幕卡住十几秒"是正常现象，不是死机。
5. **`payload_len` 取自 `recv_buf[1]` 且不做上限校验**（`zigbee.c:346-348`）：`total_frame_len = 2 + payload_len` 最大 257，而缓冲仅 200；噪声里出现 `0x55 0xFF` 会让打印/统计越界读。
6. **9-1 注释写"PE9 PE10"但只用 PE10**（`9-1/USER/main.c:74`）：PE9 是 `LORA_RST`（T2 事实卡 §2 第 80 行），此处注释属复制残留，代码正确、注释误导。
7. **PB1 只由 ZigBee 侧主动拉**：9-1/9-2 都置高；**LoRa 工程完全不拉**（见 LoRa 卡 §8.1）。跨工程混烧时若先跑 ZigBee 再跑 LoRa，PB1 可能停在"高"而 LoRa 全哑。
8. **`ZIGBEE_RESET`/`ZIGBEE_CLOSE_NET`/`ZIGBEE_ENTER_TRANS` 标了 `__attribute__((unused))`**（`zigbee.c:15-18`）：即编译期就声明了"这几条没被用到"，其中"软重启"与"关配网"各有独立函数实现，命令常量表与实际调用路径**不是一一对应**，读代码时别按常量表推断行为。
9. **`0xFC08` cluster 与 `0x20 0x00` 制造商码硬编码**（`zigbee.c:327-333`）：对接非本厂设备或换 cluster 时必改，且没有参数化入口。
10. **应答过滤依赖 `type==0x80` 丢弃**：若模块固件用其他值做异步通知（如 `0x81`），会被当"非预期应答"打印并**继续等**，表现为日志刷屏 + 超时变慢。

## 9. 可复用边界

- **可复用**：`0x55 + len + payload + XOR8` 这种"定长头 + 异或校验"的帧结构足够轻量，适合 MCU 侧现场调试；`SendCmd_WaitAck` 的"发送 → 过滤异步帧 → 匹配 type/code → 拷贝 payload"骨架可直接搬到其他带应答的私有协议；`ZIGBEE_INFO` 的"先清零再按状态位填"的解析习惯（`zigbee.c:289-303`）避免了脏数据残留。
- **强绑定**：命令码表、`0xFC08` cluster、`AT+...` 式的 `+++` 透传切换、`AT+ADS` 类参数，全部是 E18/该固件私有；`net_status` 的 `0x00/0x22/0xFF` 三态也是私有语义。
- **不可直接复用**：`zigbee_receive_process`（不解析业务，等于空壳）；9-1 的精简 `ZIGBEE_IO_Init`（只切引脚，无协议栈，不能当组网工具用）。
- **与 LoRa 卡的关系**：同 USART3、同 PB1，**互斥**；两卡都按"通道切换 -> 复位 -> 配置 -> 收发"四段式组织，可对照阅读但帧协议不可混用。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| 帧格式与命令表 | `9-2/HARDWARE/ZIGBEE/zigbee.c:14-19` |
| XOR8 校验范围 | `zigbee.c:45-53` |
| 超时 200ms / 重试 20 | `zigbee.c:7-8` |
| `SendCmd_WaitAck` 的过滤与匹配 | `zigbee.c:108-180` |
| 组网三分支（已组网跳过配置） | `zigbee.c:222-312` |
| ZCL 发送帧逐字节构造 | `zigbee.c:313-345` |
| 接收只打日志 | `zigbee.c:346-374` |
| PB1/PE10 与两向切换 | `zigbee.h:8-15`；`zigbee.c:516-567` |
| 9-2 上电全序列 | `9-2/USER/main.c:46-80` |
| 角色与 PANID 宏 | `9-2/USER/main.c:17-23` |
| 9-1 注释 PE9/PE10 瑕疵 | `9-1/USER/main.c:74` |
| USART3 中断与 200ms 超时 | `9-2/SYSTEM/usart/usart.c:404-426` |

## 11. 验证边界

- 未编译、未上板；**"两节点组网 + 双向数传"的完整现象没有实测证据**，本卡只保证"代码意图与帧结构"读通。
- 组网耗时、入网成功率、`0x22`（入网中）到 `0x00`（已组网）的迁移时间未测。
- 模块实际固件是否接受 `Zigbee_EnterTransMode()` 的带参帧、`+++` 是否需保护时间（前后静默）均未验证。
- 与备赛方案无直接对应关系（备赛 C 位是 4G/WiFi），本卡事实**不回填备赛文档**。
