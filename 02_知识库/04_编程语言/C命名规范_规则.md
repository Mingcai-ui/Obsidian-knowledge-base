---
类型: 知识
状态: 已完成
标签: [C语言, 命名规范, AI]
创建: 2026-11-20
适用范围: 主题:编程语言
文档角色: 知识
检索策略: 默认
最后核验: 2026-12-06
---

# C命名规范 · 规则 R1~R10

优先级：**禁词与作用域（R2/R3）> 前缀与风格（R1/R4/R5）> 语义偏好（R6~R10）**。冲突时按此序裁决。

词表数据（禁词 / 白名单 / 概念展开 / 豁免）以 `C命名规范_词表.json` 为准；本文件是判定表述。存量边界见 [[C命名规范_存量策略]]，执行与验收见 [[C命名规范_工作流]]。

## R1 风格统一：snake_case + 模块前缀 【C3 部分可检】

| 对象 | 格式 | 例 |
| --- | --- | --- |
| 函数 | `模块名_动词_对象` | `mb_master_poll` `frame_on_byte` `reg_write` |
| 变量 | `模块名_对象` 或 `模块名_对象_角色` | `frame_length` `slave_index` |
| static 变量 | `s_` + 完整领域词 | `s_slave_configs` |
| 类型 | snake_case + `_t` | `mb_slave_config_t` `frame_slot_t` |
| 宏 / 枚举常量 | 全大写 + 模块前缀；数值量带单位 | `MB_MASTER_TIMEOUT_MS` `FRAME_GAP_MS` `FRAME_MAX_SLOTS` |

- 函数名禁止全大写（形似宏）：`MODBUS_CRC16()` → `modbus_crc16()`。
- 禁止 Pascal/camel 混入 snake_case 模块：`Modbus_proto_check` → `mb_proto_check`。
- 同一模块只允许一种前缀；新增函数先看同文件邻居。
- 驱动模块（OLED/DHT11/MPU6050）的 `Module_PascalCase` 属存量豁免，见 [[C命名规范_存量策略]]。

## R2 禁词表：分两级作用域 【C1 部分可检】

| 级别 | 适用对象 | 禁词（裸用即违规） |
| --- | --- | --- |
| 全域禁止 | 任何标识符 | `data` `info` `tmp` `temp` `val` `var` `obj` `item` `thing` `flag` `cfg` `rt` `idx` `bc` `exc` |
| 长寿命名禁止 | 文件作用域变量、结构体成员、函数名、类型名、宏名、枚举常量 | `buf` `cnt` `len` |
| 短寿命名允许 | 函数参数、函数体内局部变量 | `len` `buf` `addr` `value` `crc` `req` `resp` `out` `now` `ch` |

判定方法：

1. 先查全域禁词；命中即违规，不因处于参数或局部变量而放行。
2. 再判断生命周期：文件作用域 / 结构体成员等长寿命名禁止裸 `buf/cnt/len`，必须带领域限定，如 `frame_length` `tx_buffer` `error_count`。
3. 函数参数和函数体内局部变量可用短寿命名；`static` 变量即使声明在函数内，也按 R5 使用 `s_` + 完整领域词。
4. 口诀：**这个名字活得比一个函数久吗？久 → 必须带领域含义。**

新代码优先使用完整词 `length / buffer / count / capacity`；白名单缩写仅在遵循同模块既有约定时保留，不把存量缩写当成新代码默认风格。

## R3 缩写白名单与概念展开 【C1 辅助，人工判定】

只允许 JSON `abbrev_whitelist` 内的缩写：

`mb rtu crc uart rs485 pc i2c spi tx rx reg coil addr len buf cnt req resp ms us hal gpio dma oled dht11 mpu6050`

- 白名单只说明缩写可识别，**不豁免 R2 的全域禁词和长寿命名限制**。
- JSON `concept_expansions` 中的项目概念缩写一律展开：`cfg→config`、`rt→runtime`、`idx→index`、`bc→byte_count`、`exc→exception`、`comp→component`、`cbs→callbacks`。
- 白名单外缩写由人工判断；协议 / 行业通用缩写可提议补入 JSON，项目自创简写不得直接使用。
- 当前脚本不扫描所有复合标识符中的缩写；`frame_cfg` 一类问题必须靠命名表和人工审查发现。

## R4 单字母禁令 【C2 可检字母，人工判定用途】

- 语义上仅循环下标 `i` `j` `k` 合法；其余单字母标识符一律禁止，包括参数、指针和返回值接收变量。
- 反例 → 正例：`c`（帧槽指针）→ `slot`；`c`（配置指针）→ `config`；`p`（帧字节指针）→ `frame_bytes`；`r`（运行时指针）→ `runtime`；`n`（期望寄存器数）→ `expected_reg_count`。
- 脚本只判断“是不是单字母”，不判断该字母是否真的用于循环。

## R5 static 变量：`s_` + 完整领域词，数组复数 【C4】

| 反例 | 正例 |
| --- | --- |
| `s_cfg` | `s_slave_configs` |
| `s_rt` | `s_slave_runtime` |
| `s_idx` | `s_active_slave_index` |
| `s_pc` / `s_pc_len` | `s_pc_frame_queue` / `s_pc_frame_length` |
| `s_tx` | `s_request_frame` |
| `reg_value[]` | `reg_values[]` |
| `diag_cnt[]` | `diag_counters[]` |
| `tick_cbs[]` | `tick_callbacks[]` |

- `s_` 后必须是完整领域词，不能只跟禁词或裸缩写。
- 数组使用复数名词；成对数组保持相同粒度，如 `request_frames[]` / `response_frames[]`。
- 存量 static 无 `s_` 前缀属迁移项（脚本 WARN）；改到哪个文件顺手迁移哪个，不批量改。

## R6 函数名：动词 + 对象 【人工/AI 判定】

- 常用动词：`init poll send build check reset get set take queue register finish`。
- 名词短语函数禁止：`reply_port()` → `get_reply_port()`；`rs485_de()` → `rs485_set_de()`；`ch_huart()` → `get_channel_huart()`；`mb_master_slave_rt()` → `mb_master_get_slave_runtime()`。
- 裸 `handle/process/do/run/end` 不带对象禁止：`transaction_end()` → `finish_transaction()`；`transaction_fail()` → `handle_transaction_failure()`。
- 事件回调允许 `on_` 开头：`frame_on_byte`、`frame_on_error` 合法。
- getter / setter 必须成对表达：`get_response_deadline()` 对应 `set_response_deadline()`。

## R7 布尔量：`bool` + 状态语义名 【人工/AI 判定】

- 新代码用 `bool`（`stdbool.h`），名字用 `is_/has_/can_` 前缀或明确状态形容词。
- 反例：`static uint8_t s_waiting` → `static bool s_awaiting_response`；`rs485_de(uint8_t tx)` → `rs485_set_de(bool transmit_enable)`。
- **纯改名任务只改标识符**；把 `uint8_t` 改成 `bool`、调整函数签名或改变真值语义，属于语义迁移，必须单独确认和验证。
- 遗留 `RESET/SET` 0/1 标志体系：未触及不动；执行语义迁移时同步检查调用方。

## R8 时间量：时长带单位，时刻带 `_until` / `_deadline` 【C5 提示 + 人工判定】

| 语义 | 后缀 | 例 |
| --- | --- | --- |
| 时长（一段间隔） | `_ms` / `_us` | `MB_MASTER_TIMEOUT_MS` `timeout_us` |
| 时刻（截止 / 起点） | `_until_ms` / `_deadline_ms` | `s_swallow_until_ms` `s_response_deadline_ms` |

- 反例：`s_next_ms` → `s_next_poll_until_ms`；`s_bus_free_ms` → `s_bus_free_until_ms`；`s_swallow_ms` → `s_swallow_until_ms`；`s_deadline` → `s_response_deadline_ms`。
- 判定口诀：看到 `_ms` 先问“这是多久，还是到什么时候？”答不上 = 命名失败。
- 脚本主要提示 `s_*_ms` 和缺单位的 `s_*deadline`；普通局部变量、结构体成员及其他时间后缀必须人工复核。

## R9 计数与成对概念 【人工/AI 判定】

- 新代码计数优先 `*_count`：累计与连续必须可区分，如 `total_error_count` 与 `consecutive_fail_count`。
- 存量可在同模块保持 `ok_count/err_count` 等对称写法，但不得写成 `ok_count/fails` 这类不对称形式。
- 成对变量必须对称：`request_count/response_count`、`read_count/write_count`。
- 出参模式沿用 `out` + `out_capacity`（缓冲 + 容量成对），如 `mb_proto_build(req, len, out, out_capacity)`。

## R10 拼写与全项目一致 【人工/AI 判定】

- 标识符拼写必须正确。反例：`uartPacketComplatedFlag`（Complated 错拼，应 Completed）；错拼名会被 AI 当先例学走。
- 同一概念全项目一个词，不混用近义词：

| 概念 | 统一用词 | 不混用 |
| --- | --- | --- |
| 从机 | `slave` | `device` / `node` |
| 帧 | `frame` | `packet` / `msg` |
| 通道 | `channel` | `ch`（只允许参数短名） |
| 配置 | `config` | `cfg` |
| 运行时状态 | `runtime` | `rt` |
