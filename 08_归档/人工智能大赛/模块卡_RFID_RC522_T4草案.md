---
类型: 知识
状态: 归档
标签: [STM32, SPL, RFID, RC522, SPI, Mifare, ISO14443, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 基础实验例程 14-RFID读取(RC522) 源码
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：RFID RC522 读卡（软件 SPI · ISO14443A，T4 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T4 显示存储族产物，覆盖基础实验 **B14 RFID 读取（RC522）**。
> **这是备赛 C 位「WiFi 传 RFID」得分点的底层读卡原型**，本卡优先高质量产出（备赛方案对应关系见 [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|任务书]] C4）。库内无 RFID 卡，本卡为新增。
> **全部结论为源码静态阅读，未编译、未上板。**

材料源基路径（只读）：`H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\STM32基础实验资料\STM32基础实验例程\`，下称 `B/`。

## 1. 结论先行

1. **接口是软件模拟 SPI**（GPIO 位翻转，非硬件 SPI）：PE2=CS(SDA)、PE3=SCK、PE4=MOSI、PE5=MISO、PE6=RST，与 [[08_归档/人工智能大赛/事实卡_比赛节点板引脚与模块_T2草案|事实卡_比赛节点板引脚与模块_T2草案]] §2 PE2–PE6 一致。
2. 驱动是**标准 MFRC522 库的移植**（Arduino 风格），完整实现 ISO14443A + Mifare One(S50) 协议栈：**寻卡 → 防冲撞 → 选卡 → 验证密钥 → 读/写块 → 休眠**。
3. 读卡主流程（`RC522_Read`）固定读**块 1（addr=0x01）**，卡号 UID 显示到 LCD 并经 USART1 打印，寻卡成功蜂鸣器提示。
4. 默认密钥 `KEY_A = KEY_B = 0xFF FF FF FF FF FF`（M1 卡出厂默认，`rc522.c:29/33`）。
5. 发现 2 处死代码/残留：`rc522.c:16-26` 连线注释（PA4/PA5/PA7/PA6/PB0）与实现（PE2-PE6）不符；`rc522.h:138-144` 的 `GPIOF` CS/RST 宏未使用（实际用 `GPIOE`）。

## 2. 职责

- **RC522 驱动**：读写 MFRC522 芯片寄存器（软件 SPI），执行 ISO14443A 寻卡/防冲撞/选卡/认证/读写块，输出卡 UID 与块数据。

## 3. 引脚

| 信号 | 引脚 | 方向 | 说明 | 证据 |
| --- | --- | --- | --- | --- |
| RC522_CS (SDA) | PE2 | 输出 | 片选（低有效） | `rc522.h:154`、`rc522.c:457` |
| RC522_SCK | PE3 | 输出 | 软件 SPI 时钟 | `rc522.h:159`、`rc522.c:462` |
| RC522_MOSI | PE4 | 输出 | 软件 SPI 数据出 | `rc522.h:162`、`rc522.c:474` |
| RC522_MISO | PE5 | 输入（浮空） | 软件 SPI 数据入 | `rc522.h:165`、`rc522.c:468` |
| RC522_RST | PE6 | 输出 | 复位（低有效） | `rc522.h:151`、`rc522.c:450` |

> IRQ 脚未接（原理图 NC），驱动全程轮询寄存器状态，不依赖硬件中断。

## 4. 初始化序列

### 4.1 GPIO（软件 SPI，`rc522.c:445-478`）

`SPI1_Init()`（注意函数名叫 SPI1 实为 GPIO 位翻转）：使能 GPIOE → RST/CS/SCK/MOSI 配推挽输出、MISO 配浮空输入。

### 4.2 复位 + ISO14443A 配置（`RC522_Init` → `PcdReset` + `M500PcdConfigISOType`）

```c
void RC522_Init(void) {                    // rc522.c:436-443
    SPI1_Init();
    RC522_Reset_Disable();  RC522_CS_Disable();
    PcdReset();                             // 复位 + 定时器/调制配置
    M500PcdConfigISOType('A');              // 配置 ISO14443A + 开天线
}
```

`PcdReset`（`rc522.c:648-665`）：RST 拉高/低复位 → 写 `CommandReg=0x0F`（软复位）→ 等复位完成 → `ModeReg=0x3D`（CRC 初值 0x6363）→ `TReloadReg=30` → `TModeReg=0x8D` → `TPrescalerReg=0x3E` → `TxAutoReg=0x40`（100% ASK）。

`M500PcdConfigISOType('A')`（`rc522.c:675-690`）：`ModeReg=0x3D`、`RxSelReg=0x86`、`RFCfgReg=0x7F`、定时器同上，最后 `PcdAntennaOn()` 开天线（置 `TxControlReg` bit0/1）。

## 5. 对外 API（`rc522.h`）

| 函数 | 签名 | 作用 | 证据 |
| --- | --- | --- | --- |
| `RC522_Init()` | `void` | GPIO + 复位 + ISO14443A 配置 | `rc522.c:436` |
| `RC522_Read(addr)` | `void` | 寻卡→读块 addr，打印卡号/数据 | `rc522.c:122` |
| `RC522_Write(addr,DATA[16])` | `void` | 寻卡→写块 addr | `rc522.c:69` |
| `PcdRequest(req,pTagType)` | `char` | 寻卡，返回卡类型 | `rc522.c:812` |
| `PcdAnticoll(pSnr)` | `char` | 防冲撞，得 4 字节 UID | `rc522.c:841` |
| `PcdSelect(pSnr)` | `char` | 选卡 | `rc522.c:923` |
| `PcdAuthState(mode,addr,pKey,pSnr)` | `char` | 验证密钥 A(0x60)/B(0x61) | `rc522.c:966` |
| `PcdRead(addr,pData)` / `PcdWrite(addr,pData)` | `char` | 读/写 16 字节块 | `rc522.c:1047/1004` |
| `PcdHalt()` | `char` | 卡休眠 | `rc522.c:1079` |
| `ReadRawRC/WriteRawRC` | `u8/void` | 寄存器读/写（软件 SPI） | `rc522.c:540/560` |

**寄存器寻址约定**（`rc522.c:540-573`）：写 `addr=(ucAddress<<1)&0x7E`，读 `addr=((ucAddress<<1)&0x7E)|0x80`——即第 0 位 R/W、高 6 位寄存器地址（0x00~0x3F 共 64 个寄存器）。

## 6. 调用链

- **主流程**（`B/14-RFID读取实验/RC522/USER/main.c:32-44`）：初始化 GPIO/LED/LCD/串口 → `RC522_Init()` → 循环 `RC522_Read(0x01)` + 三 LED 流水指示。
- **RC522_Read 内部**（`rc522.c:122-190`）：`PcdRequest(0x52)` → `PcdAnticoll(SN)` → 打印 `Card ID=` + UID 十六进制 + LCD 显示 + 蜂鸣器 → `PcdSelect(SN)` → `PcdAuthState(0x60/0x61, addr, KEY_A/KEY_B, SN)` → `PcdRead(addr, DATA)` 打印 16 字节。
- **底层通信**（`PcdComMF522`，`rc522.c:705-793`）：清 FIFO → 写命令字入 FIFO → 写 `CommandReg` → 轮询 `ComIrqReg` 等中断标志（超时 1000 次）→ 读错误标志 `ErrorReg` → 从 FIFO 读回数据。

## 7. 中断与 DMA

- **无 MCU 中断、无 DMA**：全程软件 SPI 轮询 RC522 的 `ComIrqReg` 状态寄存器判命令完成（`rc522.c:745-749`），不接 EXTI/DMA。
- RC522 芯片内部有自己的中断寄存器（`ComIrqReg`/`DivIrqReg`），但 MCU 侧靠轮询读取，未把 RC522 的 IRQ 脚（原理图 NC）接到 MCU。

## 8. 已知坑

1. **注释连线说明过时**：`rc522.c:16-26` 注释写 SDA=PA4/SCK=PA5/MOSI=PA7/MISO=PA6/RST=PB0，但代码实际用 **PE2~PE6**（`rc522.h:151-165`）。以代码/原理图为准，注释是别的板子残留。
2. **`GPIOF` 宏死代码**：`rc522.h:138-144` 的 `SET_SPI_CS`/`SET_RC522RST` 操作 `GPIOF`，但实际用的 `RC522_CS_Enable/RC522_Reset_Enable` 都是 `GPIOE`（`rc522.h:151-154`），GPIOF 宏未被调用。
3. **密钥默认 `0xFF×6`**：生产/门禁卡若改过密钥，默认 KEY_A/B 会认证失败；读块前须用匹配密钥（`rc522.c:29/33`）。
4. **只读「块 1」**：演示 `RC522_Read(0x01)` 固定读绝对块 1；M1 卡块地址 0~63，读其它块要改参数并确保该扇区密钥认证通过（`main.c:34`、`rc522.c:122`）。
5. **软件 SPI 需延时**：`SPI_RC522_SendByte/ReadByte` 每次 SCK 翻转间插 `delay_us(20)`（`rc522.c:63` 宏），保证时序裕量；频率过高会读卡失败。
6. **寻卡超时靠软件计数**：`PcdComMF522` 用 `ul=1000` 递减轮询（`rc522.c:743`），非精确定时；时钟不同需重调（源码注释已提示「根据时钟频率调整」）。
7. **`spi.c`（硬件 SPI2）是死代码**：RFID 工程的 `HARDWARE/spi.c` 配置硬件 SPI2（GPIOD 13/14/15），但 `main.c` 未调用、RC522 走软件 SPI，该文件属未用残留。

## 9. 可复用边界

- **高复用价值**：`PcdRequest/PcdAnticoll/PcdSelect/PcdAuthState/PcdRead/PcdWrite` 这套协议栈 + `ReadRawRC/WriteRawRC` 寄存器层，是完整的 MFRC522 驱动，可整体搬到备赛「WiFi 传 RFID」链路里读卡号（卡 UID 就是 `SN[4]`）。
- **备赛对接点**：读出的 UID（`SN[4]`，`rc522.c:130-138` 已转十六进制字符串 `SN_str`）即 RFID 身份，可直接拼进 WiFi 上报 payload——这正是备赛 C 位「WiFi 传 RFID」的底层素材。
- 引脚（PE2-PE6）为竞赛板专用；软件 SPI 的时序（含 `delay_us(20)`）换板/换主频需复核。
- 与库内无冲突；后续 T6 WiFi 卡、T7 云平台卡会引用本卡的 UID 读取结果。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| 引脚宏（PE2-PE6） | `B/14-RFID读取实验/RC522/HARDWARE/rc522.h:151-165` |
| GPIO 初始化 | `rc522.c:445-478` |
| 复位 + ISO14443A 配置 | `rc522.c:648-690` |
| 寄存器读写（软件 SPI 地址） | `rc522.c:540-573` |
| 软件 SPI 字节收发 | `rc522.c:488-530` |
| 寻卡/防冲撞/选卡 | `rc522.c:812-950` |
| 认证/读/写/休眠 | `rc522.c:966-1092` |
| 读卡主流程 | `rc522.c:122-190` |
| 默认密钥 | `rc522.c:29/33` |
| 过时连线注释 | `rc522.c:16-26` |
| main 调用 | `B/14-RFID读取实验/RC522/USER/main.c:32-44` |

## 11. 验证边界

- 协议栈、寄存器地址、软件 SPI 时序、卡结构（16 扇区×4 块）均为源码静态 + RC522 数据手册对照，**未上板**。实际读卡成功率、`delay_us(20)` 时序裕量、块 1 数据内容未实测。
- UID 读取出 4 字节（Mifare S50 单级防冲撞），未处理 7 字节 UID（S70/Ultralight）的双级防冲撞（`PICC_ANTICOLL2` 已定义未用）。
