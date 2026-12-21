---
类型: 知识
状态: 归档
标签: [STM32, SPL, WIFI, AT指令, UART, 中断, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 平台实验例程 实验7-1/7-2（esp12.c/h、usart.c、main）+ 实验8-1 引脚注释 + 实验指导书实验7 + STM32节点原理图 p3
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：ESP-12F WiFi 的 AT 驱动与双节点 TCP 透传（T6 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T6 产物，对应平台实验 **P7 实验7**（7-1 串口1-串口2透传 + 7-2 WiFi 数据收发）。
> 本卡主题：**ESP-12F 的 AT 指令驱动（STA/AP 双角色）+ `+IPD` 解析 + TCP 双向透传**。
> 7-1 是纯串口透传（无 WiFi 驱动），链路事实归 [[基础卡_SYSTEM五模块与SPL工程模板_T3草案]] §6，本卡只在 §7 补"中断内转发"的差异。
> **未编译、未上板**；所有 AT 应答码与寄存器值均来自源码静态阅读与指导书，未经模块实测。

材料源基路径（只读）：`P/07_实验7-WIFI模块数据收发/`（7-1、7-2 两个工程）。

## 1. 结论先行

1. **WiFi 模块不是"发指令的从机"，而是被当成一根带握手的长距离串口**。7-2 的两个角色互不通信：节点1（STA）连节点3（AP）的 TCP 服务器，之后各自把 UART1（PC 串口助手）与 UART2（ESP-12F）对穿。
2. **两侧发送路径不对称**：STA 侧用 `AT+CIPMODE=1` + `AT+CIPSEND` 进入**透传裸发**，之后串口写什么就发什么；AP 侧用 `AT+CIPSEND=0,<len>` **每帧一次握手**，靠 20ms 静默做帧聚合。
3. **AT 等待计数器的类型是个硬伤**：`cuntdelay` 声明为 `uint8_t`（`esp12.c:4`），却被拿去和 `1000/3000/5000/30000` 毫秒比较。uint8 最大 255，条件 `255 < 5000` 恒真、自增回绕到 0 后继续恒真——**除"收到预期应答"外，所有等待都不会超时退出**，函数里写的超时参数形同虚设（详见 §8.1）。
4. **复位极性存疑，暂不裁决**：`WIFI_HardReset()` 先拉高 200ms、再拉低 800+1000ms（`esp12.c:38-47`）。ESP-12F 的 RST 惯例是低有效，若 PE7 直连 RST，这段代码等于"正常 200ms 后把模块按住 1.8s"。代码与惯例相反，但未见原理图级走线与上板波形，**登记为待核不判错**（§8.2）。
5. AP 侧把 TCP 链路号**硬编码为 0**（`AT+CIPSEND=0,%d`，`esp12.c:301`），多客户端接入时只有第 0 路能发。
6. 引脚事实与 [[08_归档/人工智能大赛/事实卡_比赛节点板引脚与模块_T2草案|T2 事实卡]] 一致：**USART2（PA2/PA3）+ PE7 复位 + PB0 通道切换**（PB0 由 8-1 的注释文档化，见 §3）。

## 2. 职责

| 文件 | 职责 |
| --- | --- |
| `esp12.c` | AT 收发与等待、硬件复位、STA/AP 两种初始化、`+IPD` 状态机解析、AP 侧串口聚合发送、`+++` 退出透传 |
| `esp12.h` | 全参数宏（SSID/密码/信道/端口/TCP 服务器 IP）、串口与缓冲的间接层（`WIFI_TX_STR`→`USART2TxStr` 等） |
| `main.c`（7-2） | 编译期用 `NODE_1 / NODE_3` 宏二选一；初始化后主循环只调用 `WIFI_AP_SendSerialData()` |
| `usart.c` | USART1/2 的 115200 8N1 初始化；7-1 版本额外在中断里做逐字节对穿 |

要点：**驱动没有任何"数据就绪"抽象**，收发全靠全局标志 `Flag_Usart2_Receive` 与缓冲 `USART2_RX_BUF`，业务层每轮都要自己判标志、自己清缓冲。

## 3. 引脚与接口

| 项 | 值 | 证据 |
| --- | --- | --- |
| 与 MCU 接口 | USART2，PA2(TX)/PA3(RX)，115200 8N1，**与蓝牙共用、由 PB0 切换** | `esp12.h:29-35`；`7-2/USER/main.c:30`；`8-1/USER/main.c:14-17` |
| 通道切换脚 | PB0 `WIFI_BLE_EN`：低=WiFi，高=蓝牙 | `8-1/USER/main.c:14-17`、`28-29`；T2 事实卡 §2 第 35 脚 |
| 复位脚 | PE7 `WIFI_RST`，推挽输出 | `esp12.h:25-27`、`esp12.c:21-33` |
| 模块角色 | 节点1 STA（`CWMODE=1`）／节点3 AP+TCP Server（`CWMODE=2`） | `esp12.c:215-231`、`341-369` |
| AP 热点参数 | SSID `ESP_AP01`，密码 `12345678`，信道 1，加密 3，网关 IP `192.168.4.1` | `esp12.h:11-16` |
| TCP 端口 | 8080（Server 与 Client 共用同一宏组） | `esp12.h:16`、`21-22` |
| 缓冲规模 | `USART_REC_LEN`＝200 字节（串口层），`WIFI_RESP_LEN`＝256（拼 AT 命令用） | `07-1/SYSTEM/usart/usart.h`；`esp12.h:35` |
| 与备赛关联 | 备赛方案的"WiFi 传 RFID"即以此通道为载体（地图 C4 已确认相关，只对照不混写） | 地图 §5 C4 |

## 4. 初始化序列

**节点1（STA）**：`WIFI_RST_GPIO_Init()` → `WIFI_HardReset()` → `AT` → `AT+CWMODE=1` →（500ms）→ `AT+CWJAP="SSID","PWD"`（等 `OK`，5000ms）→ 置 `flag_wifi_init_done`；随后 `WIFI_TCP_Transparent_Init()`：`AT+CIPMUX=0` → `AT+CIPSTART="TCP","192.168.4.1",8080`（等 `CONNECT`）→ `AT+CIPMODE=1` → `AT+CIPSEND`（等 `>`）。证据 `esp12.c:215-251`、`main.c:49-51`。

**节点3（AP）**：`WIFI_RST_GPIO_Init()` → `WIFI_HardReset()` → `AT` → `AT+CWMODE=2` →（500ms）→ `AT+CWSAP="ESP_AP01","12345678",1,3` → `AT+CIPMUX=1` → `AT+CIPSERVER=1,8080` → `ESP12_WaitConnect(30000)` 等客户端 `0,CONNECT` → 置 `flag_wifi_init_done` + `flag_wifi_ap_server`。证据 `esp12.c:341-369`。

**关键设计意图（源码注释明写，值得保留）**：`ESP12_WaitConnect()` 进入时**故意不清接收缓冲**（`esp12.c:88-89`），因为"节点在线、网关重启"时 `0,CONNECT` 可能在进入函数前就已到达，清掉就永远等不到。这是本驱动里唯一带经验注释的地方。

## 5. 对外 API

| 函数 | 作用 | 关键行为 | 证据 |
| --- | --- | --- | --- |
| `WIFI_RST_GPIO_Init()` | PE7 推挽输出 | 初始化后立即拉低 | `esp12.c:21-33` |
| `WIFI_HardReset()` | 硬复位 | 高 200ms → 低 800+1000ms，清两个标志 | `esp12.c:38-47` |
| `ESP12_SendAT_WaitResp(cmd,resp,timeout_ms)`（static） | 发 AT 并等关键字 | 清缓冲 → 发 → 每 1ms 轮询标志 → `strstr` 匹配 | `esp12.c:52-74` |
| `ESP12_WaitConnect(timeout_ms)`（static） | 等 `0,CONNECT` | 逐字节状态机匹配，**不清缓冲**，用 `processed` 游标续扫 | `esp12.c:79-115` |
| `ESP12_AP_IPD_Parse(ch)` | `+IPD,<link>,<len>:<data>` 解析 | 8 态机；仅 case7 把 payload 逐字节转 USART1 | `esp12.c:134-210` |
| `WIFI_STA_Mode_Init()` | STA 连接热点 | 见 §4 | `esp12.c:215-231` |
| `WIFI_TCP_Transparent_Init()` | STA 连服务器并进透传 | `CIPMODE=1` + `CIPSEND` | `esp12.c:236-251` |
| `WIFI_AP_Mode_Init()` | AP + Server | 见 §4 | `esp12.c:341-369` |
| `WIFI_AP_SendSerialData()` | AP 侧把串口助手数据发到 TCP | 20ms 聚合 → `CIPSEND=0,len` → 等 `>` → 逐字节发 → 等 `SEND OK` | `esp12.c:256-336` |
| `WIFI_Exit_Transparent()` | 退出透传 | 1200ms → `+++` → 1200ms | `esp12.c:374-379` |

## 6. 调用链

**节点1（上行，无需软件干预）**：UART1 收到字节 → `USART1_IRQHandler` 入缓冲并置 `Flag_Usart1_Receive`；由于已 `CIPMODE=1`，USART2 侧模块自行把"串口收到的数据"发到 TCP —— **透传由模块完成，MCU 不再参与发送**。下行：模块吐出 `+IPD` 或被透传裸数据 → `USART2_IRQHandler` 入缓冲 → 主循环未消费（STA 侧无解析调用）→ 实际依赖串口助手侧观察。

**节点3（双向都要软件）**：上行 `WIFI_AP_SendSerialData()`：`flag_wifi_ap_server && Flag_Usart1_Receive` → **20ms 静默聚合**（`esp12.c:268-283`）→ 关中断取长度、拷贝到 `txbuf`、清缓冲 → `AT+CIPSEND=0,<len>` → 500ms 内等 `>` → 逐字节写 USART2 → 500ms 内等 `SEND OK`（注释说明：不等会撞 `busy s...`）。下行：应在 USART2 中断里调用 `ESP12_AP_IPD_Parse(ch)` 逐字节解析（`esp12.c:134-210`）。

## 7. 中断与 DMA

- 无 DMA，无 IDLE 中断，全靠 RXNE 逐字节。
- **7-2**：`USART2_IRQHandler` 只做"入缓冲 + 置标志 + 超时计数置 2"，解析放到主循环，**中断很短**——这是本批工程里中断写法最好的一处。
- **7-1（透传实验）**：中断里**逐字节阻塞转发**——`USART1_IRQHandler` 收到一个字节就 `USART2TxChar()`（内部 `while(TXE==RESET)` 死等），反向亦然（`7-1/SYSTEM/usart/usart.c:65-78`、`130-146`）。115200 下 1 字节约 87µs，方向键流式发数据时中断占用率接近饱和，**这是"能透传但不该学"的写法**。
- TIM3 提供 1ms 时基，`Count_Timer3_value_USART2_receive_timeout = 2` 表示 200ms 判帧（`timer.c` 递减），但 **7-2 的主循环并不读这个超时变量**，判帧实际由固定 `delay_ms` 完成。

## 8. 已知坑

1. **`cuntdelay` 类型溢出，超时永不生效（本卡最严重）**。`uint8_t cuntdelay`（`esp12.c:4`）与 `uint32_t timeout_ms` 比较：`timeout_ms > 255` 时 `cuntdelay` 从 0 递增到 255 后自增回绕为 0，条件永远成立 → **死循环**，只有 `strstr` 命中才退出。受影响调用：`AT+CWJAP`（5000）、`CIPSTART`（3000）、`WaitConnect(30000)`。**任何一次模块不回预期应答，节点就卡死在这一行，且没有任何错误返回可被上层感知。**
2. **复位极性未定**。高 200ms → 低 1.8s（`esp12.c:40-43`）与 ESP-12F "RST 低有效"的惯例相反；若 PE7 接的是 RST，则应"低有效脉冲 + 释放高"。当前写法在真板上的实际效果**未验证**（也可能 PE7 经三极管反相，或接的是 EN/CH_PD）。上板第一件事应量 PE7 波形与模块启动。
3. **AP 侧只认 0 号连接**：`AT+CIPMUX=1` 允许多连接，但发送固定 `CIPSEND=0,%d`（`esp12.c:301`），且 `+IPD` 解析把 link id 读进 `ipd_link` 后**从不使用**（`esp12.c:171`）——多客户端场景下收也分不清、发也只发一路。
4. **`ipd_len` 无上限校验**：`+IPD,0,9999:` 会把状态机推进到 case7 并连续吞掉 9999 字节才复位，期间正常数据全被当 payload 转走。
5. **20ms 聚合期间不喂业务**：`WIFI_AP_SendSerialData()` 内部 `delay_ms(1)` × 20 忙等（`esp12.c:271-283`），AP 节点在此期间不处理按键/LCD/传感器；同一原因，连续两帧间隔若小于 20ms 会被并成一帧。
6. **200 字节缓冲会静默回绕**：串口层 `USART1_RX_STA/ USART2_RX_STA` 超 `USART_REC_LEN-1` 直接归 0（`usart.c` 中断内），一次 `CIPSEND` 超过 200 字节时 `txbuf` 拷贝的 `len` 与真实字节数会错位。
7. **`ESP12_IPD_Reset(ch)` 把失配字符补发到 USART1**（`esp12.c:120-129`）：只要线路噪声里出现 `+IP` 开头，字节会被当作"非 IPD 数据"转发，**上行数据流里会掺入残留字符**，下游若按 JSON 解析会失败。
8. **STA 侧下行无人解析**：节点1 工程没有调用任何解析/显示函数，收包只在缓冲里；"双向透传"的实验现象实际由模块透传特性完成，不是 MCU 代码。
9. **`+++` 退出透传只是"发了"，不校验**（`esp12.c:374-379`）：固定 `delay_ms(1200)` 兜底，模块若不退（如正处于数据发送中），后续 AT 全部落到透传通道——典型"静默失败"。

## 9. 可复用边界

- **可复用**：`SendAT_WaitResp` 的骨架（清缓冲→发送→轮询标志→`strstr` 匹配）是所有 AT 模块的通用范式，前提是把计数改成 `uint16_t/uint32_t` 并加返回值检查；`WaitConnect` 的"进入前不清缓冲 + `processed` 游标续扫"思想在"一次性事件可能早到"的场景（模组上电通知、入网成功广播）值得照搬。
- **强绑定**：`+IPD` 解析绑死 ESP8266 的文本格式；`CIPMODE=1` 透传绑死"单连接 + 只发不收的裸流"语义；AP 侧 `CIPSERVER` 参数绑死 8080。
- **不可直接复用**：把 `ESP12_AP_IPD_Parse` 当通用帧解析器——它靠字符状态机而非长度域，一旦 payload 内含 `+` 也不能分辨（好在 case7 只按 `ipd_len` 计数）。
- **与 T3 只对照不混写**：printf 走 USART1、超时计数走 TIM3 的机制在 [[基础卡_SYSTEM五模块与SPL工程模板_T3草案]]，本卡不重复。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| `cuntdelay` 为 uint8_t | `7-2/HARDWARE/WIFI/esp12.c:4` |
| 超时循环形态（回绕点） | `esp12.c:60-72` |
| 复位时序 高 200 / 低 800+1000 | `esp12.c:40-44` |
| STA/AP 初始化全序列 | `esp12.c:215-251`、`341-369` |
| AP 发送 20ms 聚合 + 双等待 | `esp12.c:256-336` |
| `+IPD` 8 态解析、link 未使用 | `esp12.c:134-210` |
| 引脚与串口间接层 | `esp12.h:25-35` |
| PB0/PE7/PE8 三脚文档化 | `8-1/USER/main.c:14-25` |
| 中断内逐字节阻塞转发（7-1） | `7-1/SYSTEM/usart/usart.c:65-78`、`130-146` |
| 主循环只调发送函数 | `7-2/USER/main.c:62-66` |

## 11. 验证边界

- 未编译、未上板；**ESP-12F 是否真的按 §4 的 AT 序列跑通，只有指导书文字支持，没有实测证据**。
- PE7 复位极性的硬件真相未定（§8.2），需图纸图像级走线或示波器量测后才能改结论。
- TCP 双向吞吐、多客户端并发、`+IPD` 分包（一个 TCP 包跨多次 RXNE）均未验证；**分包是最可能出问题的一条**：`ipd_len` 一旦大于单次缓冲余量，`ipd_index` 会跨帧延续，代码里没有"被其他数据打断"的恢复路径。
- 与备赛方案"WiFi 传 RFID"的对接（RFID 数据经 USART1 进入、由 AP 转发）未联调。
