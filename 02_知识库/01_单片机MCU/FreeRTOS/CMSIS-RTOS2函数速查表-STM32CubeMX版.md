---
类型: 知识
状态: 已完成
标签: [FreeRTOS, CMSIS-RTOS2, STM32, CubeMX, 速查表, API]
创建: 2026-10-23
适用范围: 主题:FreeRTOS
文档角色: 索引
检索策略: 默认
最后核验: 未核验
---
 
# CMSIS-RTOS2 函数速查表（STM32CubeMX 版）

> **适用环境**：STM32CubeMX 勾选 FreeRTOS 中间件 + `Interface = CMSIS_V2` 生成的工程
> **配套文档**：`FreeRTOS函数速查表-初学者版.md`（原生 API 版）——两套 API 的完整对照见 [API 对照第 11 章](CMSIS-RTOS2_API对照与常见坑.md#11-cmsis-rtos2--原生-freertos-对照总表)
> **一句话总结**：你用 `osDelay()`、`osThreadNew()` 写的程序，**跑的就是 FreeRTOS**，只是通过 ARM 定义的标准接口层调用而已。

---

## 文档导航

| 文档 | 收录内容 |
|---|---|
| 本文（索引） | [第 0 节阅读前必看](#0-阅读前必看)、[第 10 节完整示例](#10-cubemx-风格完整示例)、[第 14 节学习路线](#14-学习路线)、[附录](#附录一句话记忆口诀) |
| [内核与线程](CMSIS-RTOS2_内核与线程.md) | 第 1～4 节：内核控制、线程、延时、软件定时器 |
| [同步与通信](CMSIS-RTOS2_同步与通信.md) | 第 5～9 节：事件标志、互斥量、信号量、消息队列、内存池 |
| [API 对照与常见坑](CMSIS-RTOS2_API对照与常见坑.md) | 第 11～13 节：原生 FreeRTOS 对照、v1/v2 对照、常见坑 |

---

## 0. 阅读前必看

### 0.1 三层关系：你写 CMSIS-RTOS2，内核跑 FreeRTOS

很多初学者疑惑："我学的到底是 FreeRTOS 还是 CMSIS-RTOS？"

答案：**两个都是**。CMSIS-RTOS2 是 ARM 定义的一套**标准 API 规范**（不是操作系统），它给 RTOS 套了一层统一接口。STM32CubeMX 里勾选 FreeRTOS 后，实际生成的代码结构是：

```
你的应用代码
     │  调用  osDelay() / osThreadNew() / osMessageQueuePut() ...
     ▼
CMSIS-RTOS2 适配层   ←  Middlewares/Third_Party/FreeRTOS/Source/CMSIS_RTOS_V2/cmsis_os2.c
     │  翻译成  vTaskDelay() / xTaskCreate() / xQueueSend() ...
     ▼
FreeRTOS 内核        ←  tasks.c / queue.c / list.c / timers.c / heap_4.c
     │
     ▼
Cortex-M 移植层      ←  port.c（PendSV / SVC / SysTick）
```

**这带来三个直接结论**：

| 结论 | 说明 |
|---|---|
| 网上 FreeRTOS 教程完全适用 | 只是函数名不同，底层机制（队列/信号量/优先级继承/时间片）一模一样 |
| 两套 API 可以混用 | 都是操作同一个内核对象。`osThreadNew` 创建的任务，用 `vTaskDelete` 也能删 |
| 换 RTOS 时应用层几乎不用改 | 这是 ARM 推出 CMSIS-RTOS 的初衷（可移植性） |

> **建议**：初学者**全程只用一套 API**。既然 CubeMX 生成的是 CMSIS-RTOS2，就以 CMSIS-RTOS2 为主；只有在 CMSIS-RTOS2 没封装的功能（如 `uxTaskGetStackHighWaterMark`、`vTaskList`）时才混用原生 API，并在注释里写明原因。

### 0.2 CubeMX 生成的工程结构

| 文件 / 目录 | 作用 |
|---|---|
| `Core/Src/main.c` | 包含 `osKernelInitialize()` → `MX_FREERTOS_Init()` → `osKernelStart()` 的启动序列 |
| `Core/Src/freertos.c`（部分 CubeMX 版本为 `app_freertos.c`） | `MX_FREERTOS_Init()`：在此创建你在 GUI 里配置的线程、队列、信号量、互斥量、定时器 |
| `Core/Inc/FreeRTOSConfig.h` | 所有 `configXXX` / `INCLUDE_XXX` 宏，**内核行为的唯一开关集中地** |
| `Middlewares/Third_Party/FreeRTOS/Source/` | FreeRTOS 内核源码 |
| `Middlewares/Third_Party/FreeRTOS/Source/CMSIS_RTOS_V2/cmsis_os2.c` | CMSIS-RTOS2 适配层实现（**想知道 osXxx 到底干了什么，就读这个文件**） |
| `Middlewares/Third_Party/FreeRTOS/Source/CMSIS_RTOS_V2/cmsis_os2.h` | 所有 `osXxx` 声明、类型、枚举、宏 |

**CubeMX 生成的 main.c 启动序列**（务必理解这个顺序）：

```c
int main(void)
{
  HAL_Init();
  SystemClock_Config();
  MX_GPIO_Init();          /* 外设初始化：全部在调度器启动之前 */
  MX_USART1_UART_Init();

  /* ---- FreeRTOS 启动三步 ---- */
  osKernelInitialize();    /* 1. 初始化内核（此时还不能创建对象？可以，见下方说明） */
  MX_FREERTOS_Init();      /* 2. 创建线程/队列/信号量（在 freertos.c 里） */
  osKernelStart();         /* 3. 启动调度器，此后 main 不再返回 */

  while (1) { }            /* 正常情况永远到不了这里 */
}
```

> `osKernelInitialize()` 的初始化与对象创建时序详见 [内核与线程第 1 章](CMSIS-RTOS2_内核与线程.md#1-内核控制-api)。

**CubeMX 生成的 freertos.c 骨架**：

```c
/* USER CODE BEGIN Includes */
/* USER CODE END Includes */

osThreadId_t defaultTaskHandle;
const osThreadAttr_t defaultTask_attributes = {
  .name = "defaultTask",
  .stack_size = 128 * 4,                        /* ★ 单位是字节！128 字 × 4 = 512 字节 */
  .priority = (osPriority_t) osPriorityNormal,  /* ★ 注意是强制转换成 osPriority_t */
};

void MX_FREERTOS_Init(void)
{
  /* USER CODE BEGIN Init */
  /* USER CODE END Init */

  defaultTaskHandle = osThreadNew(StartDefaultTask, NULL, &defaultTask_attributes);

  /* USER CODE BEGIN RTOS_THREADS */
  /* USER CODE END RTOS_THREADS */

  /* USER CODE BEGIN RTOS_QUEUES */
  /* USER CODE END RTOS_QUEUES */
}

/* USER CODE BEGIN Header_StartDefaultTask */
/**
  * @brief  Function implementing the defaultTask thread.
  */
/* USER CODE END Header_StartDefaultTask */
void StartDefaultTask(void *argument)
{
  /* USER CODE BEGIN 5 */
  for (;;)
  {
    osDelay(1);
  }
  /* USER CODE END 5 */
}
```

> **铁律**：所有代码只写在 `/* USER CODE BEGIN xxx */` 和 `/* USER CODE END xxx */` 之间。**这两个注释之外的内容在下次 CubeMX 重新生成代码时会被全部覆盖。**

### 0.3 命名与类型速查

**命名规律**：所有函数以 `os` 开头 + 对象名 + 动词，非常规整。

| 对象 | 前缀 | 句柄类型 | 创建函数 |
|---|---|---|---|
| 线程（任务） | `osThread` | `osThreadId_t` | `osThreadNew` |
| 软件定时器 | `osTimer` | `osTimerId_t` | `osTimerNew` |
| 事件标志 | `osEventFlags` | `osEventFlagsId_t` | `osEventFlagsNew` |
| 互斥量 | `osMutex` | `osMutexId_t` | `osMutexNew` |
| 信号量 | `osSemaphore` | `osSemaphoreId_t` | `osSemaphoreNew` |
| 消息队列 | `osMessageQueue` | `osMessageQueueId_t` | `osMessageQueueNew` |
| 内存池 | `osMemoryPool` | `osMemoryPoolId_t` | `osMemoryPoolNew` |
| 内核 | `osKernel` | — | — |

**类型速查**：

| 类型 | 含义 |
|---|---|
| `osStatus_t` | 几乎所有函数的统一返回值（枚举） |
| `osThreadId_t` / `osMutexId_t` / ... | 各种对象句柄（本质是 `void *`，`NULL` 表示无效） |
| `osThreadFunc_t` | 线程入口函数指针：`void (*)(void *argument)` |
| `osTimerFunc_t` | 定时器回调函数指针：`void (*)(void *argument)` |
| `osPriority_t` | 优先级枚举 |
| `osThreadState_t` | 线程状态枚举 |
| `osTimerType_t` | 定时器类型：`osTimerOnce` / `osTimerPeriodic` |
| `osVersion_t` | 版本号结构体（`osKernelGetInfo` 用） |

**CMSIS-RTOS2 的构造方式统一为"属性结构体"**，这是 v2 相对 v1 最大的改进：

```c
typedef struct {
  const char          *name;         /* 名字，调试用 */
  uint32_t             attr_bits;    /* 属性位（如 osThreadJoinable） */
  void                *cb_mem;       /* 控制块内存（NULL = 自动动态分配） */
  uint32_t             cb_size;
  void                *stack_mem;    /* 栈内存（仅线程有；NULL = 自动分配） */
  uint32_t             stack_size;   /* ★ 字节数 */
  osPriority_t         priority;     /* 优先级 */
  uint32_t             tz_module;    /* TrustZone 模块（一般填 0） */
  uint32_t             reserved;
} osThreadAttr_t;
```

**通用规律**：所有 `osXxxNew()` 的最后一个参数都是 `const osXxxAttr_t *attr`，**传 `NULL` 表示全部使用默认值**（默认走自动动态内存分配）。

### 0.4 返回值 osStatus_t

CMSIS-RTOS2 用统一的枚举做返回值，**不像原生 API 那样返回 `pdTRUE`/`pdFALSE`**：

| 值 | 含义 | 常见触发场景 |
|---|---|---|
| `osOK` | 成功 | — |
| `osError` | 未指明的错误 | 内核未启动、函数在此移植中不支持 |
| `osErrorTimeout` | 等待超时 | `osMutexAcquire` / `osMessageQueueGet` / `osSemaphoreAcquire` 超时 |
| `osErrorResource` | 资源不可用 | 同一线程重复 Acquire 同一个互斥量 |
| `osErrorParameter` | 参数错误 | 句柄为 `NULL`、`flags == 0`、数组越界等 |
| `osErrorNoMemory` | 内存不足 | `osThreadNew` / `osMessageQueueNew` 堆空间不够 |
| `osErrorISR` | **在中断中调用了不允许中断调用的函数** | 在 ISR 里调了 `osMutexAcquire`、`osThreadNew` 等 |
| `osErrorISRRecursive` | 同一 ISR 中重复调用 | 主要用于内核内部 |
| `osErrorValue` | 值超出范围 | 定时器周期为 0 等 |

**返回"数字"而不是 `osStatus_t` 的函数**（初学阶段容易看错）：

| 类型 | 函数示例 | 返回含义 |
|---|---|---|
| 创建函数 | `osThreadNew` `osMessageQueueNew` | 返回**句柄**，失败为 `NULL` |
| 计数类 | `osMessageQueueGetCount` `osThreadGetStackSpace` | 返回 `uint32_t` 数值 |
| 标志类 | `osEventFlagsSet` `osThreadFlagsWait` | 返回**标志位值**，bit31 置位表示出错（`osFlagsError`） |

### 0.5 时间与超时（重点：单位是 tick）

> ⚠️ **这是从"看网上教程"到"自己写代码"最容易翻车的一点。**

**所有 CMSIS-RTOS2 的时间参数单位都是"内核 tick"，不是毫秒。** 只不过 CubeMX 默认 `configTICK_RATE_HZ = 1000`，此时 1 tick = 1 ms，所以 `osDelay(500)` 看起来就像"500 毫秒"，让很多人误以为单位是毫秒。

```c
/* 你的工程若 configTICK_RATE_HZ = 1000（CubeMX 默认）→ osDelay(500) = 500 ms ✓ */
/* 你的工程若 configTICK_RATE_HZ = 100（改过）      → osDelay(500) = 5000 ms ✗ 慢 10 倍 */
```

**保险写法**：先确认节拍频率再写延时。

```c
uint32_t tick_freq = osKernelGetTickFreq();      /* 返回每秒 tick 数，默认 1000 */
/* 用 osKernelGetTickFreq() 换算，或干脆用宏 */
#define DELAY_MS(ms)  ((ms) * osKernelGetTickFreq() / 1000U)
osDelay(DELAY_MS(500));
```

**常量与语义**：

| 常量 / 值 | 含义 |
|---|---|
| `0` | 不等待，立即返回（无论资源是否可用） |
| `1` | 等到下一个 tick（实际等待 0 ~ 1 tick，可能非常短） |
| `n` | 最多等 n 个 tick（因为对齐 tick，实际等待时间为 (n-1) ~ n tick） |
| `osWaitForever` | 无限等待（= `0xFFFFFFFFU`） |

> **重要差异**：原生 FreeRTOS 的 `portMAX_DELAY` **只有在 `INCLUDE_vTaskSuspend = 1` 时才是"真·无限等待"**；而 CMSIS-RTOS2 的 `osWaitForever` 在适配层里也被翻译成 `portMAX_DELAY`，所以**同样受这个开关影响**。CubeMX 默认 `INCLUDE_vTaskSuspend = 1`，一般无需担心。

### 0.6 优先级（重点）

CMSIS-RTOS2 用**抽象优先级枚举**取代了原生 API 的裸数字：

| 枚举值 | 数值 | 含义 |
|---|---|---|
| `osPriorityNone` | 0 | 无优先级 |
| `osPriorityIdle` | 1 | 空闲级（最低） |
| `osPriorityLow` ~ `osPriorityLow7` | 8 ~ 15 | 低 |
| `osPriorityBelowNormal` ~ `..BelowNormal7` | 16 ~ 23 | 低于普通 |
| **`osPriorityNormal`** ~ `..Normal7` | **24 ~ 31** | 普通（**CubeMX 默认**） |
| `osPriorityAboveNormal` ~ `..AboveNormal7` | 32 ~ 39 | 高于普通 |
| `osPriorityHigh` ~ `osPriorityHigh7` | 40 ~ 47 | 高 |
| `osPriorityRealtime` ~ `..Realtime7` | 48 ~ 55 | 实时（最高） |
| `osPriorityISR` | 56 | 中断级（保留） |
| `osPriorityError` | 0x84 | 错误 |

**适配层的映射规则**（FreeRTOS 版 CMSIS-RTOS2 从 v11.0.1 起修正为）：

```
FreeRTOS 实际优先级 = (UBaseType_t)osPriority - 1
```

| 你写的 | 换算后 FreeRTOS 优先级 | 说明 |
|---|---|---|
| `osPriorityNormal` (24) | **23** | 数值越大越优先，和原生 FreeRTOS 方向一致 |
| `osPriorityHigh` (40) | 39 | |
| `osPriorityRealtime` (48) | 47 | 需 `configMAX_PRIORITIES` 足够大 |
| `osPriorityIdle` (1) | 0 | 和空闲任务同级 ⚠️ |

> ⚠️ **CubeMX 默认 `configMAX_PRIORITIES = 56`**，刚好容纳全部 CMSIS 优先级，改小它要慎重。
>
> **如果 `configMAX_PRIORITIES` 被改小**（例如改成 8），所有 ≥ 8 的优先级都会被 FreeRTOS 钳位到 `configMAX_PRIORITIES - 1 = 7`，结果是 **`osPriorityNormal` 和 `osPriorityRealtime` 变成同一个优先级，抢占关系彻底失效**。这是"任务不按预期执行"的隐蔽原因之一。

> ⚠️ **绝对不要把线程设为 `osPriorityIdle`（=1 → FreeRTOS 0）**：那是空闲任务的优先级，该线程几乎永远得不到 CPU 时间。

### 0.7 ISR 安全性一览（重点，与原生 API 最大差异）

**原生 FreeRTOS**：中断里必须用带 `FromISR` 后缀的函数，且必须手动调用 `portYIELD_FROM_ISR()`。

**CMSIS-RTOS2**：**没有 `FromISR` 后缀**。适配层会自己检测是否处于中断上下文，允许的自动走中断安全路径，不允许的直接返回 `osErrorISR`。

**✅ 可以在 ISR 中调用的完整白名单**（ARM 官方规范，务必记牢）：

| 分类 | 可在 ISR 中调用的函数 |
|---|---|
| 内核 | `osKernelGetInfo` `osKernelGetState` `osKernelGetTickCount` `osKernelGetTickFreq` `osKernelGetSysTimerCount` `osKernelGetSysTimerFreq` |
| 线程 | `osThreadGetName` `osThreadGetId` `osThreadFlagsSet` |
| 定时器 | `osTimerGetName` |
| 事件标志 | `osEventFlagsGetName` `osEventFlagsSet` `osEventFlagsClear` `osEventFlagsGet` `osEventFlagsWait`（**仅 timeout = 0**） |
| 互斥量 | `osMutexGetName`（**仅此一个**，互斥量的 Acquire/Release 严禁在 ISR 中用） |
| 信号量 | `osSemaphoreGetName` `osSemaphoreAcquire`（**仅 timeout = 0**）`osSemaphoreRelease` `osSemaphoreGetCount` |
| 内存池 | `osMemoryPoolGetName` `osMemoryPoolAlloc`（timeout = 0）`osMemoryPoolFree` `osMemoryPoolGetCapacity` `osMemoryPoolGetBlockSize` `osMemoryPoolGetCount` `osMemoryPoolGetSpace` |
| 消息队列 | `osMessageQueueGetName` `osMessageQueuePut` `osMessageQueueGet` `osMessageQueueGetCapacity` `osMessageQueueGetMsgSize` `osMessageQueueGetCount` `osMessageQueueGetSpace`（Put/Get 的 timeout 必须为 0） |

**❌ 其余函数（创建类、删除类、挂起恢复、`osDelay`、`osKernelStart` 等）在 ISR 中调用会返回 `osErrorISR`。**

> **好消息**：因为不用写 `portYIELD_FROM_ISR`，CMSIS-RTOS2 在中断里的代码比原生 API **更简洁**：
>
> ```c
> /* 原生 FreeRTOS 写法 */
> void EXTI0_IRQHandler(void) {
>     BaseType_t woken = pdFALSE;
>     xSemaphoreGiveFromISR(xSem, &woken);
>     portYIELD_FROM_ISR(woken);            /* 必须手动切换 */
> }
>
> /* CMSIS-RTOS2 写法 */
> void EXTI0_IRQHandler(void) {
>     osSemaphoreRelease(mySem);            /* 一行搞定，适配层自动处理任务切换 */
> }
> ```
>
> 注意：CMSIS-RTOS2 的中断入口**不需要 `osKernel*` 包裹**，但你的中断优先级数值必须 ≥ `configMAX_SYSCALL_INTERRUPT_PRIORITY`（CubeMX 默认 `configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY = 5`），否则会触发优先级断言。

### 0.8 CubeMX 默认配置参数

CubeMX 里 FreeRTOS 中间件的 `Parameter Settings` 页各项默认值（以 Cortex-M4 为例）：

| 参数 | CubeMX 默认值 | 说明 |
|---|---|---|
| `configTICK_RATE_HZ` | **1000** | 1 tick = 1 ms |
| `configMAX_PRIORITIES` | **56** | 与 CMSIS 优先级范围匹配 |
| `configMINIMAL_STACK_SIZE` | **128** | 单位：**字**（4 字节）= 512 字节 |
| `configTOTAL_HEAP_SIZE` | 因芯片而异（常见 3072 / 15360 / 65536） | 动态内存池总大小 |
| `configUSE_PREEMPTION` | 1 | 抢占式调度 |
| `configUSE_TIME_SLICING` | 1 | 同优先级时间片轮转 |
| `configUSE_MUTEXES` | 1 | |
| `configUSE_COUNTING_SEMAPHORES` | 1 | |
| `configUSE_TASK_NOTIFICATIONS` | 1 | |
| `configCHECK_FOR_STACK_OVERFLOW` | 0（**建议改 2**） | 栈溢出检测 |
| `configUSE_MALLOC_FAILED_HOOK` | 0（**建议改 1**） | 内存分配失败钩子 |
| `INCLUDE_vTaskSuspend` | 1 | 影响 `osWaitForever` 是否为真无限等待 |
| Heap 方案 | `heap_4` | 支持碎片合并，最通用 |
| 时基源 | SysTick | **启用 FreeRTOS 后 HAL 时基建议改为其他 TIM**（见 [常见坑第 5 项](CMSIS-RTOS2_API对照与常见坑.md#13-初学者最常踩的-12-个坑)） |

---

---

## 10. CubeMX 风格完整示例

下面这段代码可以直接放进 CubeMX 工程的 `freertos.c`，演示线程 + 队列 + 信号量 + 定时器 + 互斥量的组合用法：

```c
/* ===== freertos.c 中的用户代码段 ===== */

/* USER CODE BEGIN Includes */
#include <stdio.h>
#include <string.h>
/* USER CODE END Includes */

/* USER CODE BEGIN Variables */
osThreadId_t ledTaskHandle;
osThreadId_t logTaskHandle;
osThreadId_t cmdTaskHandle;

osMessageQueueId_t cmdQueueId;
osSemaphoreId_t    keySemId;
osMutexId_t        uartMutexId;
osTimerId_t        ledTimerId;

typedef struct { uint8_t cmd; uint16_t param; } CmdMsg_t;
/* USER CODE END Variables */

/* ---------- 线程 1：LED 定时闪烁（本质是定时器回调在工作） ---------- */
static void LedTimerCallback(void *argument)
{
    (void)argument;
    /* 定时器回调中不能阻塞，只做极短操作 */
    osThreadFlagsSet(ledTaskHandle, 0x01U);      /* 通知 LED 线程去翻转 */
}

static void LedTask(void *argument)
{
    (void)argument;
    for (;;)
    {
        /* 等标志位，等到就翻转 LED —— 无需轮询 */
        if ((osThreadFlagsWait(0x01U, osFlagsWaitAny, osWaitForever) & osFlagsError) == 0U)
        {
            HAL_GPIO_TogglePin(LED_GPIO_Port, LED_Pin);
        }
    }
}

/* ---------- 线程 2：按键事件处理（信号量同步） ---------- */
static void CmdTask(void *argument)
{
    CmdMsg_t cmd;
    for (;;)
    {
        if (osSemaphoreAcquire(keySemId, osWaitForever) == osOK)
        {
            /* 从队列取命令并执行 */
            if (osMessageQueueGet(cmdQueueId, &cmd, NULL, 0U) == osOK)
            {
                ExecuteCmd(&cmd);
            }
        }
    }
}

/* ---------- 线程 3：日志输出（互斥量保护串口） ---------- */
static void LogTask(void *argument)
{
    (void)argument;
    for (;;)
    {
        if (osMutexAcquire(uartMutexId, osWaitForever) == osOK)
        {
            printf("[LOG] tick=%lu\r\n", (unsigned long)osKernelGetTickCount());
            osMutexRelease(uartMutexId);
        }
        osDelay(2000);
    }
}

/* ---------- 中断：按键按下 → 发命令 + 释放信号量 ---------- */
void HAL_GPIO_EXTI_Callback(uint16_t GPIO_Pin)
{
    if (GPIO_Pin == KEY_Pin)
    {
        static CmdMsg_t cmd = { .cmd = 0x01, .param = 0 };
        /* 中断中 Put 的 timeout 必须为 0 */
        osMessageQueuePut(cmdQueueId, &cmd, 0U, 0U);
        /* 中断中安全，无需 FromISR，自动切换任务 */
        osSemaphoreRelease(keySemId);
    }
}

/* ---------- 初始化：在 CubeMX 生成的 MX_FREERTOS_Init 中补齐 ---------- */
void MX_FREERTOS_Init(void)
{
    /* USER CODE BEGIN Init */

    /* --- 1. 属性定义 --- */
    const osThreadAttr_t ledTask_attributes = {
        .name       = "ledTask",
        .stack_size = 256 * 4,                    /* ★ 字节：256 字 = 1024 字节 */
        .priority   = (osPriority_t) osPriorityNormal,
    };
    const osThreadAttr_t cmdTask_attributes = {
        .name       = "cmdTask",
        .stack_size = 256 * 4,
        .priority   = (osPriority_t) osPriorityNormal7,   /* 略高于普通 */
    };
    const osThreadAttr_t logTask_attributes = {
        .name       = "logTask",
        .stack_size = 512 * 4,                    /* printf 栈占用较大，给多点 */
        .priority   = (osPriority_t) osPriorityLow,
    };
    const osMutexAttr_t uartMutex_attributes = {
        .name      = "uartMutex",
        .attr_bits = osMutexPrioInherit,
    };

    /* --- 2. 创建内核对象（必须在 osKernelStart() 之前） --- */
    ledTaskHandle = osThreadNew(LedTask, NULL, &ledTask_attributes);
    cmdTaskHandle = osThreadNew(CmdTask, NULL, &cmdTask_attributes);
    logTaskHandle = osThreadNew(LogTask, NULL, &logTask_attributes);

    cmdQueueId  = osMessageQueueNew(8U, sizeof(CmdMsg_t), NULL);
    keySemId    = osSemaphoreNew(1U, 0U, NULL);        /* 二值信号量，初始 0 */
    uartMutexId = osMutexNew(&uartMutex_attributes);
    ledTimerId  = osTimerNew(LedTimerCallback, osTimerPeriodic, NULL, NULL);

    /* --- 3. 检查创建结果（CubeMX 生成代码不会帮你检查，自己加） --- */
    configASSERT(ledTaskHandle != NULL);
    configASSERT(cmdTaskHandle != NULL);
    configASSERT(logTaskHandle != NULL);
    configASSERT(cmdQueueId    != NULL);
    configASSERT(keySemId      != NULL);
    configASSERT(uartMutexId   != NULL);
    configASSERT(ledTimerId    != NULL);

    /* --- 4. 启动定时器 --- */
    osTimerStart(ledTimerId, 500U);                    /* 默认配置下 = 500 ms */

    /* USER CODE END Init */

    /* CubeMX 自动生成的默认任务创建代码（保留） */
    /* ... defaultTaskHandle = osThreadNew(StartDefaultTask, NULL, &defaultTask_attributes); ... */
}
```

---

---

## 14. 学习路线

| 阶段 | 目标 | 要掌握的 API | 练习 |
|---|---|---|---|
| **第 1 步** | 看懂 CubeMX 生成的代码骨架 | `osKernelInitialize` `osKernelStart` `osThreadNew` `osDelay` | 在 CubeMX 里建两个线程，分别以不同频率闪 LED |
| **第 2 步** | 会用队列传数据 | `osMessageQueueNew/Put/Get` | 串口接收中断 → 队列 → 处理线程 |
| **第 3 步** | 会用信号量做中断同步 | `osSemaphoreNew/Acquire/Release` | 按键中断唤醒线程打印 |
| **第 4 步** | 会保护共享资源 | `osMutexNew/Acquire/Release` | 多线程共享串口打印乱码 → 加互斥量修复 |
| **第 5 步** | 会用定时器 / 事件标志 / 线程标志 | `osTimerNew/Start` `osEventFlags*` `osThreadFlags*` | 周期采集 + 多条件触发上报 |
| **第 6 步** | 会观测与调优 | `osThreadGetStackSpace` `osKernelGetTickCount` + 原生 `vTaskList` | 打印各线程栈余量，优化栈与优先级 |
| **第 7 步** | 打通两套 API | 见 [API 对照第 11 章](CMSIS-RTOS2_API对照与常见坑.md#11-cmsis-rtos2--原生-freertos-对照总表) | 用原生 `uxTaskGetStackHighWaterMark`、`vTaskList`、`xPortGetMinimumEverFreeHeapSize` 做监控面板 |

**一条总原则**：先用**最简单**的机制解决问题。能用"一个线程 + 一个队列"搞定的事，就别上"信号量 + 事件标志 + 定时器"的组合。RTOS 的复杂度应该是被需求推出来的，不是一开始堆出来的。

---

---

## 附录：一句话记忆口诀

| 机制 | 一句话 |
|---|---|
| **CMSIS-RTOS2** | ARM 定义的标准接口层，底层还是 FreeRTOS，两套 API 可混用 |
| **时间单位** | 全部是 tick，不是毫秒；CubeMX 默认 1000 Hz 才恰好 1 tick = 1 ms |
| **`osThreadNew`** | 栈大小单位是**字节**（`128 * 4` = 512 字节） |
| **中断里** | 直接用 `osSemaphoreRelease` / `osThreadFlagsSet` / `osMessageQueuePut(…,0U)`，不需要 FromISR |
| **互斥量** | 中断里**绝对不能用**，创建后即可 Acquire |
| **信号量** | `osSemaphoreNew(1, 0, NULL)` 就是二值信号量，**创建后是空的** |
| **队列** | `osMessageQueuePut/Get`，值拷贝，`msg_prio` 参数被忽略 |
| **事件标志** | bit31 保留，默认返回后自动清位；`flags` 不能传 0 |
| **标志返回值** | `osEventFlagsSet/Wait` 返回的是**位值**不是 `osStatus_t`，bit31 置位表示出错 |
| **优先级** | `osPriorityNormal` = 24 → FreeRTOS 优先级 23；别设成 `osPriorityIdle` |
| **返回值** | 创建类返回**句柄**（失败 `NULL`），操作类返回 `osStatus_t` |
| **USER CODE** | 所有代码写在 `/* USER CODE BEGIN/END */` 之间，否则会被覆盖 |

---

> **参考依据**：ARM CMSIS-RTOS2 官方规范（arm-software.github.io/CMSIS_6）、CMSIS-FreeRTOS 版本修订记录、STM32CubeMX 生成代码模板。
> 本表以 **STM32CubeMX + FreeRTOS 10.3.x/10.5.x + CMSIS-RTOS2 适配层** 的通用行为整理；具体默认值（如 `configTOTAL_HEAP_SIZE`）因芯片系列与 CubeMX 版本不同而有差异，请以实际工程的 `FreeRTOSConfig.h` 和 `cmsis_os2.c` 为准。
