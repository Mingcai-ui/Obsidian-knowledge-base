---
类型: 知识
状态: 进行中
标签: [C语言, 命名规范, ai]
创建: 2026-11-20
---

# 嵌入式C代码命名规范（AI 写码用）

目标只有一条：**不了解这个文件的人，不回看上下文也能猜出名字的含义；猜不出就换名。**

方法论来源：DeepSeek 对话「怎么让 AI 改掉命名毛病」（https://chat.deepseek.com/share/ztshhqf0g84mljqeek ，核心结论：禁词表 + 正反例 + 先命名后编码 + 自检 + grep 验收，比"命名要清晰"有效十倍）。全部反例取自本机项目 `H:\Projects\CubeIDE\Modbus_RS485_PC` 实测代码。

用法：完整版留知识库；**第 7 节精简版直接贴进代码仓库的 `AGENTS.md` / `CLAUDE.md` / `.cursor/rules`**，AI 每次会话自动读取。单次任务再配合第 5 节提示词模板。

## 1. 适用范围与存量代码策略

新写的模块、函数、变量一律遵守本规范。存量代码分三类，**不搞一刀切大改名**：

| 类别 | 例子 | 策略 |
| --- | --- | --- |
| 新架构模块（snake_case） | `frame.c` `tick.c` `register_map.c` `modbus_proto.c` | 以本规范为准；不合规处**改到哪个文件就顺手 rename 哪个文件** |
| 厂商/第三方驱动风格 | `OLED.c` `dht11.c` `mpu6050.c`（`Module_PascalCase`、参数 `X/Y/DataStruct`） | 保持原风格，**不混入 snake_case**，不批量改名 |
| 遗留接口 | `uartDataHandler_PC` `MODBUS_CRC16` | 被重构触及时改名并同步全部调用方；没触及就不动 |

两条纪律：

- **改名和改逻辑必须分开提交**。AI 被要求"重构命名"时会顺手改逻辑，review 成本翻倍；提示词里明写"只改名，不动逻辑"。
- 同一模块内只允许一种前缀风格（反例：`modbus_proto.c` 里 `Modbus_proto_check` 与 `mb_proto_build` 并存）。新增函数先看同文件邻居的前缀。

## 2. 十条核心规则

优先级：**禁词表 > 前缀/风格 > 语义偏好**。规则必须可判定、可 grep，不写"尽量清晰"。

### R1 风格统一：snake_case + 模块前缀

- 函数/变量：`模块名_动词_对象`，如 `mb_master_poll` `frame_on_byte` `reg_write`。
- 类型：snake_case + `_t`，如 `mb_slave_config_t` `frame_slot_t`。
- 宏/枚举常量：全大写 + 模块前缀 + 单位，如 `MB_MASTER_TIMEOUT_MS` `FRAME_GAP_MS`。
- **函数名禁止全大写**（看着像宏）：反例 `MODBUS_CRC16()` → `modbus_crc16()`。
- **禁止 Pascal/camel 混入 snake_case 模块**：反例 `Modbus_proto_check` → `mb_proto_check`；`Kalman_getAngle` 属驱动风格，按第 1 节保留。

### R2 禁词表：裸泛化词不许单独做标识符

`data` `info` `tmp` `temp` `val` `var` `obj` `item` `thing` `flag` `buf` `cnt` `len` `cfg` `rt` `idx` `bc` `exc`

- 这些词**只能带领域限定做后缀**：`frame_len` `tx_buf` `err_cnt` `resp_len` 合法；裸 `len` `buf` `cnt` 不合法。
- 例外：函数体内 ≤15 行短作用域的局部变量可用 `len` `addr` `value` `crc` 这类通用短词（上下文就在眼前）；**文件作用域变量、结构体成员、函数参数一律不许裸用**。
- 项目概念缩写必须展开：`cfg→config` `rt→runtime` `idx→index` `bc→byte_count` `exc→exception` `comp→component` `cbs→callbacks`。

### R3 缩写白名单（只允许这些）

`mb` `rtu` `crc` `uart` `rs485` `pc` `i2c` `spi` `tx` `rx` `reg` `coil` `addr` `len` `buf` `cnt` `req` `resp` `ms` `us` `hal` `gpio` `dma` `oled` `dht11` `mpu6050`

白名单外的缩写一律展开。识别标准：这个词是不是嵌入式/协议领域的通用词？是 → 可进白名单；只是本项目自创的简写（`rt` `swallow` 除外，swallow 是完整动词）→ 展开。

### R4 单字母禁令

- 循环下标 `i` `j` `k` 合法，其余单字母一律禁止。
- 反例（`mb_master.c`）：`c`（配置指针）→ `config`；`p`（帧字节指针）→ `frame_bytes`；`r`（运行时指针）→ `runtime`；`n`（期望寄存器数）→ `expected_reg_count`。
- 反例（`frame.c`）：`frame_slot_t *c` → `*slot`。

### R5 static 变量：`s_` + 完整领域词，数组用复数

反例 → 正例（全部来自 `mb_master.c`）：

| 反例 | 正例 |
| --- | --- |
| `s_cfg` | `s_slave_configs` |
| `s_rt` | `s_slave_runtime` |
| `s_idx` | `s_active_slave_index` |
| `s_pc` / `s_pc_len` | `s_pc_frame_queue` / `s_pc_frame_len` |
| `s_tx` | `s_request_frame` |

数组名用复数：`reg_value[]` → `reg_values[]`；`diag_cnt[]` → `diag_counters[]`；`tick_cbs[]` → `tick_callbacks[]`。

### R6 函数名：动词开头，动词 + 对象

- 常用动词：`init` `poll` `send` `build` `check` `reset` `get` `set` `take` `queue` `register` `finish`。
- **名词短语函数禁止**：`reply_port()` → `get_reply_port()`；`rs485_de()` → `rs485_set_de()`；`ch_huart()` → `get_channel_huart()`；`mb_master_slave_rt()` → `mb_master_get_slave_runtime()`。
- 裸 `handle/process/do/run/end` 不带对象禁止：`transaction_end()` → `finish_transaction()`；`transaction_fail()` → `handle_transaction_failure()`。
- 事件回调可用 `on_` 开头：`frame_on_byte` `frame_on_error` 合法。

### R7 布尔量：`bool` 类型 + 状态语义名

- 用 `bool`（`stdbool.h`），名字用 `is_/has_/can_` 前缀或明确的状态形容词。
- 反例：`static uint8_t s_waiting` → `static bool s_awaiting_response`；`rs485_de(uint8_t tx)` → `rs485_set_de(bool transmit_enable)`。
- 遗留 0/1 标志（`RESET/SET` 体系）被触及时迁移到 `bool`，没触及不动。

### R8 时间量：时长带单位，时刻带 `_until` / `_deadline`

- **时长**（一段间隔）：`_ms` / `_us` 结尾，如 `MB_MASTER_TIMEOUT_MS` `timeout_us`。
- **时刻**（某个截止/起点）：`_until_ms` 或 `_deadline_ms` 结尾。反例（`mb_master.c`，全是时刻却长得像时长）：
  - `s_next_ms` → `s_next_poll_until_ms`
  - `s_bus_free_ms` → `s_bus_free_until_ms`
  - `s_swallow_ms` → `s_swallow_until_ms`
  - `s_deadline` → `s_response_deadline_ms`
- 看到 `_ms` 结尾先问一句：这是"多久"还是"到什么时候"？答不上来就是命名失败。

### R9 计数与成对概念：累计 vs 连续必须可区分

- 反例（`mb_master.h`）：`err_cnt`（累计失败）与 `fails`（连续失败）无法区分 → `total_error_count` 与 `consecutive_fail_count`（或保留对称的 `ok_cnt/err_cnt`，把 `fails` 改成 `consecutive_fail_cnt`）。
- 成对变量必须对称：`ok_cnt/err_cnt` 合法；`ok_cnt/fails` 不合法。
- 出参风格沿用现有约定：`out` 缓冲 + `out_cap` 容量（`mb_proto_build(req, len, out, out_cap)` 的参数模式合法，裸 `out` 属函数体内短作用域例外时可用，跨函数传递建议 `out_frame`）。

### R10 拼写与一致性

- 标识符必须拼写正确。反例（遗留代码）：`uartPacketComplatedFlag`（Complated 是错拼，应为 Completed）——错拼名会被 AI 当先例学走。
- 同一概念全项目一个词：从机统一 `slave`（不混用 `device/node`），帧统一 `frame`（不混用 `packet/msg`），通道统一 `channel`（不混用 `ch` 做完整名，`ch` 只允许做参数短名）。

## 3. 正反例对照表（few-shot，喂 AI 用）

全部来自本项目真实代码，提示词里塞这一小段比抽象规则服从度高得多：

```text
反例 → 正例（mb_master.c / .h）：
s_cfg           → s_slave_configs
s_rt            → s_slave_runtime
s_idx           → s_active_slave_index
s_waiting       → s_awaiting_response（bool）
s_swallow_ms    → s_swallow_until_ms
bc              → byte_count
n               → expected_reg_count
transaction_end → finish_transaction
rx_reset_485    → reset_rs485_receive_state
mb_slave_cfg_t  → mb_slave_config_t
exc_code        → exception_code
fails           → consecutive_fail_cnt

反例 → 正例（其他模块）：
Modbus_proto_check → mb_proto_check（同模块前缀统一）
reply_port         → get_reply_port（函数动词开头）
rs485_de           → rs485_set_de
ch_huart           → get_channel_huart
tick_cbs           → tick_callbacks
comp_list          → component_table
diag_cnt           → diag_counters
reg_value[]        → reg_values[]（数组复数）
MODBUS_CRC16()     → modbus_crc16()（函数不全大写）

好例子（保持）：
MB_MASTER_TIMEOUT_MS   宏 = 模块前缀 + 单位
frame_slot_t 成员 rx_count / frame_ready / time_counter   完整领域词
mb_proto_build(req, len, out, out_cap)   出参 + 容量成对
frame_on_byte / frame_on_error           事件回调 on_ 前缀
```

## 4. 先命名表、后代码（性价比最高的一招）

让 AI 写任何新模块前，**第一步只输出命名表，确认后再写实现**。AI 在命名阶段被迫解释每个名字，泛化名立刻暴露；纠偏发生在写代码之前，省掉大段返工。

命名表格式：

| 标识符 | 种类（函数/static/类型/宏/成员） | 含义 | 为什么不是更短的名字 |
| --- | --- | --- | --- |

## 5. 单次任务提示词模板（首尾强化）

长上下文中间的约束会被忽略，关键约束**开头和结尾各放一次**：

```text
任务：<一句话描述>。
命名硬约束（违反即返工）：
1. 遵守仓库 AGENTS.md 命名规范。禁词：data/info/tmp/val/flag/cfg/rt/idx/bc/exc；
   单字母只许循环下标 i/j/k。
2. static 变量 = s_ + 完整领域词；函数 = 动词 + 对象；
   时刻变量以 _until_ms / _deadline_ms 结尾；布尔用 bool。
3. 只改名/只写新代码，不动既有逻辑（按任务性质二选一）。
工作流程（必须遵守）：
第一步：只输出命名表（标识符 | 种类 | 含义 | 为什么不是更短的名字），等我确认。
第二步：确认后写实现。
第三步：末尾附自检表，逐条对照禁词表确认无违规。
记住：命名违规即返工，先出命名表。
```

生成后自审（低成本兜底）：

```text
现在扮演严格的代码审查员，只审命名，不审逻辑。
逐行列出所有标识符，标出：单字母/裸缩写、泛化词、需要回看上下文才能理解的名字。
对每个问题给出替换名。不要改代码，只出清单。
```

交叉审查：开一个**新会话**贴代码，只问"哪些变量名让你必须回看上下文才能理解？"——新会话没有生成时的上下文包袱，更容易发现作者盲区。

## 6. grep 验收（机器兜底，可挂 pre-commit）

在代码仓库根目录执行（Git Bash）：

```bash
# ① 裸禁词（命中即人工复核；函数体内短作用域 len/addr 属例外）
grep -rnE '\b(data|info|tmp|temp|val|var|obj|item|thing|flag|cfg|rt|idx|bc|exc)\b' \
  Core/APP --include='*.c' --include='*.h'

# ② 单字母变量（排除 i/j/k）
grep -rnE '\b[a-zA-Z]\b *=' Core/APP --include='*.c' | grep -vE '\b[ijk]\b *='

# ③ 非 snake_case 函数定义（排除白名单驱动模块与 HAL）
grep -rnE '^[a-zA-Z_][a-zA-Z0-9_ *]*[A-Z][a-zA-Z0-9_]*\(' Core/APP --include='*.c' \
  | grep -vE 'HAL_|OLED_|DHT11_|MPU6050_|Kalman_'

# ④ 时刻变量漏标（_ms 结尾但语义是时刻的，人工对照 R8）
grep -rnE 's_[a-z_]+_ms\b' Core/APP --include='*.c'
```

注意：grep 只是提示器，①③ 的命中要人工判断是否属于第 1 节豁免（驱动风格、遗留接口、短作用域局部变量）。

## 7. AGENTS.md 精简版（直接粘贴到代码仓库）

控制在 10 条以内，AI 才不会忘。以下为可直接粘贴的成品：

```markdown
# 命名规范（强制，违反即返工）

## 通用
- 禁止单字母标识符，循环下标 i/j/k 除外。
- 禁止裸泛化词单独做标识符：data/info/tmp/temp/val/var/obj/item/thing/flag/buf/cnt/len/cfg/rt/idx/bc/exc。
  这些词只能带领域限定做后缀（frame_len、tx_buf、err_cnt 合法）。
  例外：函数体内短作用域局部变量可用 len/addr/value/crc。
- 缩写只允许白名单：mb rtu crc uart rs485 pc i2c spi tx rx reg coil addr len buf cnt req resp ms us hal gpio dma。
  项目概念一律完整词：config/runtime/index/byte_count/exception/component/callback。
- 标识符必须让不了解本文件的人猜出含义；拼写必须正确。

## C 风格
- 新代码一律 snake_case + 模块前缀；类型加 _t；宏全大写 + 模块前缀 + 单位（MB_MASTER_TIMEOUT_MS）。
- 函数名禁止全大写、禁止 Pascal/camel 混入；同一模块只用一种前缀。
- 函数 = 动词 + 对象（get_reply_port，禁止 reply_port）；事件回调可 on_ 开头。
- static 变量 = s_ + 完整领域词（s_slave_configs，禁止 s_cfg/s_rt/s_idx）；数组用复数。
- 布尔用 bool + is_/has_ 或状态形容词（s_awaiting_response，禁止 uint8_t s_waiting）。
- 时长 _ms/_us 结尾；时刻 _until_ms/_deadline_ms 结尾（s_swallow_until_ms，禁止 s_swallow_ms）。
- 累计计数与连续计数必须可区分（total_error_count vs consecutive_fail_cnt）。

## 存量代码
- OLED/dht11/mpu6050 等驱动保持 Module_PascalCase 原风格，不混改。
- 遗留接口（uartDataHandler_PC、MODBUS_CRC16）被触及时才改名，并同步全部调用方。
- 改名与改逻辑分开提交；"重构命名"任务只改名，不动逻辑。

## 工作流程
- 新模块先只输出命名表（标识符 | 种类 | 含义 | 为什么不是更短的名字），确认后再写实现。
- 写完代码末尾附自检表，逐条对照禁词表确认无违规。
```

## 8. 落地步骤（最短路径）

1. 把第 7 节精简版贴进 `Modbus_RS485_PC` 仓库根目录 `AGENTS.md`（Claude Code 用 `CLAUDE.md`，Cursor 用 `.cursor/rules/naming.mdc`，内容相同）。
2. 对 AI 说："按 AGENTS.md 重构 `mb_master.c` 的命名，先出命名表，不要动逻辑。"
3. 确认命名表后让它改；改完跑第 6 节 grep 验收。
4. 之后每个新模块都走"命名表 → 实现 → 自检表"三步。

## 来源

- 方法论：DeepSeek 分享对话（2026-11，链接见文首）；规则框架为其五层方案的落地裁剪，禁词表与正反例按本项目实测代码改写。
- 反例出处：`H:\Projects\CubeIDE\Modbus_RS485_PC` 之 `.workbuddy/ref/master-p0/mb_master.c|.h`、`Core/APP/Modbus/modbus_proto.c`、`Core/APP/Modbus/modbus_rtu.c`、`Core/APP/Modbus/Mb_port.c`、`Core/APP/Core/tick.c`、`Core/APP/Core/component.c`、`Core/APP/App/diag.c`、`Core/APP/Modbus/register_map.c`、`Core/APP/Transport/frame.c`（2026-11-20 扫描）。
- 落位建议：周归档时移入 `02_知识库/04_编程语言/`；精简版以代码仓库 `AGENTS.md` 为唯一执行入口，本笔记为完整版依据。