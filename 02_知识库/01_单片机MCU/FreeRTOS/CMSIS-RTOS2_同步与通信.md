---
类型: 知识
状态: 已完成
标签: [freertos, CMSIS-RTOS2, stm32, CubeMX]
创建: 2026-11-30
适用范围: 主题:FreeRTOS
文档角色: 知识
检索策略: 默认
最后核验: 未核验
---

# CMSIS-RTOS2 同步与通信：事件标志、互斥量、信号量、消息队列与内存池

> **适用范围**：STM32CubeMX 生成、Interface = CMSIS_V2 的 STM32 + FreeRTOS 工程；涵盖事件标志、互斥量、信号量、消息队列和内存池 API。

---

## 章节导航

- [5. 事件标志 API（osEventFlags）](#5-事件标志-apiosflags)
- [6. 互斥量 API](#6-互斥量-api)
- [7. 信号量 API](#7-信号量-api)
- [8. 消息队列 API](#8-消息队列-api)
- [9. 内存池 API](#9-内存池-api)

---

## 5. 事件标志 API（osEventFlags）

> 事件标志组 = 一组 32 位的标志（**bit31 保留**，实际可用 31 位），支持：
> - 一个线程**等多个条件的组合**（"全部满足"或"任一满足"）
> - **一个事件唤醒多个线程**（广播）
> - 中断里置位、多个线程各自等待不同的位组合

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osEventFlagsNew` | `osEventFlagsId_t osEventFlagsNew(const osEventFlagsAttr_t *attr)` | 创建事件标志组 | 属性（可 `NULL`） | 句柄 / `NULL` | 创建后所有位为 0。**ISR❌** |
| `osEventFlagsSet` | `uint32_t osEventFlagsSet(osEventFlagsId_t ef_id, uint32_t flags)` | 置位（可一次置多位） | ②要置的位掩码 | 置位后的事件组完整值 | ⭐ **ISR✅！中断里可安全调用** |
| `osEventFlagsClear` | `uint32_t osEventFlagsClear(osEventFlagsId_t ef_id, uint32_t flags)` | 清位 | ②要清的位掩码 | 清除**前**的值 | **ISR✅** |
| `osEventFlagsGet` | `uint32_t osEventFlagsGet(osEventFlagsId_t ef_id)` | 读取当前值 | 句柄 | 当前完整标志值 | **ISR✅** |
| `osEventFlagsWait` | `uint32_t osEventFlagsWait(osEventFlagsId_t ef_id, uint32_t flags, uint32_t options, uint32_t timeout)` | 等待标志位 | ①句柄 ②关心的位 ③选项（见下） ④超时 tick | 满足时的标志值 / `osFlagsErrorTimeout` | **ISR✅ 但仅当 timeout = 0**。非 0 超时在 ISR 中会返回 `osFlagsErrorParameter` |
| `osEventFlagsDelete` | `osStatus_t osEventFlagsDelete(osEventFlagsId_t ef_id)` | 删除事件标志组 | 句柄 | `osOK` / `osErrorParameter` | **ISR❌**。会唤醒所有等待者 |

**`options` 常量**：

| 常量 | 值 | 含义 |
|---|---|---|
| `osFlagsWaitAny` | 0x00000000 | 任一位置位即返回（默认） |
| `osFlagsWaitAll` | 0x00000001 | 全部指定位置位才返回 |
| `osFlagsNoClear` | 0x00000002 | 返回后**不清除**标志位 |

> ⚠️ **两个高频错误**：
> 1. `flags` 参数**不能为 0** → 返回 `osFlagsErrorParameter`。
> 2. 默认行为是"返回后自动清除"这些位。如果你希望标志保持，必须加 `osFlagsNoClear`。

**典型用法**：

```c
#define FLAG_WIFI_READY    (1UL << 0)
#define FLAG_SERVER_READY  (1UL << 1)

osEventFlagsId_t netFlagsId;

/* 线程：等"WiFi 就绪 且 服务器就绪" */
static void UploadTask(void *argument)
{
    for (;;)
    {
        uint32_t flags = osEventFlagsWait(netFlagsId,
                                          FLAG_WIFI_READY | FLAG_SERVER_READY,
                                          osFlagsWaitAll,      /* 全部满足 */
                                          osWaitForever);      /* 一直等 */
        if ((flags & osFlagsError) == 0)      /* ⚠️ 必须检查 bit31 判断是否出错 */
        {
            UploadData();
        }
    }
}

/* 中断里置位：CMSIS-RTOS2 直接调用即可，不需要 FromISR */
void WIFI_IRQHandler(void)
{
    osEventFlagsSet(netFlagsId, FLAG_WIFI_READY);
}
```

---

---

## 6. 互斥量 API

> 互斥量用于**保护共享资源**（串口、I2C/SPI 总线、全局变量、文件）。它比普通信号量多了**优先级继承**，可缓解优先级翻转。
> ⚠️ **互斥量绝不能在中断中使用**（Acquire/Release 都不行）。

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osMutexNew` | `osMutexId_t osMutexNew(const osMutexAttr_t *attr)` | 创建互斥量 | 属性（可 `NULL`） | 句柄 / `NULL` | **创建后即可 Acquire**（这点和信号量不同）。属性位见下表 |
| `osMutexAcquire` | `osStatus_t osMutexAcquire(osMutexId_t mutex_id, uint32_t timeout)` | 获取互斥量（上锁） | ①句柄 ②等待超时 tick | `osOK` / `osErrorTimeout` / `osErrorResource` / `osErrorISR` | **ISR❌**。`osWaitForever` = 一直等 |
| `osMutexRelease` | `osStatus_t osMutexRelease(osMutexId_t mutex_id)` | 释放互斥量（解锁） | 句柄 | `osOK` / `osErrorResource` / `osErrorParameter` | **ISR❌**。必须由**持有者线程**释放 |
| `osMutexGetOwner` | `osThreadId_t osMutexGetOwner(osMutexId_t mutex_id)` | 查询当前持有者 | 句柄 | 线程句柄 / `NULL` | 排查死锁很有用 |
| `osMutexGetName` | `const char *osMutexGetName(osMutexId_t mutex_id)` | 获取名字 | 句柄 | 名字 | **ISR✅**（互斥量中唯一允许在 ISR 调用的） |
| `osMutexDelete` | `osStatus_t osMutexDelete(osMutexId_t mutex_id)` | 删除互斥量 | 句柄 | `osOK` / `osErrorParameter` | **ISR❌**。⚠️ 被线程持有时删除会导致未定义行为 |

**`osMutexAttr_t.attr_bits` 可用属性**：

| 属性 | 含义 | 说明 |
|---|---|---|
| `osMutexRecursive` | 递归互斥量 | 同一线程可重复 Acquire 多次，**Acquire 几次就要 Release 几次** |
| `osMutexPrioInherit` | 优先级继承 | CubeMX 生成代码默认带上（Native FreeRTOS 互斥量天然支持） |
| `osMutexRobust` | 健壮互斥量 | ⚠️ **FreeRTOS 移植不支持**，加了也不生效 |

**典型用法**：

```c
osMutexId_t uartMutexId;
const osMutexAttr_t uartMutex_attr = {
    .name = "uartMutex",
    .attr_bits = osMutexPrioInherit,        /* 优先级继承 */
    .cb_mem = NULL,
    .cb_size = 0U,
};

static void LogTask(void *argument)
{
    for (;;)
    {
        /* 最多等 100 tick，等不到就放弃本次，避免死等 */
        if (osMutexAcquire(uartMutexId, 100U) == osOK)
        {
            printf("Task running...\r\n");     /* 临界资源 */
            osMutexRelease(uartMutexId);       /* 必须成对释放 */
        }
        osDelay(500);
    }
}

void MX_FREERTOS_Init(void)
{
    /* USER CODE BEGIN RTOS_MUTEX */
    uartMutexId = osMutexNew(&uartMutex_attr);
    configASSERT(uartMutexId != NULL);
    /* USER CODE END RTOS_MUTEX */
}
```

> **🔴 死锁预防**：多个互斥量时，约定**全局统一的加锁顺序**，所有线程都按同一顺序拿锁。反向加锁必然死锁。

---

---

## 7. 信号量 API

> CMSIS-RTOS2 **只用 `osSemaphoreNew` 一个函数**同时覆盖二值信号量和计数信号量，靠参数区分：
> - `osSemaphoreNew(1, 0, NULL)` → **二值信号量**（初始为 0）
> - `osSemaphoreNew(N, M, NULL)` → **计数信号量**（最大 N，初始 M）

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osSemaphoreNew` | `osSemaphoreId_t osSemaphoreNew(uint32_t max_count, uint32_t initial_count, const osSemaphoreAttr_t *attr)` | 创建信号量 | ①最大计数 ②初始计数 ③属性（可 `NULL`） | 句柄 / `NULL` | ⚠️ `initial_count` 必须 ≤ `max_count`，且 `max_count` 不能为 0 |
| `osSemaphoreAcquire` | `osStatus_t osSemaphoreAcquire(osSemaphoreId_t semaphore_id, uint32_t timeout)` | 获取信号量（计数 −1） | ①句柄 ②超时 tick | `osOK` / `osErrorTimeout` / `osErrorResource` | ⭐ **ISR✅ 但仅当 timeout = 0** |
| `osSemaphoreRelease` | `osStatus_t osSemaphoreRelease(osSemaphoreId_t semaphore_id)` | 释放信号量（计数 +1） | 句柄 | `osOK` / `osErrorResource`（已满） | ⭐ **ISR✅**。**中断通知任务最常用的函数** |
| `osSemaphoreGetCount` | `uint32_t osSemaphoreGetCount(osSemaphoreId_t semaphore_id)` | 查询当前计数 | 句柄 | 当前计数 | **ISR✅** |
| `osSemaphoreGetName` | `const char *osSemaphoreGetName(osSemaphoreId_t semaphore_id)` | 获取名字 | 句柄 | 名字 | **ISR✅** |
| `osSemaphoreDelete` | `osStatus_t osSemaphoreDelete(osSemaphoreId_t semaphore_id)` | 删除信号量 | 句柄 | `osOK` / `osErrorParameter` | **ISR❌**。也可用于删除互斥量 |

> ⚠️ **二值信号量创建后是"空的"（计数 = 0）**。这和互斥量相反，是最容易踩的坑之一。
> 如果希望任务第一次就能立刻拿到，创建后需要先 `osSemaphoreRelease()` 一次。

**典型用法**：

```c
osSemaphoreId_t keySemId;

/* 中断通知线程：一行搞定，无需 FromISR，无需手动切换任务 */
void EXTI0_IRQHandler(void)
{
    HAL_GPIO_EXTI_IRQHandler(KEY_Pin);       /* 内部清中断标志 */
    osSemaphoreRelease(keySemId);            /* 计数 +1，自动唤醒等待线程 */
}

/* 等待线程 */
static void KeyTask(void *argument)
{
    for (;;)
    {
        if (osSemaphoreAcquire(keySemId, osWaitForever) == osOK)
        {
            HandleKeyPress();
        }
    }
}

void MX_FREERTOS_Init(void)
{
    /* USER CODE BEGIN RTOS_SEMAPHORES */
    keySemId = osSemaphoreNew(1, 0, NULL);   /* 最大 1、初始 0 = 二值信号量 */
    configASSERT(keySemId != NULL);
    /* USER CODE END RTOS_SEMAPHORES */
}
```

**二值 / 计数 / 互斥量 三者的选择**：

| 需求 | 用哪个 | 创建方式 |
|---|---|---|
| 中断 → 线程单次同步 | 二值信号量 | `osSemaphoreNew(1, 0, NULL)` |
| 统计事件次数（多次累加） | 计数信号量 | `osSemaphoreNew(max, 0, NULL)` |
| 保护共享资源 | 互斥量 | `osMutexNew(&attr)` |
| **只需要唤醒一个固定线程** | 线程标志（更快更省） | `osThreadFlagsSet` + `osThreadFlagsWait` |

---

---

## 8. 消息队列 API

> 队列用于**线程间传递数据**，采用**值拷贝**（元素被复制进队列，而不是传指针），因此元素大小与队列长度都要在创建时确定。

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osMessageQueueNew` | `osMessageQueueId_t osMessageQueueNew(uint32_t msg_count, uint32_t msg_size, const osMessageQueueAttr_t *attr)` | 创建消息队列 | ①最大消息条数 ②单条消息**字节数** ③属性（可 `NULL`） | 句柄 / `NULL` | **ISR❌**。失败一般是 `configTOTAL_HEAP_SIZE` 不够 |
| `osMessageQueuePut` | `osStatus_t osMessageQueuePut(osMessageQueueId_t mq_id, const void *msg_ptr, uint8_t msg_prio, uint32_t timeout)` | 往队尾发送消息 | ①句柄 ②数据地址（会**拷贝**） ③消息优先级（⚠️ FreeRTOS 移植**忽略此参数**） ④队满时最多等多久 | `osOK` / `osErrorTimeout` / `osErrorResource`（满） | ⭐ **ISR✅ 但仅当 timeout = 0** |
| `osMessageQueueGet` | `osStatus_t osMessageQueueGet(osMessageQueueId_t mq_id, void *msg_ptr, uint8_t *msg_prio, uint32_t timeout)` | 从队头取出消息 | ①句柄 ②接收缓冲区地址 ③消息优先级输出（一般传 `NULL`） ④队空时最多等多久 | `osOK` / `osErrorTimeout` / `osErrorResource`（空） | ⭐ **ISR✅ 但仅当 timeout = 0** |
| `osMessageQueueGetCapacity` | `uint32_t osMessageQueueGetCapacity(osMessageQueueId_t mq_id)` | 队列最大条数 | 句柄 | 容量 | **ISR✅** |
| `osMessageQueueGetMsgSize` | `uint32_t osMessageQueueGetMsgSize(osMessageQueueId_t mq_id)` | 单条消息大小 | 句柄 | 字节数 | **ISR✅** |
| `osMessageQueueGetCount` | `uint32_t osMessageQueueGetCount(osMessageQueueId_t mq_id)` | 当前已排队的消息数 | 句柄 | 条数 | **ISR✅** |
| `osMessageQueueGetSpace` | `uint32_t osMessageQueueGetSpace(osMessageQueueId_t mq_id)` | 剩余空位 | 句柄 | 空位数 | **ISR✅** |
| `osMessageQueueReset` | `osStatus_t osMessageQueueReset(osMessageQueueId_t mq_id)` | 清空队列 | 句柄 | `osOK` | **ISR❌**。只清数据，不删除队列 |
| `osMessageQueueDelete` | `osStatus_t osMessageQueueDelete(osMessageQueueId_t mq_id)` | 删除队列 | 句柄 | `osOK` / `osErrorParameter` | **ISR❌** |
| `osMessageQueueGetName` | `const char *osMessageQueueGetName(osMessageQueueId_t mq_id)` | 获取名字 | 句柄 | 名字 | **ISR✅** |

> ⚠️ **`msg_prio` 参数说明**：CMSIS-RTOS2 规范里允许"按优先级入队"，但**FreeRTOS 移植的底层 `xQueueSend` 是纯 FIFO，该参数被直接忽略**。别指望它实现插队。

**典型用法**：

```c
osMessageQueueId_t sensorQueueId;

typedef struct {
    uint8_t  id;
    int16_t  value;
} SensorMsg_t;

/* 生产者线程 */
static void SensorTask(void *argument)
{
    SensorMsg_t msg;
    for (;;)
    {
        msg.id    = 1;
        msg.value = ReadSensor();
        /* 队列满时最多等 100 tick，等不到就丢弃本帧 */
        osMessageQueuePut(sensorQueueId, &msg, 0U, 100U);
        osDelay(20);
    }
}

/* 消费者线程 */
static void ProcessTask(void *argument)
{
    SensorMsg_t msg;
    for (;;)
    {
        /* 一直等到有数据（阻塞不消耗 CPU） */
        if (osMessageQueueGet(sensorQueueId, &msg, NULL, osWaitForever) == osOK)
        {
            Process(msg);
        }
    }
}

/* 中断中发送：timeout 必须为 0 */
void ADC_IRQHandler(void)
{
    SensorMsg_t msg = { .id = 0, .value = AdcValue };
    osMessageQueuePut(sensorQueueId, &msg, 0U, 0U);
}

void MX_FREERTOS_Init(void)
{
    /* USER CODE BEGIN RTOS_QUEUES */
    sensorQueueId = osMessageQueueNew(10U, sizeof(SensorMsg_t), NULL);
    configASSERT(sensorQueueId != NULL);
    /* USER CODE END RTOS_QUEUES */
}
```

---

---

## 9. 内存池 API

> 内存池用于**按固定块大小动态分配/释放内存**，避免堆碎片。但要注意：
> ⚠️ **在 CMSIS-FreeRTOS 适配层中，内存池是用 FreeRTOS 队列实现的**（每个块当作一个队列元素），因此实际内存占用**明显高于** `block_count × block_size`，且效率不高。初学者一般用不到，**了解即可**。

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osMemoryPoolNew` | `osMemoryPoolId_t osMemoryPoolNew(uint32_t block_count, uint32_t block_size, const osMemoryPoolAttr_t *attr)` | 创建内存池 | ①块数量 ②每块字节数 ③属性 | 句柄 / `NULL` | **ISR❌**。⚠️ FreeRTOS 移植下不支持 `cb_mem` 自定义控制块 |
| `osMemoryPoolAlloc` | `void *osMemoryPoolAlloc(osMemoryPoolId_t mp_id, uint32_t timeout)` | 申请一块内存 | ①句柄 ②超时 tick | 指针 / `NULL`（超时或无块） | **ISR✅ 但仅当 timeout = 0** |
| `osMemoryPoolFree` | `osStatus_t osMemoryPoolFree(osMemoryPoolId_t mp_id, void *block)` | 归还内存块 | ①句柄 ②指针 | `osOK` / `osErrorParameter` | **ISR✅** |
| `osMemoryPoolGetCapacity` | `uint32_t osMemoryPoolGetCapacity(osMemoryPoolId_t mp_id)` | 块总数 | 句柄 | 数量 | **ISR✅** |
| `osMemoryPoolGetBlockSize` | `uint32_t osMemoryPoolGetBlockSize(osMemoryPoolId_t mp_id)` | 每块大小 | 句柄 | 字节数 | **ISR✅** |
| `osMemoryPoolGetCount` | `uint32_t osMemoryPoolGetCount(osMemoryPoolId_t mp_id)` | 已用块数 | 句柄 | 数量 | **ISR✅** |
| `osMemoryPoolGetSpace` | `uint32_t osMemoryPoolGetSpace(osMemoryPoolId_t mp_id)` | 剩余可用块数 | 句柄 | 数量 | **ISR✅** |
| `osMemoryPoolDelete` | `osStatus_t osMemoryPoolDelete(osMemoryPoolId_t mp_id)` | 删除内存池 | 句柄 | `osOK` / `osErrorParameter` | **ISR❌** |
| `osMemoryPoolGetName` | `const char *osMemoryPoolGetName(osMemoryPoolId_t mp_id)` | 获取名字 | 句柄 | 名字 | **ISR✅** |

> 💡 **更实用的替代方案**：CubeMX 工程里直接用 FreeRTOS 原生 `pvPortMalloc()` / `vPortFree()`（`heap_4`，支持碎片合并），或直接定义静态数组 + 队列传指针。

---
