---
类型: 知识
状态: 归档
标签: [STM32, SPL, LCD, SPI, ILI9341, 显示, 竞赛资料]
创建: 2026-12-12
适用范围: 历史
文档角色: 知识
检索策略: 显式历史
事实截止: 2026-12-12
最后核验: 2026-12-12
可信度: L1 官方资料核对
来源: 基础实验例程 13-LCD液晶显示屏显示 源码
---

> 历史文档：本文件已随人工智能大赛赛后归档（2026-12-21），默认不参与普通任务检索；仅在用户明确要求追溯该赛事时读取。当前状态以活跃入口为准。

# 模块卡：LCD 彩色屏（软件 SPI · ILI9341，T4 草案）

> [[08_归档/人工智能大赛/收尾记录_竞赛STM32资料蒸馏|收尾记录_竞赛STM32资料蒸馏]] T4 显示存储族产物，覆盖基础实验 **B13 LCD 液晶显示屏显示**。
> 库内 [[OLED显示_软件I2C驱动]] 是 **软件 I2C 单色 OLED**，本卡是 **软件 SPI 彩色 TFT**，主题不同、互为补充，本卡链接而非覆盖。
> **接口纠正**：任务书/蒸馏地图曾记本实验为「8080 并口」，经源码复核**实际是 4 线软件 SPI**（驱动 IC ILI9341），见 §1 与 §8。
> **全部结论为源码静态阅读，未编译、未上板。**

材料源基路径（只读）：`H:\QQ\FileRecv\竞赛硬件资料\竞赛资料\STM32\STM32基础实验资料\STM32基础实验例程\`，下称 `B/`。

## 1. 结论先行

1. **接口是 SPI，不是 8080 并口**：`LCD_Writ_Bus()` 用 GPIO 位翻转模拟 SPI（`lcd_init.c:34-53`），4 线（SCLK/MOSI/CS/DC）+ RES + BLK，无 8 位并行数据总线。任务书/地图的「8080 并口」表述需修正为「软件 SPI」。
2. 驱动 IC 为 **ILI9341**：初始化序列（0xCF/0xED/0xE8/0xCB/0xF7/0xEA/0xC0/0xC1/0xC5/0xC7/0x3A/0x36/0xB1/0xB6/0xE0/0xE1/0x29，`lcd_init.c:121-211`）是 ILI9341 标准序列；分辨率 240×320（竖屏 `USE_HORIZONTAL=0`）。
3. 与库内 OLED 的本质区别：**彩色 TFT（16bit RGB565）vs 单色 OLED**、**软件 SPI vs 软件 I2C**、**2.8 寸 240×320 vs 0.96 寸 128×64**；驱动模型也不同（ILI9341 需显存分块写 + 坐标窗，OLED 是页式显存）。
4. 显示与触摸共用 SCLK/MOSI（PC8/PC7），触摸用独立 MISO(PD13)/CS(PD11)，显示用 CS1(PD12)。

## 2. 职责

- **LCD 驱动**：初始化 ILI9341 彩色屏，提供画点/填充/画线/画矩形/画圆、显示字符/汉字/数字/图片等绘制接口。

## 3. 引脚

| 信号 | 引脚 | 方向 | 说明 | 证据 |
| --- | --- | --- | --- | --- |
| LCD_SCLK | PC8 | 输出 | SPI 时钟 | `lcd_init.h:28-29` |
| LCD_MOSI | PC7 | 输出 | SPI 数据（显示/触摸共用） | `lcd_init.h:31-32` |
| LCD_RES | PC6 | 输出 | 复位 | `lcd_init.h:34-35` |
| LCD_DC | PD15 | 输出 | 数据/命令选择 | `lcd_init.h:37-38` |
| LCD_BLK | PD14 | 输出 | 背光 | `lcd_init.h:40-41` |
| LCD_CS | PD12 | 输出 | 显示片选 CS1 | `lcd_init.h:43-44` |
| 触摸 DOUT(MISO) | PD13 | 输入 | 触摸数据回读 | `lcd_init.h:21` |
| 触摸 TCS(CS2) | PD11 | 输出 | 触摸片选 | `lcd_init.h:22` |
| 触摸 PEN(INT) | PD10 | 输入 | 触摸中断 | `lcd_init.h:23` |

> GPIO 方向配置：PC6/7/8 推挽输出（`lcd_init.c:8-12`）、PD11/12/14/15 推挽输出（`lcd_init.c:14-18`）、PD10/PD13 上拉输入（`lcd_init.c:20-23`）。

## 4. 初始化序列

### 4.1 GPIO + 软件 SPI（`lcd_init.c:4-53`）

```c
// GPIO 方向配置见上表（PC6/7/8、PD11/12/14/15 推挽，PD10/13 上拉输入）
void LCD_Writ_Bus(u8 dat) {          // 软件 SPI 写 1 字节（MSB 先行）
    LCD_CS_Clr();
    for(i=0;i<8;i++){
        LCD_SCLK_Clr();
        if(dat & 0x80) LCD_MOSI_Set(); else LCD_MOSI_Clr();
        LCD_SCLK_Set();
        dat <<= 1;
    }
    LCD_CS_Set();
}
```

### 4.2 命令/数据写入（`lcd_init.c:61-89`）

- `LCD_WR_DATA8(dat)`：直接写 1 字节（`lcd_init.c:61`）。
- `LCD_WR_DATA(dat)`：写 2 字节 = 高字节 + 低字节（RGB565 一个像素，`lcd_init.c:72`）。
- `LCD_WR_REG(dat)`：先 `DC=0` 写命令字节，再 `DC=1`（`lcd_init.c:84`）。
- `LCD_Address_Set(x1,y1,x2,y2)`：写列地址 0x2A + 行地址 0x2B + 0x2C 存储器写（`lcd_init.c:98-107`）。

### 4.3 上电复位 + ILI9341 初始化序列（`lcd_init.c:109-212`）

复位（RES 拉低 100ms → 拉高 100ms）→ 开背光 → 写 sleep out(0x11) + 120ms → 电源/伽马/像素格式(0x3A=0x55 RGB565)/扫描方向(0x36) 等一串寄存器 → display on(0x29)。完整序列见 `lcd_init.c:121-211`（ILI9341 标准，不逐条展开）。

## 5. 对外 API（`lcd.h`）

| 函数 | 作用 | 证据 |
| --- | --- | --- |
| `LCD_Init()` | GPIO + 复位 + ILI9341 初始化 | `lcd_init.h:55`、`lcd_init.c:109` |
| `LCD_Fill(x1,y1,x2,y2,color)` | 区域填充 | `lcd.h:6` |
| `LCD_DrawPoint/Line/Rectangle`、`Draw_Circle` | 画点/线/矩形/圆 | `lcd.h:7-10` |
| `LCD_ShowString(x,y,str,fc,bc,sizey,mode)` | 显示 ASCII 字符串 | `lcd.h:18` |
| `LCD_ShowChinese(x,y,s,fc,bc,sizey,mode)` | 显示汉字（16/24/32 点阵） | `lcd.h:12` |
| `LCD_ShowIntNum/ShowFloatNum1` | 显示整数/两位小数 | `lcd.h:20-21` |
| `LCD_ShowPicture(x,y,len,width,pic)` | 显示图片（字模数组） | `lcd.h:23` |

颜色宏为 16bit RGB565（`lcd.h:27-47`，如 `RED=0xF800`、`WHITE=0xFFFF`）。

## 6. 调用链（`B/13-LCD液晶显示屏显示实验/USER/main.c:7-29`）

`delay_init()` → `LCD_Init()` → `LCD_Fill(0,0,LCD_W,LCD_H,BLACK)` 清屏 → 显示 `LCD_W:`/`LCD_H:`/`Increaseing Nun:` → `LCD_ShowPicture` 画 5×6 张图 → 主循环空转。

> 平台实验（如 P3/P5/RTC）的 LCD 用法相同：`LCD_Init()` → `LCD_Fill` 清屏 → `LCD_ShowChinese/LCD_ShowString` 显示文本（如 `P/03.../USER/main.c:30-36`）。RTC 实验用横屏（320×240，`USE_HORIZONTAL=2`）。

## 7. 中断与 DMA

- 无中断、无 DMA。纯 GPIO 软件 SPI 位翻转，速度受限于 GPIO 翻转频率（无硬件 SPI 加速），整屏刷新慢。

## 8. 已知坑

1. **接口误标「8080 并口」**：任务书/蒸馏地图 B13 记为 8080 并口，但源码是**软件 SPI**（无 8 位数据总线）。这是 T4 复核发现的表述错误，已在本卡纠正，需回改地图/任务书（收尾处理）。
2. **软件 SPI 速度慢**：`LCD_Writ_Bus` 逐位翻转 GPIO（`lcd_init.c:34-53`），无硬件 SPI，整屏 240×320 刷新约需较长时间，动画/视频类场景不适用。
3. **显示与触摸共用 SCLK/MOSI**：显示片选 CS1(PD12)、触摸片选 CS2(PD11) 分时复用同一总线，操作触摸屏时须保证显示 CS 拉高，避免总线冲突。
4. **RGB565 双字节写**：`LCD_WR_DATA` 写 16bit 颜色分高/低两字节（`lcd_init.c:72-76`），自建绘图函数时勿只写单字节导致颜色错位。
5. **物理分辨率未确认**：代码按 240×320 配置/刷新（`lcd_init.h:10-11`），但**面板物理分辨率未上板确认**（继承 [[08_归档/人工智能大赛/事实卡_比赛节点板引脚与模块_T2草案|事实卡_比赛节点板引脚与模块_T2草案]] §8 未确认项）。
6. **触摸屏代码未在主流程演示**：`lcd_init.h` 定义了触摸引脚，但 B13 主流程只做显示，触摸部分（`touch.c` 在 RFID 工程才出现）未在本实验跑通。

## 9. 可复用边界

- 可复用：ILI9341 软件 SPI 初始化序列（`lcd_init.c:121-211`）+ 绘制接口层，是平台实验 3/5/RTC 等多个实验的显示底座，跨实验通用。
- 与库内 [[OLED显示_软件I2C驱动]] 的分工：单色 OLED 的软件 I2C 时序看 canonical；本卡负责彩色 TFT 的软件 SPI 时序 + ILI9341 命令。两者都是「软件协议 + 显存/寄存器模型」，但器件与协议不同，不互相替代。
- 引脚（PC6/7/8、PD10-15）为竞赛板专用，换板需重映射宏。

## 10. 证据位置

| 结论 | 文件:行号 |
| --- | --- |
| 软件 SPI 写字节 | `B/13-LCD液晶显示屏显示实验/HARDWARE/LCD/lcd_init.c:34-53` |
| 命令/数据/坐标窗 | `lcd_init.c:61-107` |
| ILI9341 初始化序列 | `lcd_init.c:109-212` |
| 引脚宏定义 | `B/13.../HARDWARE/LCD/lcd_init.h:19-45` |
| 绘制接口 + 颜色宏 | `B/13.../HARDWARE/LCD/lcd.h:6-48` |
| 分辨率宏 | `lcd_init.h:9-16` |
| main 调用链 | `B/13.../USER/main.c:7-29` |

## 11. 验证边界

- ILI9341 型号、SPI 接口、240×320 分辨率、引脚映射均为源码静态推断（驱动 IC 由初始化序列特征匹配），**未上板**。面板物理分辨率、触摸功能未实测。
- 「8080 并口」为表述纠错，依据是源码 `LCD_Writ_Bus` 的软件 SPI 实现，非上板结论。
