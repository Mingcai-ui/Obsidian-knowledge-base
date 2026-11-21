---
类型: 理解债
状态: 未清零
标签: [Modbus, 主站, 状态机, 理解债, 2026-11-21]
创建: 2026-11-21
---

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
