---
类型: 知识
状态: 已完成
标签: [C语言, 命名规范, AI]
创建: 2026-11-20
适用范围: 主题:编程语言
文档角色: 知识
检索策略: 默认
最后核验: 2026-11-30
---

# C命名规范 · 规则 R1~R10

优先级：**禁词表（R2/R3）> 前缀/风格（R1/R4/R5）> 语义偏好（R6~R10）**。冲突时按此序裁决。
词表数据（禁词 / 白名单 / 豁免）以 `C命名规范_词表.json` 为准；本文件是规则的判定表述。
存量代码豁免见 [[C命名规范_存量策略]]；检查脚本 `06_工具箱/命名检查.py`，检查项编号 C1~C5 在下文标注。

## R1 风格统一：snake_case + 模块前缀 【C3】

| 对象 | 格式 | 例 |
| --- | --- | --- |
| 函数 / 变量 | `模块名_动词_对象` | `mb_master_poll` `frame_on_byte` `reg_write` |
| 类型 | snake_case + `_t` | `mb_slave_config_t` `frame_slot_t` |
| 宏 / 枚举常量 | 全大写 + 模块前缀 + 单位 | `MB_MASTER_TIMEOUT_MS` `FRAME_GAP_MS` |

- 函数名禁止全大写（形似宏）：`MODBUS_CRC16()` → `modbus_crc16()`。
- 禁止 Pascal/camel 混入 snake_case 模块：`Modbus_proto_check` → `mb_proto_check`。
- 同一模块只允许一种前缀；新增函数先看同文件邻居。
- 驱动模块（OLED/DHT11/MPU6050）的 `Module_PascalCase` 属豁免风格，见 [[C命名规范_存量策略]]。

## R2 禁词表：分两级作用域 【C1】

| 级别 | 适用对象 | 禁词（裸用即违规） |
| --- | --- | --- |
| 全域禁止 | 任何标识符 | `data` `info` `tmp` `temp` `val` `var` `obj` `item` `thing` `flag` `cfg` `rt` `idx` `bc` `exc` |
| 长寿命名禁止 | 文件作用域变量、结构体成员、函数名、类型名、宏名 | `buf` `cnt` `len` |
| 短寿命名允许 | 函数参数、函数体内局部变量 | 通用短词 `len` `buf` `addr` `value` `crc` `req` `resp` `out` `now` `ch` 可用 |

- 长寿命名必须"领域词 + 角色词"：`frame_len` `tx_buf` `err_cnt` 合法（禁词做后缀且有领域限定）；裸 `len` `buf` `cnt` 做 static 变量或结构体成员不合法，函数参数和函数体内局部变量可按短寿命名规则使用。
- 项目概念缩写一律展开：`cfg→config` `rt→runtime` `idx→index` `bc→byte_count` `exc→exception` `comp→component` `cbs→callbacks`。
- 判定口诀：**这个名字活得比一个函数久吗？久 → 必须带领域含义。**

## R3 缩写白名单 【C1 辅助】

只允许 JSON `abbrev_whitelist` 内的缩写：`mb rtu crc uart rs485 pc i2c spi tx rx reg coil addr len buf cnt req resp ms us hal gpio dma oled dht11 mpu6050`。

进白名单标准：嵌入式 / 协议领域通用词。本项目自创简写（`rt` `cfg` `idx`）一律展开。白名单外缩写 = 违规。

## R4 单字母禁令 【C2】

- 仅循环下标 `i` `j` `k` 合法，其余单字母标识符一律禁止（含参数、指针、返回值接收变量）。
- 反例→正例：`c`（帧槽指针）→ `slot`；`c`（配置指针）→ `config`；`p`（帧字节指针）→ `frame_bytes`；`r`（运行时指针）→ `runtime`；`n`（期望寄存器数）→ `expected_reg_count`。

## R5 static 变量：`s_` + 完整领域词，数组复数 【C4】

| 反例 | 正例 |
| --- | --- |
| `s_cfg` | `s_slave_configs` |
| `s_rt` | `s_slave_runtime` |
| `s_idx` | `s_active_slave_index` |
| `s_pc` / `s_pc_len` | `s_pc_frame_queue` / `s_pc_frame_len` |
| `s_tx` | `s_request_frame` |
| `reg_value[]` | `reg_values[]` |
| `diag_cnt[]` | `diag_counters[]` |
| `tick_cbs[]` | `tick_callbacks[]` |

存量 static 无 `s_` 前缀属迁移项（脚本 WARN），改到哪个文件顺手迁移哪个，不批量改。

## R6 函数名：动词 + 对象 【人工/AI 判定，脚本不查语义】

- 常用动词：`init poll send build check reset get set take queue register finish`。
- 名词短语函数禁止：`reply_port()` → `get_reply_port()`；`rs485_de()` → `rs485_set_de()`；`ch_huart()` → `get_channel_huart()`；`mb_master_slave_rt()` → `mb_master_get_slave_runtime()`。
- 裸 `handle/process/do/run/end` 不带对象禁止：`transaction_end()` → `finish_transaction()`；`transaction_fail()` → `handle_transaction_failure()`。
- 事件回调允许 `on_` 开头：`frame_on_byte` `frame_on_error` 合法。

## R7 布尔量：`bool` + 状态语义名 【人工/AI 判定】

- 用 `bool`（`stdbool.h`），名字用 `is_/has_/can_` 前缀或明确状态形容词。
- 反例：`static uint8_t s_waiting` → `static bool s_awaiting_response`；`rs485_de(uint8_t tx)` → `rs485_set_de(bool transmit_enable)`。
- 遗留 `RESET/SET` 0/1 标志体系：被触及时迁移 `bool`，未触及不动。

## R8 时间量：时长带单位，时刻带 `_until`/`_deadline` 【C5 提示 + 人工判定】

| 语义 | 后缀 | 例 |
| --- | --- | --- |
| 时长（一段间隔） | `_ms` / `_us` | `MB_MASTER_TIMEOUT_MS` `timeout_us` |
| 时刻（截止 / 起点） | `_until_ms` / `_deadline_ms` | `s_swallow_until_ms` `s_response_deadline_ms` |

反例（全是时刻却形似时长）：`s_next_ms` → `s_next_poll_until_ms`；`s_bus_free_ms` → `s_bus_free_until_ms`；`s_swallow_ms` → `s_swallow_until_ms`；`s_deadline` → `s_response_deadline_ms`。
判定口诀：看到 `_ms` 先问"这是多久，还是到什么时候？"答不上 = 命名失败。

## R9 计数与成对概念 【人工/AI 判定】

- 累计 vs 连续必须可区分：`err_cnt`（累计）与 `fails`（连续）→ `total_error_count` 与 `consecutive_fail_count`；或保留对称 `ok_cnt/err_cnt`，`fails` → `consecutive_fail_cnt`。
- 成对变量必须对称：`ok_cnt/err_cnt` 合法；`ok_cnt/fails` 不合法。
- 出参模式沿用 `out` + `out_cap`（缓冲 + 容量成对），如 `mb_proto_build(req, len, out, out_cap)`。

## R10 拼写与全项目一致 【人工/AI 判定】

- 标识符拼写必须正确。反例：`uartPacketComplatedFlag`（Complated 错拼，应 Completed）——错拼名会被 AI 当先例学走。
- 同一概念全项目一个词：从机 `slave`（不混 `device/node`）；帧 `frame`（不混 `packet/msg`）；通道 `channel`（`ch` 只允许做参数短名，不做完整名）。
