---
类型: 知识
状态: 归档
标签: [STM32, 4G, AT指令, ML307C, EC600M, 竞赛资料]
创建: 2026-12-13
适用范围: 主题:人工智能设计大赛4G模组AT边界
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-13
最后核验: 2026-12-13
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 对照卡：ML307C 与 EC600M 的 AT 指令边界

本卡回答一件事：比赛板（STM32F103**VET6**）上要跑的是移远 **EC600M**，而手上只有中移物联网 **ML307C**，
两套模组的 AT 指令（ATtention 命令，以 `AT` 开头的模组控制字符串）到底哪些能照抄、哪些必须重写、哪些只能上板实测。

术语先对齐（每个缩写只在此处展开一次，后文直接用）：

- **AT**：ATtention 命令，串口上的模组控制协议。
- **URC**：Unsolicited Result Code，模组主动上报的异步串，不是命令的应答。
- **MQTT**：Message Queuing Telemetry Transport，比赛用的物联网上报协议。
- **PDP**：Packet Data Protocol，分组数据承载（可以粗理解为"模组向运营商要到的 IP 通道"）。
- **PWRKEY / PWR_ON/OFF**：模组开关机引脚（两边叫法不同）。
- **IMEI**：International Mobile Equipment Identity，模组 15 位硬件串号。
- **QoS**：Quality of Service，MQTT 消息可靠性等级 0/1/2。
- **NITZ / CEREG**：`AT+CEREG?` 是 LTE 网络注册状态查询（`AT+CGREG?` 是 2G/3G 时代的老命令，LTE 上以 CEREG 为准）。

**来源等级约定**（本文表格里每条 ML307C 结论都带标记）：

- 【官方手册】= 中移物联网官方 PDF，本次已逐页提取原文（本地文件，见 `## 来源`）。
- 【本库代码】= 本库已实现、但**未上板**的 `contest_ec600m.*` 代码与模块卡。
- 【未检索到】= 官方手册与网页都没有对应项，必须实测或问厂商。
- 【二手】= 本库既有推论/第三方说法，未经官方手册佐证。

> 纪律声明：**全文除"本库代码"外，没有任何一条结论来自上板实测。**
> ML307C 的命令来自官方手册文本，属于"有文档依据、未实测"；EC600M 的命令来自本库代码与模块卡，属于"已写代码、未上板"。

---

## 一句话结论

1. **通用注网命令可以直接搬**：`AT`、`AT+CIMI`、`AT+CGATT=1`、`AT+CGATT?`、`AT+CGPADDR`、`AT+GSN` 以及
   `AT+CPIN?`、`AT+CSQ`、`AT+CEREG?`、`AT+CFUN?` 在 ML307C 官方手册里**逐条存在且是 3GPP TS 27.007 标准语法**，
   与 EC600M 同构，注释里连期望应答都一样（`+CGATT: 1`、`+CGPADDR: 0,"10.x.x.x"`）。
2. **MQTT 命令族不能靠"改前缀"通过**：EC600M 是 `AT+QMT*`（Quectel MQTT），ML307C 是 `AT+MQTT*`（OneMO MQTT）。
   两者不只是多了个字母：
   - EC600M 是**两步建链**（`AT+QMTOPEN` 先开 TCP，再 `AT+QMTCONN`），ML307C **没有 QMTOPEN**，`AT+MQTTCONN` 里直接带 host/port；
   - 发布参数表完全不同（ML307C 是 `=0,"topic",qos,retain,dup,msg_len`，topic 在第 2 位且必须带 qos/retain/dup）；
   - 下行 URC 负载格式不同（EC600M 的 payload 带引号，ML307C 的 payload **裸输出**、要靠长度字段截取）；
   - 断线上报不同（EC600M 是 `+QMTSTAT:`，ML307C 统一走 `+MQTTURC: "conn",<id>,<state>`）。
   → 结论：**协议层要重写解析器，不只是换命令字符串**。
3. **必须先实测的是电气，不是命令**：ML307C 官方硬件手册明确写"**模组串口电平为 1.8V**，使用 3.3V TTL 需电平转换"。
   若把 ML307C 直接怼到 STM32F103 的 3.3V UART 上，可能连 `AT` 的 `OK` 都收不回来——这属于接线级风险，与 AT 改写**相互独立**。
4. 本库既有结论"ML307C 命令族 = `AT+MQTT*`，精确语法不在知识库内，需现场确认"（`使用与排查.md`）：
   **前半句已被官方手册证实为真，后半句本次已补齐**（见下表），不再是未解项。

---

## 三档分级表

判定含义：**可直接搬** = 命令字符串原样改前缀即可；**需改写法** = 语义对应但参数/解析必须改；**需实测** = 文档没写清或依赖硬件；**不支持** = 官方手册无对应能力。

### 1) 通用与注网

| 能力 | EC600M 命令（比赛板/已实现） | ML307C 命令（检索所得） | 判定 |
| --- | --- | --- | --- |
| 链路探测 | `AT` | `AT`（[官方手册] 2.1 节，同 27.007） | **可直接搬** |
| 开机就绪提示 | 无固定（开机会吐厂商信息） | 开机吐 `+MATREADY` 后才可发 AT（[官方手册] 通信流程 3.1） | **需改写法**（初始化要等/容忍 `+MATREADY`） |
| SIM 状态 | `AT+CPIN?`（[本库代码] 未使用） | `AT+CPIN?`（[官方手册] p.127） | **可直接搬** |
| 信号质量 | `AT+CSQ` | `AT+CSQ`（[官方手册] p.74） | **可直接搬** |
| 卡号 | `AT+CIMI` | `AT+CIMI`（[官方手册] 8.6 节 p.138，同 27.007） | **可直接搬** |
| 附着 | `AT+CGATT=1` | `AT+CGATT=1`（[官方手册] 7.3，`<state>` 0/1） | **可直接搬** |
| 附着查询 | `AT+CGATT?` → `+CGATT: 1` | `AT+CGATT?` → `+CGATT: <state>` 1=Attached（[官方手册] 7.3） | **可直接搬** |
| 取 IP | `AT+CGPADDR` | `AT+CGPADDR` → `+CGPADDR: <cid>,"<ipv4>"[,"<ipv6>"]`（[官方手册] 7.5，双栈时**多一个 IPv6 字段**） | **可直接搬**（解析别假设只有 1 个地址） |
| 取 IMEI | `AT+GSN` | `AT+GSN` 执行式直接返回 `<sn>` 一行 + `OK`（[官方手册] 3.18，**注意裸串没有 `+GSN:` 前缀**）；亦可 `AT+CGSN` | **可直接搬**（本库 `contest_ec600m_imei_extract` 找 15 位连续数字，与有无前缀无关，正好兼容） |
| LTE 注册 | `AT+CEREG?`（比赛板未用，本库只判 CGATT） | `AT+CEREG?` → `+CEREG: <n>,<stat>`，stat=1(本地)/5(漫游)（[官方手册] p.107-111） | **可直接搬**（建议加为注网判据） |
| 功能模式 | `AT+CFUN?` / `AT+CFUN=1` | `AT+CFUN?` / `AT+CFUN=<fun>[,<rst>]`（[官方手册] p.72；CFUN=0 关机、CFUN=4 飞行模式） | **可直接搬**（ML307C 要求 `+MATREADY` 后 ≥2s 才能发 CFUN） |
| PDP 激活 | 无需手动，`AT+QMTOPEN` 内部按 cid 激活 | `AT+CGACT` 存在但官方**不建议**用；正路是 `AT+CGDCONT=1,"IPV4V6","cmnet"` + `AT+MIPCALL=1,1`（[官方手册] 通信流程 3.2） | **需改写法**（下一步见下） |
| 拨号/联网状态 | 无对应命令 | `AT+MIPCALL?` → `+MIPCALL: <cid>,1,"<ipv4>","<ipv6>"`；`AT+MIPCALL=1,1` 激活、`AT+MIPCALL=0,1` 断开（[官方手册] 通信流程 3.2） | **ML307C 独有**（EC600M 侧无对应物） |
| 串口波特率 | 靠 STM32 侧配置，模组侧未固定 | `AT+IPR=115200`（立即生效、存 NV）；UART0 默认**自适应波特率**（[官方手册] 硬件 3.4 / 通信流程 p.27） | **需实测**（自适应模式下**不会**主动吐 `+MATREADY`，要先发一条 `AT`） |

### 2) MQTT 连接与收发（核心差异区）

| 能力 | EC600M 命令（比赛板/已实现） | ML307C 命令（检索所得） | 判定 |
| --- | --- | --- | --- |
| 保活配置 | `AT+QMTCFG="keepalive",0,60` | `AT+MQTTCFG="keepalive",0,60`（[官方手册] 3.1，`<keepalive_time>` 仅允许 0 或 60~65535，默认 120） | **可直接搬**（只差前缀 `QMTCFG`→`MQTTCFG`） |
| 接收模式 | `AT+QMTCFG="recv/mode",0,0,1` | **无 `recv/mode` 参数**；等价物为 `AT+MQTTCFG="cached",0,0`（0=收到即 URC 上报，1=缓存待 `AT+MQTTREAD` 读）。默认值就是 0（[官方手册] 3.1） | **可省略**（默认行为已等价；要显式写就发 `AT+MQTTCFG="cached",0,0`） |
| 协议版本 | 无（QMTOPEN 隐式） | `AT+MQTTCFG="version",0,4`（当前仅支持 4 = MQTT v3.1.1，[官方手册] 3.1） | **ML307C 独有**（可选，默认已是 4） |
| 开 TCP 通道 | `AT+QMTOPEN=0,"<IP>",1883` → `+QMTOPEN: 0,0` | **不支持**，无任何等价独立命令（[官方手册] 3.x 全表无 OPEN） | **不支持**（合并进下一步） |
| 建链 | `AT+QMTCONN=0,"<ClientID>","<user>","<pwd>"` → `+QMTCONN: 0,0,0` | `AT+MQTTCONN=0,"<host>",1883,"<ClientID>","<user>","<pwd>"`；立即回 `OK`，结果走 URC `+MQTTURC: "conn",0,0`（[官方手册] 3.2） | **需改写法**（host/port 并进来；成功判据从 `+QMTCONN` 改成 `+MQTTURC: "conn",0,0`） |
| 订阅 | `AT+QMTSUB=0,1,"<topic>",0` → `+QMTSUB: 0` | `AT+MQTTSUB=0,"<topic>",0` → `+MQTTSUB: 0,<mid>` + `OK`，随后 `+MQTTURC: "suback",0,<mid>,0`（[官方手册] 3.3） | **需改写法**（第 2 参位置从"消息 ID"变成 topic） |
| 发布 | `AT+QMTPUB=0,0,0,0,"<topic>"` → 等 `>` → 发载荷 + `0x1A`(CTRL+Z) → `+QMTPUB: 0,0,0` | `AT+MQTTPUB=0,"<topic>",<qos>,<retain>,<dup>,<msg_len>[,<message>]`；`<message>` 省略时进数据模式：回 `>` → 发数据 → **达到 msg_len 或超时**自动发送 → `+MQTTPUB: 0,<mid>,<length>` + `OK`（[官方手册] 3.5） | **需改写法**（参数个数/顺序全变；结束条件从 CTRL+Z 变为"长度达标/超时"） |
| 发布·单行带载荷 | 无对应写法 | `AT+MQTTPUB=0,"world",0,0,0,4,"3242"`（[官方手册] 3.5 示例）——**推荐**，免数据模式时序 | **新写法**（比赛上报首选） |
| 下行消息 | `+QMTRECV: 0,<len>,"<topic>","<payload>"` | `+MQTTURC: "publish",<cid>,<mid>,<topic>,<total_len>,<payload_len>,<payload>`（[官方手册] 3.9；topic 带引号、**payload 裸串不带引号**，按 `payload_len` 截取） | **需改写法**（解析器必须重写，不能按引号找 payload） |
| 下行分包 | 无（本库单帧假设） | ML307C 的 publish URC 中 `topic+msg` 超 **512 字节会分包**（[官方手册] p.33 Note），靠 `total_len`/`payload_len` 拼接 | **需实测**（本库 `PAYLOAD 192` 上限，短报文暂不触发） |
| 断线/异常上报 | `+QMTSTAT: <cid>,<err>` | 统一 `+MQTTURC: "conn",<cid>,<state>`：0 成功 /1 重连 /2 用户断开 /3 服务器拒绝 /4 服务器断开 /5 ping 超时 /6 网络异常 /255 未知（[官方手册] 3.2、3.9） | **需改写法**（`is_mqtt_stat` 的关键字 `+QMTSTAT:` 失效） |
| 状态主动查询 | 无（只有 `+QMTSTAT`） | `AT+MQTTSTATE=0` → `+MQTTSTATE: <state>`，2=连接成功（[官方手册] 3.7） | **ML307C 独有**（很好的排障抓手） |
| 主动断开 | 无对应命令（本库靠重新 OPEN） | `AT+MQTTDISC=0` → `OK` + `+MQTTURC: "conn",0,2`（[官方手册] 3.8） | **ML307C 独有** |
| QoS1/2 回执 | 未用（本库 QoS=0） | `+MQTTURC: "puback"/"pubrec"/"pubcomp",<cid>,<mid>,<dup>`（[官方手册] 3.5、3.9） | **需实测**（QoS=0 时无回执，比赛够用） |
| 自动重连 | 无（本库失败不重连，上层决定） | `AT+MQTTCFG="reconn",0,<times>,<interval>,<mode>`，默认 3 次 / 20s（[官方手册] 3.1） | **需实测**（比赛建议关掉自动重连，避免一次失败卡 20~30s 重演旧坑） |
| SSL | 未用 | `AT+MQTTCFG="ssl",0,1` + 端口 8883（[官方手册] 3.1、4.2） | **不支持/不使用**（1883 明文够比赛） |
| 错误码 | Quectel 自有错误码 | `+CME ERROR: 600~608`（600 未知 / 601 无效参数 / 602 未连接 / 603 正在连接 / 604 已连接 / 605 网络 / 606 存储 / 607 状态 / 608 DNS，[官方手册] 5） | **需改写法**（排障查表要换） |
| 物模型/OneNET 专用上报 | 无（本库自己拼 JSON 到 `/152/<ClientID>/property/post`） | **未检索到**通用物模型 AT 指令（ML307C 手册里 MQTT 章节无 `AT+ONENET`/物模型族；其 OneNET 能力在平台侧，不经 AT） | **维持现状**（继续用 `AT+MQTTPUB` 发 JSON，主题不变） |
| JSON 报文长度上限 | 本库 `PAYLOAD 192` 字节 | `AT+MQTTPUB` 的 `<msg_len>`：直接输入/数据模式 0~1024 字节（[官方手册] p.27 脚注 19） | **可直接搬**（192 < 1024，安全） |

### 3) 引脚与电气（详见下一节）

| 能力 | EC600M（比赛板） | ML307C（[官方手册] 硬件设计手册） | 判定 |
| --- | --- | --- | --- |
| 主串口 | UART4：PC10(TX)/PC11(RX)，115200 8N1 | UART0（pin17 RXD / pin18 TXD），**仅用于 AT 通信** | **需改接线** |
| 串口电平 | 未核实 | **1.8V**（"模组串口电平为 1.8V…使用 3.3V TTL 线需电平转换"） | **需实测/需转换** |
| 开关机引脚 | PWRKEY（座脚 73），有效电平与脉宽未核实 | `PWR_ON/OFF`（pin7，低有效）：拉低 **2s~3.5s 开机**、**3.5s~4s 关机**；可下拉到地实现上电自动开机 | **需改写法** |
| 复位引脚 | PE11 推挽，"高 50ms→低 50ms"（极性未量测） | `RESET`（pin15，**低有效**）：拉低**至少 300ms** 后释放 | **需改写法**（脉宽差一个量级） |
| 网络指示灯 | 未核实 | `NETLIGHT`（pin16）：慢闪 100ms 高/1900ms 低=已注册 LTE；快闪 50/950=未注册；常灭=关机 | **ML307C 独有**（现场排障神器） |
| 供电 | 未核实 | VBAT（pin42/43）**3.4V~4.5V，典型 3.8V**；建议 ≥2A 电源 + 至少 2×220µF；1.8~3.4V 之间可能进入不定状态 | **需实测** |
| 其他 | — | `VDD_EXT`(24) 1.8V/50mA 输出、`WAKEUPOUT`(49)、`STATE`、`BOOT_MODE`（开机前拉低=强下载模式）、双卡 USIM0/USIM1 | 备用信息 |

---

## 串口与电气差异

这一节把"接线"和"AT 改写"彻底分开——**它们互不构成前提**，但接线错了会让人误判成 AT 不对。

### 串口（STM32 侧）

| 项 | ZET6 工程现状（ML307C） | VET6 比赛板（EC600M） | 备注 |
| --- | --- | --- | --- |
| 外设 | USART1 | **UART4** | 换外设名 = 换 `huart1`→`huart4`，属 CubeMX 配置级改动 |
| 引脚 | PA9(TX) / PA10(RX) | **PC10(TX) / PC11(RX)** | UART4 在 F103 上不可重映射 |
| 波特率 | 115200 8N1 | **115200 8N1** | ML307C 侧默认自适应波特率，收敛后可用 `AT+IPR=115200` 固化 |
| 时钟域 | USART1 挂 APB2 | UART4 挂 APB1 | 115200 分频误差需在 CubeMX 里确认（**未实测**） |

关键点：`串口换 huart4` 只是**接线级**动作。哪怕换完串口，AT 命令族照样对不上；反过来，命令对照表写得再准，串口电平不对也一条都通不了。

### 电平（本次最大的新增风险）

官方硬件手册原文（p.30 Note）：

> 模组串口电平为 1.8V，应用时注意电平是否匹配；
> UART0 仅可用于 AT 通信；模组使用 RS232 或 3.3V TTL 线进行串口通信时，需进行电平转换；
> 模组内部 RTS 和 CTS 已做交换，与外设连接时直连即可。

含义与操作建议：

- ML307C 的 AT 串口是 **1.8V 域**，STM32F103 是 3.3V 域。**直连有风险**：模组 TX→MCU RX 方向 1.8V 高电平可能达不到 F103 的 VIH；MCU TX→模组 RX 方向 3.3V 可能超模组绝对最大值。
- 必须确认 ZET6 工程里那块板是怎么接的（很可能板载了电平转换/1.8V 供电），**不能凭"以前能通"就认为可以裸接**。此项列为待实测第 1 条。
- EC600M 的串口电平本库未记录，**未核实**；比赛板是成品座子，默认按"座子已处理"对待，但同样建议量一次。

### 电气（开关机/复位/供电）

- **ML307C**：`PWR_ON/OFF` 低电平有效，拉低 2~3.5s 开机、3.5~4s 关机；不打算关机时可直接下拉到地做上电自动开机（省一个 GPIO）。`RESET` 低有效 ≥300ms，且手册提醒该脚极敏感（预留 10nF~0.1µF、走线 <20mm、包地）。`VBAT` 3.4~4.5V（典型 3.8V），瞬态能力要 ≥2A。
- **EC600M（比赛板）**：复位走 PE11 推挽，现有代码是"高 50ms→低 50ms"，**极性未量测**；PWRKEY 在座脚 73；PB2 是 4G/NB 通道选择（低选 4G），现有代码从不操作它。这些都属于"照抄现有板级约定"，换模块时不能平移。
- **结论**：复位脉宽/极性这一层两边完全不通用（50ms 双脉冲 vs 低有效 300ms），换模块必须重测；而 AT 层的差异是另一回事。两者都改完，链路才算通。

---

## 移植动作清单

排序原则：**先能通（物理+AT 回 OK），再能发（MQTT 上行），最后才谈业务**。每一步都有成功判据，失败时先查最可能的那一层。

### S0 接线与电平（不改代码）

- 确认 ML307C 的 AT 串口经电平转换接到目标 UART，共地，VBAT 供电 ≥3.4V 且能出 2A 峰值。
- 若要上电自动开机：`PWR_ON/OFF` 下拉到地；否则用 GPIO 拉低 2~3.5s。
- **成功判据**：用 USB-TTL 或 STM32 任一通路，115200 下发 `AT` 能收到 `OK`。
- **失败先查**：① 电平是否 1.8V 直连 3.3V；② 是否 `PWR_ON/OFF` 没拉够时间；③ 波特率（模组自适应模式下要先发一条 `AT` 才收敛）；④ TX/RX 是否交叉。

### S1 只跑通 `AT`

- 发 `AT`，等 `OK`；连续 5 次成功。此时**不要**碰任何 MQTT 命令。
- **成功判据**：5/5 次回 `OK`，且能看到开机 URC `+MATREADY`（自适应波特率模式下看不到是正常的）。
- **失败先查**：同上 S0；再用逻辑分析仪/示波器看 MCU TX 脚是否有波形、模组 TX 脚摆幅多少伏。

### S2 注网六步（**可直接搬**，顺序与 EC600M 完全一致）

```
AT+CPIN?          // 期望 +CPIN: READY
AT+CFUN?          // 期望 +CFUN: 1
AT+CEREG?         // 期望 +CEREG: 0,1 或 0,5（1=本地注册，5=漫游）
AT+CGATT=1        // 期望 OK
AT+CGATT?         // 期望 +CGATT: 1
AT+CGPADDR        // 期望 +CGPADDR: 0,"10.x.x.x"[,"2409:..."]
AT+GSN            // 期望 15 位 IMEI 裸串 + OK
```

- **成功判据**：`+CGATT: 1` 且 `+CGPADDR` 里出现 IPv4 地址。
- **失败先查**：① `+CPIN: READY` 有没有（SIM 座/USIM 卡方向/是否双卡选错）；② 天线；③ 欠费——官方明确说欠费中断后**模组不会自动重新搜网**，要 `AT+CFUN=0` 再 `AT+CFUN=1`；④ 弱信号（`AT+CSQ` 的 rssi < 10）。

### S3 确认拨号（ML307C 新增环节，EC600M 没有）

```
AT+MIPCALL?       // 期望 +MIPCALL: 1,1,"<ipv4>","<ipv6>"（模组上电默认自动拨号）
```
若返回 `1,0`（未拨号）再执行：
```
AT+CGDCONT=1,"IPV4V6","cmnet"
AT+MIPCALL=1,1    // 期望 OK + +MIPCALL: 1,1,"<ip>"
```
- **成功判据**：`AT+MIPCALL?` 第 2 参为 1 且给出 IPv4。
- **失败先查**：① 是否用了 `AT+CGACT`（官方不建议，自动拨号模式下会打架）；② APN 是否应为 `cmnet`（物联网卡可能另有 APN）；③ cid 8 被 IMS 占用，别用。

### S4 MQTT 建链（**必须改写法**）

```
AT+MQTTCFG="keepalive",0,60
AT+MQTTCONN=0,"<host>",1883,"<ClientID>","<user>","<pwd>"
```
- 命令本身立即回 `OK`，**真正的成功判据是随后到来的 URC**：`+MQTTURC: "conn",0,0`。
- 可复核：`AT+MQTTSTATE=0` → `+MQTTSTATE: 2`。
- **失败先查**：`<state>` 值即诊断——3=服务器拒绝（ClientID/用户名/密码错，最常见）、6=网络异常、5=ping 超时（保活过大）；`+CME ERROR: 608` 是 DNS 失败（host 写错或没拨号成功）、`602` 是未连接。

### S5 订阅与发布（**必须改写法**）

订阅：
```
AT+MQTTSUB=0,"/152/<ClientID>/function/get",0
```
- 期望 `+MQTTSUB: 0,<mid>` + `OK`，然后 `+MQTTURC: "suback",0,<mid>,0`（末位 0 表示订阅成功 QoS0；128 = 订阅失败）。

发布（推荐单行带载荷，避开数据模式时序）：
```
AT+MQTTPUB=0,"/152/<ClientID>/property/post",0,0,0,<msg_len>,"<json>"
```
- 期望 `+MQTTPUB: 0,<mid>,<length>` + `OK`。
- 若坚持数据模式：`AT+MQTTPUB=0,"<topic>",0,0,0,<msg_len>` → 等 `>` → 发 `<msg_len>` 字节 → 自动发送。**注意 ML307C 手册里没有 CTRL+Z 结束的写法**（只有 MR880A 提到 `msg_len=0` 时 ctrl+z 发送），所以必须给准 `msg_len`，否则要等超时。
- **成功判据**：`+MQTTPUB` 的 `<mid>` 非 0 且 `<length>` 合理；平台侧能看到数据点。
- **失败先查**：① 主题是否 `/152/<ClientID>/...`（152 是产品 ID 位，写错平台收不到）；② `msg_len` 与实际字节数是否一致（不一致会截断或等超时）；③ 是否还在 `+MQTTURC: "conn"` 里 state≠0。

### S6 收下行（**解析器必须重写**）

URC 形如：
```
+MQTTURC: "publish",0,<mid>,"<topic>",<total_len>,<payload_len>,<payload>
```
- 解析规则：topic 在引号内；payload **在最后一个逗号之后、无引号**，长度取 `payload_len`；`total_len > payload_len` 说明分包，要拼。
- **成功判据**：能从板子日志还原出完整 topic 与 JSON 字符串。
- **失败先查**：① 是否还在用 `+QMTRECV:` 关键字（必然匹配不到）；② 是否按引号取 payload（会取错/取空）；③ 缓存模式是否被误开（`AT+MQTTCFG="cached",0,1` 时消息不会主动上报，要 `AT+MQTTREAD`）。

### S7 接业务层

- 主题、JSON 结构与现有 `/152/<ClientID>/property/post`、`/152/<ClientID>/function/get` 保持一致，`contest_props` 侧不用动。
- **成功判据**：平台属性/功能双向可视。
- **失败先查**：JSON 字段名与平台物模型是否对得上（与 AT 层无关）。

---

## 待实测清单

- [ ] **ML307C 串口电平实测**：示波器看模组 TXD 高电平摆幅（预期 1.8V 或经转换后 3.3V）。**怎么测**：模块上电出 `+MATREADY` 或回 `AT`→`OK` 时抓 10 帧。**若不符**：需加电平转换（1.8V↔3.3V 双向），或确认 ZET6 底板是否已带转换；不要靠"能收到字"判断，摆幅不够会间歇性丢字节。
- [ ] **`AT+CGSN` 与 `AT+GSN` 哪个返回 IMEI 好用**：分别发两条，比对长度是否 15 位。**若不符**：`contest_ec600m_imei_extract` 仍按"连续 15 位数字"找，无需改；若两条都给不出，改用 `AT+CIMI` 做设备标识。
- [ ] **`AT+MQTTCONN` 成功判据确认**：发完看是否**先** `OK` **再** `+MQTTURC: "conn",0,0`，两者间隔多少毫秒。**若不符**（例如无 URC）：改用 `AT+MQTTSTATE=0` 轮询 `+MQTTSTATE: 2` 作为判据，改 `contest_ec600m_master.c` 的 `_mqtt_open` 等待关键字。
- [ ] **`AT+MQTTPUB` 数据模式是否需要 CTRL+Z**：发 `AT+MQTTPUB=0,"<topic>",0,0,0,5`，等 `>`，发 `abcde`（不带 0x1A）看是否自动回 `+MQTTPUB`。**若不符**（不发）：补 0x1A 再试；仍不发则确认 `msg_len` 是否与实际长度一致。
- [ ] **payload 长度上限**：把 JSON 逐步加长到 192/512/1024 字节各发一次。**若不符**（超 512 收不到或分包）：改 `CONTEST_EC600M_PAYLOAD_CAPACITY`，并按 `total_len` 做分包拼接。
- [ ] **下行 URC 是否分包**：让平台下发 >512 字节的 function 报文，观察是否出现两条 `+MQTTURC: "publish"`。**若分包**：解析函数要改成"按 total_len 累积"。
- [ ] **`+MQTTCFG="cached",0,0` 是否真的等价 `recv/mode,0,0,1`**：默认值下直接不配、收一条平台下行，看是否主动出 `+MQTTURC: "publish"`。**若不出**：显式发 `AT+MQTTCFG="cached",0,0`；仍不出再试 `AT+MQTTREAD=0,<n>`。
- [ ] **`AT+MQTTCFG="reconn"` 默认值影响**：断网 30s 再恢复，计时看多久自动重连成功。**若不符预期**（像旧坑一样卡 20~30s）：发 `AT+MQTTCFG="reconn",0,0,20,0` 关掉自动重连，改由主控状态机决定。
- [ ] **`PWR_ON/OFF` 与 `RESET` 时序**：用 GPIO 拉低 2.5s 验证开机、拉低 300ms 验证复位。**若不符**：加长到 3.5s / 400ms，或改用"下拉到地"的上电自动开机方案。
- [ ] **UART4 在 115200 下的分频误差**：CubeMX 里看 UART4 实际波特率误差百分比（目标 <2%）。**若不符**：改用 USART1/USART2（但要重新处理引脚冲突表），或把模组 `AT+IPR` 降到 115200 以外更规整的值。
- [ ] **`+MATREADY` 是否需要等**：上电后立刻发 `AT` 与等 2s 后发 `AT`，各试 5 次。**若不符**（立刻发无响应）：初始化流程里加"等 `+MATREADY` 或超时后盲发 `AT`"。
- [ ] **EC600M 侧串口电平**：比赛板到手后用示波器量 EC600M TXD 摆幅。**若为 1.8V**：说明座子带转换，VET6 侧无需额外电路；若为 3.3V 则确认无直连风险。**未核实项**。

---

## 与既有资料的关系

1. **引脚/外设迁移的总账**在 `比赛板全模块引脚映射与ZET6改动清单(1).md:154`：
   `| 4G | USART1(PA9/10) = ML307C | UART4(PC10/11) = EC600M | 改+换协议 | 串口换 huart4；AT+MQTT→AT+QMT，ml307.c 重写 |`
   本卡是该行"**换协议**"四个字的展开：证实 ML307C 命令族确为 `AT+MQTT*`（`AT+MQTTCFG/MQTTCONN/MQTTSUB/MQTTUNSUB/MQTTPUB/MQTTREAD/MQTTSTATE/MQTTDISC` + `+MQTTURC`），
   EC600M 确为 `AT+QMT*`，方向与表一致。**该行唯一需要补充的是**：ML307C 串口为 1.8V 电平、且需要 `AT+MIPCALL` 拨号，这两点在原有清单里没有体现。
2. **EC600M 侧的现状与坑**见 `模块卡_4G_EC600M_注网与MQTT上下行_T6草案.md`（复位 PE11 极性未量测、`+CGATT: 1` 强判、IMEI 写死偏移等 11 条）。
   本卡与该模块卡**无口径冲突**；差异只在粒度：模块卡讲"EC600M 怎么用"，本卡讲"换到 ML307C 要改什么"。
3. **代码侧**在 `竞赛代码模块\4g模块\`：`contest_ec600m.h/.c` 是纯协议层（SPL-free，可主机测试），`contest_ec600m_master.h/.c` 是传输层（注入四个回调）。
   若要支持 ML307C，**只需改协议层这 6 处**，其余骨架不动：
   - `contest_ec600m.h`：命令常量（`AT+QMT*` → `AT+MQTT*`）与应答关键字（`+QMTOPEN: 0,0`/`+QMTCONN: 0,0,0`/`+QMTSUB: 0`/`+QMTPUB: 0,0,0` 全部作废，改成 `+MQTTURC: "conn",0,0` / `+MQTTSUB: 0,` / `+MQTTPUB: 0,`）。
   - `contest_ec600m.c:111-131` `contest_ec600m_is_mqtt_recv`：前缀 `+QMTRECV:` → `+MQTTURC: "publish",`。
   - `contest_ec600m.c:133-153` `contest_ec600m_is_mqtt_stat`：前缀 `+QMTSTAT:` → `+MQTTURC: "conn",`（并按 `<state>` 分派）。
   - `contest_ec600m.c:188-226` `contest_ec600m_parse_mqtt_recv`：**从"按引号取 topic/payload"改成"topic 取引号内、payload 取最后一个逗号后按 payload_len 截取"**——这是最容易漏改、也最容易静默出错的一处。
   - `contest_ec600m.c:228-253` `contest_ec600m_build_mqtt_open`：**整个函数作废**（ML307C 无 QMTOPEN），host/port 并入 conn。
   - `contest_ec600m.c:255-331` `build_mqtt_conn/sub/pub`：conn 加 host/port；sub 去掉第 2 参；pub 改成 `<topic>,<qos>,<retain>,<dup>,<msg_len>` 且默认走"单行带载荷"。
4. 本卡不替代 `使用与排查.md`：那份文档里的"ML307C 命令族 = `AT+MQTT*`，精确语法不在知识库内，需现场确认"可以用本卡的三档表替换掉括号内容。

---

## 来源

**一、官方手册（本地官方资料包，本次逐页提取原文核对；无在线 URL —— 见"二"）**

中移物联网 OneMO 4G 系列 AT 资料包根目录：`H:\Projects\rgzn\ML307C-AT打包250512(2)\ML307C-AT打包250512\`

- MQTT 命令族（`AT+MQTTCFG/CONN/SUB/UNSUB/PUB/READ/STATE/DISC`、`+MQTTURC` 全集、错误码 600~608、四条完整示例）：
  `H:\Projects\rgzn\ML307C-AT打包250512(2)\ML307C-AT打包250512\应用指导\MQTT用户手册.pdf`（版本 V6.8.5，2025/3/26，37 页；适用范围表含 **ML307C-DL-CN**）
- 通用 AT（`AT+GSN` 3.18 节、`AT+CGATT` 7.3 节、`AT+CGPADDR` 7.5 节、`AT+CEREG`、`AT+CFUN`、`AT+CSQ`、`AT+CPIN`，共 198 页）：
  `H:\Projects\rgzn\ML307C-AT打包250512(2)\ML307C-AT打包250512\AT手册英文\AT_Commands_Reference_Guide_4G_Series.pdf`
- 注网/拨号流程（`+MATREADY`、"建议用 `AT+CFUN=0` 关机"、"欠费后不自动重搜网"、`AT+CGDCONT`+`AT+MIPCALL=1,1`、`AT+IPR=115200`、`AT+MLED` 网络灯）：
  `H:\Projects\rgzn\ML307C-AT打包250512(2)\ML307C-AT打包250512\应用指导\ML307C_通信流程示例.pdf`（29 页）
- 硬件（串口 **1.8V 电平**、`PWR_ON/OFF` 低有效 2~3.5s/3.5~4s、`RESET` 低有效 ≥300ms、`NETLIGHT` 闪烁定义、VBAT 3.4~4.5V 典型 3.8V、`VDD_EXT` 1.8V/50mA、`WAKEUPOUT`、`BOOT_MODE`）：
  `H:\Projects\rgzn\ML307C-AT打包250512(2)\ML307C-AT打包250512\硬件手册\ML307C_硬件设计手册_AT版本适用.pdf`（65 页）
- 主机侧拨号（RNDIS/ECM，与 MCU 场景无关，仅备查）：`...\应用指导\ML307C_拨号上网用户手册.pdf`

**二、在线检索结果（本次未能拿到官方在线手册，如实记录）**

- `https://cn.bing.com/search?q=%22ML307C%22+AT%E6%8C%87%E4%BB%A4%E6%89%8B%E5%86%8C` —— 返回结果与查询**完全无关**（坚果云/Obsidian/网盘类），页面另附"为回应符合本地法律要求的通知，部分搜索结果未予显示"，判定不可用。
- `https://duckduckgo.com/`、`https://searx.be/`、`https://r.jina.ai/` —— 连接超时；`https://www.sogou.com/`、`https://yandex.com/` —— 出验证码；`https://so.com/`、`https://m.baidu.com/` —— 返回 JS 空壳。
- `https://gitee.com/api/v5/search/repositories?q=ML307C` —— 返回 `[]`（无仓库命中）。
- `https://open.iot.10086.cn/doc/` —— 可访问，但只有 OneNET 平台文档（标准板 WIFI/2G、MQTT 套件），**无 ML307C AT 指令手册**。
- `https://onemo10086.com`（MQTT 用户手册 p.2 标注的 OneMO 官网）—— 本次抓取失败（域名解析/不可达）。
- 工具侧：会话内 `web_search` 两次失败（`TypeError: fetch failed`、`HTTP 402: Insufficient Balance`），故改用上述本地官方资料包。

**三、本库内部依据**

- `比赛板全模块引脚映射与ZET6改动清单(1).md`（L154 4G 行；L176 PA8、L177 PC0/PC1 硬冲突）
- `模块卡_4G_EC600M_注网与MQTT上下行_T6草案.md`（EC600M 引脚、复位、11 条已知坑，标注"未编译、未上板"）
- `H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\竞赛代码模块\4g模块\contest_ec600m.h` / `.c` / `contest_ec600m_master.h` / `使用与排查.md`

**四、哪些是二手/未证实（一句话版）**

EC600M 的全部命令与引脚结论来自本库代码与模块卡（**代码已写、未上板**）；ML307C 的命令来自官方 PDF（**有文档、未上板**）；
ML307C 串口 1.8V 电平与 3.3V MCU 的兼容性、EC600M 串口电平、EC600M 复位极性、以及全部"期望应答"在实际模组上的表现，**均为未实测项**，见 `## 待实测清单`。
