---
类型: 工具
状态: 已完成
标签: [AGENT, WORKBUDDY]
创建: 2026-12-08
适用范围: 待处理
文档角色: 计划
检索策略: 材料处理
最后核验: 2026-12-08
---

# WorkBuddy 全局 Agent 改造方案（已批准）

## Context

用户希望不修改 WorkBuddy 内核，仅通过官方扩展点提升 Agent 的任务执行质量，达到接近 Qoder 的 Spec → Coding → Verify 闭环。核心纠正是：架构必须对所有任务默认生效，知识库只是相关任务按需加载的领域背景，不能把嵌入式规则、C 命名规范或知识库维护制度注入到无关任务。

已核实 WorkBuddy Code CLI 官方支持用户级 `CODEBUDDY.md`、`settings.json`、`agents/`、`skills/` 和 Hooks。当前沙箱未安装 WorkBuddy CLI，因此本轮交付可安装到用户本机的版本化套件，不直接修改当前 `~/.codebuddy`。用户选择“按任务类型验收”：代码改动硬门禁，文档/研究任务轻量验证。

## 推荐架构

采用“全局核心 + 项目验证适配器 + 按需领域技能”，首版使用独立用户级配置，不引入本地插件市场或 MCP，降低安装与维护成本。

1. 全局核心：精简的六协议、任务分级、工具克制、交付与证据要求。
2. 确定性 Hooks：只执行本地 Python 脚本，不使用 Flash/lite prompt hook 做强制判断。
3. 独立 verifier 子代理：只读审查并运行验证，绑定 reasoning 变体，禁止自行修改代码。
4. 项目验证配置：通过项目内 `.codebuddy/verify.json` 声明构建、测试、lint 命令；未知项目不猜测命令。
5. 领域技能：`knowledge-context` 仅在嵌入式、Modbus、LoRa、知识库或 `/workspace` 相关任务中加载，并遵守知识库自身作用域。

## 首版范围

### 1. 全局规则与任务分级

安装到 `~/.codebuddy/CODEBUDDY.md` 的受管区块，仅包含：

- 六条工作协议：无 Spec 不动手、先拆解再执行、上下文按需注入、工具克制、验证是闭环一部分、交付物导向。
- T0 只读问答、T1 单点可逆改动、T2 多文件/模糊任务、T3 删除/迁移/部署/数据库/安全任务的分级流程。
- Spec 按任务规模伸缩，简单任务只在会话内确认目标、范围、验收，不强制生成文档。
- 项目规则优先于通用默认；知识库规则只在知识库任务中生效。
- 不得把“未运行”“未验证”描述成通过。

### 2. Hooks 验证闭环

在 `~/.codebuddy/settings.json` 中合并受管 Hooks，不覆盖用户现有配置：

- `PostToolUse`：记录 Write/Edit 涉及的文件，区分代码、工程配置与文档。
- `Stop`：根据本会话变更类型执行验证。
  - 代码/工程配置：读取项目 `.codebuddy/verify.json`，运行配置的 build/test/lint 命令。
  - 缺少验证配置：阻断交付，并要求先建立验证配置或执行明确的手工验证。
  - 纯文档：仅运行已配置的文档检查；无配置时不做编译类验证。
  - 无文件变更：直接放行，不增加问答任务开销。
- `PreCompact`：把当前任务目标、已改文件、验证命令与失败证据压缩为短台账，防止压缩后丢失闭环状态。
- 防循环：记录失败签名与重试次数；同一失败最多自动回炉 3 次，之后停止并明确报告阻塞证据。
- Hook 不调用模型、不联网、不安装依赖、不修改业务文件。

### 3. 独立 verifier 子代理

安装到 `~/.codebuddy/agents/verifier.md`：

- `model: reasoning`，避免把强制验收交给 Flash。
- 工具仅 `Read, Grep, Glob, Bash`，禁止 `Write, Edit`。
- 必须运行项目验证配置中的命令，检查变更与需求一致性，输出 PASS/FAIL/BLOCKED 及命令、退出码、关键证据。
- 未运行的检查必须明确标记，不得自我认证。

### 4. 按需 Skills

- `task-spec`：为 T2/T3 任务生成简短 Spec、拆解、验收与回滚方案。
- `verify-setup`：扫描项目现有构建系统，生成 `.codebuddy/verify.json` 草案，经用户授权后落盘。
- `knowledge-context`：仅描述触发条件与 `/workspace/AGENTS.md` 路由；不预载知识库正文，不把 C 命名、归档限制、代码授权规则外溢到外部项目。

### 5. 安装包

输出到独立目录 `workbuddy-agent-kit/`，与知识库内容目录分离：

- `install.py`：默认安装到 `~/.codebuddy`，支持 `--dry-run`、自定义 `--config-dir`、安装前备份、JSON 合并、受管区块更新和幂等安装。
- `core/CODEBUDDY.md`：全局规则模板。
- `agents/verifier.md`：独立验收代理。
- `skills/`：三个按需技能。
- `scripts/wb_hook.py`：统一 Hook 入口。
- `examples/verify.json`：项目验证配置示例。
- `tests/`：Hook 与安装器回归测试。
- `README.md`：安装、项目验证配置、端到端验收与回滚说明。

## 关键文件

| 文件 | 作用 |
| --- | --- |
| `install.py` | 安全合并用户配置、备份、幂等安装 |
| `core/CODEBUDDY.md` | 全局六协议与任务分级 |
| `scripts/wb_hook.py` | 变更识别、验证执行、防循环、压缩台账 |
| `agents/verifier.md` | reasoning 模型只读验收代理 |
| `skills/knowledge-context/SKILL.md` | 知识库按需注入边界 |
| `examples/verify.json` | 项目验证命令契约 |
| `tests/test_hook.py` | 验证闭环回归测试 |
| `tests/test_install.py` | 配置保留与幂等安装测试 |

复用现有资产：知识库任务通过 `/workspace/AGENTS.md` 路由；C 任务在适用时调用 `/workspace/06_工具箱/命名检查.py`；知识库维护任务调用 `/workspace/06_工具箱/知识库检查.py`。这些命令只作为领域适配示例，不进入全局默认验证。

## 验证方案

1. 运行安装器单元测试：已有 `settings.json` 和 `CODEBUDDY.md` 保留、重复安装不产生重复区块、dry-run 不写文件。
2. 运行 Hook 单元测试：无变更放行、文档变更不跑编译、代码变更缺少配置时阻断、验证通过放行、验证失败回炉、重试上限生效。
3. 用示例项目做本地干跑：Node 项目执行 test/lint/build；临时失败项目确认失败证据注入且不会无限循环。
4. 静态检查：所有 JSON 可解析、Markdown frontmatter 完整、脚本 `--help` 正常、无硬编码本机敏感信息。
5. 用户本机端到端验收：
   - `codebuddy --version`
   - 在临时目录执行 `python3 install.py --config-dir ~/.codebuddy`
   - 重启 WorkBuddy Code CLI，检查 verifier 与 Skills 是否可发现
   - 分别测试 T0 问答、外部仓库代码修复、知识库文档任务，确认无知识库规则外溢
6. 回滚：安装器保留带时间戳的备份；按 README 恢复受管文件和配置备份。

## 官方参考

- https://www.workbuddy.ai/docs/zh/cli/settings
- https://www.workbuddy.ai/docs/zh/cli/hooks
- https://www.workbuddy.ai/docs/zh/cli/sub-agents
- https://www.workbuddy.ai/docs/zh/cli/skills
- https://www.workbuddy.ai/docs/zh/cli/plugins-reference
- https://www.codebuddy.ai/docs/zh/cli/best-practices
