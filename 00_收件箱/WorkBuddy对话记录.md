---
类型: 工具
状态: 已完成
标签: [AGENT, WORKBUDDY]
创建: 2026-12-08
适用范围: 待处理
文档角色: 参考
检索策略: 材料处理
最后核验: 2026-12-08
---

# WorkBuddy 改造对话记录

记录时间：2026-12-08
说明：本记录按会话中可见的请求与结论整理。早期工具输出已被沙箱清理，细节以《WorkBuddy改造交接.md》和《WorkBuddy全局改造方案.md》为准。

## 第 1 轮：任务背景与目标

### 用户

改造腾讯 WorkBuddy，优先 WorkBuddy Code CLI，利用 plugins / agents / hooks / skills / MCP / 项目规则文件，把使用体验提升到接近 Qoder 的 Agent 任务执行水平。不改内核，只在扩展点上补架构层。

并给出前期调研结论：

- Qoder 的 Agent 效果来自模型能力 × 架构（Context + Tools + Agent Loop），核心是 Spec→Coding→Verify 闭环、子代理专家团、知识 Scope 分层、Agentic 上下文压缩、极简工具集、对抗模型中途甩锅。
- 已蒸馏六条工作协议：无 Spec 不动手、先拆解再执行、上下文按需注入、工具克制、验证是闭环一部分、交付物导向。
- 周边结论：Qoder 支持 BYOK；阿里云学生券不能抵扣百炼三方直供模型；开源平替包括 deepwiki-open、serena、workbuddy2api-panel。

实施计划分四层：

- L1 协议注入：WorkBuddy 项目规则文件。
- L2 验证闭环：verifier 子代理 + Stop/PostToolUse hook。
- L3 知识引擎：架构卡 + serena / deepwiki-open MCP。
- L4 专家团：MCU 固件、通信协议、测试三个子代理。

环境：工作区是嵌入式知识库 `/workspace`，入口契约见 `AGENTS.md`，已有任务路由表、项目主档卡、frontmatter 元数据、`06_工具箱/命名检查.py`。项目领域为 STM32、Modbus、低功耗 LoRa，以 C 为主。

关键纠偏：此前使用 qwen-Flash，判断不准。目标不是只作用于知识库，而是让架构对所有任务生效；知识库只作为可检索的背景。

### 助手

进入方案模式，核查 WorkBuddy 官方扩展点与知识库现有资产，确认：

- 用户级规则 `~/.codebuddy/CODEBUDDY.md`
- 用户级设置 `~/.codebuddy/settings.json`
- 用户级子代理 `~/.codebuddy/agents/*.md`
- 用户级 Skills `~/.codebuddy/skills/<name>/SKILL.md`
- Hooks 支持 PostToolUse、Stop、PreCompact 等

提出两个决策问题，用户选择：

1. 落地环境：生成本机安装包。
2. 验收强度：按任务类型验收。

方案获批准，全文见《WorkBuddy全局改造方案.md》。

## 第 2 轮：转本地（中断）

### 用户

转本地

（该请求随后被用户中断，未产生文件操作。）

## 第 3 轮：将产物转到本地

### 用户

将产物转到本地

### 助手

发现工作区已被重置，原套件丢失，于是重建并交付：

- 源码：`/workspace/.trae/workbuddy-agent-kit/`
- 安装包：`/workspace/workbuddy-agent-kit.zip`

套件内容：

- `core/CODEBUDDY.md`：六协议、T0–T3 分级、验证与知识库边界
- `scripts/wb_hook.py`：PostToolUse 记录变更、Stop 执行验证、PreCompact 固化台账
- `agents/verifier.md`：只读验收，绑定 reasoning 模型
- `skills/task-spec`、`skills/verify-setup`、`skills/knowledge-context`
- `examples/verify.json`：项目验证配置模板
- `install.py`：幂等安装，合并配置并备份
- `tests/`：Hook 与安装器测试

验证结果：

- 12 项回归测试全部通过
- 真实 C 项目干跑通过
- ZIP 解压安装到临时目录并冒烟通过
- 知识库检查无硬错误

## 第 4 轮：检查产物

### 用户

检查一下东西有没有问题

### 助手

核查发现产物与源码均不存在，工作区再次被重置：

- 无 `/workspace/workbuddy-agent-kit.zip`
- 无套件源码目录
- Git 工作区干净

因此无法给出“当前产物没问题”的结论。同时复盘出上一版的 8 个设计缺陷：

1. Hook 状态只按 session_id 保存，未绑定项目根目录，切换目录可能验证错项目。
2. 只监听 Write/Edit/MultiEdit，漏掉 Bash、格式化工具、代码生成器造成的变更。
3. PostToolUse 未检查工具执行结果，失败写入也可能被登记。
4. verify.json 以 cwd 为根查找，子目录运行会漏找。
5. verifier 只是建议调用，T2/T3 交付前没有强制机制。
6. 重试签名按文件列表生成，文件持续变化时计数不稳。
7. 安装器覆盖同名 Skill 的恢复说明不够精确。
8. 自测通过不等于官方运行时兼容，需用真实 CLI 验证 Hook JSON、timeout、matcher 与子代理 frontmatter。

## 第 5 轮：Serena 与 DeepWiki-Open

### 用户

deepwiki-open，serena 32k 这两个 GitHub 上的开源东西也准备到了这个工程里了吗，需要我在本地部署模型吗，我的电脑能力还算可以

### 助手

结论：两者都未集成，属于后续 L3。

Serena：

- 定位是 MCP 语义代码工具，提供符号级检索、编辑、重构。
- 不需要本地模型，模型仍由 WorkBuddy 提供。
- “32k”通常指 Ollama 上下文长度，不是 Serena 的部署要求。
- 建议优先接入，需要 Python、uv、Git、语言服务器（如 clangd）和 WorkBuddy MCP 配置。

DeepWiki-Open：

- 是独立的仓库 Wiki 生成系统，不是即时 MCP 工具。
- 需要生成模型与 Embedding 模型。
- 用云端 API 时不需要本地部署模型；离线或私有代码场景才考虑 Ollama。
- 已有知识库和项目主档卡时，建议等 Serena 验证有效后再评估。

部署前需要确认内存、CPU、显卡型号、显存、操作系统，以及是否接受私有代码发送到云端。

## 第 6 轮：整理交接

### 用户

先整理一下，我换到本地对话，报告你把这些文件放到了哪

### 助手

确认工作区仍无套件，创建唯一实际交付的交接文档：

- `/workspace/00_收件箱/WorkBuddy改造交接.md`

文档包含目标、边界、官方扩展点、方案、目标目录结构、8 个已知问题、Serena 与 DeepWiki 决策、本地第一条指令和验收清单。

## 第 7 轮：再次转本地并包含对话

### 用户

在进行一次将文件转到本地，包括对话

### 助手

整理本记录，与交接文档、已批准方案一起打包为交接包，放到工作区根目录，便于下载到本地。

## 第 8 轮：列出文件供手动下载

### 用户

把文件都列出来我手动下载

### 助手

发现工作区再次被重置，重新生成全部交接文件与 ZIP，并列出绝对路径、大小和下载链接。

## 关键决策清单

- 只改扩展点，不改 WorkBuddy 内核。
- 全局生效，知识库按需加载。
- 强制验收使用确定性命令，不使用 Flash/lite 做门禁判断。
- 代码变更跑构建、测试、lint；文档只跑文档检查；无变更放行。
- 缺少验证配置时阻断，并提供显式 skip 出口。
- 首版不引入 MCP 与插件市场，降低安装与维护成本。
- Serena 优先，DeepWiki-Open 暂缓。

## 未完成事项

- 套件源码与安装包当前不存在，需要在本地重建或恢复上传的 ZIP。
- 需要用真实 WorkBuddy Code CLI 做端到端验收。
- 第 4 轮列出的 8 个缺陷尚未在代码中修复。
