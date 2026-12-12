---
类型: 项目
状态: 进行中
标签: [Modbus, DMA, IDLE, P1, 设计]
创建: 2026-11-29
适用范围: 项目:Modbus边缘采集网关
文档角色: 计划
检索策略: 默认
最后核验: 2026-12-07
---

> 设计提案：尚未修改代码，不得作为当前实现事实。仅适用于 Modbus 网关 P1 接收层。

# Modbus P1：DMA+IDLE 接收设计

> 目标：将 USART2 从单字节中断接收迁移到 DMA circular + IDLE 判帧，降低 DHT11 关中断窗口造成的串口丢帧风险，并为三从机轮询、255 字节长帧和真实帧率验证打基础。
> 当前状态：设计完成，尚未修改代码。P0 已验收，代码基线为 `p0-verified-2026-11-29`。

## 1. 范围与原则

- 第一阶段只迁移 USART2，USART1 暂时保持 IT 接收。
- 不改变 `frame_poll()` 对外 API 语义，Modbus 层无需理解 DMA 细节。
- 一次只改变一个变量：先加帧队列，再切 USART2 DMA，最后做压力验收。
- 所有丢弃原因必须可计数、可观察，不能静默丢帧。
- 保持 P0 可回退：DMA 路径通过编译开关与旧 IT 路径切换。

## 2. 当前现状

USART2 的 DMA 已配好一半：

- `DMA1_Channel6` 已配置为 `DMA_PERIPH_TO_MEMORY`、`MINC`、BYTE、`DMA_CIRCULAR`、LOW。
- 已通过 `__HAL_LINKDMA()` 链接到 `huart2.hdmarx`。
- `MX_DMA_Init()` 已使能 DMA1 时钟和 `DMA1_Channel6_IRQn`。
- `stm32f1xx_it.c` 已有 `DMA1_Channel6_IRQHandler()`。
- USART2 当前为 9600bps、8N1。

但 `frame_init()` 仍调用 `HAL_UART_Receive_IT()`，DMA 尚未实际参与接收。

## 3. 推荐架构

```text
USART2 RX
    ↓
DMA1_Channel6 circular 512B
    ↓ IDLE
计算本帧长度 + wrap 拷贝
    ↓
SPSC 帧队列：4 × 255B
    ↓ frame_poll()
modbus_poll_rs485_frames()
```

USART1 暂时保持：

```text
USART1 RX IT → frame 队列 → modbus_poll_pc_frames()
```

## 4. 缓冲与队列

### 4.1 DMA 环形缓冲

- 大小：512B，2 的幂，便于掩码计算。
- 9600bps 下约可覆盖 532ms 数据，远大于 Modbus 最大帧 255B 的线上时间。
- DMA 独占写入，应用层只读快照。

### 4.2 帧队列

- 深度：4 帧。
- 每帧：`data[255] + len + flags`。
- 单生产者：USART2 IDLE 中断。
- 单消费者：主循环 `frame_poll()`。
- 使用 `volatile uint8_t head/tail`，发布和释放处加 `__DMB()`。
- 队列满：丢最新帧，丢弃计数加 1，仍然推进 DMA 边界。
- 超长 >255B：整帧丢弃，不向上交付半帧，设置 overflow/drop 统计。

### 4.3 内存预算

- DMA 环：512B。
- 帧队列：约 1020B。
- USART2 路径新增约 1.5KB RAM，对 STM32F103C8T6 的 20KB RAM 可接受。
- 后续若 USART1 也迁 DMA，再增加约 1.5KB。

## 5. IDLE 与长度计算

使用：

```c
HAL_UARTEx_ReceiveToIdle_DMA(&huart2, dma_buf, 512);
```

在 `HAL_UARTEx_RxEventCallback()` 中只处理：

```c
HAL_UART_GetRxEventType(huart) == HAL_UART_RXEVENT_IDLE
```

circular 模式下，回调参数 `Size` 是当前圈内的 DMA 写位置，不是累计帧长。保存上一次帧边界 `pos`：

```c
head = Size & 511U;
len  = (head - pos) & 511U;
pos  = head;
```

跨环时拷贝分两段：

```text
pos → 511
0   → head
```

事件处理：

- IDLE：提交一帧。
- HT：忽略，不代表帧边界。
- TC：连续 512B 没有 IDLE，按超长/连续噪声丢弃，直到下一个 IDLE 重新同步。

## 6. 同步与丢弃策略

- ISR 只生产，主循环只消费。
- 写入 slot 数据、长度和标志后，执行 `__DMB()`，再发布 `head`。
- 主循环复制出 slot 后，执行 `__DMB()`，再推进 `tail`。
- 队列满丢最新帧，保留已经入队的旧帧。
- 超长帧整帧丢弃，不把前 255B 当合法帧上传。
- frame 层维护 drop 统计，主循环读取；不在 ISR 中直接调用当前只在主循环使用的 `diag_inc()`。

## 7. 错误恢复

HAL 在 ORE 或 DMA 接收错误时会中止 DMA。恢复流程：

1. `HAL_UART_ErrorCallback()` 中清除 ORE/FE/NE。
2. 保留已经入队的合法帧。
3. 设置 `restart_pending`。
4. 主循环调用 `frame_poll(FRAME_CH_RS485)` 时重启：

```c
HAL_UARTEx_ReceiveToIdle_DMA(&huart2, dma_buf, 512);
```

不要在 DMA abort 回调中立即重启 HAL DMA，避免重入。

## 8. 文件改动范围

| 文件 | 改动 |
| --- | --- |
| `Core/APP/Transport/frame.c` | 增加 DMA 环、帧队列、IDLE 回调、drop 统计；调整 `frame_init/frame_poll/frame_tick` |
| `Core/APP/Transport/frame.h` | 增加配置说明和统计接口，保持 `frame_poll()` API 不变 |
| `Core/Inc/usart.h` | 导出 `hdma_usart2_rx`，供 frame 层读取 CNDTR/重启 |
| `Core/APP/Modbus/modbus_rtu.c` | RS485 取帧传入 `overflowed`；超长帧只计数不转发 |
| `Core/Src/main.c` | 初始化路径切换为 DMA+IDLE；主循环顺序不变 |
| `Core/Src/dma.c` | 预计无需改，Channel6 已就绪 |
| `Core/Src/stm32f1xx_it.c` | 预计无需改，DMA IRQ 已就绪 |

## 9. 分阶段实施

> 多步骤教学默认按 [[参考_Modbus_P1任务拆分与教学顺序]] 一次只展开一个子任务；本篇保留技术设计和阶段验收依据，不重复任务表。

### 阶段 A：帧队列抽象

- 将现有 USART1 IT 接收结果先写入帧队列。
- `frame_poll()` 改为从队列取帧。
- 目标：行为与 P0 完全一致，先验证队列不同引入回归。

### 阶段 B：增加 USART2 DMA 路径

- 增加编译开关，例如 `FRAME_RS485_USE_DMA`。
- DMA 与 IT 路径可切换。
- 新增 IDLE 回调、长度计算、wrap 拷贝和 drop 统计。
- 目标：DMA 路径可独立编译和测试。

### 阶段 C：默认切换 DMA+IDLE

- USART2 默认使用 DMA+IDLE。
- 删除或停用 USART2 单字节 IT 接收。
- 保留 ORE 后主循环重启机制。
- 目标：P0 功能回归通过。

### 阶段 D：压力验收

- 长帧、跨环、突发、DHT11 关中断窗口、队列满、超长帧和错误恢复。
- 目标：形成 P1 接收层验收证据。

### 阶段 E：评估 USART1 DMA

- USART1 使用 `DMA1_Channel5`。
- 只有在 USART2 稳定后才实施，避免同时改变两路。

## 10. 验收用例

| 用例 | 操作 | 预期 |
| --- | --- | --- |
| 短帧 | 发送 1B/8B 数据 | 帧边界正确，内容逐字节一致 |
| 最大合法帧 | 发送 255B | 完整交付，不溢出 |
| 跨环 | 制造 `511→0` 边界 | 两段拷贝正确，无字节错位 |
| DHT11 窗口 | 采样期间连续收发 1000 轮 | 统计丢帧/drop，和 P0 对比 |
| 超长帧 | 发送 256B/511B | 整帧丢弃并计数 |
| 连续噪声 | 发送 512B 以上无 IDLE 数据 | 进入丢弃状态，下一合法帧恢复 |
| 队列突发 | 主循环阻塞时突发 4 帧 | FIFO 顺序正确，不覆盖 |
| 队列满 | 突发超过队列深度 | 丢最新帧，后续帧继续 |
| USART1 回归 | 重复 P0 请求/应答 | 行为与 P0 一致 |

## 11. 待拍板

- 默认建议：USART2 优先、512B DMA 环、4 帧队列、满队列丢最新帧。
- 备选：两路串口同时迁移；资源更充裕时可改 1024B/8 帧，但不建议第一轮同时放大。

## 12. 完成标准

- USART2 正常帧和 255B 长帧均能稳定接收。
- DHT11 关中断窗口内的丢帧/drop 有量化前后对比。
- 队列满、超长帧、ORE 后均可恢复。
- Modbus 层 API 不变，P0 功能无回归。
- 形成可提交、可回退的 P1 接收层版本。
