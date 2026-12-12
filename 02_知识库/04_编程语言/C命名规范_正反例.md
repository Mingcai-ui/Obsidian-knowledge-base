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

# C命名规范 · 正反例（few-shot 注入块）

用途：AI 对"对照示例"的服从度远高于抽象规则。写码 / 改名任务把下方 text 块整段复制进提示词。全部反例取自 `H:\Projects\CubeIDE\Modbus_RS485_PC` 真实代码（2026-11-20 扫描），出处标注在块内。新增反例追加到对应分组并注明出处文件。

示例中的 `len/cnt` 等写法用于说明存量迁移；新代码按 R2/R9 优先使用 `length/count/capacity` 完整词。

## 注入块（直接复制）

```text
反例 → 正例（.workbuddy/ref/master-p0/mb_master.c|.h）：
s_cfg           → s_slave_configs
s_rt            → s_slave_runtime
s_idx           → s_active_slave_index
s_pc / s_pc_len → s_pc_frame_queue / s_pc_frame_len
s_tx            → s_request_frame
s_waiting       → s_awaiting_response（bool，原 uint8_t）
s_next_ms       → s_next_poll_until_ms（时刻不是时长）
s_bus_free_ms   → s_bus_free_until_ms
s_swallow_ms    → s_swallow_until_ms
s_deadline      → s_response_deadline_ms
bc              → byte_count
n               → expected_reg_count
c（配置指针）    → config
p（帧字节指针）  → frame_bytes
r（运行时指针）  → runtime
transaction_end → finish_transaction
transaction_fail→ handle_transaction_failure
rx_reset_485    → reset_rs485_receive_state
mb_slave_cfg_t  → mb_slave_config_t
mb_slave_rt_t   → mb_slave_runtime_t
exc_code        → exception_code
fails           → consecutive_fail_cnt（与累计 err_cnt 区分）

反例 → 正例（Core/APP 各模块）：
Modbus_proto_check → mb_proto_check（modbus_proto.c，同模块前缀统一）
reply_port         → get_reply_port（modbus_rtu.c，函数动词开头）
rs485_de           → rs485_set_de（Mb_port.c，参数 uint8_t tx → bool transmit_enable）
ch_huart           → get_channel_huart（frame.c）
frame_slot_t *c    → *slot（frame.c，单字母指针）
tick_cbs           → tick_callbacks（tick.c）
comp_list          → component_table（component.c）
const component_t *c → *component（component.c，单字母参数）
diag_cnt           → diag_counters（diag.c）
reg_value[]        → reg_values[]（register_map.c，数组复数）
MODBUS_CRC16()     → modbus_crc16()（CRC16.c，函数不全大写；遗留接口，触及时改）

好例子（保持，教 AI 泛化好习惯）：
MB_MASTER_TIMEOUT_MS                宏 = 模块前缀 + 单位
frame_slot_t 成员 rx_count / frame_ready / time_counter   完整领域词
mb_proto_build(req, len, out, out_capacity)   短寿命参数通用短词 + 出参容量成对
frame_on_byte / frame_on_error           事件回调 on_ 前缀
s_swallow_ms 的领域词思路对，只缺时刻后缀 → 教出 _until_ms 规则
```

## 遗留错拼警示（R10 教材）

`uartPacketComplatedFlag`：Complated 是错拼（应 Completed），已被 `frame_slot_t.frame_ready` 取代。错拼标识符会被 AI 当先例学走，生成同风格错拼名。
