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

# CMSIS-RTOS2 内核、线程、延时与软件定时器

> **适用范围**：STM32CubeMX 生成、Interface = CMSIS_V2 的 STM32 + FreeRTOS 工程；涵盖内核控制、线程管理、延时和软件定时器 API。

---

## 章节导航

- [1. 内核控制 API](#1-内核控制-api)
- [2. 线程（任务）管理 API](#2-线程任务管理-api)
- [3. 延时 API](#3-延时-api)
- [4. 软件定时器 API](#4-软件定时器-api)

---

## 1. 内核控制 API

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osKernelInitialize` | `osStatus_t osKernelInitialize(void)` | 初始化内核 | 无 | `osOK` / `osError` | CubeMX 已在 main.c 调好，一般不用自己写。**必须在任何创建函数之前调用** |
| `osKernelStart` | `osStatus_t osKernelStart(void)` | 启动调度器 | 无 | `osOK` / `osError` | **必须最后调用**，调用后 main() 不再返回 |
| `osKernelGetState` | `osKernelState_t osKernelGetState(void)` | 查询内核状态 | 无 | `osKernelInactive` / `osKernelReady` / `osKernelRunning` / `osKernelLocked` / `osKernelSuspended` / `osKernelError` | **ISR✅** |
| `osKernelGetTickCount` | `uint32_t osKernelGetTickCount(void)` | 当前节拍计数 | 无 | tick 数 | **ISR✅**。相当于系统"开机毫秒数"（默认配置下） |
| `osKernelGetTickFreq` | `uint32_t osKernelGetTickFreq(void)` | 每秒多少个 tick | 无 | 通常 1000 | **ISR✅**。写延时前先用它确认单位 |
| `osKernelGetSysTimerCount` | `uint32_t osKernelGetSysTimerCount(void)` | 读取底层硬件计数器 | 无 | 计数值 | **ISR✅**。比 tick 更精细，用于高精度计时 |
| `osKernelGetSysTimerFreq` | `uint32_t osKernelGetSysTimerFreq(void)` | 底层计数器频率 | 无 | Hz | **ISR✅** |
| `osKernelGetInfo` | `osStatus_t osKernelGetInfo(osVersion_t *version, char *id_buf, uint32_t id_size)` | 获取内核版本与标识 | ①版本结构体（可 NULL） ②名称缓冲区 ③缓冲区大小 | `osOK` / `osErrorParameter` | **ISR✅**。打印 `"FreeRTOS Vxx"` 用 |
| `osKernelLock` | `int32_t osKernelLock(void)` | 锁定调度器（不关中断） | 无 | 新的锁定计数（≥0）或负错误码 | 保护"多步共享数据操作"，比临界区轻量 |
| `osKernelUnlock` | `int32_t osKernelUnlock(void)` | 解锁调度器 | 无 | 解锁后计数 | 与 `osKernelLock` 成对 |
| `osKernelRestoreLock` | `int32_t osKernelRestoreLock(int32_t lock)` | 恢复到指定锁定状态 | 目标计数 | 之前的状态 | 嵌套锁定场景用 |
| `osKernelSuspend` | `osStatus_t osKernelSuspend(void)` | 挂起内核（低功耗） | 无 | **在 FreeRTOS 移植下返回 `osError`（不支持）** | ⚠️ 常见困惑点：CubeMX 的 FreeRTOS 版**未实现**，别去用它做低功耗 |
| `osKernelResume` | `uint32_t osKernelResume(uint32_t sleep_ticks)` | 恢复内核 | 睡眠 tick | **未实现** | 同上。低功耗请用 `vApplicationIdleHook()` + `__WFI()` |

---

---

## 2. 线程（任务）管理 API

> CMSIS-RTOS2 把 FreeRTOS 的"任务"叫"线程"（Thread）。**线程函数绝对不能 return**。

### 2.1 创建与身份

| 函数                      | 原型                                                                                          | 功能             | 参数说明                                                         | 返回值                                                                                                                   | 要点                                                                           |
| ----------------------- | ------------------------------------------------------------------------------------------- | -------------- | ------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| `osThreadNew`           | `osThreadId_t osThreadNew(osThreadFunc_t func, void *argument, const osThreadAttr_t *attr)` | **创建线程**       | ①线程函数 `void f(void *arg)` ②传给它的参数 ③属性结构体（**可传 `NULL` 用默认值**） | 句柄 / `NULL`（失败）                                                                                                       | **最重要**。属性里 `stack_size` 单位是**字节**；失败一般是 `configTOTAL_HEAP_SIZE` 不够。**ISR❌** |
| `osThreadGetId`         | `osThreadId_t osThreadGetId(void)`                                                          | 获取当前线程句柄       | 无                                                            | 当前线程句柄                                                                                                                | **ISR✅**。若在中断里调用返回 `NULL`                                                    |
| `osThreadGetName`       | `const char *osThreadGetName(osThreadId_t thread_id)`                                       | 获取线程名          | 线程句柄                                                         | 名字字符串                                                                                                                 | **ISR✅**。日志打印用                                                               |
| `osThreadGetState`      | `osThreadState_t osThreadGetState(osThreadId_t thread_id)`                                  | 查询线程状态         | 线程句柄                                                         | `osThreadInactive` / `osThreadReady` / `osThreadRunning` / `osThreadBlocked` / `osThreadTerminated` / `osThreadError` | 调试利器                                                                         |
| `osThreadGetCount`      | `uint32_t osThreadGetCount(void)`                                                           | 线程总数           | 无                                                            | 数量                                                                                                                    |                                                                              |
| `osThreadEnumerate`     | `uint32_t osThreadEnumerate(osThreadId_t *thread_array, uint32_t array_items)`              | 枚举所有线程句柄       | ①句柄数组 ②数组容量                                                  | 实际写入个数                                                                                                                | 自己做"任务监控面板"时用                                                                |
| `osThreadGetStackSize`  | `uint32_t osThreadGetStackSize(osThreadId_t thread_id)`                                     | 线程栈总大小         | 线程句柄                                                         | **字节数**                                                                                                               |                                                                              |
| `osThreadGetStackSpace` | `uint32_t osThreadGetStackSpace(osThreadId_t thread_id)`                                    | 线程栈**历史最小剩余量** | 线程句柄                                                         | **字节数**                                                                                                               | 🔑 **调栈大小必备**。返回个位数 → 快溢出了，必须加大                                              |

### 2.2 删除 / 挂起 / 恢复 / 让出

| 函数                  | 原型                                                     | 功能                 | 参数说明 | 返回值                         | 要点                                                                                                          |
| ------------------- | ------------------------------------------------------ | ------------------ | ---- | --------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `osThreadTerminate` | `osStatus_t osThreadTerminate(osThreadId_t thread_id)` | 终止线程并释放资源          | 线程句柄 | `osOK` / `osErrorParameter` | **ISR❌**。传自己的句柄 = 自杀。⚠️ 用 `osThreadNew` 创建（detached）的线程终止后其资源由空闲任务回收                                        |
| `osThreadExit`      | `__NO_RETURN void osThreadExit(void)`                  | 线程主动退出             | 无    | 不返回                         | 线程函数末尾想结束时的正确姿势（**不要用 `return`，更不要用 `osThreadTerminate(osThreadGetId())`**）                                 |
| `osThreadSuspend`   | `osStatus_t osThreadSuspend(osThreadId_t thread_id)`   | 挂起线程（无限期不参与调度）     | 线程句柄 | `osOK` / `osErrorParameter` | **ISR❌**。挂起 ≠ 删除，内存仍占用；慎用（容易造成资源悬挂）                                                                         |
| `osThreadResume`    | `osStatus_t osThreadResume(osThreadId_t thread_id)`    | 恢复被挂起的线程           | 线程句柄 | `osOK` / `osErrorParameter` | **ISR❌**。⚠️ CMSIS-RTOS2 **没有** `osThreadResumeFromISR`，中断里想唤醒线程请用 `osThreadFlagsSet` 或 `osSemaphoreRelease` |
| `osThreadYield`     | `osStatus_t osThreadYield(void)`                       | 主动让出 CPU           | 无    | `osOK` / `osError`          | **ISR❌**。同优先级线程轮转                                                                                           |
| `osThreadDetach`    | `osStatus_t osThreadDetach(osThreadId_t thread_id)`    | 把线程设为"分离态"（资源自动回收） | 线程句柄 | `osOK` / `osErrorParameter` | `osThreadNew` 默认就是 detached，一般不需要手动调用                                                                       |
| `osThreadJoin`      | `osStatus_t osThreadJoin(osThreadId_t thread_id)`      | 等待线程结束并回收其资源       | 线程句柄 | `osOK` / `osErrorParameter` | 需线程创建时 `attr_bits` 含 `osThreadJoinable`                                                                     |

### 2.3 优先级

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osThreadSetPriority` | `osStatus_t osThreadSetPriority(osThreadId_t thread_id, osPriority_t priority)` | 修改线程优先级 | ①句柄（`osThreadGetId()` 可改自己） ②新优先级 | `osOK` / `osErrorParameter` | **ISR❌**。⚠️ 只能传 CMSIS 枚举，别把原生数字混进来 |
| `osThreadGetPriority` | `osPriority_t osThreadGetPriority(osThreadId_t thread_id)` | 读优先级 | 线程句柄 | `osPriority_t` 枚举 | 返回的是**枚举**，不是 FreeRTOS 裸数字 |

### 2.4 线程标志 osThreadFlags（"轻量级信号量"）

> 每线程自带 32 个标志位，**只能被设置给"某一个具体线程"**（一对一），本质就是 FreeRTOS 的**任务通知**。速度快、RAM 省，用于"中断 → 单个线程"的唤醒。

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osThreadFlagsSet` | `uint32_t osThreadFlagsSet(osThreadId_t thread_id, uint32_t flags)` | **给指定线程**置标志位 | ①目标线程句柄 ②标志位掩码 | 置位后的完整标志值 | ⭐ **ISR✅！中断里可安全调用**。这是 CMSIS-RTOS2 里中断唤醒线程最推荐的方式 |
| `osThreadFlagsClear` | `uint32_t osThreadFlagsClear(uint32_t flags)` | 清除**当前线程**的标志位 | 标志掩码 | 清除前的值 | **ISR❌**。注意：只能操作自己 |
| `osThreadFlagsGet` | `uint32_t osThreadFlagsGet(void)` | 读取**当前线程**的标志位 | 无 | 当前标志值 | **ISR❌** |
| `osThreadFlagsWait` | `uint32_t osThreadFlagsWait(uint32_t flags, uint32_t options, uint32_t timeout)` | 等待（并消费）标志位 | ①关心的位 ②选项 ③超时 tick | 满足时的标志值 / `osFlagsErrorTimeout` 等 | **ISR❌**。超时返回 `osFlagsErrorTimeout`（bit31 置位） |

**`osThreadFlagsWait` 的 options**：

| 常量 | 值 | 含义 |
|---|---|---|
| `osFlagsWaitAny` | 0x00000000 | 任一位置位即返回（默认） |
| `osFlagsWaitAll` | 0x00000001 | 全部指定位置位才返回 |
| `osFlagsNoClear` | 0x00000002 | 返回后不自动清除标志位 |

> ⚠️ **bit31 保留**：不要用 `0x80000000` 作为标志位，它被用作错误指示（`osFlagsError`）。

---

---

## 3. 延时 API

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osDelay` | `osStatus_t osDelay(uint32_t ticks)` | **相对延时**（从调用时刻开始算） | 延时 tick 数（默认配置下 = 毫秒） | `osOK` / `osErrorISR` | 延时期间线程处于**阻塞态，不消耗 CPU**。**ISR❌** |
| `osDelayUntil` | `osStatus_t osDelayUntil(uint32_t ticks)` | **绝对延时**到指定 tick 时刻 | **目标时刻的绝对 tick 值**（不是延时时长！） | `osOK` / `osErrorISR` | ⭐ **周期性任务必用**，可避免 `osDelay` 造成的周期漂移 |

**`osDelay` 与 `osDelayUntil` 的区别（重点）**：

```c
/* ✗ osDelay：周期会漂移
   假设任务体执行 3 ms，osDelay(10) 后实际周期是 13 ms，误差不断累积 */
void Task_Bad(void *argument)
{
    for (;;)
    {
        Work();            /* 耗时 3 ms */
        osDelay(10);       /* 实际周期 ≈ 13 ms，且随 Work() 耗时变化 */
    }
}

/* ✓ osDelayUntil：周期固定
   传的是"下一个应该醒来的绝对时刻"，任务体耗时波动不影响周期 */
void Task_Good(void *argument)
{
    uint32_t tick = osKernelGetTickCount();      /* 必须先取一次当前时刻 */
    for (;;)
    {
        Work();                                   /* 耗时变化无所谓 */
        tick += 10;                               /* 下一个目标时刻 */
        osDelayUntil(tick);                       /* 睡到那个绝对时刻 */
    }
}
```

> **与 HAL_Delay 的区别**（初学高频疑问）：
> `osDelay()` 会**让出 CPU**，其他线程照常运行，系统保持实时性；
> `HAL_Delay()` 是**忙等**（轮询 SysTick 计数），在这期间**整个 CPU 都被它占着**，所有同/低优先级线程全部卡死。**RTOS 工程里禁止在任务中使用 `HAL_Delay`。**

---

---

## 4. 软件定时器 API

> CMSIS-RTOS2 的定时器由 FreeRTOS 的**定时器服务任务**统一管理，回调函数在**该任务的上下文**中执行，因此：
> ① **回调里绝对不能阻塞**（不能 `osDelay`、不能带超时地等信号量）；
> ② 需要 `configUSE_TIMERS = 1`（CubeMX 勾选 Timers 后自动配置）；
> ③ 定时器需要在 `osKernelStart()` 之前创建。

| 函数 | 原型 | 功能 | 参数说明 | 返回值 | 要点 |
|---|---|---|---|---|---|
| `osTimerNew` | `osTimerId_t osTimerNew(osTimerFunc_t func, osTimerType_t type, void *argument, const osTimerAttr_t *attr)` | 创建软件定时器 | ①回调函数 `void f(void *arg)` ②`osTimerOnce` / `osTimerPeriodic` ③传给回调的参数 ④属性（可 `NULL`） | 句柄 / `NULL` | 创建后**处于停止状态**，需要 `osTimerStart` |
| `osTimerStart` | `osStatus_t osTimerStart(osTimerId_t timer_id, uint32_t ticks)` | 启动 / 重新启动定时器 | ①句柄 ②周期（**tick 数，不能为 0**） | `osOK` / `osErrorParameter` / `osErrorResource` | **ISR❌**。重复调用 = 重新计时。周期传 0 会返回 `osErrorParameter` |
| `osTimerStop` | `osStatus_t osTimerStop(osTimerId_t timer_id)` | 停止定时器 | 句柄 | `osOK` / `osErrorResource` | **ISR❌**。单次定时器到期后自动停止 |
| `osTimerIsRunning` | `uint32_t osTimerIsRunning(osTimerId_t timer_id)` | 定时器是否在运行 | 句柄 | 1 = 运行中，0 = 停止 | **ISR❌** |
| `osTimerDelete` | `osStatus_t osTimerDelete(osTimerId_t timer_id)` | 删除定时器 | 句柄 | `osOK` / `osErrorParameter` | **ISR❌** |
| `osTimerGetName` | `const char *osTimerGetName(osTimerId_t timer_id)` | 获取定时器名 | 句柄 | 名字 | **ISR✅**（唯一可在 ISR 用的定时器函数） |

> ⚠️ **CMSIS-RTOS2 没有定时器的 ISR 版本函数**。中断里想启动/停止定时器，请改用 `osThreadFlagsSet()` 通知一个线程去操作，或者混用原生 `xTimerStartFromISR()`。

**典型用法**：

```c
osTimerId_t ledTimerId;

static void LedTimerCallback(void *argument)
{
    (void)argument;
    HAL_GPIO_TogglePin(LED_GPIO_Port, LED_Pin);
    /* ✗ 严禁在此阻塞：osDelay / 带超时的 Acquire / 阻塞式 printf */
}

void MX_FREERTOS_Init(void)
{
    /* USER CODE BEGIN RTOS_TIMERS */
    ledTimerId = osTimerNew(LedTimerCallback, osTimerPeriodic, NULL, NULL);
    configASSERT(ledTimerId != NULL);
    osTimerStart(ledTimerId, 500);          /* 默认配置下 = 500 ms */
    /* USER CODE END RTOS_TIMERS */
}
```

---
