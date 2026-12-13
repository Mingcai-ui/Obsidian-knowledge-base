---
类型: 知识
状态: 已完成
标签: [C语言, 命名规范, AI]
创建: 2026-11-20
适用范围: 主题:编程语言
文档角色: 知识
检索策略: 默认
最后核验: 未核验
---

# C命名规范 · 存量代码策略

原则：**新代码全遵守，存量代码分类豁免，不搞一刀切大改名。** 豁免清单的机器可读版在 `C命名规范_词表.json`（`exempt_files` / `exempt_prefixes` / `legacy_identifiers` / `skip_dirs` / `test_dirs` / `vendor_dirs` / `generated_patterns`），改豁免先改 JSON。

## 三分类

| 类别 | 例子 | 策略 | 脚本行为 |
| --- | --- | --- | --- |
| 新架构模块（snake_case） | `frame.c` `tick.c` `register_map.c` `modbus_proto.c` `modbus_rtu.c` `Mb_port.c` `diag.c` `component.c` `critical.c` `console.c` | 以 [[C命名规范_规则]] 为准；不合规处**改到哪个文件顺手 rename 哪个文件** | 正常检查；static 缺 `s_` 报 WARN（迁移项） |
| 厂商/第三方驱动风格 | `OLED.c` `OLED_Data.c` `dht11.c` `mpu6050.c`（`Module_PascalCase`，参数 `X/Y/DataStruct/I2Cx`） | 保持原风格，**不混入 snake_case**，不批量改名 | 整文件豁免（`exempt_files`） |
| 遗留接口 | `uartDataHandler_PC` `uartDataHandler_Modbus` `MODBUS_CRC16` | 被重构触及时改名并同步全部调用方；未触及不动 | 命中降级 INFO（`legacy_identifiers`） |

目录级跳过：`Drivers/` `build/` `_diff_snapshot/` `Middlewares/` 等（`skip_dirs`），CubeMX 生成代码与 HAL 库不检查。另有两类免改词表的自动豁免：测试替身目录按 `test_dirs` 跳过（如 `_host_test/`、`tests/`），第三方库按 `vendor_dirs` 路径片段跳过（如 `cJSON/`、`third_party/`）；启动文件与中断入口这类生成函数按 `generated_patterns` 命中降级为 INFO（如 `*_IRQHandler`、`SystemInit`）。新增测试目录或第三方库时优先用这三项，不要逐个文件加进 `exempt_files`。

## 两条纪律

1. **改名和改逻辑分开提交。** AI 被要求"重构命名"时会顺手改逻辑，review 成本翻倍。提示词明写"只改名，不动逻辑"；改完 diff 里不应出现任何行为变化。
2. **同一模块一种前缀。** 反例：`modbus_proto.c` 里 `Modbus_proto_check` 与 `mb_proto_build` 并存。新增函数先看同文件邻居的前缀风格。

## 遗留接口改名对照（触及时执行）

| 现名 | 目标名 | 调用方同步点 |
| --- | --- | --- |
| `uartDataHandler_PC` | `modbus_poll_pc_frames` | `main.c` while(1) |
| `uartDataHandler_Modbus` | `modbus_poll_rs485_frames` | `main.c` while(1) |
| `MODBUS_CRC16` | `modbus_crc16` | 全部 `#include "CRC16.h"` 的模块 |
| `Modbus_proto_check` | `mb_proto_check` | `modbus_rtu.c`（此项不属遗留，属风格违规，优先改） |

历史错拼警示：`uartPacketComplatedFlag`（Complated 错拼）已被 `frame_slot_t.frame_ready` 取代——错拼名会被 AI 当先例学走，见 R10。
