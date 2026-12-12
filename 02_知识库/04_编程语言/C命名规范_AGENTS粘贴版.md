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

# C命名规范 · AGENTS 粘贴版

用途：下方代码块是**成品**，整块复制进目标代码仓库根目录的 `AGENTS.md`（Claude Code 用 `CLAUDE.md`，Cursor 用 `.cursor/rules/naming.mdc`，Copilot 用 `.github/copilot-instructions.md`）。固定为 10 条，避免规则膨胀。

维护：本块与 [[C命名规范_规则]]、`C命名规范_词表.json` 同步；改词表先改 JSON。本块是精简派生，详细判定与例外以规则和存量策略为准。

```markdown
# 命名规范（强制，违反即返工）

1. 目标与优先级：名字必须让不了解上下文的人猜出含义；禁词/作用域 > 前缀/风格 > 语义偏好。
2. 风格：新代码用 snake_case + 模块前缀；类型加 _t；宏全大写 + 模块前缀，数值量带单位；函数不全大写、不混 Pascal/camel。
3. 全域禁词（任何标识符不许裸用）：data/info/tmp/temp/val/var/obj/item/thing/flag/cfg/rt/idx/bc/exc。
4. 生命周期与缩写：文件作用域变量、成员、函数名、类型、宏、枚举常量禁止裸 buf/cnt/len，必须带领域限定；参数/局部可用 len/buf/addr/value/crc/req/resp/out/now/ch。缩写只用白名单：mb rtu crc uart rs485 pc i2c spi tx rx reg coil addr len buf cnt req resp ms us hal gpio dma oled dht11 mpu6050；白名单不豁免禁词。config/runtime/index/byte_count/exception/component/callback 必须写完整。
5. 单字母仅循环下标 i/j/k 合法；static 变量用 s_ + 完整领域词，数组用复数，如 s_slave_configs、reg_values。
6. 函数用动词 + 对象（get_reply_port，禁止 reply_port），事件回调可 on_ 开头；布尔新代码用 bool + is_/has_/can_ 或状态形容词。
7. 时长用 _ms/_us；时刻用 _until_ms/_deadline_ms；新计数优先 total_error_count、consecutive_fail_count 等完整词；出参 out + out_capacity 成对。
8. 同一概念全项目只用一个词：从机 slave、帧 frame、通道 channel；拼写必须正确，不把错拼名当先例。
9. 存量边界：OLED/dht11/mpu6050 等驱动保持原风格；遗留接口被触及时才改名并同步调用方；纯改名任务不改逻辑，bool/接口类型迁移单独确认。
10. 工作流：新模块先只输出命名表（标识符 | 种类 | 含义 | 为什么不是更短的名字），确认后写实现；收尾跑命名检查至 ERROR 清零，并人工复核动词、布尔、计数、拼写与脚本未覆盖的作用域。
```

代码仓库中的实际检查命令按仓库路径配置；知识库内的命令为 `python 06_工具箱/命名检查.py <代码目录或文件>...`。
