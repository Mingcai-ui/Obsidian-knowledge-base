---
类型: 进度
状态: 归档
标签: [Modbus, 主站, 状态机, 理解债, 2026-11-21, 2026-11-27]
创建: 2026-11-21
适用范围: 项目:Modbus边缘采集网关
文档角色: 参考
检索策略: 显式历史
最后核验: 未核验
---

> 归档参考：作为支撑资料按需读取；当前状态以活跃入口为准。

> ⚠️ 已归档：主站状态机详细证据，已合并 2026-11-27 收件箱材料；当前摘要见 [[核心一_ModbusRTU协议栈与多机轮询-档卡]]，未闭环项见 [[清单_Modbus待解决问题]]。请勿在此更新。

# 理解债：Modbus 主站事务状态机（mb_master.c）

> 触发条件：主站参考实现已整体采纳，功能尚未验证通过（PC 侧无返回）。
> 按约定，本文件清零前不进下一个功能。

## 一、采纳了什么

文件：`H:\Projects\CubeIDE\Modbus_zhu\Core\APP\Modbus\mb_master.c`（全量）

| 函数 | 职责 |
|---|---|
| `finish_transaction` | 结案三件事：解锁 → 推进索引 → 定下一次发送时刻 |
| `fail_transaction` | 失败记账（status / error_count / consecutive_fail）+ 结案 |
| `build_read_request` | 组 8 字节 0x03 请求；发送前置锁、记 deadline |
| `mb_master_poll` | 两分支：等答判超时 / 空闲判到点 |
| `mb_master_take_frame` | 六步校验：地址 → 长度+CRC → 异常码 → 三者自洽 → 拷贝 → 记账结案 |
| `mb_master_print` | 自己加的部分，向 PC（USART1）发 reg_values |

## 二、已自查通过（能自己讲出来）

1. 索引只在**结案**时推进，不在发送时推进——这是接收侧地址校验能成立的前提。
2. `poll` 两条分支互斥；锁必须由两个出口之一解开（收到应答 / 等到 deadline）。
3. 发送前必须 `frame_reset`，否则上一帧残留会被静默计时器判成本次应答。
4. 从机表顺序有语义：慢台（0x01，经从站转发 @9600）放最后，吃满一个轮询周期。

## 三、还没看懂（目前是背下来的，不是推出来的）

1. `consecutive_fail_count` 为什么在**异常应答**时要清 0，而不是加 1。
2. `byte_count == reg_count*2` 与 `frame_len == 3+bc+2` 两条等式各自防的是什么。
3. 为什么 `poll` 不能自己推索引——"发完就推"到底坏在哪。
4. 迟到帧（地址不匹配）为什么不能给当前从机记失败。
5. `s_retry_count`、`s_swallow_until_ms` 将来分别接在哪一步。

## 四、验证方式（未完成）

- 主站 `s_slave_runtime[0].ok_count` 与 `[1].ok_count` 是否在 0x02 / 0x01 之间轮转。
- 一轮预期约 1145ms：0x02 应答 12ms + gap 20ms + 0x01 应答 105ms + 整轮 1000ms。

## 五、验证受阻记录（2026-11-21 19:30）

**现象**：PC 串口助手（USART1，115200 8N1）完全无数据。

**已确认**：
- `usart.c:42-49`：USART1 = 115200 / 8N1 / TX_RX，PC 侧口就是它。
- `main.c` 主循环无其它阻塞调用，不存在卡死点。
- 工程 `gpio.c` 未配置任何输出脚，**没有可用的 LED**，只能靠断点或串口观察。

**未确认（下次第一步）**：
- USB-TTL 的 RX 是否接在 **PA9**、是否与板子共地。这一步不通过，后面全部免谈。
- `ok_count` 是否在涨——它决定是"没东西可发"还是"发不出去"。

**已知缺陷（暂未修）**：
`mb_master_print` 读 `s_slave_runtime[s_slave_configs_index].status`，但调用它时索引已在 `take_frame` 内被结案推进，读到的是**下一台**的状态；且它在 while 里每轮都调用，条件成立时会连续重复发送。发送正确位置应在 `take_frame` 的 ⑤⑥ 之间（索引尚指向本次对象）。

## 六、清零标准

第三部分 5 条能对着代码讲出"为什么"，且第四部分验证通过 → 本文件状态改「已清零」。

## 七、2026-11-27 主站闭环评审

> 合并来源：收件箱 `日志_Modbus主站闭环评审_2026-11-27.md` 与 `进度_Modbus结案发PC.md`。本节记录代码复核结论，不代表编译和上板已经通过。

### 7.1 本轮背景

- UART2 直连 STM32，工程沿用 RS485 命名，`rs485_set_de` 暂不启用；UART1 连接 PC。
- `mb_master.c` 已由用户重写，`.h` 仍有 AI 骨架残留。
- 方案只使用现有命名，新增项限定为 `mb_waiting`、`finish_transaction()`、`MB_SLAVE_GAP_MS`。

### 7.2 核心修正

1. **`status` 一职两用导致轮询停摆**：原实现同时用 `status` 表示事务状态和从机健康度，第一轮事务后无法回到 IDLE。拆成 `mb_waiting` 管理总线锁，`status` 只表示健康度。
2. **超时位置错误**：超时原写在 `take_frame` 内，但没有帧时该函数不会调用；移入 `mb_master_poll` 的等应答分支。
3. **绝对时刻类型错误**：`timeout_ms` 原为 `uint16_t`，存 `HAL_GetTick()+150` 后约 65 秒发生回绕，导致恒超时；改为 `uint32_t deadline_ms`。
4. **四出口结案**：
   - 合法帧：解析 `reg_values`，`ok_count++`，`consecutive_fail=0`，结案；
   - 地址不匹配：只计数，不结案，避免无关帧终结事务；
   - 异常应答：证明从机存活，`consecutive_fail=0`，不重试；
   - 格式错误：`err_count++`，结案不重试；
   - 超时：`retry_left>0` 时原地重发，不经过 UATS，避免重试次数被重置；用尽后结案。
5. **结案推进语义**：`next_send_ms` 写给推进后的新索引，避免下一台在结案瞬间抢发。
6. **已修复的小硬伤**：`buf_crc` 成功路径缺 `return MB_ERR_NONE`；`mb_zhu` 调用 CRC 时缺少强转；`take_frame` 未在 `.h` 声明；`main.c` 补齐 init / take_frame / poll 三处接线。

### 7.3 当前代码状态

状态机路径为空闲 → 到点发送（`frame_reset` → send → 上锁 → 置 deadline，新事务置满 `retry_left`）→ 等应答 → 四出口 → 结案推索引。索引全工程只在 `finish_transaction` 推进。

`mb_master.h` 已删除 `MB_ST_OFFLINE`，`deadline_ms` 已就位。**本地无 `arm-none-eabi-gcc`，编译与上板验证未完成。**

### 7.4 未清零项

- UATS 中 `retry_left` 重复置值，应只保留 poll 一处。
- `mb_waiting=1` 建议移到发送之前。
- UATS 参数 `cfs` 与 `mb_run[mb_cur]` 混用。
- 发送返回值缺少 `(void)`。
- `.h` 仍有 `consecutive_fail` 的 OFFLINE 注释和 `MB_MASTER_SKELETON_H` 骨架残留。
- `Mb_port.h` 写“阻塞发送、返回时 TC 已置位”，实现却是 `HAL_UART_Transmit_IT`；将来接真 RS485 时按注释提前拉低 DE 会截断帧。
- `MB_SLAVE_GAP_MS` 定值待拍：用户暂填 150ms，参考建议 5~20ms。
- `FRAME_CH_PC` 无人取帧，数据攒满 255 会置 overflow；不影响 RS485 通道，P1 再接数据集中器。
- OFFLINE 降级、迟到帧屏蔽窗口、tick 回绕安全比较、PC 口日志打印本轮刻意未做。

## 八、2026-11-27 结案数据发 PC

### 8.1 实现选择

`finish_transaction` 需要把读回的寄存器数据发到 PC，但 `Modbus_UART_send` 接收 `const uint8_t *buf`。最终没有在发送时拆字节，而是把存储层改为原始字节：

- `mb_master.h`：`uint16_t reg_values[8]` 改为 `uint8_t reg_values[8]`。
- `mb_master.c`：用 `memcpy(reg_values, buf+3, reg_count*2)` 原样保存 Modbus 数据字节。
- 发送长度从 `reg_count` 改为 `reg_count*2`。
- 状态发送行暂时注释。

优点：UART 链路全程按字节处理，不经过 16/8 位数值转换，避免 STM32 小端把帧内 `12 34` 读成 `0x3412`。代价是 MCU 内部不能直接把该缓冲当 `uint16_t` 数值数组使用。

### 8.2 数据与状态语义

- `last_err` 是枚举值，不是地址；若要通过 `const uint8_t*` 发送，必须取地址后强转，例如 `(const uint8_t*)&last_err`。
- PC 端需要按 Modbus 大端约定自行组合：`(hi << 8) | lo`。
- 状态机状态尚未发送，需确认要发 `status` 还是 `last_err`。

### 8.3 新发现的问题

- `mb_cur` 在结案时先自增，当前发送位置会读到下一台的 `reg_values`，索引错位。
- 连续两次 `HAL_UART_Transmit_IT` 可能让第二次返回 `HAL_BUSY` 并丢帧；恢复状态发送时要一并处理。
- `MB_MAX_REG=8`，当 `reg_count>4` 时 `reg_count*2>8` 会溢出；当前双寄存器读取不触发，但接口容量不一致。

## 九、验证清单

1. CubeIDE 编译通过，消除骨架残留和返回值警告。
2. USB-TTL 接 USART1，确认 RX 到 PA9 且共地。
3. 观察 USART2 上 0x02 / 0x01 请求帧交替。
4. watch `mb_run[]`，确认 `reg_values`、`ok_count` 刷新。
5. 拔掉一台，确认 `consecutive_fail` / `err_count` 增长且另一台不受影响。
6. 插回，确认自动恢复 OK。
7. 核对 PC 收到的数据字节序、数组容量和结案索引。
8. 验证迟到帧、超时重试和 `MB_SLAVE_GAP_MS` 定值。

## 十、2026-11-29 P0 后续闭环

本篇第七至九节记录的是 11-27 代码状态，最新结论以 [[Modbus边缘采集网关-主档卡]] 和 [[进度_Modbus能力基线]] 为准。

- 已修复结案先推进索引导致 PC 数据晚一台的问题；现在先发送当前从机，再推进 `mb_cur`。
- 已修复 `next_send_ms` 设置到旧索引的问题；现在给推进后的下一台设置调度时间。
- 正常数据按完整应答帧 `reg_count*2+5` 字节保存，异常帧固定 5 字节；当前 `MB_MAX_REG=9` 覆盖 2 寄存器配置。
- DHT11 离线时从站返回异常 `04`，主站按异常帧处理；PC 分帧不再固定按正常帧长读取。
- 主站提交 `8cb4076`、从站提交 `6c75821`，tag `p0-verified-2026-11-29`，已推送远端。
- 尚未清零：`HAL_BUSY` 返回值处理、通用帧容量契约、DMA+IDLE、三从机故障隔离、DHT11 采样门控。

## 相关

- [[Modbus边缘采集网关-主档卡]]
- [[核心一_ModbusRTU协议栈与多机轮询-档卡]]
- [[清单_Modbus待解决问题]]
- [[详档_主站P0执行计划]]
