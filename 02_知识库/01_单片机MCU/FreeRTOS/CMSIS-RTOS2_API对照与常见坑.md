---
类型: 知识
状态: 已完成
标签: [FREERTOS, CMSIS-RTOS2, STM32, CUBEMX]
创建: 2026-11-30
适用范围: 主题:FreeRTOS
文档角色: 知识
检索策略: 默认
最后核验: 2026-11-30
来源: CMSIS-RTOS2 官方 API 文档（osKernelLock / osThreadExit / 线程销毁语义）
---

# CMSIS-RTOS2 API 对照与常见坑：原生 FreeRTOS、CMSIS-RTOS v1/v2

> **适用范围**：STM32CubeMX 生成、Interface = CMSIS_V2 的 STM32 + FreeRTOS 工程；用于查阅原生 FreeRTOS 对照、CMSIS-RTOS v1/v2 差异和常见问题。

---

## 章节导航

- [11. CMSIS-RTOS2 ↔ 原生 FreeRTOS 对照总表](#11-cmsis-rtos2--原生-freertos-对照总表)
- [12. CMSIS-RTOS v1 ↔ v2 对照表（看老教程必备）](#12-cmsis-rtos-v1--v2-对照表看老教程必备)
- [13. 初学者最常踩的 12 个坑](#13-初学者最常踩的-12-个坑)

---

## 11. CMSIS-RTOS2 ↔ 原生 FreeRTOS 对照总表

> 两套 API 可以混用，操作的是同一批内核对象。**但同一类操作请保持一致，不要来回换算优先级数字。**

### 11.1 内核与调度

| 功能 | CMSIS-RTOS2 | 原生 FreeRTOS |
|---|---|---|
| 初始化内核 | `osKernelInitialize()` | 无（FreeRTOS 无此步骤） |
| 启动调度器 | `osKernelStart()` | `vTaskStartScheduler()` |
| 内核状态 | `osKernelGetState()` | `xTaskGetSchedulerState()` |
| 获取节拍数 | `osKernelGetTickCount()` | `xTaskGetTickCount()` |
| 节拍频率 | `osKernelGetTickFreq()` | `configTICK_RATE_HZ` |
| 锁调度器 | `osKernelLock()` / `osKernelUnlock()` | `vTaskSuspendAll()` / `xTaskResumeAll()` |
| 进入临界区 | 无直接等价 API；`osKernelLock` 只锁调度，不是关中断 | `taskENTER_CRITICAL()` / `taskEXIT_CRITICAL()` |
| 关中断 | 无 | `taskDISABLE_INTERRUPTS()` / `taskENABLE_INTERRUPTS()` |
| 断言 | `configASSERT` 同 | `configASSERT` |

### 11.2 线程（任务）

| 功能 | CMSIS-RTOS2 | 原生 FreeRTOS |
|---|---|---|
| 创建 | `osThreadNew()`（动态） | `xTaskCreate()` / `xTaskCreateStatic()` |
| 当前句柄 | `osThreadGetId()` | `xTaskGetCurrentTaskHandle()` |
| 任务名 | `osThreadGetName()` | `pcTaskGetName()` |
| 任务状态 | `osThreadGetState()` | `eTaskGetState()` |
| 删除 | `osThreadTerminate(id)` | `vTaskDelete(id)` |
| 自删（正常退出） | `osThreadExit()` | `vTaskDelete(NULL)` |
| 挂起 | `osThreadSuspend()` | `vTaskSuspend()` |
| 恢复 | `osThreadResume()` | `vTaskResume()`（ISR 中用 `xTaskResumeFromISR()`） |
| 让出 CPU | `osThreadYield()` | `taskYIELD()` |
| 设优先级 | `osThreadSetPriority()` | `vTaskPrioritySet()` |
| 读优先级 | `osThreadGetPriority()` | `uxTaskPriorityGet()` |
| **栈历史最小剩余** | `osThreadGetStackSpace()`（**字节**） | `uxTaskGetStackHighWaterMark()`（**字**） |
| 栈总大小 | `osThreadGetStackSize()` | 无对应（自己记录） |
| 线程总数 | `osThreadGetCount()` | `uxTaskGetNumberOfTasks()` |
| 枚举所有线程 | `osThreadEnumerate()` | `uxTaskGetSystemState()` |
| 延时 | `osDelay(ticks)` | `vTaskDelay(ticks)` |
| 周期延时 | `osDelayUntil(ticks)` | `xTaskDelayUntil(&t, inc)` / `vTaskDelayUntil()` |
| 线程标志 | `osThreadFlagsSet/Wait` | 任务通知 `xTaskNotify*` / `ulTaskNotifyTake()` |

### 11.3 通信与同步

| 功能          | CMSIS-RTOS2                                            | 原生 FreeRTOS                                                      |
| ----------- | ------------------------------------------------------ | ---------------------------------------------------------------- |
| 二值信号量创建     | `osSemaphoreNew(1, 0, NULL)`                           | `xSemaphoreCreateBinary()`                                       |
| 计数信号量创建     | `osSemaphoreNew(max, init, NULL)`                      | `xSemaphoreCreateCounting(max, init)`                            |
| 获取信号量       | `osSemaphoreAcquire(id, timeout)`                      | `xSemaphoreTake()`（ISR：`xSemaphoreTakeFromISR()`）                |
| 释放信号量       | `osSemaphoreRelease(id)`                               | `xSemaphoreGive()`（ISR：`xSemaphoreGiveFromISR()`）                |
| 信号量计数       | `osSemaphoreGetCount()`                                | `uxSemaphoreGetCount()`                                          |
| 互斥量创建       | `osMutexNew(&attr)`                                    | `xSemaphoreCreateMutex()`                                        |
| 递归互斥量       | `osMutexNew(&attr)` 且 `attr_bits` 含 `osMutexRecursive` | `xSemaphoreCreateRecursiveMutex()`                               |
| 上锁          | `osMutexAcquire(id, timeout)`                          | `xSemaphoreTake()` / `xSemaphoreTakeRecursive()`                 |
| 解锁          | `osMutexRelease(id)`                                   | `xSemaphoreGive()` / `xSemaphoreGiveRecursive()`                 |
| 互斥量持有者      | `osMutexGetOwner()`                                    | `xSemaphoreGetMutexHolder()`                                     |
| 队列创建        | `osMessageQueueNew(count, size, NULL)`                 | `xQueueCreate(len, item_size)`                                   |
| 入队          | `osMessageQueuePut(id, ptr, prio, timeout)`            | `xQueueSend()` / `xQueueSendToBack()`（ISR：`xQueueSendFromISR()`） |
| 出队          | `osMessageQueueGet(id, ptr, prio, timeout)`            | `xQueueReceive()`（ISR：`xQueueReceiveFromISR()`）                  |
| 预览不移除       | 无                                                      | `xQueuePeek()`                                                   |
| 清空队列        | `osMessageQueueReset()`                                | `xQueueReset()`                                                  |
| 已排队数        | `osMessageQueueGetCount()`                             | `uxQueueMessagesWaiting()`                                       |
| 剩余空位        | `osMessageQueueGetSpace()`                             | `uxQueueSpacesAvailable()`                                       |
| 事件标志创建      | `osEventFlagsNew(NULL)`                                | `xEventGroupCreate()`                                            |
| 置位          | `osEventFlagsSet(id, flags)`                           | `xEventGroupSetBits()`（ISR：`xEventGroupSetBitsFromISR()`）        |
| 清位          | `osEventFlagsClear(id, flags)`                         | `xEventGroupClearBits()`                                         |
| 读取          | `osEventFlagsGet(id)`                                  | `xEventGroupGetBits()`                                           |
| 等待          | `osEventFlagsWait(id, f, opt, to)`                     | `xEventGroupWaitBits()`                                          |
| 多任务同步点      | 无（可组合实现）                                               | `xEventGroupSync()`                                              |
| 定时器创建       | `osTimerNew(func, type, arg, NULL)`                    | `xTimerCreate(...)`                                              |
| 启动/停止/删除    | `osTimerStart/Stop/Delete()`                           | `xTimerStart/Stop/Delete()`（ISR：`xTimerStartFromISR()` 等）        |
| 定时器在跑?      | `osTimerIsRunning()`                                   | `xTimerIsTimerActive()`                                          |
| 内存池         | `osMemoryPoolNew/Alloc/Free`                           | 无直接对应（用 `pvPortMalloc`/`vPortFree` 或自定义）                         |
| 邮箱（Mailbox） | 无（用内存池 + 队列组合）                                         | 长度 1 的队列 + `xQueueOverwrite()`                                   |

### 11.4 三个必须牢记的差异

| 差异点 | CMSIS-RTOS2 | 原生 FreeRTOS |
|---|---|---|
| **栈大小单位** | **字节** | **字**（32 位机上 1 字 = 4 字节） |
| **中断里怎么写** | 直接调用白名单内的函数（**无 FromISR 后缀**，自动处理任务切换） | 必须用 `xxxFromISR()` + `portYIELD_FROM_ISR()` |
| **返回值** | `osStatus_t` 枚举（`osOK`/`osErrorTimeout`/...） | `pdTRUE`/`pdFALSE`/`pdPASS`/`errQUEUE_FULL`... |
| **优先级** | `osPriority_t` 枚举（24 = Normal） | 裸数字 0 ~ `configMAX_PRIORITIES-1` |

---

---

## 12. CMSIS-RTOS v1 ↔ v2 对照表（看老教程必备）

> 网上大量 STM32 教程是 2019 年前的，用的是 **CMSIS-RTOS v1**（`osThreadCreate`、`osMessagePut`…）。在 CubeMX 里可以在 `FREERTOS → Interface` 下拉框中切换 `CMSIS_V1` / `CMSIS_V2`。**新工程一律选 CMSIS_V2。**

| 功能 | CMSIS-RTOS v1（老） | CMSIS-RTOS v2（新） |
|---|---|---|
| **线程定义/创建** | `osThreadDef(name, func, prio, instances, stacksz)`<br>`osThreadCreate(osThread(name), arg)` | `osThreadAttr_t attr = {...}`<br>`osThreadNew(func, arg, &attr)` |
| 线程栈大小单位 | 字（4 字节） | **字节** |
| 优先级枚举 | `osPriorityIdle = -3` ~ `osPriorityRealtime = +3`（**负数！**） | `osPriorityIdle = 1` ~ `osPriorityRealtime = 48`（正数） |
| 延时 | `osDelay(ticks)` | `osDelay(ticks)`（相同） |
| 线程让出 | `osThreadYield()` | `osThreadYield()`（相同） |
| 线程终止 | `osThreadTerminate(id)` | `osThreadTerminate(id)`（相同） |
| 挂起/恢复 | `osThreadSuspend/Resume(id)` | `osThreadSuspend/Resume(id)`（相同） |
| 信号 | `osSignalSet(id, sig)`<br>`osSignalWait(sig, timeout)` | `osThreadFlagsSet(id, flags)`<br>`osThreadFlagsWait(flags, options, timeout)` |
| **互斥量定义/创建** | `osMutexDef(name)`<br>`osMutexCreate(osMutex(name))` | `osMutexAttr_t attr = {...}`<br>`osMutexNew(&attr)` |
| 互斥量上锁 | `osMutexWait(id, timeout)` | **`osMutexAcquire(id, timeout)`**（改名） |
| 互斥量解锁 | `osMutexRelease(id)` | `osMutexRelease(id)`（相同） |
| **信号量定义/创建** | `osSemaphoreDef(name)`<br>`osSemaphoreCreate(osSemaphore(name), count)` | `osSemaphoreNew(max_count, initial_count, &attr)` |
| 信号量获取 | `osSemaphoreWait(id, timeout)` | **`osSemaphoreAcquire(id, timeout)`**（改名） |
| 信号量释放 | `osSemaphoreRelease(id)` | `osSemaphoreRelease(id)`（相同） |
| 信号量计数 | `osSemaphoreGetCount(id)` | `osSemaphoreGetCount(id)`（相同） |
| **消息队列定义/创建** | `osMessageQDef(name, queue_sz, type)`<br>`osMessageCreate(osMessageQ(name), NULL)` | `osMessageQueueNew(count, sizeof(type), &attr)` |
| 发消息 | `osMessagePut(id, info, timeout)` | `osMessageQueuePut(id, ptr, prio, timeout)` |
| 收消息 | `osMessageGet(id, timeout)`（返回 `osEvent` 结构体） | `osMessageQueueGet(id, ptr, prio, timeout)` |
| **邮箱（Mail）** | `osMailQDef` / `osMailCreate` / `osMailAlloc` / `osMailPut` / `osMailGet` / `osMailFree` | **v2 取消了邮箱**，改用"内存池 + 消息队列"组合 |
| **内存池** | `osPoolDef` / `osPoolCreate` / `osPoolAlloc` / `osPoolFree` | `osMemoryPoolNew` / `osMemoryPoolAlloc` / `osMemoryPoolFree` |
| **事件标志** | `osEventFlagsDef` / `osEventFlagsCreate`<br>`osEventFlagsSet/Clear/Wait/Get` | `osEventFlagsNew(&attr)`<br>其余同名 |
| 定时器创建 | `osTimerDef(name, func)`<br>`osTimerCreate(osTimer(name), type, arg)` | `osTimerNew(func, type, arg, &attr)` |
| 定时器启停 | `osTimerStart/Stop/Delete(id, ticks)` | `osTimerStart/Stop/Delete(id, ticks)`（相同） |
| 错误码 | `osOK` / `osError` / `osEventTimeout` / `osErrorISR` 等 | `osOK` / `osError` / **`osErrorTimeout`** / `osErrorISR` / `osErrorParameter` / `osErrorNoMemory` / `osErrorResource` |

**v1 → v2 迁移时最容易出的三个错**：

| # | 错误 | 后果 | 修正 |
|---|---|---|---|
| 1 | 把 v1 的栈大小直接搬过来 | v1 的 `128` 是 512 字节，v2 的 `128` 只有 128 字节 → **必然栈溢出** | v2 里写 `128 * 4` |
| 2 | 继续用 `osMutexWait` / `osSemaphoreWait` | 编译报错（未定义） | 改成 `osMutexAcquire` / `osSemaphoreAcquire` |
| 3 | 继续用 v1 的负优先级枚举 | 优先级错乱 | 改用 v2 的正值枚举 |

---

---

## 13. 初学者最常踩的 12 个坑

| # | 坑 | 现象 | 正确做法 |
|---|---|---|---|
| 1 | **把 tick 当毫秒** | 改了 `configTICK_RATE_HZ` 后所有延时都不对 | 用 `osKernelGetTickFreq()` 确认；或定义 `#define MS(x) ((x)*osKernelGetTickFreq()/1000U)` |
| 2 | **`stack_size` 单位当成"字"** | 栈溢出、莫名 HardFault | `osThreadAttr_t.stack_size` 是**字节**。CubeMX 生成的是 `128 * 4`，照抄即可 |
| 3 | **忽略创建函数的返回值** | 内存不够时静默失败，运行起来才发现线程没跑 | 每次 `osThreadNew` / `osXxxNew` 后加 `configASSERT(handle != NULL)` |
| 4 | **在中断里调用非白名单函数** | 返回 `osErrorISR` 或触发断言 | 记住 [第 0.7 章白名单](CMSIS-RTOS2函数速查表-STM32CubeMX版.md#07-isr-安全性一览重点与原生-api-最大差异)；不确定时用 `osThreadFlagsSet` / `osSemaphoreRelease` / `osMessageQueuePut(…,0U)` |
| 5 | **RTOS 任务里用 `HAL_Delay()`** | 其他任务全部卡死，系统失去实时性 | 用 `osDelay()`。CubeMX 启用 FreeRTOS 后，**HAL 时基建议改为其他 TIM**（CubeMX 会提示 `Timebase Source` 冲突） |
| 6 | **`osMessageQueuePut`/`Get` 在中断里传非 0 超时** | 返回 `osErrorParameter` | 中断里 `timeout` 参数必须写 `0U`；它是 Put/Get 的第 4 个参数，不是“第二个时间参数” |
| 7 | **改了 `configMAX_PRIORITIES`** | 优先级"塌陷"，抢占失效（Normal 和 Realtime 变成同级） | 保持默认 56；非要改小，就要同步降低所有线程的 CMSIS 优先级 |
| 8 | **线程设为 `osPriorityIdle`** | 线程几乎拿不到 CPU | 最低用 `osPriorityLow` 及以上 |
| 9 | **`osEventFlagsWait` 的 flags 传 0，或不检查 bit31** | 返回 `osFlagsErrorParameter`；把错误码当标志值用 | flags 必须非 0；返回值必须先判 `(ret & osFlagsError) == 0` |
| 10 | **线程函数里直接 `return`** | CMSIS-RTOS2 规范中返回会终止线程；不同移植层行为需核对，不能笼统写成必然 HardFault | 长期任务用 `for(;;)`；需要退出时显式调用 `osThreadExit()`，不要依赖隐式返回 |
| 11 | **在 `osKernelStart()` 之前调用阻塞 API** | 断言失败或行为异常 | `osKernelStart()` 之前只能创建对象，不能 `osDelay`、不能带超时地 Acquire |
| 12 | **代码写在 `USER CODE` 区之外** | 下次 CubeMX 生成代码时全部丢失 | 严格在 `/* USER CODE BEGIN xxx */` 和 `/* USER CODE END xxx */` 之间写 |

**补充建议：一开始就把这两个钩子打开**

CubeMX → FreeRTOS → `Advanced settings` / `Config parameters` 里：

```
configCHECK_FOR_STACK_OVERFLOW = 2    /* 栈溢出检测 */
configUSE_MALLOC_FAILED_HOOK  = 1     /* 内存分配失败钩子 */
```

然后在 `freertos.c` 的用户代码区实现：

```c
/* USER CODE BEGIN Application */
void vApplicationStackOverflowHook(TaskHandle_t xTask, char *pcTaskName)
{
    (void)xTask;
    printf("[FATAL] Stack overflow: %s\r\n", pcTaskName);
    taskDISABLE_INTERRUPTS();
    for (;;) { }
}

void vApplicationMallocFailedHook(void)
{
    printf("[FATAL] Malloc failed: heap exhausted\r\n");
    taskDISABLE_INTERRUPTS();
    for (;;) { }
}
/* USER CODE END Application */
```

**查看各线程剩余栈空间**（CMSIS-RTOS2 原生支持）：

```c
/* 在某个低优先级监控线程里定期打印 */
extern osThreadId_t ledTaskHandle, cmdTaskHandle, logTaskHandle;

void PrintStackUsage(void)
{
    printf("led: %lu free  cmd: %lu free  log: %lu free\r\n",
           (unsigned long)osThreadGetStackSpace(ledTaskHandle),
           (unsigned long)osThreadGetStackSpace(cmdTaskHandle),
           (unsigned long)osThreadGetStackSpace(logTaskHandle));
    /* 数值持续下降 → 说明该线程栈不够，加大 stack_size */
}
```

---
