---
类型: 知识
状态: 进行中
标签: [STM32, SPL, MQTT, 4G, AT指令, 中断, 竞赛资料]
创建: 2026-12-12
适用范围: 待处理
文档角色: 知识
检索策略: 材料处理
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 平台实验例程 实验11-1/11-2（EC600M.c/h、usart.c、main）+ 实验指导书实验11 + STM32节点原理图 p5/p6
---

# 模块卡：EC600M 4G 注网与 MQTT 上下行（T6 关键卡）

> [[04_竞赛/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T6 产物，对应平台实验 **P11 实验11**（11-1 串口1-串口4透传 + 11-2 4G 与 MQTT）。
> **本卡为 T6 关键卡**：地图 §5 C4 已确认"4G 连 MQTT"是备赛 C 位的命脉，本卡是全库第一张 EC600M/4G/MQTT 驱动卡。
> 本卡主题：**注网链路（AT→CIMI→CGATT→CGPADDR→GSN）+ MQTT 五步（QMTCFG/keepalive/QMTOPEN/QMTCONN/QMTSUB/QMTPUB）+ 中断内 `+QMTRECV` 帧采集 + 发布失败自动重连**。
> **未编译、未上板**；AT 应答串全部来自源码静态阅读与指导书，未经模块实测。

材料源基路径（只读）：`P/11_实验11-4G模块与MQTT数据收发/`（11-1、11-2）。

## 1. 结论先行

1. **链路是"串口桥"，不是"协议栈"**：11-2 的 `main()` 只做一件事——USART1 收到什么，就把这串字节当作 MQTT 载荷 `AT+QMTPUB` 发出去（`11-2/USER/main.c:52-72`）。**没有 JSON 组包、没有字段映射、没有发布周期**，全部由上位机串口决定。
2. **MQTT 五步里只有前四步有"失败→重试"，第五步（QPUB）的等待是坏的**：`AT+QMTPUB` 后等 `>` 的循环**体内没有 `delay_ms`**（`EC600M.c:212-220`、`253-257`），50 次纯内存轮询在微秒级跑完，几乎必然拿不到 `>`；而代码并不检查这个结果，**照样把数据发出去**。所以"发布"实际是"盲发"。
3. **订阅的下行数据进了缓冲，但没有任何消费者**：`+QMTRECV:` 状态机在 UART4 中断里把整帧拼进 `MQTT_RECV_BUF[1024]`（`usart.c:538-601`），但 `mqtt_process_at_command()` 是**空函数体**（`EC600M.c:355-358`），`extract_json_payload()` 是**无调用点的 static 函数**（`EC600M.c:305-353`）。**这条链路是"半截的"：物理上有下行，软件上没有落地。**
4. **`is_mqtt_frame` 一旦置 2 永不复位**（`usart.c:556`）：第一帧拼完后状态机永久停摆，**后续所有下行都不再进 `MQTT_RECV_BUF`**。即使补上消费者，也只能拿到第一帧。
5. **4G/NB 共用 UART4，但代码从不切 PB2**（全工程检索无 `GPIOB`+`Pin_2` 操作）：与 LoRa 卡 §8.1 同型风险——**依赖硬件默认电平**，混烧 NB-IoT 工程后可能选错通道。
6. **凭据与应用参数全部明文硬编码在头文件**（`EC600M.h:32-38`）：服务器 IP、端口、ClientID、用户名、密码、发布/订阅主题。**入库须知**：本卡只登记位置，不复述口令；对外分享/demo 前必须脱敏。
7. 11-1 是纯**串口1↔串口4 透传**（`usart.c:546-561` 中断内逐字节转发），作用是"用串口助手手动敲 AT 摸清模块"，本身不含 MQTT 逻辑。

## 2. 职责

| 文件 | 职责 |
| --- | --- |
| `EC600M.c` | 复位与注网（`Init_4G`）、MQTT 建连与首帧（`MQTT_Init`）、发布（`EC600M_Send_Data`，含失败重连）、JSON 载荷提取（死代码）、空壳命令处理 |
| `EC600M.h` | 串口/复位宏、注网 AT 命令宏、MQTT 参数宏（IP/端口/ClientID/账号/密码/主题）、MQTT AT 命令宏 |
| `usart.c` | 五路串口初始化；UART4 中断内含 `+QMTRECV` 帧采集状态机 |
| `11-2/USER/main.c` | 初始化 → 建连 → LCD 显示参数与状态 → 主循环把 USART1 数据转发布 |
| `11-1/USER/main.c` | 只做 `Usart1_Init` + `Uart4_Init` + `TIM3`，透传在中断里 |

## 3. 引脚与接口

| 项 | 值 | 证据 |
| --- | --- | --- |
| 与 MCU 接口 | UART4，PC10(TX)/PC11(RX)，115200 8N1 | `11-2/SYSTEM/usart/usart.c:439-500`；T2 事实卡 §2 第 64/78-79 行 |
| 4G/NB 通道切换 | PB2 `4G/NB_EN`：**代码未操作** | T2 事实卡 §2 第 45/92 行；本工程全文检索无对应 GPIO |
| 复位 | PE11 `4G_RST`：推挽；`EC600M_RESET()` 高 50ms → 低 50ms | `EC600M.h:10-12`；`EC600M.c:22-42` |
| 模块形态 | U16 92 脚模块座（图纸未标型号，代码佐证 EC600M 类）；PWRKEY 在座脚 73 | T2 事实卡 §2 第 107 行 |
| 缓冲规模 | `USART_REC_LEN`＝200（UART4 接收），`MQTT_RECV_BUF_SIZE`＝1024（下行专用） | `11-2/SYSTEM/usart/usart.h:8`、`10` |
| MQTT 主题 | 发布 `/152/<ClientID>/property/post`，订阅 `/152/<ClientID>/function/get` | `EC600M.h:37-38` |
| keepalive | 60s | `EC600M.h:45` |
| 接收模式 | `AT+QMTCFG="recv/mode",0,0,1`（自动上报） | `EC600M.h:43` |

## 4. 初始化序列

**`Init_4G()`（注网）**：`EC600M_RESET()`（高 50 → 低 50）→ **5000ms 稳定等待**（用 `while(cnt<5000){delay_ms(1);cnt++;}`，注释强调"中断不影响"）→ 依次：

| 步 | AT | 判据 | 重试上限 |
| --- | --- | --- | --- |
| 1 | `AT` | 含 `OK` | 50 × 100ms |
| 2 | `AT+CIMI` | 含 `OK`（**未解析 IMSI 值**） | 50 |
| 3 | `AT+CGATT=1` | 含 `OK` | 50 |
| 4 | `AT+CGATT?` | 含 `+CGATT: 1` | 50 |
| 5 | `AT+CGPADDR` | 含 `OK`（**未解析 IP**） | 50 |
| 6 | `AT+GSN` | 含 `OK` 后取 `RX_BUF[9..23]` 存 `IMEI_4G` | 0（单次，无重试） |

证据 `EC600M.c:45-138`。

**`MQTT_Init()`**：`QMTCFG recv/mode` → `QMTCFG keepalive,0,60` → `QMTOPEN=0,"<IP>",1883` 等 `+QMTOPEN: 0,0` → `QMTCONN=0,"<ClientID>","<user>","<pwd>"` 等 `+QMTCONN: 0,0,0` → `QMTSUB=0,1,"<sub topic>",0` 等 `+QMTSUB: 0` → `QMTPUB` 等 `>` → 发 `"Connection successful\r\n"` + `0x1A` → 等 `+QMTPUB: 0,0,0` → **据此置 `flag_EC600M_init_done`**。前四步均 50 次重试，第五步无延时盲轮询。证据 `EC600M.c:140-244`。

## 5. 对外 API

| 函数 | 作用 | 关键行为 | 证据 |
| --- | --- | --- | --- |
| `EC600M_RST_GPIO_Config()` | GPIOE Pin11 推挽 | 只配方向，不设初值 | `EC600M.c:22-32` |
| `EC600M_RESET()` | 复位脉冲 | 高 50ms → 低 50ms | `EC600M.c:34-42` |
| `Init_4G()` | 注网六步 | 见 §4；**无返回值**，失败只影响后续 | `EC600M.c:45-138` |
| `MQTT_Init()` | 建连五步 | 见 §4；末端置连接标志 | `EC600M.c:140-244` |
| `EC600M_Send_Data(char*)` | 发布一条消息 | 发 `QMTPUB` → 等 `>`（无延时）→ 发数据 + `0x1A` → 等 `+QMTPUB: 0,0,0`；**任一步失败即 `Init_4G()+MQTT_Init()` 整体重连** | `EC600M.c:246-302` |
| `extract_json_payload()`（static） | 从 `+QMTRECV` 帧里抠 JSON | 用"最后一个引号 + 大括号计数"反向找起点；**无调用点** | `EC600M.c:305-353` |
| `mqtt_process_at_command()` | 下行处理入口 | **函数体为空** | `EC600M.c:355-358` |

## 6. 调用链

**上行（唯一可用链路）**：
`USART1_IRQHandler`（逐字节入 `USART1_RX_BUF` + `Flag_Usart1_Receive=1` + 超时计数置 2）→ 主循环 `if(Flag_Usart1_Receive && !Count_Timer3_value_USART1_receive_timeout)` → 补 `'\0'` → 打印 → `if(flag_EC600M_init_done)` → `EC600M_Send_Data(buf)` → 清 `USART1_RX_STA`。证据 `11-2/USER/main.c:52-72`。

**`EC600M_Send_Data` 内部**：发 `QMTPUB` →（`delay_ms(100)`）→ 微秒级轮询 `>`（**失败也继续**）→ 清缓冲 → 发数据 + `0x1A` →（`delay_ms(200)`）→ 微秒级轮询 `+QMTPUB: 0,0,0` → 分支：
- 命中：打印"数据发送成功"；
- 未命中：`flag_EC600M_init_done=0` → `delay_ms(500)` → **`Init_4G()`（含 5s 稳定等待）+ `MQTT_Init()`（每步最多 50×100ms）** ——一次发布失败最坏可阻塞 **20~30 秒**。

**下行（断链）**：`UART4_IRQHandler` → 每个字节先 `USART1TxChar()` 转发给调试口 → 入 `UART4_RX_BUF` → 状态机匹配 `+QMTRECV:` 9 字节头 → 拼到 `\r\n` → 置 `is_mqtt_frame=2` → **之后无人读取**。

## 7. 中断与 DMA

- 无 DMA、无 IDLE。
- **UART4 中断是全批最重的一个**：每收到 1 字节，(a) 阻塞调 `USART1TxChar()` 等 TXE；(b) 写 `UART4_RX_BUF`；(c) 跑 `+QMTRECV` 逐字符匹配 / payload 拼接 / `\r\n` 判定。115200 下中断服务时间被拉长，**与主循环的 `delay_ms` 轮询形成竞争**（主循环在等 AT 应答时靠缓冲标志，ISR 越慢越容易丢字节）。
- `UART4_RX_STA` 到 `USART_REC_LEN`(200) 时**回绕 0**（`usart.c:552`），而 MQTT 下行帧（`+QMTRECV: 0,<len>,"<topic>","<payload>"`）通常 >200 字节 → **`UART4_RX_BUF` 必然错位**，这也是为什么下行必须靠独立的 `MQTT_RECV_BUF`(1024)。
- 11-1 的 UART4 中断与 11-2 的差异：11-1 **无状态机**，只做缓冲 + 逐字节转发 `USART1`（`11-1/SYSTEM/usart/usart.c:546-561`）——**11-1 是干净的透传基线，11-2 是在它上面叠了采集逻辑**。

## 8. 已知坑

1. **`QMTPUB` 等待 `>` 的循环没有延时**（`EC600M.c:212-220`、`253-257`）：`while(strx==NULL && cuntdelay<50){ strx=strstr(...); cuntdelay++; }` 无 `delay_ms`，50 次纯粹读内存，微秒级结束。`MQTT_Init` 里靠前面 `delay_ms(100)` 侥幸让 `>` 早到；`Send_Data` 里则基本拿不到。**修法：循环里加 `delay_ms(10)`，或改为"等 `>` 再发、超时则重发 `QMTPUB`"。**
2. **`+QMTRECV` 帧只收第一帧**：`is_mqtt_frame` 置 2 后，`UART4_IRQHandler` 的 `if(is_mqtt_frame==2) return;`（`usart.c:556`）使状态机**永久停止**，且没有任何复位点。**订阅功能实际上"能收一次"。**
3. **下行无消费者**：`MQTT_RECV_BUF` 只写不读；`mqtt_process_at_command()` 空体；`extract_json_payload()` 是 `static` 且无调用 → 链接期就会被裁掉。**"下发控制继电器"这条路在本工程里完全没有实现**（而 ACK 回 `{"ack":"ok"}` 的 LoRa 卡至少还闭环了）。
4. **失败重连是"整体重启"，代价极高**：`EC600M_Send_Data` 任一步失败 → `Init_4G()`（5s 固定等待 + 6 步注网）+ `MQTT_Init()`（5 步建连）。**在"每 5 秒发一次数据"的节奏下，一旦网络抖动就会陷入"重连→发→失败→再重连"**，且期间 USART1 收到的数据被直接丢弃（`字flag_EC600M_init_done` 判断在发送前）。
5. **`cuntdelay` 是全局共享计数器**（`EC600M.c:19` `static volatile int`）：每个 AT 段靠"末尾清零"保证独立，但**任何提前 `return`/`continue` 都会把计数带给下一段**，使下一段一开始就"已重试 N 次"。当前代码所有路径都清零，属"靠纪律维持"，加分支即破。
6. **`AT+CGATT?` 只认 `+CGATT: 1`**：注网慢时 50 次 ×100ms＝5s 通常够，但弱信号（地下车库/金属机柜）下会**静默继续往下走**（因为 `Init_4G` 无返回值、无失败出口），后续 `QMTOPEN` 才失败，报错位置与真实原因错位。
7. **IMEI 取偏移写死 `RX_BUF[9..23]`**（`EC600M.c:131-135`）：依赖"模块回显 `AT+GSN\r\n`（8 字节）后再回 15 位数字"这一假设。**若模块关回显，整个 IMEI 就错位 1~8 字节**；且 `at+i` 不判 `\r`，`IMEI_4G[17]` 数组（实际只需 16）存在 1 字节余量设计混淆。
8. **PB2（4G/NB 切换）从不操作**：与 LoRa 卡 §8.1 同型——单烧 4G 工程可依赖默认电平；但**先烧过 NB-IoT 演示工程再换 4G**，若 PB2 停在 NB 侧，所有 AT 无响应，且 `Init_4G` 无失败返回，表现为"一直重连"。
9. **凭据明文 + 外部 IP 硬编码**（`EC600M.h:32-38`）：换服务器/换设备要重编译；把本卡或源码交付他人时，**必须先处理 `MQTT_USERNAME/MQTT_PASSWORD` 两行**（本卡刻意不复述其值）。
10. **`Flag_timer_20S` 空转**：`main.c:75-79` 有 20s 标志分支但**函数体只有清标志**，没有周期性上报——"定期上云"要靠外部串口持续喂数据，与"物联网节点自采集"的预期不符。
11. **`printf` 与数据同走 USART1**：`main.c:60` 每收到一帧就打印，**调试日志会与透传数据混在同一串口**；上位机若按行解析，日志行会被误认为业务数据。

## 9. 可复用边界

- **可复用（本批价值最高）**：① **注网六步 + MQTT 五步的顺序与判据串**，是可移植到任何 Quectel 系（EC600/EC20/BC260）AT 模块的骨架；② `QMTCFG recv/mode,0,0,1` + `keepalive` 的前置配置顺序；③ "发布失败 → 整体重连"的兜底思路（虽然代价大，但比静默卡死强）；④ `+QMTRECV` 的"9 字节头匹配 + 拼到 `\r\n`"采集法（结构对，缺复位与消费者）。
- **强绑定**：所有 AT 串与应答码（`+QMTOPEN/+QMTCONN/+QMTSUB/+QMTPUB/+QMTRECV`）是 Quectel MQTT AT 集；`/152/<ClientID>/property/post` 是特定云平台的主题规范；`MQTT_CLIENT_ID="S&ZNWLSXYJPT01&152&12"` 是平台分配的实例标识。
- **不可直接复用**：`extract_json_payload`（反向找引号的启发式，遇到嵌套/转义即错，且无调用）；`mqtt_process_at_command`（空壳）；`EC600M_Send_Data` 的"失败即重连"直接搬到低功耗场景会耗光电量（每失败一次注网 5s + 重连数十秒）。
- **与备赛的关系**：本卡是备赛 C 位"4G 连 MQTT"的**平台原型**，可对照 [[04_竞赛/2026第八届物联网_C位备赛方案]] 的链路设计，但**只对照不混写**——备赛工程的实际主题/凭据/JSON 结构以备赛方案为准，不回填。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| 复位宏与引脚 | `11-2/HARDWARE/EC600M/EC600M.h:10-12`；`EC600M.c:34-42` |
| 串口/缓冲间接层 | `EC600M.h:15-21` |
| 凭据与主题宏 | `EC600M.h:32-38` |
| MQTT AT 命令宏 | `EC600M.h:43-53` |
| 注网六步与 5000ms 稳定等待 | `EC600M.c:45-138` |
| MQTT 五步与连接标志 | `EC600M.c:140-244` |
| 发布 + 失败重连 | `EC600M.c:246-302` |
| `>` 等待无延时 | `EC600M.c:212-220`、`253-257` |
| 死代码：JSON 提取 / 空壳处理 | `EC600M.c:305-353`、`355-358` |
| `+QMTRECV` 状态机与永久停摆 | `11-2/SYSTEM/usart/usart.c:538-601`（关键 556） |
| UART4 缓冲回绕 200 | `11-2/SYSTEM/usart/usart.c:550-552` |
| USART1→发布主循环 | `11-2/USER/main.c:52-72` |
| 11-1 纯透传中断 | `11-1/SYSTEM/usart/usart.c:546-561` |

## 11. 验证边界

- 未编译、未上板；**"注网→建连→发布→订阅"是否全通，没有实测证据**。指导书给出的是实验现象描述，不构成本卡的实测结论。
- `+QMTOPEN / +QMTCONN / +QMTSUB / +QMTPUB` 的**失败码**（如 `+QMTCONN: 0,0,4`）未在本工程被处理，哪种码对应"账号错/网络未就绪"未验证。
- `+QMTRECV` 帧的真实长度、是否含 topic、是否被 `recv/mode=0,0,1` 改变格式，**未验证**；`MQTT_RECV_BUF` 1024 是否够用属推断。
- PB2 默认电平、PE11 复位极性（高有效/低有效）未量测；`EC600M_RESET()` 的"高 50 → 低 50"在真板上是否产生有效复位脉冲未确认。
- 注网耗时（正常 4G 环境下 `CGATT` 到 `QMTOPEN` 的典型秒级分布）未实测——这直接决定 §8.4 的"重连代价"是否可接受。
