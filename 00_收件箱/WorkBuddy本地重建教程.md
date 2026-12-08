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

# WorkBuddy 全局 Agent 套件本地重建教程

## 0. 适用场景

本地已安装 WorkBuddy Code CLI，但之前的套件文件已丢失。本教程交给本地 Agent 执行，从零重建一套用户级扩展：

- 全局规则：六协议 + T0–T3 任务分级
- 确定性 Hooks：变更记录、验证门禁、压缩台账
- 独立 verifier 子代理
- 三个按需 Skill
- 可幂等安装、可回滚的安装器

本教程是执行规格，不是背景介绍。按阶段执行，每阶段有检查点。

## 1. 环境检查（不通过就停）

在本地终端执行并记录结果：

```bash
codebuddy --version
python3 --version
ls -la ~/.codebuddy
```

要求：

- WorkBuddy Code CLI 可执行
- Python 3.9 及以上
- 明确 `~/.codebuddy` 是否存在、里面已有哪些文件

先查官方文档确认当前版本的 Hooks、子代理和 Skills 字段，不要凭记忆写：

- https://www.workbuddy.ai/docs/zh/cli/hooks
- https://www.workbuddy.ai/docs/zh/cli/sub-agents
- https://www.workbuddy.ai/docs/zh/cli/skills
- https://www.workbuddy.ai/docs/zh/cli/settings

如果文档中的 Hook 字段、退出码语义或子代理 frontmatter 与本教程不一致，以官方文档为准，并在交付说明中记录差异。

## 2. 目标目录

在任意空目录创建：

```text
workbuddy-agent-kit/
├── README.md
├── install.py
├── core/CODEBUDDY.md
├── agents/verifier.md
├── scripts/wb_hook.py
├── skills/task-spec/SKILL.md
├── skills/verify-setup/SKILL.md
├── skills/knowledge-context/SKILL.md
├── examples/verify.json
└── tests/test_hook.py
    tests/test_install.py
```

安装目标是 `~/.codebuddy`，安装器必须支持 `--config-dir` 覆盖。

## 3. 文件规格

### 3.1 core/CODEBUDDY.md

只写工作方式，不写具体项目知识。必须包含：

1. 六条协议：无 Spec 不动手、先拆解再执行、上下文按需注入、工具克制、验证是闭环一部分、交付物导向。
2. T0–T3 分级：T0 只读问答；T1 单点可逆改动；T2 多文件/跨模块/需求模糊；T3 删除、迁移、部署、数据库、安全。
3. Spec 伸缩：T1 在会话内用三行确认，T2/T3 先拆解并等确认，不强制生成文档。
4. 验证规则：代码/工程配置变更必须运行项目声明的命令；未运行必须标注“未验证”。
5. 知识库边界：只有涉及 `/workspace`、STM32、Modbus、LoRa、知识库时才加载 `knowledge-context`；知识库的 C 命名、归档、权限规则不得外溢。
6. 交付要求：改动清单、验证命令与结果、剩余风险。

不得把知识库目录制度、个人偏好、某个项目的实测结论写进全局规则。

安装时这段内容要包在受管区块里：

```html
<!-- BEGIN workbuddy-agent-kit -->
...规则正文...
<!-- END workbuddy-agent-kit -->
```

### 3.2 agents/verifier.md

frontmatter 至少包含：

```yaml
---
name: verifier
description: 独立验收代理。只读复核变更并运行项目验证命令，输出 PASS/FAIL/BLOCKED。
tools: Read, Grep, Glob, Bash
model: reasoning
---
```

正文要求：

- 只判断是否可交付，不补代码
- 按 build → test → lint 运行 `.codebuddy/verify.json`
- 记录命令、退出码、失败输出摘要
- 未运行的检查标“未运行”
- 禁止修改文件、安装依赖、提交推送

### 3.3 skills

三个技能都用 `SKILL.md`，frontmatter 至少有 `name` 和 `description`，描述要能区分触发场景。

- `task-spec`：T2/T3 动手前生成目标、范围、步骤、验收、回滚；单文件小改动不要触发。
- `verify-setup`：扫描 `package.json`、`Makefile`、`CMakeLists.txt`、`pyproject.toml`、`Cargo.toml` 等，生成 verify.json 草案；写入前要用户确认；不允许编造命令。
- `knowledge-context`：只有涉及 `/workspace` 或嵌入式项目档案时读取 `AGENTS.md`，按任务路由检索，不预载全库。

### 3.4 scripts/wb_hook.py

统一 Hook 入口，从 stdin 读 JSON，不调用模型、不联网、不修改业务文件。

必须处理三个事件：

| 事件 | 行为 |
| --- | --- |
| PostToolUse | 记录 Write/Edit/MultiEdit 的目标文件；检查工具结果，失败不登记 |
| Stop | 按变更类型执行验证；失败阻断；超过重试上限后放行并报告 BLOCKED |
| PreCompact | 把变更文件和最近验证状态写入台账 |

必须满足：

1. 状态按“项目根目录 + session”隔离，不能只用 session_id。
2. 代码变更识别要包含 Bash 场景：可以从工具输入中的命令文本提取被修改的源码路径；无法可靠判断时，至少把本次会话标记为“存在未追踪变更”，Stop 时要求验证，不能静默放行。
3. 文件分类：源码、工程配置、文档、其他；只忽略 `.git`、`node_modules`、`.venv`、`__pycache__`、`.codebuddy`、`.trae`、`.workbuddy` 等目录。
4. 从当前目录向上查找 `.codebuddy/verify.json`，直到项目根或文件系统边界。
5. 验证失败时把退出码和输出尾部返回给 Agent；同一失败最多自动回炉 3 次。
6. 重试计数必须考虑内容变化：建议用“变更文件 + 文件内容哈希或 mtime”生成签名，避免文件持续修改导致计数失效，也避免修好后仍沿用旧计数。
7. 项目缺少验证配置时阻断，并提示两种出口：建立配置，或写 `{"skip": "原因与手工验证方式"}`。
8. 纯文档变更只运行 `doc` 命令；无文档命令时放行。
9. Hook 自身异常时不要硬阻断：记录日志到状态目录，并输出允许继续的 JSON，附带错误位置。

输出约定：允许继续时输出 `{"continue": true}`；阻断时输出 `{"decision": "block", "reason": "..."}`。如果官方文档对 Stop 的阻断方式有不同规定，按官方文档实现，并在 README 写明。

### 3.5 install.py

行为要求：

- 默认安装到 `~/.codebuddy`，支持 `--config-dir` 和 `--dry-run`
- 修改前备份 `CODEBUDDY.md` 和 `settings.json` 到 `backups/<时间戳>/`
- `CODEBUDDY.md` 只替换受管区块，保留用户原有内容
- `settings.json` 只合并自己管理的 Hook 条目，保留其他键和其他 Hook
- 重复执行不产生重复区块或重复 Hook
- `--dry-run` 不写任何文件
- 原 JSON 损坏时停止并报错，不覆盖原文件
- 复制 `agents/`、`skills/`、`scripts/` 到配置目录

安装后 `settings.json` 中应包含类似结构（命令路径按实际配置目录替换）：

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit|MultiEdit|Bash",
        "hooks": [
          { "type": "command", "command": "python3 \"~/.codebuddy/scripts/wb_hook.py\"" }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          { "type": "command", "command": "python3 \"~/.codebuddy/scripts/wb_hook.py\"" }
        ]
      }
    ],
    "PreCompact": [
      {
        "hooks": [
          { "type": "command", "command": "python3 \"~/.codebuddy/scripts/wb_hook.py\"" }
        ]
      }
    ]
  }
}
```

### 3.6 examples/verify.json

```json
{
  "version": 1,
  "timeout_seconds": 300,
  "commands": {
    "build": [],
    "test": [],
    "lint": [],
    "doc": []
  }
}
```

### 3.7 tests

`test_hook.py` 至少覆盖：

- 无变更放行
- 纯文档无配置放行
- 代码变更缺配置阻断
- 验证命令通过放行
- 验证失败阻断并带输出
- 连续失败达到上限后放行并标记 BLOCKED
- `skip` 声明放行
- 非法 JSON 输入放行
- 子目录运行能找到根目录配置
- 不同项目状态互不污染

`test_install.py` 至少覆盖：

- 全新安装文件齐全
- 保留已有 `CODEBUDDY.md` 内容和 `settings.json` 其他键
- 重复安装幂等
- `--dry-run` 不落盘
- 损坏 JSON 不被覆盖

## 4. 执行阶段

阶段 A：环境检查与官方文档核对。输出差异清单后停止，等确认。

阶段 B：实现目录、规则、子代理、Skills、示例配置。不写 Hook 逻辑。

阶段 C：实现 `wb_hook.py` 与测试，先跑单元测试，全部通过再继续。

阶段 D：实现 `install.py` 与测试，用临时目录模拟安装。

阶段 E：真实安装到 `~/.codebuddy`，重启 WorkBuddy Code CLI，做端到端验收。

每个阶段结束给出：完成了什么、运行了什么命令、结果、下一步。

## 5. 端到端验收

准备两个临时项目：

项目 A（能通过）：有 `src/main.c` 和 `.codebuddy/verify.json`，命令为 `cc -fsyntax-only src/main.c`。

项目 B（会失败）：测试命令为 `false`。

依次验证：

1. 在 A 修改源码后结束任务，应运行验证并通过。
2. 在 B 修改源码后结束任务，应被阻断并显示退出码与输出。
3. 重复 B 三次，应停止回炉并标记 BLOCKED。
4. 只改 `README.md`，不应触发编译类命令。
5. 在项目子目录启动，应能找到根目录 `verify.json`。
6. 在另一个项目操作后回到 A，验证状态不应串项目。
7. 用 Bash 修改源码后结束任务，应触发验证。
8. 提一个无关项目的通用问题，不应加载知识库规则。

## 6. 回滚

```bash
ls ~/.codebuddy/backups/
```

恢复对应时间戳下的 `CODEBUDDY.md`、`settings.json`，删除套件新增的 `agents/verifier.md`、`scripts/wb_hook.py` 和 `skills/` 下三个技能目录，重启 CLI。

## 7. 给本地 Agent 的启动提示词

```text
阅读 WorkBuddy本地重建教程.md，按阶段 A→E 执行。

约束：
- 先核对 WorkBuddy Code CLI 当前版本的 Hooks、子代理、Skills 官方字段，再写代码。
- 不改 WorkBuddy 内核，只写用户级 ~/.codebuddy 配置和套件。
- 强制验收只用确定性命令，不使用 lite/Flash prompt hook。
- 知识库只按需加载，不得进入全局规则。
- 修改前备份，安装器必须幂等，支持 --dry-run。
- 修复教程第 3.4 节列出的全部问题，特别是项目隔离、Bash 变更、向上查找 verify.json、重试计数。
- 每阶段结束报告命令与结果；测试不通过不要进入下一阶段。

完成后给出：文件清单、测试输出、安装位置、端到端验收结果、未解决风险。
```

## 8. 完成标准

- [ ] 所有单元测试通过
- [ ] 两个临时项目的端到端验收通过
- [ ] 重复安装不产生重复配置
- [ ] 备份可恢复
- [ ] README 写明安装、验证配置、回滚和官方文档差异
- [ ] 未运行或无法验证的项明确标注，不用“应该可以”代替
