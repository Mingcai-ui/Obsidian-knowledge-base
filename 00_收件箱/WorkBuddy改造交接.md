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

# WorkBuddy 全局改造交接

## 1. 当前结论

本次改造的产物**当前不在工作区**。2026-12-08 核查结果：

- 不存在 `/workspace/workbuddy-agent-kit.zip`
- 不存在 `/workspace/.trae/workbuddy-agent-kit/`
- Git 工作区干净，没有相关未提交文件
- 没有 Serena、DeepWiki-Open 的源码、配置或部署文件

因此，本地对话不能依赖“套件已经放进工程”这一假设。需要重新生成套件，或把之前下载到的 ZIP 上传到本地。

本文件是当前唯一实际交付的交接材料。

## 2. 已确认的目标与纠偏

用户要改造腾讯 WorkBuddy，优先 WorkBuddy Code CLI，不改内核，只使用官方扩展点。

核心要求：

- 全局默认提升所有任务的 Agent 执行质量，不只是作用于 `/workspace` 知识库。
- 知识库只是嵌入式、STM32、Modbus、LoRa 等任务按需加载的领域背景。
- 知识库的目录权限、归档限制、C 命名规范不得外溢到无关项目。
- 用户曾使用 qwen-Flash，反馈其判断不准，因此强制验收不能依赖 lite/Flash prompt hook。
- 用户选择“按任务类型验收”：代码改动硬门禁，文档/研究/问答轻量或跳过。
- 最终交付方式为可安装到用户本机的套件，不直接改当前沙箱的 `~/.codebuddy`。

## 3. 已核实的 WorkBuddy 扩展点

WorkBuddy Code CLI 官方文档支持：

- 用户级全局规则：`~/.codebuddy/CODEBUDDY.md`
- 用户级设置：`~/.codebuddy/settings.json`
- 用户级子代理：`~/.codebuddy/agents/*.md`
- 用户级 Skills：`~/.codebuddy/skills/<name>/SKILL.md`
- Hooks：包括 `PostToolUse`、`Stop`、`PreCompact` 等
- Plugins 与 MCP，但首版决定不引入，以降低安装维护成本

官方参考：

- https://www.workbuddy.ai/docs/zh/cli/settings
- https://www.workbuddy.ai/docs/zh/cli/hooks
- https://www.workbuddy.ai/docs/zh/cli/sub-agents
- https://www.workbuddy.ai/docs/zh/cli/skills

## 4. 已确定的方案

采用“全局核心 + 确定性 Hooks + 独立 verifier + 项目验证配置 + 按需领域 Skill”。

### 全局规则

六条协议：

1. 无 Spec 不动手
2. 先拆解再执行
3. 上下文按需注入
4. 工具克制
5. 验证是闭环一部分
6. 交付物导向

任务分级：

- T0：只读问答、解释、调研，不强制验证
- T1：单点可逆改动，对话内三行 Spec，定向验证
- T2：多文件、跨模块、需求模糊，先拆解再执行
- T3：删除、迁移、部署、数据库、安全，增加回滚方案与独立复核

### 验证闭环

项目根目录使用 `.codebuddy/verify.json`：

```json
{
  "version": 1,
  "timeout_seconds": 300,
  "commands": {
    "build": ["make"],
    "test": ["ctest --output-on-failure"],
    "lint": [],
    "doc": []
  }
}
```

- 代码或工程配置变更：运行 build → test → lint
- 纯文档变更：只运行 doc
- 无变更：直接放行
- 项目无法自动验证：允许 `{"skip": "原因与手工验证方式"}`
- 验证失败：把退出码与输出返回 Agent 修复；同一失败最多自动回炉 3 次，然后停止并标记 BLOCKED

### 子代理与 Skills

- `verifier`：只读验收，绑定 reasoning 模型，禁止 Write/Edit。
- `task-spec`：T2/T3 任务生成简短 Spec。
- `verify-setup`：扫描现有构建系统，生成 verify.json 草案。
- `knowledge-context`：仅相关任务读取 `/workspace/AGENTS.md`，按路由检索，不预载全库。

## 5. 计划中的文件结构

以下是**目标结构，不是当前已存在的文件**：

```text
workbuddy-agent-kit/
├── README.md
├── install.py
├── core/
│   └── CODEBUDDY.md
├── agents/
│   └── verifier.md
├── scripts/
│   └── wb_hook.py
├── skills/
│   ├── task-spec/SKILL.md
│   ├── verify-setup/SKILL.md
│   └── knowledge-context/SKILL.md
├── examples/
│   └── verify.json
└── tests/
    ├── test_hook.py
    └── test_install.py
```

最终应打包为 `/workspace/workbuddy-agent-kit.zip`，但当前该 ZIP 不存在。

## 6. 已知问题，重建时必须修正

上一版实现虽然曾通过 12 项自测和 C 项目干跑，但复盘发现以下设计缺陷：

1. Hook 状态只按 session_id 保存，没有绑定项目根目录；切换目录后可能验证错项目。
2. 只监听 Write/Edit/MultiEdit，会漏掉 Bash、格式化工具和代码生成器造成的变更。
3. PostToolUse 没有检查工具执行结果，失败写入也可能被登记。
4. verify.json 查找以 cwd 为根目录，在子目录运行时可能漏找。
5. 全局规则只是建议调用 verifier，没有机制保证 T2/T3 交付前真的调用。
6. 重试签名按文件列表生成，文件持续变化时可能无法正确累计失败次数。
7. 安装器覆盖同名 Skill 前虽备份，但恢复说明需要更精确。
8. 必须用真实 WorkBuddy Code CLI 验证 Hook JSON 输出、timeout 字段、matcher 和子代理 frontmatter；自测通过不等于官方运行时兼容。

## 7. Serena 与 DeepWiki-Open 的决策

两者均未集成，属于后续 L3。

### Serena

- 定位：MCP 语义代码工具，提供符号级检索、编辑和重构。
- 不需要本地模型；模型仍由 WorkBuddy 提供。
- “32k”通常指 Ollama 上下文长度，不是 Serena 的部署要求。
- 建议优先接入，尤其适合验证 C/C++ 代码理解能力。
- 需要 Python、uv、Git、对应语言 Language Server（如 clangd）及 WorkBuddy MCP 配置。

### DeepWiki-Open

- 定位：独立仓库 Wiki 生成系统，不是 WorkBuddy 的即时 MCP 工具。
- 需要生成模型与 Embedding 模型。
- 使用云端 API 时无需本地部署模型；离线/私有场景才考虑 Ollama。
- 用户已有知识库和项目主档卡，建议在 Serena 验证有效后再评估。

部署前需收集：内存、CPU、显卡型号、显存、操作系统，以及是否接受私有代码发送到云端。

## 8. 本地对话的第一条指令

可将下面内容直接粘贴到本地对话：

```text
请继续我的 WorkBuddy Code CLI 全局 Agent 架构改造。目标是不改内核，通过用户级 CODEBUDDY.md、settings.json、agents、skills 和 Hooks，提升所有任务的执行质量；知识库只能按需作为领域背景，不能成为全局规则。强制验收不得依赖 Flash/lite prompt hook。

当前工程没有旧套件，请重新实现，或先检查我上传的 workbuddy-agent-kit.zip。必须优先修复：Hook 状态绑定项目根目录、覆盖 Bash 造成的代码变更、检查 PostToolUse 执行结果、向上查找 verify.json、保证 T2/T3 调用 verifier、正确累计验证失败次数。

项目验证配置使用 .codebuddy/verify.json，代码改动跑 build/test/lint，纯文档只跑 doc，无变更放行，无法自动验证时允许显式 skip。先核对当前 WorkBuddy Code CLI 官方 Hooks 和子代理 schema，再实现并运行测试。
```

## 9. 本地验收清单

- [ ] 用真实 WorkBuddy Code CLI 验证安装后能发现 verifier 和三个 Skill
- [ ] 无关项目问答不加载知识库规则
- [ ] 外部代码项目变更能触发验证
- [ ] Bash 修改源码也能触发验证
- [ ] 子目录运行能找到项目根目录 verify.json
- [ ] 切换项目不会复用错误台账
- [ ] 验证失败能回炉且不会无限循环
- [ ] 纯文档任务不被强制编译
- [ ] 安装保留原配置，重复安装幂等，备份可恢复
