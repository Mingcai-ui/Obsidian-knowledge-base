# Modbus 主站工程基线 v2

> 目标平台：STM32F1 + HAL。Modbus RTU **主站**，轮询 2 台从机、功能码 0x03 读保持寄存器。
> 物理链路：USART2 = RS485 总线（带 DE 方向控制），USART1 = PC 调试口。
> 本文件是后续编码的**唯一基线**，已合并全部 11 个源文件正文，冗余注释已删，仅保留语义锚点。
> 复用模块（frame / Mb_port / tick / CRC16）已完整可用，正文不重复收录，只在 §5 给接口契约。

---

## 0. 分层与依赖（单向，禁回边）

```
main.c ──► mb_master.{c,h}   协议层：轮询事务状态机（本项目待实现主体）
              │  ├─► Mb_port.{c,h}  端口层：DE 方向 + 阻塞发送
              │  ├─► frame.{c,h}    传输层：字节流→整帧（5ms 静默判帧）
              │  └─► CRC16.{c,h}    工具：Modbus CRC16
              └─► tick.{c,h}        1ms 节拍分发器（解耦中断与各业务模块）
HAL/usart ◄── frame、Mb_port；SysTick_Handler(stm32f1xx_it.c) ──► tick_handle()
```
铁律：传输层 frame 不得 include 任何协议头；HAL 回调只对接 frame 层，业务模块不认识 huart 句柄。

---

## 1. 实现状态总览

| 接口 / 单元 | 文件 | 状态 |
|---|---|---|
| `mb_master_buf_crc()` 收帧六步校验 | mb_master.c | ✅ 已写，**含 5 处缺陷**（见 §7） |
| `MB_CFG[] / mb_run[] / mb_cur / mb_addr_mismatch_count` | mb_master.c | ✅ 已定义 |
| `mb_master_init()` | mb_master | ⛔ 未实现（.h 已注释） |
| `mb_master_poll()` | mb_master | ⛔ 未实现 |
| `build_read_request()` | mb_master | ⛔ 未实现 |
| `fail_transaction()` | mb_master | ⛔ 未实现 |
| `finish_transaction()` | mb_master | ⛔ 未实现 |
| `mb_master_print()` | mb_master | ⛔ 未实现 |
| main 主循环把帧喂给主站 / 周期调 poll | main.c | ⛔ **断链**（见 §2.2） |
| frame / Mb_port / tick / CRC16 | 各自文件 | ✅ 完整可用，仅依赖 |

---

## 2. 接线现状（main.c + SysTick）

### 2.1 初始化顺序（已落实，勿改）
```c
HAL_Init();
SystemClock_Config();          // HSE *9, SYSCLK=PLLC
MX_GPIO_Init();
MX_USART1_UART_Init();         // PC 调试口
MX_USART2_UART_Init();         // RS485
mb_port_init();                // DE 置接收态（须在 GPIO/USART 之后、开收中断之前）
tick_register(frame_tick);     // 注册 1ms 判帧回调
frame_init();                  // 启动两路 UART 单字节中断接收
// TODO: mb_master_init() —— 待实现后插在此处（while(1) 之前）
```

### 2.2 主循环现状 —— **两处断链（编码首要接线点）**
```c
while (1) {
    uint8_t rx_frame[FRAME_BUF_SIZE];   // 主循环私有缓冲，不与中断共享
    uint8_t rx_len;
    uint8_t rx_overflowed = 0u;

    rx_len = frame_poll(FRAME_CH_RS485, rx_frame, &rx_overflowed);
    // ⛔ 断链①：取到帧后没有把帧交给主站。应补：
    //    if (rx_len) mb_master_buf_crc(rx_frame, rx_len);   // 且需先过 swallow 窗口（见 §7-5）

    // ⛔ 断链②：没有周期调用。应在循环内补：
    //    mb_master_poll();   // 判超时 / 到点发送 / OFFLINE 跳过
}
```
> `rx_overflowed` 目前未参与判决：0x03 应答定长 ≤9 字节不可能超长，真超长属总线误码，交给 `mb_master_buf_crc` 的 CRC 检查即可。

### 2.3 SysTick_Handler（stm32f1xx_it.c，本轮确认）
```c
void SysTick_Handler(void) {
    tick_handle();   // 分发 1ms 回调（当前仅 frame_tick）。放在 HAL_IncTick 之前，与从站一致。
    HAL_IncTick();   // 回调内只能做几行赋值比较，耗时操作会拖慢系统节拍
}
```

---

## 3. 协议层数据结构（mb_master.h）

常量：`MB_MAX_REG=8`、`MB_SLAVE_NUM=2`；(mb_master.c) `MB_REQUEST_LEN=8`、`MB_RESP_MIN_LEN=5`。

```c
typedef enum { MB_ST_IDLE=0, MB_ST_BUSY, MB_ST_OK, MB_ST_ERR, MB_ST_OFFLINE } MbStatus;
typedef enum { MB_ERR_NONE=0, MB_ERR_ADDR, MB_ERR_LEN, MB_ERR_CRC,
               MB_ERR_EXCEPTION, MB_ERR_DATA_LEN, MB_ERR_TIMEOUT } MbErr;

typedef struct {                 // 配置表 "点名簿"：const，运行期只读
    uint8_t  addr;               // 从机地址（帧第0字节）
    uint16_t reg_start;          // 起始寄存器
    uint8_t  reg_count;          // 读几个寄存器 = 对账 byte_count==reg_count*2 的事实源
    uint16_t timeout_ms;         // 本机专属超时(150)，坏一台不拖累别人
    uint8_t  retry_max;          // 重试用尽前允许重发次数(2)
} MbSlaveCfg;

typedef struct {                 // 运行态 "成绩单"：每个字段运行中被改写
    MbStatus status;             // OFFLINE 的台在 poll 空闲分支被跳过，不占总线
    MbErr    last_err;           // 最近失败原因（与 status 分开记）
    uint32_t ok_count;           // 成功轮询次数；校验全过收尾 +1
    uint32_t last_ok_ms;         // 最后成功时刻（判新鲜度）★当前代码从未赋值，见 §7-4
    uint32_t err_count;          // 累计错误（只统计，不触发降级）
    uint8_t  consec_fail;       // 连续失联数，攒够阈值→OFFLINE；收到帧即清0，只有超时才++
    uint8_t  retry_left;         // 本次剩余重试（发请求前置=retry_max）
    uint32_t next_send_ms;       // 下次该发请求的时刻（finish_transaction 结案时定）
    uint32_t swallow_until_ms;   // 迟到帧屏蔽窗口截止（超时结案时=now+100）★当前从未读写，见 §7-5
    uint16_t reg_values[MB_MAX_REG]; // 读回寄存器值，take_frame 第⑤步大端拷入
} MbSlaveRun;

extern const MbSlaveCfg MB_CFG[MB_SLAVE_NUM];
extern MbSlaveRun mb_run[MB_SLAVE_NUM];
extern uint8_t    mb_cur;                 // 正在服务第几台；★只在结案时推进，绝不在发送时推
extern uint32_t   mb_addr_mismatch_count; // 全局：无关/迟到帧计数（定义了但当前未被使用）
```

**从机表实配（mb_master.c）—— 下标顺序陷阱：**
```c
const MbSlaveCfg MB_CFG[2] = {
    {0x02, 0x0000, 2, 150, 2},   // mb_cur=0 → 地址 0x02
    {0x01, 0x0000, 2, 150, 2},   // mb_cur=1 → 地址 0x01
};   // addr, reg_start, reg_count, timeout_ms, retry_max
```

---

## 4. 已实现：`mb_master_buf_crc()`（含 FIXME）

> 收到一整帧时调用。六步短路校验：地址 → 长度 → CRC → 异常码 → 数据长度 → 取数记账。
> 保留真实逻辑骨架，行内 `FIXME` 即 §7 缺陷清单，编码时逐条修。

```c
void mb_master_buf_crc(const uint8_t *buf, uint16_t len)
{
    uint16_t buten = (uint16_t)MB_CFG[mb_cur].reg_count * 2;   // 期望数据字节数

    if (buf[0] != MB_CFG[mb_cur].addr) {
        mb_run[mb_cur].err_count++;   // FIXME-1 冤枉当前台；应 mb_addr_mismatch_count++ 后 return
        return;
    }
    if (len < MB_RESP_MIN_LEN) {      // ② 过短
        mb_run[mb_cur].status = MB_ST_ERR;
        mb_run[mb_cur].last_err = MB_ERR_LEN;
        mb_run[mb_cur].err_count++;
        mb_run[mb_cur].consec_fail = 0;   // FIXME-3 与 CRC 分支不一致（见 §7-3）
        return;
    }
    if (modbus_crc16((const char*)buf, (uint8_t)len) != 0) {  // FIXME-2 len 强转 uint8_t 截断
        mb_run[mb_cur].status = MB_ST_ERR;
        mb_run[mb_cur].last_err = MB_ERR_CRC;
        mb_run[mb_cur].err_count++;
        mb_run[mb_cur].consec_fail++;      // FIXME-3
        return;
    }
    if (buf[1] & 0x80) {              // ③ 异常应答 → 从机在线
        mb_run[mb_cur].status = MB_ST_ERR;
        mb_run[mb_cur].last_err = MB_ERR_EXCEPTION;
        mb_run[mb_cur].err_count++;
        mb_run[mb_cur].consec_fail = 0;
        return;                        // TODO 应调 finish_transaction 结案（当前只记账未结案）
    }
    if (buf[2] != buten || len != (uint16_t)(3 + buten + 2)) {  // ④ 数据长度对账
        mb_run[mb_cur].status = MB_ST_ERR;
        mb_run[mb_cur].last_err = MB_ERR_DATA_LEN;
        mb_run[mb_cur].err_count++;
        mb_run[mb_cur].consec_fail++;      // FIXME-3
        return;
    }
    for (uint8_t i = 0; i < MB_CFG[mb_cur].reg_count; i++)      // ⑤ 大端取数
        mb_run[mb_cur].reg_values[i] = (uint16_t)(buf[3 + i*2] << 8 | buf[3 + i*2 + 1]);
    mb_run[mb_cur].ok_count++;             // ⑥ 成功记账
    mb_run[mb_cur].consec_fail = 0;
    mb_run[mb_cur].status = MB_ST_OK;
    mb_run[mb_cur].next_send_ms = HAL_GetTick();  // FIXME-4 时间戳错位（见 §7-4）
    // TODO 成功也应调 finish_transaction 推索引/定 next_send_ms/开 swallow 窗口
}
```

---

## 5. 复用模块契约（正文不收录，编码只调不读）

| 模块 | 关键接口 | 契约要点 |
|---|---|---|
| **Mb_port** | `void mb_port_init(void)` | DE 上电置接收态；须在 GPIO/USART init 后调用 |
| | `int Modbus_UART_send(mb_port_t port, const uint8_t*buf, uint8_t len)` | 0=发出,-1=非法。**阻塞发送**，返回时 TC 已置位、DE 已拉低；9600 下 8B≈8.3ms 占总线，调用方须处"总线归我"态 |
| | 端口枚举 | `MB_PORT_PC=0`(USART1,只发) / `MB_PORT_RS485`(USART2,DE 控制)；DE 默认 `GPIOA_PIN1`（CubeMX 未配时兜底，配好 `RS485_Pin` 后自动失效） |
| **frame** | `uint8_t frame_poll(ch,out,*overflowed)` | 主循环唯一取帧口；返回长度(0=无帧非错误)，拷入 out，overflow 取走即清零 |
| | `void frame_reset(ch)` | **发请求前必调**，清半帧防残留被当应答 |
| | `void frame_tick(void)` | 1ms 累加静默，≥`FRAME_GAP_MS`(5ms) 置 frame_ready |
| | `frame_init()` / `frame_on_byte/error` | init 启动两路单字节 IT；HAL 弱回调 `HAL_UART_RxCpltCallback/ErrorCallback` 在本层接管，按 `huart->Instance` 分派 |
| | 通道枚举 | `FRAME_CH_PC=0 / FRAME_CH_RS485`；`FRAME_BUF_SIZE=255`（uint8_t 计数不可升 256，会回绕） |
| **tick** | `tick_register(cb)` / `tick_handle()` | init 阶段注册 1ms 回调（容量 8，满则静默丢）；运行在 SysTick 中断，禁阻塞/禁 HAL_Delay |
| **CRC16** | `uint16_t modbus_crc16(const char*buf, uint8_t len)` | 多项式 0xA001,初值 0xFFFF。**整帧含 CRC 自洽性**：对完整帧（带末尾 2 字节 CRC）算 == 0 即通过；组帧时低字节先发 |

---

## 6. 待实现接口 —— 步骤要点

- **`mb_master_init()`**：`mb_run[]` 清零、各 `status=MB_ST_IDLE`、`mb_cur=0`；在 main 初始化段 `frame_init()` 之后调用。
- **`mb_master_poll()`**（主循环每轮调）：两互斥分支，锁必由出口解。
  - 等应答态：`now >= deadline`？否→返回；是→走超时（重试/降级/结案）。
  - 空闲态（总线已解锁）：`MB_CFG[mb_cur]` 到点(`next_send_ms`)且非 OFFLINE → 调 `build_read_request()`；OFFLINE 直接跳过转下一台。
- **`build_read_request()`**：先 `frame_reset(FRAME_CH_RS485)` → 组 8 字节 0x03 帧（addr,0x03,reg_start_hi,reg_start_lo,reg_count_hi,reg_count_lo,CRC_lo,CRC_hi）→ `Modbus_UART_send(MB_PORT_RS485,...)` → 置 `retry_left=retry_max`、记 deadline、置锁。★发送阶段**不推进 mb_cur**。
- **`fail_transaction()`**：先判 `retry_left`：>0 → 同台下推重发（`retry_left--`，不结案）；=0 → `consec_fail++`、够阈值置 `MB_ST_OFFLINE`、调 `finish_transaction`。
- **`finish_transaction()`**：一个原子动作三件事 —— ① 解锁总线 ② 推进 `mb_cur`（到 N 回 0）③ 定 `next_send_ms = now + 周期`；超时结案时另开 `swallow_until_ms = now + 100ms`。★推索引**只在此处**。
- **`mb_master_print()`**：把 `mb_run[mb_cur]` 打到 USART1；★调用点须在 take_frame 的⑤⑥之间（mb_cur 仍指本机），**不能**放 finish_transaction 推索引之后（否则读错对象）。

---

## 7. 缺陷汇总（编码时逐条闭环）

1. **地址不符冤枉当前台**：`buf[0]!=addr` 分支 `mb_run[mb_cur].err_count++`，违反"迟到/无关帧不计到当前台"。→ 改 `mb_addr_mismatch_count++`（该全局已定义未用），直接 return。
2. **CRC 长度截断**：`modbus_crc16(...,(uint8_t)len)` 把 `uint16_t len` 强转 `uint8_t`。→ 形参 len 需 ≤255（帧本就 ≤255，安全），但应传不截断的宽度或加断言，语义上修正。
3. **`consec_fail` 分支不一致**：长度错=0、异常码=0，CRC 错++、数据长错++。→ 收敛为"**只要收到地址匹配的帧就证明在线 → consec_fail 清 0**；只有超时才 ++"。
4. **时间戳错位**：成功分支把 `HAL_GetTick()` 写进了 `next_send_ms`，而 `last_ok_ms` 全程未赋值。→ 成功应 `last_ok_ms = now`；`next_send_ms` 交给 `finish_transaction` 结案时定。
5. **`swallow_until_ms` 无读写**：定义了却从不使用。→ 超时结案时 = `now+100ms`；接收入口（main 调 `mb_master_buf_crc` 之前）判 `now < swallow_until_ms` 则丢弃整帧，不进校验记账。
6. **接链缺失**：`mb_master_buf_crc` 命中合法应答后只记账、未调 `finish_transaction`（索引不推进、总线不解锁、下台不发）；异常码分支同样未结案。
7. **主循环断链**：见 §2.2，`frame_poll` 取帧后未喂给主站、未周期调 `mb_master_poll`。

---

## 8. 推荐实现顺序（闭卷填充主线）

```
mb_master_init  →  build_read_request  →  mb_master_poll（空闲/超时两分支）
   →  fail_transaction  →  finish_transaction（含 swallow 开窗）
   →  回填 §4 的 6 处 FIXME + 在 buf_crc 末尾接 finish_transaction
   →  接 main.c（§2.1 加 init / §2.2 接 poll + 喂帧带 swallow 判断）
   →  mb_master_print 接调试 → 上板验证（先看 ok_count 是否随轮次增长）
```
