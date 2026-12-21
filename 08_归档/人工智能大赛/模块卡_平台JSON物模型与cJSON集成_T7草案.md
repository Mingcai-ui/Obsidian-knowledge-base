---
类型: 知识
状态: 归档
标签: [STM32, SPL, MQTT, JSON, cJSON, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 平台实验例程 实验12/13（cJSON 目录、EC600M.c、LORA/lora.c、main.c）+ 实验指导书实验12/13 + 工程 Listings/Template.map
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：平台 JSON 物模型契约与 cJSON 集成（T7）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T7 产物，对应平台实验 **P12/P13**（实验12 云平台设备创建与管理、实验13 农业物联网综合）。
> 本卡主题：**平台与设备之间的 JSON 契约（`[{id,value}]` 物模型数组）＋ cJSON 1.7.16 在本工程的接入方式、内存模型与释放配对**。
> 与 [[08_归档/人工智能大赛/模块卡_4G_EC600M_注网与MQTT上下行_T6草案|EC600M 卡（T6）]] 的分工：T6 管"AT 链路怎么建、帧怎么收"，本卡管"收上来的那串字节里放的是什么结构、谁负责组包与拆包"。
> **未编译、未上板**；全部结论来自静态阅读与指导书，不含实测。

材料源基路径（只读）：`P/12_实验12-物联网云平台设备创建与管理/`、`P/13_实验13-农业物联网采集与控制综合实验/`。

## 1. 结论先行

1. **协议只有一种形状**：上下行都是数组，元素固定为 `{"id":"<标识符>","value":"<字符串>"}`（下行可多一个 `remark`）。**value 一律是字符串**，布尔用 `"0"/"1"`，数值也用 `"17.7"` 这种带引号写法。这是本项目全部 JSON 代码的唯一依据。
2. **全链路共 8 个 id**：上行属性 `Temp` / `Hum` / `ILL` / `SMOKE` / `motor`；下行控制项 `led` / `com0` / `motor`。`motor` **一身两职**（既是属性又是指令），方向靠"属性帧字段名 `motor`、指令帧字段名 `cmd`"区分（见数据流卡 §4）。
3. **cJSON 只在网关侧组包**：节点侧用 `sprintf` 手拼短 JSON、网关侧用 `sscanf` 从节点帧里抠数（`10-.../lora.c:348-460`），真正 `cJSON_Parse` / `cJSON_PrintUnformatted` 只出现在网关的两处上行组包与一处下行解析。**这不是"全链路 JSON"，而是"网关做格式归一化的单向翻译"**。
4. **cJSON 版本与内存模型是"裸奔"的**：上游 1.7.16，**没有任何 `cJSON_InitHooks` 调用**（map 里该函数被链接器剔除），所以 `global_hooks` 就是 libc 的 `malloc/free`，堆来自 startup 的 `Heap_Size=0x2000`（8 KB）。代价是：**释放函数被混用成 `cJSON_free()` 和 `free()` 两套**，眼下"碰巧都对"，换钩子或换内存池立刻变成隐患。
5. **cJSON 目录里躺着两个 Linux 死文件**：`Detect_app.c`（693 行，pthread/socket/ad7175 应变采集，`#include "../nfs/cJSON.h"`）与 `util.c`（`unistd.h` + `usleep` + 一个无 return 的 `char get_number()`）。两者**都未加入 Keil 编译**，但留在源码树里，任何"整理目录"或"批量加文件到工程"的动作都会立刻编译失败。
6. **节点工程编译了 cJSON 却零引用**：节点 `main.c` 全用 `sprintf`，`lora.c` 全用 `sscanf`，`cJSON.c/cJSON_Utils.c` 在工程列表里但无人调用（网关 map 显示链接器会 `Removing` 未引用函数，故多半不占 flash，未复编译确认）。
7. **上报语义是"设备级"不是"节点级"**：上行数组里**没有节点号/设备号字段**，两个节点的数据被网关合进同一个设备的物模型。平台只看到"一台设备 5 个属性"，看不到"两台节点"。这不是 bug，是指导书明文设计（实验13 §（一）："各节点对平台并不可见"），但**加第三个节点时必须扩 id，而不是加地址**。

## 2. 职责与文件

| 文件 | 行数 | 实际职责 | 是否参与编译 |
| --- | --- | --- | --- |
| `cJSON/cJSON.c` | 3119 | 上游解析/打印核心，1.7.16 | 是（网关、节点都编） |
| `cJSON/cJSON.h` | 300 | API、`CJSON_NESTING_LIMIT 1000` | 头文件 |
| `cJSON/cJSON_Utils.c` | 1481 | JSON Pointer / 排序 / 合并等扩展 | 是 |
| `cJSON/util.c` / `util.h` | 57 / 12 | **Linux 遗留**：`usleep`/`sleep`/`get_string()`；`get_number()` 无返回值 | **否** |
| `cJSON/Detect_app.c` | 693 | **Linux 遗留**：TCP 心跳、pthread、ad7175 应变采集、BOCX 协议 | **否** |
| `HARDWARE/EC600M/EC600M.c` | 490 | 下行解析 `extract_json_payload()` + `mqtt_process_at_command()` + 回传组包 | 是（网关编、节点不编） |
| `HARDWARE/LORA/lora.c` | 478 | 网关同步聚合上行：`sscanf` 抠数 → `cJSON` 组包 → 发布 | 是 |

## 3. 平台契约（本卡的事实核心）

| 项 | 值 | 证据 |
| --- | --- | --- |
| 帧形状 | `[{"id":"Temp","value":"17.7"},{"id":"Hum","value":"56.3"},...]` | 指导书实验12 §（七）3；`lora.c:411-447` |
| 下行帧 | `[{"id":"com0","remark":"","value":"1"}]`（`remark` 可省） | 指导书实验12 §（八）2；`EC600M.c:384-441` |
| value 类型 | **全部字符串**；布尔 `"0"/"1"`、枚举给枚举键值、数组用英文逗号、数值给数字字符串 | 指导书实验12 §（二）value 取值规则 |
| 上行属性 id | `Temp` `Hum` `ILL` `SMOKE` `motor`（5 项） | `lora.c:416-446`；指导书实验13 §七 |
| 下行控制 id | `led`（0~100 亮度）`com0`（0/1）`motor`（0/-1/1/2） | `EC600M.c:397-437` |
| 发布主题 | `/152/<ClientID>/property/post` | `EC600M.h:37`；指导书实验12 §四 |
| 订阅主题 | `/152/<ClientID>/function/get` | `EC600M.h:38` |
| 接入三要素 | ClientID / 用户名 / 密码写在 `EC600M.h:34-36`（本卡不复述口令） | `EC600M.h:32-38` |
| keepalive | 60s；Broker 侧约 90s 无报文判离线 | `EC600M.h:45`；指导书实验13 §六 |
| 大小写 | **id 大小写敏感**，与物模型标识符不一致时平台"在线但数据为空" | 指导书实验12 §（二） |

精度约定（写死在代码里，平台侧靠"小数类型"接住）：`Temp/Hum` 用 `%.1f`，`ILL/SMOKE` 用 `%.0f`，`led/com0/motor` 用 `%d` 转字符串；节点侧上报前也已是字符串（`lora_send_node1` 传 `AIR_temperature_str` 等）。

## 4. cJSON 接入方式

| 项 | 实际情况 | 证据 |
| --- | --- | --- |
| 版本 | 1.7.16（`CJSON_VERSION_MAJOR/MINOR/PATCH`） | `cJSON.h:82-84` |
| 内存钩子 | `global_hooks = {malloc, free, realloc}`，**全工程无 `cJSON_InitHooks()` 调用** | `cJSON.c:186`、`:209-236`；map 显示该符号被 `Removing` |
| 堆 | startup `Heap_Size = 0x2000`（8 KB），`Stack_Size = 0x400`（1 KB） | `CORE/startup_stm32f10x_hd.s:35,45` |
| 嵌套上限 | 1000（对 3 层以内的本协议无影响） | `cJSON.h:136-137` |
| 镜像参考 | 网关历史编译产物：RO 43.43 kB / RW 12.70 kB | `USER/Listings/Template.map:3492-3494`（**非本轮编译**） |
| 组包惯用法 | `CreateArray` → 每项 `CreateObject` + 两个 `AddStringToObject` → `PrintUnformatted` → 发 → `Delete` + `free/ cJSON_free` | `lora.c:411-458`；`main.c:166-184`、`370-415`；`EC600M.c:454-485` |

**为什么整条链路都用字符串而不是数值**：平台物模型按"数据类型"解释 value，若设备发 `17.7`（数值）而物模型是"小数"，多数平台可接；但发 `"17.7"`（字符串）对所有类型都兼容。**这是"少踩坑"的选择，不是协议要求**——写新设备时沿用字符串即可，别自作聪明改成数值型，否则会出现"部分属性有数、部分为空"的诡异现象。

## 5. 调用链

**上行（网关汇聚 → 平台）**：
`USART3_IRQHandler`（LoRa 帧 → `LORA255_USART_RX_BUF`）→ 主循环判 `Flag_LORA255_Usart_Receive && !Count_..._USART3_receive_timeout`（`main.c:127`）→ `lora_gateway_receive_process_function()` → ①可打印字符清洗（上限 240）→ ②`strstr` 判帧型（`"cmd"` 丢弃 / `"Temp"` / `"motor"`）→ ③`sscanf` 抠 float → ④写 `LORA_*` 显示缓存 + `lora_data_updated=1` → ⑤`cJSON` 组数组 → ⑥`PrintUnformatted` → ⑦`flag_EC600M_init_done` 为真时 `EC600M_Send_Data()` → ⑧`cJSON_Delete` + `free` → ⑨`CLR_LORA255_BUF()`。

**下行（平台 → 网关本地）**：
`UART4_IRQHandler` 状态机拼 `+QMTRECV` 帧（`usart.c:538-601`，缓冲 1024、有界写入、`\r\n` 收尾）→ 主循环 `is_mqtt_frame==2` → 补 `'\0'` → `mqtt_process_at_command()` → `extract_json_payload()`（末引号 + 大括号计数反向找起点）→ `cJSON_Parse` → 数组遍历 `id/value` → `led` 改 `TIM_SetCompare1` / `com0` 发 Modbus 0x10 帧 / `motor` → `LoRa_Send_Motor_Command()` → `cJSON_Delete`。

**回传（网关本地执行结果）**：`led_changed || relay_changed` → 重新组同样形状的数组 → `EC600M_Send_Data` → `cJSON_Delete` + `cJSON_free`（`EC600M.c:451-485`）。**motor 不回传**，它由节点2 状态帧经 LoRa 回来再当属性上报，属"用状态回报代替命令 ACK"。

## 6. 已知坑

1. **释放函数两套并存**：`cJSON_free()`（`main.c:182`、`EC600M.c:484`）与裸 `free()`（`main.c:411`、`lora.c:458`）。当前两者等价（默认钩子就是 libc `malloc`），所以"碰巧不出错"；**一旦调用 `cJSON_InitHooks()` 换到内存池/RTOS 分配器，裸 `free()` 立刻是非法释放**。统一成 `cJSON_free()` 是零成本修复。
2. **`extract_json_payload()` 是启发式而非解析器**：先 `strrchr(command,'"')` 取最后一个引号当 payload 结束，再向前按 `{}` 计数找起始引号（`EC600M.c:308-356`）。它成立的前提是"`+QMTRECV` 的 payload 一定被引号包住且是最后一个引号段"。**若 payload 内出现转义引号 `\"`（如 `{"a":"x\"y"}`）或 broker 附加尾随字段，起点就会错**。这是全工程最脆的一处解析，未上板验证真实帧格式前不要改写。
3. **`Detect_app.c` / `util.c` 是编译地雷**：不进工程，但同在 `HARDWARE/cJSON/` 下。`Detect_app.c` 依赖 `queue.h`、`../nfs/cJSON.h`；`util.c` 的 `char get_number()` **没有 return**（UB，开了 `-Wreturn-type` 直接告警）。任何人"顺手把目录文件全加进工程"就炸。
4. **`platform_light_brightness` / `led_switch` 是悬空 extern**：`EC600M.c:16-17` 声明，全工程**无定义、无使用**。不报错（未被引用故不产生外部符号），但会误导阅读者以为存在"平台亮度"这条通路。
5. **堆只有 8 KB，且每次上报都在组新对象**：网关一次上行 4~5 个对象 ≈ 十余个 `cJSON` 节点（节点约 64 B + 字符串），加上 `PrintUnformatted` 的缓冲。**正常往返几十字节级别没问题，但"漏一个 `cJSON_Delete` 就以 5 秒周期线性吃堆"**——指导书自己也把"释放严格配对"写进了代码解析（实验13 §五（六））。
6. **精度在组包处写死**：`%.1f` / `%.0f` 决定平台看到几位小数。改精度要去 `lora.c:417-445` 与 `main.c:171/387/398/460` 多处同步改，**没有统一的"格式化表"**。
7. **上行不含节点标识**（详见数据流卡 §5）：`motor` 来自节点2、其余来自节点1，平台侧无法从报文分辨来源，只能靠"哪个 id 变了"反推。
8. **`cJSON_PrintUnformatted` 返回值必须判空**：`main.c:407-412` 判了，`lora.c:449-458` 与 `EC600M.c:475-480` **没判**就直接 `printf("%s")`/`Send_Data`。堆碎片导致返回 NULL 时是空指针解引用。
9. **网关 `main.c` 的 `free(json_str)` 与 `cJSON_free` 混用**（同坑 1）且 `Key_Send_Changed_Status()` 里的 `arr` 在 `cJSON_CreateArray()` 失败时 return，**这条路径没有泄漏**（未创建子对象），但同函数里先 `free` 后 `cJSON_Delete` 的顺序说明作者对所有权边界并不确定。

## 7. 可复用边界

- **可复用（本卡最值钱的部分）**：① `[{id,value}]` + value 全字符串的**帧契约模板**；② "网关翻译层"这一角色划分——下层节点只发最短文本、上层平台只认物模型，转换点唯一；③ `cJSON` 的最小用法四件套（CreateArray/CreateObject/AddStringToObject/PrintUnformatted + Delete/Free 配对）；④ `CJSON_NESTING_LIMIT`、`Heap_Size` 这类"改之前先看一眼"的边界值。
- **强绑定**：`/152/<ClientID>/property/post` 与 `function/get` 是**该云平台的主题规范**；8 个 id 是**该平台物模型实例**，换平台即换契约；`remark` 字段只有该平台下发时才带。
- **不可直接复用**：`extract_json_payload()`（启发式，取决于 `+QMTRECV` 帧格式）；`Detect_app.c`（Linux 用户态，与 MCU 无关）；`util.c`（同上，且含 UB 函数）。
- **与备赛的关系**：备赛 C 位的 4G 链路若要"云端下发控制"，可直接借用本卡的帧契约思路，但**必须替换成自有平台的 id 与主题**；本卡不复述凭据，也不把平台实例当通用事实。

## 8. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| cJSON 版本 | `cJSON/cJSON.h:82-84` |
| 默认钩子与 `InitHooks` | `cJSON/cJSON.c:186`、`:209-236` |
| 嵌套上限 | `cJSON/cJSON.h:136-137` |
| 死文件（Linux 遗留） | `cJSON/Detect_app.c:1-24`（含 `../nfs/cJSON.h`、`queue.h`）；`cJSON/util.c:5`、`:54-57` |
| 编译文件清单（含/不含） | `USER/template.uvprojx`（`cJSON.c`、`cJSON_Utils.c` 在列；`Detect_app.c`、`util.c` 不在列） |
| 堆栈大小 | `CORE/startup_stm32f10x_hd.s:35`、`:45` |
| 上行组包（网关聚合） | `HARDWARE/LORA/lora.c:409-458` |
| 上行组包（ADC 按键亮度） | `USER/main.c:164-184` |
| 上行组包（本地按键状态变化） | `USER/main.c:370-415` |
| 下行解析与执行 | `HARDWARE/EC600M/EC600M.c:358-441` |
| 下行载荷提取启发式 | `HARDWARE/EC600M/EC600M.c:308-356` |
| 回传组包 | `HARDWARE/EC600M/EC600M.c:451-485` |
| 悬空 extern | `HARDWARE/EC600M/EC600M.c:16-17` |
| MQTT 参数与主题宏 | `HARDWARE/EC600M/EC600M.h:32-38`、`:43-53` |
| `+QMTRECV` 采集状态机 | `SYSTEM/usart/usart.c:538-601` |
| 镜像尺寸（历史编译） | `USER/Listings/Template.map:3492-3494` |
| 平台契约原文 | 指导书实验12 §（二）value 规则、§（七）3、§（八）2；实验13 §（一） |

## 9. 验证边界

- **未编译、未上板**：`cJSON` 在 8 KB 堆上的真实余量、数组元素的实测字节数、`PrintUnformatted` 的峰值占用，全部未测。
- `extract_json_payload()` 对真实 `+QMTRECV` 帧的适配性未验证（真实帧格式需现场打印一次，与 [[08_归档/人工智能大赛/模块卡_4G_EC600M_注网与MQTT上下行_T6草案|EC600M 卡]] §11 同一待办）。
- 平台"value 全字符串"是否对全部数据类型（含枚举、数组）都成立，只有指导书文字，未见平台接口文档。
- `USER/Listings/Template.map` 是**作者环境的编译产物**，只能证明"该工程曾编过"，不能证明当前源码逐字可编（本轮未复编译）。
- 节点工程"编了 cJSON 但无引用"是否真的不占 flash，取决于链接器 `--remove`/`--split_sections` 设置，未在本轮确认；网关 map 里的 `Removing` 记录只证明网关那次构建开启了裁剪。
