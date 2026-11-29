---
类型: 知识
状态: 已完成
标签: [C语言, 命名规范, AI]
创建: 2026-11-20
适用范围: 主题:04_编程语言
文档角色: 知识
检索策略: 默认
最后核验: 未核验
---

# C命名规范 · AGENTS 粘贴版

用途：下方代码块是**成品**，整块复制进目标代码仓库根目录的 `AGENTS.md`（Claude Code 用 `CLAUDE.md`，Cursor 用 `.cursor/rules/naming.mdc`，Copilot 用 `.github/copilot-instructions.md`）。控制在 10 条内，AI 才不会忘。
维护：本块与 [[C命名规范_规则]]、`C命名规范_词表.json` 同步；改词表先改 JSON。

```markdown
# 命名规范（强制，违反即返工）

## 通用
- 禁止单字母标识符，循环下标 i/j/k 除外。
- 全域禁词（任何标识符不许裸用）：data/info/tmp/temp/val/var/obj/item/thing/flag/cfg/rt/idx/bc/exc。
- 长寿命名（文件作用域变量、结构体成员、函数名、类型名、宏名）另禁裸 buf/cnt/len，
  必须带领域限定（frame_len、tx_buf、err_cnt 合法）。
  函数参数与函数体内局部变量可用通用短词：len/buf/addr/value/crc/req/resp/out/now/ch。
- 缩写只允许白名单：mb rtu crc uart rs485 pc i2c spi tx rx reg coil addr len buf cnt req resp ms us hal gpio dma。
  项目概念一律完整词：config/runtime/index/byte_count/exception/component/callback。
- 标识符必须让不了解本文件的人猜出含义；拼写必须正确；同一概念全项目一个词
  （从机 slave、帧 frame、通道 channel）。

## C 风格
- 新代码一律 snake_case + 模块前缀；类型加 _t；宏全大写 + 模块前缀 + 单位（MB_MASTER_TIMEOUT_MS）。
- 函数名禁止全大写、禁止 Pascal/camel 混入；同一模块只用一种前缀。
- 函数 = 动词 + 对象（get_reply_port，禁止 reply_port）；事件回调可 on_ 开头。
- static 变量 = s_ + 完整领域词（s_slave_configs，禁止 s_cfg/s_rt/s_idx）；数组用复数。
- 布尔用 bool + is_/has_ 或状态形容词（s_awaiting_response，禁止 uint8_t s_waiting）。
- 时长 _ms/_us 结尾；时刻 _until_ms/_deadline_ms 结尾（s_swallow_until_ms，禁止 s_swallow_ms）。
- 累计计数与连续计数必须可区分（total_error_count vs consecutive_fail_cnt）；出参 out + out_cap 成对。

## 存量代码
- OLED/dht11/mpu6050 等驱动保持 Module_PascalCase 原风格，不混改。
- 遗留接口（uartDataHandler_PC、MODBUS_CRC16）被触及时才改名，并同步全部调用方。
- 改名与改逻辑分开提交；"重构命名"任务只改名，不动逻辑。

## 工作流程
- 新模块先只输出命名表（标识符 | 种类 | 含义 | 为什么不是更短的名字），确认后再写实现。
- 写完代码末尾附自检表，逐条对照禁词表确认无违规。
```
