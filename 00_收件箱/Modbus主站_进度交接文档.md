# Modbus RTU 主站 · 学习进度交接文档

> 用途：本文档是给「新窗口的 AI 教练」看的上下文快照。请基于本文继续辅导，已讲透的概念不要重复从头再讲，直接接续「下一步任务」。本文是进度存档，请勿修改。

---

## 0. 项目背景与学习方式

- 目标：STM32 裸机 Modbus RTU 主站，轮询多台从机（温湿度类传感器），逐台读寄存器。
- 学习方式：「理解债 + 闭卷检验」驱动。教练先讲清「为什么」，学习者自己上手改代码。
- 当前特点：学习者偏好「改动小、印象深」的增量修改，不欢迎一次性代写大段。已验证有效。
- 里程碑路线：M1/M2 通信骨架（进行中）→ M3 FreeRTOS 任务化 → M4 离线缓存/上报。

---

## 1. 数据结构与约定（已定，勿改口径）

### 配置表（静态）
```c
typedef struct {
    uint8_t  addr;        // 从机地址
    uint16_t reg_start;   // 起始寄存器地址
    uint8_t  reg_count;   // 读取寄存器数量
    uint16_t timeout_ms;  // 超时等待时长
    uint8_t  retry;       // 重试次数
} MbSlaveCfg;

const MbSlaveCfg MB_CFG[MB_SLAVE_NUM] = {
    {0x02, 0x0000, 2, 150, 2},
    {0x01, 0x0000, 2, 150, 2},
};
```

### 运行态（每台一份）
```c
MbSlaveRun mb_run[MB_SLAVE_NUM];
// 字段：reg_values[8] / ok_count / err_count / consec_fail / retry_left
//      / status / last_err / last_ok_ms / swallow_until_ms
uint8_t mb_cur;                   // 当前轮询索引
uint32_t mb_addr_mismatch_count;  // 全局：无关帧/迟到帧计数，不进 mb_run
```

### 枚举（已补齐 ERR/BUSY，status 与 last_err 分离）
```c
typedef enum { MB_ST_IDLE=0, MB_ST_BUSY, MB_ST_OK, MB_ST_ERR, MB_ST_OFFLINE } MbStatus;
typedef enum { MB_ERR_NONE=0, MB_ERR_ADDR, MB_ERR_LEN, MB_ERR_CRC,
               MB_ERR_EXCEPTION, MB_ERR_DATA_LEN, MB_ERR_TIMEOUT } MbErr;
```

### status 五态语义（关键，poll 全靠它）
| 值 | 含义 | 谁写 |
|---|---|---|
| MB_ST_BUSY | 这笔请求在飞（已发待答） | poll 发送时置 |
| MB_ST_OK | 本轮成功拿到数据 | take_frame 第6关 |
| MB_ST_ERR | 本轮失败，等 poll 处置（重试/降级） | take_frame 各失败关 |
| MB_ST_IDLE | 事务正常结束、总线可发下一笔 | 仅 poll 结案时写 |
| MB_ST_OFFLINE | 连续失败达阈值降级 | poll |

status 管「在线/成败/忙不忙」，last_err 管「因为什么失败」——两个维度，绝不挤一个字段。

---

## 2. 已完成：mb_master_take_frame（已编译验证、逻辑立住）

职责边界：收帧 → 六关校验 → 记账 → return。不推索引、不解 mb_waiting（那是 poll 的活）。

```c
void mb_master_take_frame(const uint8_t *buf, uint16_t len)
{
    const MbSlaveCfg *cfg = &MB_CFG[mb_cur];
    MbSlaveRun       *run = &mb_run[mb_cur];
    uint16_t buten = (uint16_t)cfg->reg_count * 2;

    if (mb_now_ms() < run->swallow_until_ms) return; // 吞帧窗口：丢弃刚超时那台的迟到答

    /* (1) 地址闸门：不属于本机 -> 记全局账，不动 mb_run（可能是迟到帧） */
    if (buf[0] != cfg->addr) { mb_addr_mismatch_count++; return; }

    /* (2) 最小长度 */
    if (len < MB_RESP_MIN_LEN) {
        run->status = MB_ST_ERR; run->last_err = MB_ERR_LEN;
        run->err_count++; run->consec_fail++; return;
    }

    /* (3) CRC（约定：对整帧含CRC计算，结果为0才通过） */
    if (modbus_crc16(buf, len) != 0) {
        run->status = MB_ST_ERR; run->last_err = MB_ERR_CRC;
        run->err_count++; run->consec_fail++; return;
    }

    /* (4) 异常应答：从机明确开口->证明在线->清consec_fail，但本次仍算失败(写ERR非OK) */
    if (buf[1] & 0x80) {
        run->status = MB_ST_ERR; run->last_err = MB_ERR_EXCEPTION;
        run->err_count++; run->consec_fail = 0; return;
    }

    /* (5) 语义长度两条等式：|| 不是 &&；异常帧必须先于本关判（异常帧定长5无bc） */
    if (buf[2] != buten || len != (uint16_t)(3 + buten + 2)) {
        run->status = MB_ST_ERR; run->last_err = MB_ERR_DATA_LEN;
        run->err_count++; run->consec_fail++; return;
    }

    /* (6) 大端组装：数据从[3]起，每2字节一个寄存器，高字节先发，禁止memcpy */
    for (uint8_t i = 0; i < cfg->reg_count; i++)
        run->reg_values[i] = (uint16_t)((buf[3 + 2*i] << 8) | buf[3 + 2*i + 1]);

    run->ok_count++; run->consec_fail = 0;
    run->status = MB_ST_OK; run->last_ok_ms = mb_now_ms();
}
```

---

## 3. 已讲透的概念（新窗口不要重复从头教）

1. 三个事实源：buf[2](从机自报byte_count) / len(3.5T实到字节) / buten(本机配置reg_count*2)。两条等式分别对账「帧vs配置」和「帧vs帧自身」，互相独立，所以是 ||。&& 会让「一条碰巧蒙对」的坏帧漏进 memcpy。
2. byte_count 不等于主站设定：buf[2] 是从机自报「我塞了几个数据字节」，是元数据；主站侧的是 reg_count/buten（我预期的）。数据永远从 [3] 起。
3. 大端 vs 小端：Modbus 高字节先发；STM32 小端。memcpy 整块会把每个寄存器高低字节颠倒（例：00 1A 读出 0x1A00=6656，应为 26）。必须逐字节组装。这是「看着通了、值全乱」的阴险 bug。
4. consec_fail 清 0 的唯一判据：只有「从机明确开口说话」才配清——即第(4)关异常应答、第(6)关成功。地址不符(第1关迟到帧)不动、语义长度坏帧(第5关)不动。清 0 是证明在线的专属奖励。
5. 失败分支绝不写 MB_ST_IDLE：IDLE=「可发下一笔」，失败写它会让 poll 误判正常结案、直接推索引，重试与降级全废。失败一律 MB_ST_ERR。
6. 异常应答写 ERR 不写 OK：从机拒绝了请求，没拿到数据不算成功；但证明它活着，所以 consec_fail 清 0。
7. 地址闸门的账不属于 mb_cur：迟到帧可能来自别的从机，误记会污染当前台的 consec_fail。用全局 mb_addr_mismatch_count。
8. reg_values 是「最新快照」会覆盖（设计意图），三个坑：(1) 尾巴残留，print/上云只认前 reg_count 格，别遍历[8]；(2) 离线陈旧值冒充实时，靠 last_ok_ms 判新鲜度；(3) 撕裂读，take_frame 不要放 UART 中断里，放 poll 里调用（中断只搬字节+置 frame_ready），M3 任务化后共享内存需加锁/消息队列。
9. buten 用 uint16_t：reg_count 是 uint8_t，将来 >127 时 *2 会溢出。
10. CRC 函数约定：确认 modbus_crc16 是「整帧含CRC算，结果为0则通过」，!=0 判失败才成立。

---

## 4. 下一步任务（新窗口从这里开始）：mb_master_poll

take_frame 只管记账，结案（推 mb_cur、解 mb_waiting、重试、降级、swallow）全在 poll。

要求默写两个分支，串起这条链：超时 / 收到帧处置 → retry_left 重试 → consec_fail 达阈值降级 → swallow_until_ms 吞迟到答 → 推 mb_cur。

关键变量语义（先纸上列一遍再动笔）：
- mb_waiting：是否有事务在飞
- mb_cur：当前轮询哪台
- retry_left：本次事务剩余重试次数（发请求时按 MB_CFG.retry 装载）
- last_tx_ms / mb_deadline_ms：发送时刻 / 超时时刻（=last_tx_ms + timeout_ms）
- swallow_until_ms：超时结案后设一个窗口，丢弃这台姗姗来迟的旧应答（理解债第5条）

等待中分支要点：
- 超时(mb_now_ms >= deadline) -> 置 MB_ST_ERR/MB_ERR_TIMEOUT，走重试；重试用尽则推索引并设 swallow_until_ms
- take_frame 已把 status 改成 OK/ERR -> 结案：成功推索引；失败看 retry_left，够就重发、不够就降级或推索引
- 发完请求自己绝不推索引（理解债第3条）

空闲分支要点：解锁总线、对下一台（跳过 OFFLINE）发请求、置 BUSY、装 last_tx_ms/deadline/retry_left。

---

## 5. 待办清单（非代码 / 硬件）

- [ ] USB-TTL 的 RX 接 PA9、共地，验通链路，让 ok_count 真机上涨。
- [ ] 写完 poll 后，gcc 编译 + 构造用例跑通状态机全链（成功/超时/重试/降级/吞帧）。
- [ ] 之后进 M3：裸机 poll → FreeRTOS 采集任务化，处理 reg_values 跨任务并发（加锁/队列）。

---

## 6. 教练须知（延续风格）

- 沿用「先讲为什么 -> 闭卷检验 -> 学习者上手改」节奏；一次别塞太多，改一处验一处。
- 用户已把 take_frame 内化为自己的代码（印象深）。poll 建议先让用户闭卷默写骨架，教练再逐处对账纠错，而不是直接给成品。
