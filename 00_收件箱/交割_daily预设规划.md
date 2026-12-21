---
类型: 清单
状态: 进行中
标签: [AGENT, 交割, DSH, Agent预设, daily]
创建: 2026-12-17
适用范围: 待处理
文档角色: 计划
检索策略: 材料处理
最后核验: 2026-12-17
---

# 交割文档：daily Agent 预设规划（2026-12-17）

> 用途：跨会话 / 跨模型交接件。只交接用户意图、事实更正、已验证环境、可落地规划、授权边界、下一项动作。
> 本文是**探讨阶段的快照**，不是执行记录。截至本文，daily 预设未创建、两社区插件未安装；唯一落盘动作是 §6 的 GitHub 链路修复。
> 冲突时以用户最新原话（§2）、本机实测（§4/§6）和社区插件 README 原文（§5）为准。

## 1. 一句话现状

用户要建一个日常默认 Agent 预设 `daily`（基于 standard 改，目标是压短任务耗时与 token）。网页端草案经三轮核查被证明有**三处硬伤**（遗留文件格式、`dsh-tool-manager` 不存在的误判、漏掉社区插件池），修正后规划变成"装两个社区插件 + 在现有 bundle 追加 `preset-daily` + 用工具管理器分组"。用户中途要求"先解决 GitHub 链接问题"，该问题本轮已解决；daily 本身仍在探讨，**未授权落地**。

## 2. 用户意图与授权边界（verbatim）

- **m00001**：创建便捷式日常 agent 预设 daily，以 standard 为基准修改，解决"短任务耗时也长"和"token 剧烈消耗"。草案要点：基于 standard 复制、id=daily、不改原版；产物 `agent.cordis.yml` + `preset.yml`；常驻工具只留 bash / 文件读写 / 联网搜索，subagent / Skills / plan / todo / goal 收为按需或关闭；优先用 dsh-tool-manager 分组，按需组需 `tool_list` 打开；系统提示词写"节点式规划规则"（仅**任务启动 / 阶段切换 / 遇阻塞**三类节点规划，阶段内常规步骤不重复规划）；用三类任务验收；**不做** Router/Worker 双层架构、不配模型路由、不改 standard。
- **m00001 明确定位**："现在就是很探讨它的优化和可改点"——探讨阶段，**未授权创建预设 / 安装插件 / 改配置**。GitHub 链路修复（m00115）是用户单独追加的、已完成的授权动作。
- **m00071（verbatim）**："在规划一下，你现在只考虑已有的插件、技能，但你却遗漏了，插件是可以下的，所以在插件市场或 GitHub 上可以下载的插件，适合 dsh 的插件都算是本机可安装的预备插件，你漏了插件池"——规划必须把**可安装社区插件**计入预备池。
- **m00115（verbatim）**："先解决 GitHub 链接问题"——已执行完毕（§6），当前无待执行的授权动作。

## 3. 三轮事实修正（避免重蹈覆辙）

| # | 最初判断（错误/不全） | 修正后结论 | 依据 |
|---|---|---|---|
| 1 | 产物是 `agent.cordis.yml` + `preset.yml` 两个文件 | **遗留格式**。旧目录 `$DSH_HOME/.agent-presets/<id>/` 已无人读取。现代方式：装一个 bundle，其 `cordis.patch.yml` 用 `- insert: - id: preset-<id> name: '@deepseek-ai/dsh-agent-preset' config: {...}` 声明预设 | dsh-doc skill `references/compositions.md:65` |
| 2 | 本机没有 dsh-tool-manager、没有 `tool_list`，草案机制不成立 | `dsh-tool-manager` 是**社区插件**（非官方内置），本机已装集里没有不等于不存在；它正是草案描述的 per-preset 分组 + `tool_list` 按需机制，且适配本机 DSH 版本 | GitHub README（§5.1）；用户 m00071 纠正 |
| 3 | "插件启用是 profile 全局，preset 只决定工具行" → 工具无法 per-preset 收起 | 两层不矛盾：插件本身 profile 级全局启用，但 dsh-tool-manager 提供的**工具可见性按 preset 独立配置** | dsh-tool-manager README §开启或关闭工具 / 不同 Agent Preset 可以使用不同的工具配置 |

> 教训：查"是否可用"必须区分**本机已装 / 官方 optional / 社区可装**三个池，不能从已装集缺席推出机制不存在。

## 4. 本机环境事实（实测，2026-12-17）

| 项 | 值 |
|---|---|
| DSH 版本 | `@deepseek-ai/dsh-base` / `dsh-web-app` 均 `0.3.0-rc.1` |
| DSH 安装目录 | `D:\Program Files\DeepSeek\resources\app.asar\dsh\node_modules\@deepseek-ai\dsh` |
| 当前 profile | `desktop`；`DSH_PROFILE_DIR=C:\Users\17107\.dsh\profiles\desktop`；`DSH_HOME=C:\Users\17107\.dsh` |
| 当前 GUI | `http://127.0.0.1:50473`（插件文档里写的 3080 不适用，以实际为准） |
| Node | `v24.14.0`（满足 dsh-tool-manager 要求的 `^24.22.3 \|\| >=26.13.1`） |
| standard 骨架 | `D:\Program Files\DeepSeek\resources\app.asar\dsh\node_modules\@deepseek-ai\dsh-web-app\presets\standard.patch.yml`（136 行） |
| 现有自定义 bundle | `@local/dsh-custom-presets` → `C:\Users\17107\Documents\deepseek-harness\default-workspace\dsh-custom-presets`，含 `preset-qoder` / `preset-workbuddy` / `preset-dsh-executor` |
| 已启用社区插件 | `@liustack/modsearch 5.10.17`、`dsh-better-sidebar 0.35.1`、`@nanmicoder/dsh-agent-teams 0.1.34`、`dsh-boot-suite 2.16.18`、`dsh-purge-community 1.8.2`（overrides 含 system-prompt）、`@local/dsh-custom-presets 1.0.0` |

**standard 常驻插件面**（`standard.patch.yml` 实际清单）：persona(prefix=`You are a helpful AI assistant.`) → agent-instructions(maxBytes 65536) → time-context → tool-bash(win 禁用)/tool-pwsh(非 win 禁用) → tool-fs → tool-fs-search → tool-jobs → tool-schedule → skill-filesystem + tool-skill → command-goal + tool-goal → `planning` 组(plan-mode 长 section) → `compaction` 组(compaction-basic / command-compact / tool-result-pruner 8192) → `delegation` 组(subagent-control / subagent / subagent-fork / workflow-ptc / tool-workflow) → tool-ask-user → tool-todo → tool-web → tool-cordis → present → tool-document → tool-plugin-manager → tool-plugin-market(disabled)。

> 收起工具的正确做法：在 preset `config.plugins` 里**不列出**该工具行（`disabled: true` 只是不激活、行仍在），或交给 dsh-tool-manager 按 preset 策略过滤。
> `dsh-purge-community` 有 system-prompt override，persona prefix 注入与之可能交互，写提示词时需实测。
> bundle 安装后现有 session 保留旧 revision；新行为需**新会话**验证，选择器通常安装后即可见。

## 5. 社区插件池（草案漏掉、本轮补齐）

### 5.1 dsh-tool-manager —— 解决"工具面常驻占 token"

- 仓库：https://github.com/pan17/dsh-tool-manager ，适配 `>=0.3.0-rc.1 <0.4.0-0`，README 明确 0.3.0-rc.1 已验证。
- 机制：按 Agent Preset 独立配置；每工具/组三档——**常驻**（完整 schema）/ **按需**（只声明组名+描述，模型调 `tool_list({group})` 打开）/ **关闭**（整组不声明）；组内成员可单独禁用；支持跨 preset 复制配置、压缩后保留最近 N 个按需组。
- token 估算按 4 字符/token，可直接看到"收起一组省多少"（PTC 下口径不同：SDK 成员块字符数/4 + 平台常数卡）。
- 另有 MCP 按需模式（`tool_find({group})` 只返回 schema 不改状态），依赖供应商允许未声明工具名。
- 安装：`dsh plugin --profile desktop add dsh-tool-manager`（README 原文为 desktop profile）；WebUI 设置 → 工具管理；文档端口 127.0.0.1:3080（本机以 50473 为准）；Node 要求 `^24.22.3 || >=26.13.1`（本机满足）。

### 5.2 dsh-plugin-save-token —— 解决"token 剧烈消耗"

- 仓库：https://github.com/vibe-any/dsh-plugin-save-token
- 能力：结构感知压缩（管道表格头 60 行 + 中段带行号步进采样 + 尾 40 行）、均匀 JSON 走 TOON 无损重编码、压缩前经 dsh spillStore 落盘可一键还原、90 秒窗口跨轮去重、never-worse 双门控（≤72% 且绝对省≥500B 且 token 严格下降）、错误行保护、上下文 >120k token 触发 compaction（10 分钟冷却）、全链路计量 + dashboard。
- 官方 A/B：token 5.25M→4.32M（−17.6%），成功率 48/48 零损伤，缓存命中 90.0%→90.7%。
- 安装：README 原文 `dsh plugin --profile web add dsh-plugin-save-token`（**本机 profile 是 desktop，实际安装参数需确认，勿照抄 web**）；需 PATH 有 `pnpm`。
- 注意：它是 **profile 级全局生效**，不按 daily 独立；若只想 daily 省 token，需接受全局开启。

## 6. GitHub 链路修复（本轮唯一已落盘动作，已完成）

### 6.1 根因

本机 hosts 把 `github.com` / `raw.githubusercontent.com` / `api.github.com` 全部硬解析到 `127.0.0.1`；`Steam++.Accelerator`（Steam++ 加速器，监听 `0.0.0.0:443`）以两张 `CN=SteamTools Certificate` 根 CA 做 MITM 转发。于是三条链路各自卡住：

| 链路 | 卡点（错误原文） | 修法 | 状态 |
|---|---|---|---|
| `curl` | `CRYPT_E_NO_REVOCATION_CHECK (0x80092012)`（CRL 吊销检查失败） | `--ssl-no-revoke`（**无需 -k**） | ✅ `HTTP=200 SSL_verify=0` |
| `read_page`（modsearch） | `firecrawl/keenable does not fetch the private or reserved target ... -> 127.0.0.1`（私网 SSRF 拒绝） | `modsearch config set allowPrivateNetwork true` → local engine | ✅ local fetch 200，已抓到 tool-manager README 全文 |
| `web_fetch`（Node） | `UNABLE_TO_VERIFY_LEAF_SIGNATURE: unable to verify the first certificate`（Node 不读系统 CA 存储） | 导出 MITM CA → PEM + `NODE_EXTRA_CA_CERTS` | ⚠️ 配置已落，**需重启 DSH** 生效 |

### 6.2 已落地的改动

1. `C:\Users\17107\.dsh\steamtools-ca.pem`：两张 SteamTools 根 CA（thumb `A74CBEA49B466EA69719FEC0D2BEEB06A7D61214`、`0D23D3D078D3ABA725D9CC34916F708246BADC17`），2832 字节。
2. User 级环境变量 `NODE_EXTRA_CA_CERTS` = 上述 PEM 路径（新进程可读；当前 DSH 进程是启动前设置，故本会话 `web_fetch` 仍失败，**重启后自动恢复**）。
3. `C:\Users\17107\.modsearch\config.json` 写入 `allowPrivateNetwork: true`。
4. 新进程实测：`raw.githubusercontent.com`、`api.github.com`、`github.com` 三者 fetch 均 `200`。

### 6.3 代价与回滚

- `allowPrivateNetwork: true` 是 modsearch **全局**开关，之后对私网地址不再拦截（仅在用户主动给 URL 时访问，风险可控）。要收紧：`modsearch config set allowPrivateNetwork false`，代价是 `read_page` 重新抓不了 GitHub，改用 `web_fetch`（重启后）或 `curl --ssl-no-revoke`。
- Node CA 若不想要：`[Environment]::SetEnvironmentVariable('NODE_EXTRA_CA_CERTS',$null,'User')` 并删除 PEM。

## 7. 修订后的四阶段规划（待授权，尚未执行）

- **阶段 0 — 装两社区插件**：`dsh plugin --profile desktop add dsh-tool-manager`；save-token 命令的 profile 参数先确认（README 写 web / 本机 desktop），再 `dsh plugin --profile <确认后> add dsh-plugin-save-token`。装完重启 DSH（同时让 §6 的 Node CA 生效）。
- **阶段 1 — 建 daily 骨架**：在 `@local/dsh-custom-presets/cordis.patch.yml` 追加一个 `- insert: - id: preset-daily ... config: {...}` 块（**复用已装 bundle，不新建目录/不重装**）；`persona.prefix` 放精简版"节点式规划规则"（§2）；保留 compaction 组；id=daily、order 自定（现有 20/21/22）。**不改 standard.patch.yml**。
- **阶段 2 — 工具分组**（WebUI 设置 → 工具管理，选 daily）：常驻 = pwsh / fs / fs-search / web 搜索 / present；按需 = subagent/workflow / skill / goal / plan / todo / jobs / schedule；关闭 = 确定不用的。这一步替代草案里"改 config.plugins 行"的手工做法。
- **阶段 3 — 三类任务验收**：按 m00001 的三类任务跑（单文件修改 / 两步搜索 / 两阶段小任务），看规划是否只发生在启动、阶段切换、阻塞三处；用工具管理器 token 估算 + inspector-profile per-turn 统计 + save-token dashboard 交叉量化。新会话验证（旧 session 保留旧 revision）。

## 8. 待确认点

1. daily 是否接受 save-token **全局**开启（它不按 preset 独立）。
2. save-token 安装命令的 profile 参数：README 原文 `web`，本机实际 profile `desktop`，安装前确认。
3. WebUI 端口用本机实际的 `50473`（插件文档 3080 不适用）。
4. daily 的 order 编号与是否影响现有 preset 顺序。

## 9. 直接依赖证据

- dsh-doc skill（`D:\Program Files\DeepSeek\resources\app.asar\dsh\node_modules\@deepseek-ai\dsh-agent-preset\skills\dsh-doc`）：`references/compositions.md:65`（遗留格式）、`references/composition-reference.md`、`references/packages.md`（620 行，无 dsh-tool-manager）、`references/locate-docs.md`。
- `standard.patch.yml`：`D:\Program Files\DeepSeek\resources\app.asar\dsh\node_modules\@deepseek-ai\dsh-web-app\presets\standard.patch.yml`（1–136 行全文已读）。
- 社区入口：https://github.com/dsh-market/dsh-market 、https://github.com/awesome-dsh-plugin/awesome-dsh-plugin 、https://github.com/topics/dsh-plugin
- 两插件 README 经 `curl -k` / `read_page` 抓取核实（§5）。
- 本机实测环境见 §4，链路修复实测见 §6。

## 10. 下一项动作

等用户两点确认（§8 的 1、2）后，按 §7 阶段 0→3 顺序执行；执行前先重读本文 §3 的三条修正，避免回退到错误前提。**在明确授权前，不创建预设、不装插件、不改配置。**
