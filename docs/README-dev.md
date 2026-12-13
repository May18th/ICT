# ICT：城市内涝跨部门决策智能体

> **工程版说明**（给要装环境、跑复现、改代码的人）。面向评委的精简主页在仓库根的 [`README.md`](../README.md)。
>
> 本文档位于 `docs/` 下，**下面所有命令都在仓库根目录执行**（`cd agent_poc`）。

给排水防涝应急处置的推演工具。输入一场降雨和一套台账，输出谁负责、先做什么、缺多少资源；
每条结论都能定位到台账里的原文行。

结论由本地规则引擎算出，语言模型只负责把结果写成人话，不参与判定。

## 项目目标

外部知识引用可通过 `external_items_to_tool_result` 转成现有证据信封后再进入决策校验；`equipment_decision_agent`（历史对照，已于 2026-11-05 从本机平台下线，以下为历史观测）的四段式报告则通过 `parse_business_report` 独立解析，不与 JSON 决策契约混用。

- 用通用 Schema 表达决策请求、证据、选项、风险、审批和反馈。
- 用状态图串联“证据 → 决策 → 校验 → 审批 → 执行 → 反馈 → 进化”。
- 验证有限重试、证据一致性校验、结构化失败和 JSON 状态序列化。
- 验证候选策略经过评测后才能发布，失败时保留旧版本并支持回滚。

## 快速开始

要求：Python 3.12 和 [uv](https://docs.astral.sh/uv/)。不用自己装 Python —— uv 会按 `pyproject.toml` 自动取 3.12。

```powershell
uv sync --locked
uv run --locked pytest -q
```

起网页 —— 浏览器打开 http://127.0.0.1:18765/ ，六个页面都从首页进（首次访问 2.5D 大屏会自动生成，约 1 秒）：

```powershell
uv run --locked python -m decision_poc.web_demo --port 18765
```

一条命令生成并核对全部对外说明（测试、数据集、数据核对、布局、回放、实体表、推演、反事实、Skill 编排、P8 评测、MCP 契约、P9 进化、P11 消融与锚定、108 项自检）：

```powershell
uv run --locked python scripts/reproduce.py            # 全量，约 45 秒（本机实测 25/25 步通过）
uv run --locked python scripts/reproduce.py --fast     # 跳过 pytest 与 P9 进化，只核对数字
uv run --locked python scripts/reproduce.py --list     # 只看会跑哪些步骤
```

期望末行 `结果：25/25 步通过`（`--fast` 为 22/22）；明细写 `artifacts/reproduce/summary.json`（已被 .gitignore 忽略）。
脚本只比对、不改数字：任一期望不成立即退出码 1，并把失败步骤的原始输出打出来。

一条命令核对全部对外宣称数字（六步、P8 评测、P9 双会话进化、MCP 工具数；任一项漂移即失败）：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.evidence_check
# 期望末行：对外数字自检：108/108 项一致（期望的校验值 9bc727220c3240e4）
```

期望值固定在 `samples/eval/evidence_expectations.json`；改数字必须改期望文件并同步 README/报告/对外说明，
不允许为过检放宽期望。报告见 [对外数字自检报告](reports/evidence-check-report.md)。

数据核对：逐条核对**数据来源分级、高程基准、跨字段一致性**，不通过即退出码 1：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.data_gate
# 期望：PASS facts=60 errors=0 warns=1
# 报告：加 --out docs/reports/data-gate-report.md（reproduce.py 第 8 步会自动生成）
```

它回答的是另外三个模块都不回答的问题：这份数据里哪一条是实测、哪一条是推导、哪一条是假设。
`deduction.verify_rules` 只校规则出处，`provenance` 只校运行时 claim，`evidence_check` 只校对外数字，
三者都不管"CSV 里这个数到底是台账还是占位"。来源标注写在 `samples/gate/data_provenance.json`，
**不改数据集 CSV**——改 CSV 会让 `manifest.json` 里的校验值和上面的 108/108 一起变。
眼下唯一的 warn 是「50 条未逐条标注来源，按数据集自述记为 synthetic」：这是当前真实状况，
不是可以忽略的提示，对外说明不得把这一批说成实测值。

运行技术基线：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -c "from decision_poc.baseline import run_technical_baseline; print(run_technical_baseline())"
```

生成资产清单与本体候选（都不联网）：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.asset_manifest       # -> samples/assets/manifest.json
uv run --locked python -m decision_poc.ontology_bootstrap   # -> samples/assets/ontology_candidates.json
```

导入城市内涝最小数据集（19 个资产：17 合成 + 2 真实公开预案，含治理字段与版本有效期）：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.urban_dataset        # -> samples/assets/urban/manifest.json
uv run --locked python -m decision_poc.health --dataset samples/assets/urban
```

预期 `assets=15 types=12 modalities={'image': 1, 'table': 8, 'text': 6}`；健康检查全绿。
数据集说明见 [samples/assets/urban/README.md](../samples/assets/urban/README.md)，
推演标准答案见 [核心事件 Ground Truth](urban-scenario-ground-truth.md)。

跑六步跨部门推演（规则来自 `samples/rules/`，每条带原文行号并在加载时校验）：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.deduction --event WO-20261029-007 --as-of 2026-10-29T09:40:00+08:00
uv run --locked python -m decision_poc.deduction --event WO-20261029-007 --as-of 2026-10-29T09:40:00+08:00 --record artifacts/ledger
uv run --locked python -m decision_poc.deduction --event WO-20261029-007 --as-of 2026-10-29T09:40:00+08:00 --json
```

预期：三类冲突 C1/C2/C3、资源缺口 2 台、`隔离风险源` 序位在 `抽排` 之前；`--record` 把结论写成 claim 落进溯源账本并打印 `verify=True`。

跑五个 Skill 的编排（事件理解 → 影响分析 → 资源检查 → 跨部门推演 → 证据审计）：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.skills --event WO-20261029-007 --as-of 2026-10-29T09:40:00+08:00 --caller-labels ORG-EMERG
uv run --locked python -m decision_poc.skills --event WO-20261029-007 --as-of 2026-10-29T09:40:00+08:00 --caller-labels ORG-ROAD   # 越权身份：推演被拒
uv run --locked python -m decision_poc.skills --manifest > samples/nexent/skills.json                                          # 重新生成绑定表
```

预期：末行打印 `claim 15/15 通过  引用完整率 1.00`；换 `ORG-ROAD` 后状态变 `partial`、可发布为 `否`，终止原因写明依据不可见。
Nexent 侧只需消费 `samples/nexent/skills.json`（顺序、请求 Schema、工具绑定、失败语义），说明见 [samples/nexent/README.md](../samples/nexent/README.md)。

跑反事实（CF1–CF3：改一个输入后重放同一套规则，取与基线的差异）：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.counterfactual --case all     # CF1 / CF2 / CF3
uv run --locked python -m decision_poc.counterfactual --case CF2 --json
```

预期：CF1 封路使 J-01↔J-02 从 820 m/1.2 分钟变为 3860 m/6.3 分钟（绕行经 R-102/R-103/R-104）；CF2 库存 6→2 台、缺口 2→6 台、A-03 本片区需 6 台（缺 3）、B-01 需 2 台（缺 2），优先保障 A-03；CF3 开挖面暴露等级 orange→red、新增二次风险；越权身份退出码 2 且不返回空差异。

跑 MCP Server（stdio，JSON-RPC 2.0，不依赖任何 MCP SDK）：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.mcp_server --list-tools     # 打印 15 个工具的参数结构
uv run --locked python -m decision_poc.mcp_server                  # 进入 stdio 服务循环
```

一行请求做自检（Windows 下用单引号包 JSON，管道进进程）：

```powershell
'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' | uv run --locked python -m decision_poc.mcp_server
```

15 个工具，按 `TOOL_GROUPS` 分四个互斥分区（一个工具只属于一个分区）：

| 分区 | 数量 | 用途 |
| --- | --- | --- |
| `decision` | 10 | 检索、取证、追溯、冲突、分配、反事实 |
| `presentation` | 3 | 渲染作业、状态查询、结果对比 |
| `bootstrap` | 1 | 装配期的资产查找 |
| `collaboration` | 1 | 多智能体协同编排 |

名称与分区**以 `samples/nexent/tools.json` 为准**，该文件与代码同源、由 `tests/test_nexent_tools.py` 锁死。
本文不复述清单：手抄一份就会和代码各说一套（曾出现过文档写 "12 个"、实际 15 个的口径漂移）。
需要看具体名字就打开该 JSON，或跑 `uv run python -m decision_poc.mcp_server --list-tools`（打印全部 schema 后退出）。
全部返回既有 `ToolResult` 信封；失败返回 `status="error"` 且不返回伪造数据。
可视化三个工具做工具分组隔离（`--groups decision|presentation|bootstrap`），推演循环里看不见渲染工具。
`scene_render` 只接受状态记录 id 与策略参数（不接受位姿/材质/镜头），作业落盘即返回——引擎没起只体现为 `delivery=pending`，不算失败。
推演、冲突与分配工具需要 `caller_labels`：结论引用了调用方不可见的依据时返回 `PERMISSION_DENIED`，而不是删掉依据照给结论。
调用日志用 `--log artifacts/mcp_calls.jsonl` 落盘（缺省写 `artifacts/visual/tool_log.jsonl`，与 Web 端工具日志面板同一份），
`trace_id` 随请求透传到 `context.trace_id` 并写进日志；每条带 `origin`（`mcp` / `manual`），演示时能分辨是谁触发的渲染。

测试使用 Pydantic AI 内置 `TestModel`，无需 API Key，不会连接真实模型、调用 Nexent 或执行生产动作。
Nexent 传输层单测全部使用 `httpx.MockTransport` 回放 SSE，同样不触网。

## 入口

`python -m decision_poc.web_demo --port 18765` 起服务后：

| 路径 | 是什么 |
| --- | --- |
| `/` | 门户首页：五个问题各一个入口 + 平台状态（Agent 版本 / MCP 工具 / 验收口径） |
| `/workbench` | 证据工作台：问一句，每条结论点开是台账那一行；含工具轨迹、自检与重跑 |
| `/map2d` | 2.5D 俯视大屏：真实底图 + 场景路网，积水 / 封路 / 泵站 / 跨区调泵，六步可播放 |
| `/data` | 数据来源：哪些是真实、哪些是编写、哪些由台账算出 |
| `/limits` | 「能力边界与已知误差」：同一道题三组对照（给工具 8/8、不给工具 2/8、逼它编造）+ 自己交代的偏差 |
| `/evolution` | 策略版本与调整记录 |
| `/status` | 运行自检（内部核对页，不对外链） |

Windows 一键起演示环境（检查容器 → 拉起未运行的容器 → 取北向 key → 起工作台 → 打开门户）：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start_demo.ps1
# 只体检不改状态：
powershell -ExecutionPolicy Bypass -File scripts\start_demo.ps1 -CheckOnly
```

离线部署自检（镜像 / 容器 / 端点 / 断网证据）在 `deploy/nexent/offline/verify-offline.sh`。

## 当前范围

已完成：

- 通用决策 Schema 与 JSON 兼容状态；
- 模拟证据工具、模拟动作工具和模拟审批；
- 可重试/不可重试错误与有限重试；
- 关联 ID、证据来源、版本和内容一致性校验；
- 缺少审批或审批拒绝时阻断执行；
- 反馈记录、候选策略、评测校验、发布和回滚；
- LangChain 同步/异步适配；
- Nexent 北向传输层（SSE 聚合、幂等键、401/429/冲突错误映射，默认不联网）；
- Nexent SDK 传输层（无平台环境时的内嵌路径，可选依赖）；
- 北向链路实测验证（本机 Nexent v2.7.0，SSE → 结构化决策）；
- 城市内涝主链路 Nexent 集成实测：MCP-over-SSE（15 工具）+ 当前主 Agent 发布 v34（DeepSeek-Chat）+ conversation 290 的 8/8 结论一致性；协同 conversation 291 与离线指纹一致，重复协同 3/3 通过（详见证据索引）；
- 多模态数据资产标识（表格 / 文本 / 图片统一登记、结构摘要、标准引用、可引用定位）；
- 本体半自动构建（种子本体 → 规则抽取 → 置信度分档 + 跨文档多跳证据 + 合并计划）；
- 城市内涝语义孪生层（孪生对象是职责与状态，不是实时水体）+ 六步跨部门推演 + 三类职责冲突 + 反事实重放（P4–P6）；
- 五个 Skill 编排与 15 个 MCP 工具（9 个决策语义 + 4 个可视化 + 1 个协同，含权限收口、trace_id、失败语义、工具分组 allowlist）（P6/P9/P10）；
- P8 评测：22 个事件用例、七项指标口径与改进前后对比；
- P9 决策层：推演输出片区决策输入、稀缺资源分配策略、偏差归因 + 评测校验 + 回滚的受控演进流程；
- P9.1 持续进化：分层决策记忆（离线同构）+ 人工评审第二反馈通道 + 语义化策略版本标签；
- P9.2 浏览器进化对比面板：`/evolution` 一屏展示双会话、评审、版本标签与真实事件分配；
- P10 可视化工具层：决策状态记录（`snapshot_id` 内容哈希）→ UE 渲染作业 → 引擎 ack 的异步流程，
  3 个 MCP 工具（`scene_render` / `scene_compare` / `asset_lookup`）+ 工具分组 allowlist，
  让"智能体决定调策略 → 自动调可视化工具 → 场景呈现变化"可核对而不是人工切镜头；
- P10.1 实体重投影与绑定表：把决策层 `TW-*` 投影成场景实体（`twin_id ↔ 布局几何 ↔ Actor tag`），
  回放高亮的 19 个对象里 16 个可画、3 个无几何显式记入 `unrepresented`（不静默丢），
  同一真源逐位一致、`projection_hash` 可当场核对；
- 平台技能仓库：2 个 `SKILL.md` 上传到 Nexent 技能仓库（`skill_id=2/3`，正文逐位一致，幂等脚本 `deploy/nexent/upload_skills.py`）；
- 平台界面取证：`deploy/nexent/capture_platform_ui.py` 一命令出 3 张可核对截图（技能仓库 / 智能体 / MCP 连通性校验），
  每页"必须出现的文字"写成断言，图被换过 `evidence_check` 立刻失败；
- 对外数字自检：一条命令核对 108 项宣称证据（含漂移检测，改坏即退出码 1）；
- P11 消融阶梯：五档配置 × 22 用例的同口径指标、leave-one-out（逐例剔除）稳健性与**精确符号翻转检验**（2²² 全枚举、零随机、无种子）（`decision_poc.ablation`，报告 `docs/reports/p11-ablation-report.md`）；
- P11 决策锚定包：`H(o),H(Z),H(a*),meta` 哈希链提交 + 链下原文复核，改一个字节即检出（`decision_poc.anchoring`，表述仍是哈希链审计日志，不宣称区块链）；
- 技术基线与风险记录。

暂不做：

- 固定行业业务流程和主题专属逻辑；
- 生产环境 Nexent / 数据库 / 生产工具接入（当前只在本地 Docker 演示环境做实测验证）；
- 完整业务 UI；
- 最终行业评价指标。

## 架构边界

| 组件 | 职责 | 当前边界 |
| --- | --- | --- |
| LangGraph | 唯一流程编排器、状态流和终止路由 | 不引入第二套 Agent Loop |
| Pydantic AI | 生成类型化决策输出 | 当前使用无凭据的 `TestModel` |
| 确定性 Python 规则 | Schema、证据校验、审批校验、版本发布和回滚 | 不绑定行业规则 |
| LangChain Core | 同步/异步 `Runnable` 演示和评测适配 | 不负责流程编排 |
| httpx 传输层 | 调用 Nexent 北向 `/nb/v1/chat/run`、聚合 SSE、映射错误 | 不做编排，不影响离线路径 |
| Nexent SDK 传输层（可选） | 无平台环境时内嵌运行 Nexent Agent | 需手动装 `nexent`，不验证北向契约 |

## 边界

- **没有实时采集，也没有控制回路。** 这是离线场景推演，不接 SCADA，不向现场下发指令。
- **台账是构造的评测场景**：工单、部门、库存、告示均为编写内容。底图是成都真实路网
  （© OpenStreetMap 贡献者，ODbL 1.0）；路名使用场景代号，与底图路名不重叠。
- **产流参数含假设**：ψ=0.70 取自 GB 50014，汇水面积按台账反算，堵塞率 10% 为假设。
  逐条列在 `/limits`。
- **尚未在真实业务中投用过。** 目前是一套完整跑通的方案验证，不是已上线的系统。

## 与 Nexent 的关系

默认离线（不联网、不带凭据），需要时才通过北向 API / MCP 接入 Nexent v2.7.0。
接入后平台 Agent 调 MCP 工具产出的六步结论与离线推演 8/8 一致，两轮对话记录见
`samples/nexent/live/`（`conversation_120.json` 是换模型后的首测，
`main_v19_baseline.json` 是当日基线复采）。

`NexentAdapter` 是离线适配边界：只把 `DecisionRequest` 转成可传输的 JSON 负载并调用注入的
传输函数，默认不联网。`NexentHttpTransport` 承担真实接入，走官方北向 `/nb/v1/chat/run` SSE
契约（Bearer API Key + `Idempotency-Key`），只在显式构造时才联网；审批、评测和回滚校验逻辑不变。

策略演进通过 `evaluate_and_apply` 执行离线评测校验：候选策略只有在 `EvaluationReport.passed`
为真时才升为 active 版本，评测失败则保留当前版本并记录拒绝历史。`run_evolution_showcase()`
可重复演示一次发布和一次拒绝路径。

## Nexent 平台接入（已验证：8/8）

赛题 3 的「基于 Nexent 可运行」不是"能连上"，而是"平台 Agent 调工具产出的结论与离线一致"。仓库保留了本机
Nexent **v2.7.0** 的外部实跑快照，当前主 Agent 快照为 v34（`urban-mcp-v5`），模型为 DeepSeek-Chat。早期接入的公有云模型走华为 ModelArts，已于 2026-11-06 停服，
主/协同 Agent 因此改挂平台已注册的 DeepSeek-Chat（`MODEL_IDS` 默认 5），
v19 / v24 文字属于历史记录，当前版本、链路和时间点以 [Nexent 证据索引](reports/nexent-evidence-index.md) 为准：

- MCP 服务 `urban-twin-mcp`（15 工具）以 SSE 方式跑在 `nexent_network` 容器里；
- Agent `urban_deduction_agent`（agent_id=3，已发布 v34）接了四个工具（`event_deduce` / `evidence_locate` / `doc_search` / `collab_run`；`collab_run` 于 2026-11-18 补挂，当初把主 Agent 收窄到 2 个的过程见集成实测报告 §6）；`doc_search` 只查规则依据，事实仍只认 `event_deduce`；
- 历史对话（包括 **conversation_id=120**）产出六步 JSON，与离线 `DeductionEngine` **8/8 项一致**；
- 平台侧确实发生了工具调用：`event_deduce`（18ms）+ 一次协议修复重试（6ms），
  两条日志记录的哈希一致（同一事件的主链与协同链实测另见 `samples/nexent/live/chain_live.json`、`collab_live.json`，协同 3/3 通过；会话号与采集时间以证据索引为准）。

```powershell
# 1) 构建并启动 MCP 容器（详细步骤见 deploy/nexent/README.md）
docker build -t urban-twin-mcp:dev -f deploy/mcp_sse/Dockerfile .
docker run -d --name urban-twin-mcp --network nexent_network --restart unless-stopped urban-twin-mcp:dev

# 2) 平台侧装配（注册 MCP → 同步工具 → 两个 Agent → 技能上传/绑定 → 签发 Key）
#    四个脚本缺一不可：bind_skills.py 会 import upload_skills
docker cp deploy/nexent/platform_client.py nexent-config:/tmp/platform_client.py
docker cp deploy/nexent/setup_nexent.py    nexent-config:/tmp/setup_nexent.py
docker cp deploy/nexent/upload_skills.py   nexent-config:/tmp/upload_skills.py
docker cp deploy/nexent/bind_skills.py     nexent-config:/tmp/bind_skills.py
docker cp samples/nexent/skill             nexent-config:/tmp/nexent_skills
docker exec nexent-config sh -c "cd /opt/backend && .venv/bin/python /tmp/setup_nexent.py all"
# 自检：0=MCP/15 工具/两个 Agent/技能草稿与发布状态全就位；1=有失败；2=有项无法断言
docker exec nexent-config sh -c "cd /opt/backend && .venv/bin/python /tmp/setup_nexent.py status"

# 3) 结论级验证（宿主机）
$env:NEXENT_API_KEY = "<上一步生成的 Key>"
$env:NEXENT_AGENT_NAME = "urban_deduction_agent"
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.nexent_urban --json samples/eval/nexent_urban_smoke.json
# 期望：Nexent 城市内涝主链路：8/8 项一致；conversation_id=<n>
```

证据固化：`python deploy/nexent/capture_evidence.py` → `samples/nexent/live/`（Agent 列表、会话、MCP 调用日志、
汇总 JSON）。完整排障与边界见 [集成实测报告](reports/nexent-live-integration-report.md)。

边界：只在小规模本机 Docker 演示环境验证；两个 SKILL.md 已上传技能仓库（skill_id=2/3）**并已绑定到已发布 Agent**（草稿与发布版本各 2 条实例、全部 enabled，`bind_skills.py verify --require-published` 退出码 0，证据 `samples/nexent/live/skill_bindings.json`）；
平台界面截图 3 张已固化（`docs/reports/captures/nexent/`，含 sha256 自检），问答已有 3/3 来源命中 JSON 探针；v34 多事件实测回归已覆盖 4 个工单（各一次对话 8/8），问答录屏仍待补，且问答响应仍有内部引用标记需要清理。

## 策略演进（P9 / P9.1）

六步推演只回答「缺多少台」，不回答「这几台先给谁」。P9 把「分配」做成一层**有版本、可评测、可回滚的策略**，
并把它接进受控进化循环：偏差归因 → 候选策略 → 评测校验（训练集提升 + 留出集不退化 + 不违反人工评审）→
采纳/拒绝 → 回滚验证。

P9.1 再把「一次演示」做成「持续机制」，三个新增证据：

- **分层记忆 warm start**：同类场景第二次遇到，从已验证有效的策略起步（离线同构契约：Tenant/User/Agent 三层）；
- **人工评审第二信号**：评审给出的修正转成评审用例进校验，候选违反即拒（演示为角色扮演，非真实批复）；
- **语义化版本标签**：每次采纳产出 `flood-response-v1.N`，带触发反馈 ID、触发评审 ID 与预期改善，可回滚。

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.policy_evolution --report docs/reports/p9-policy-evolution-report.md
```

预期（第一次运行从零进化，第二次运行从记忆 warm start）：

```text
第一次运行：训练偏差 0.2264 → 0.0000；留出 0.2182 → 0.0000；标签 flood-response-v1.2
轮次 3（采纳 2 / 拒绝 1）；关键片区未满足 15 → 6 台；应调拨未调拨 4 → 0
人工评审 REV-001（水务调度负责人（角色扮演））：评审偏差 0.1171 → 0.0000
第二次运行（记忆 M-3979c3901de5，相似度 1.0000）：起点偏差 0.0000，轮次 1
真实事件：v1 {"A-03": 4, "B-01": 2} → {"A-03": 5, "B-01": 1}
```

关键片区未满足 `15 → 6` 的 6 是 ground truth 自身也解决不了、必须上报增援的下限；真实事件的
`A-03 6 台 / B-01 0 台` 对应 40 分钟跨区时延（台账字段，不是叙事）。记忆落盘在
`samples/eval/decision_memory.json`，加 `--reuse-memory` 可演示真正跨进程沉淀。

反馈信号来自 `samples/eval/allocation_cases.json`（8 训练 + 4 留出，逐例标注依据条款）的**固定 ground truth**
与 `samples/eval/decision_reviews.json` 的**人工评审结论**，不是真实市政数据回流；报告口径统一写作
「受控评测环境下的反馈信号」。分层记忆的**进化循环**是离线同构实现，没有在平台上跑过；平台侧验证的是记忆本身——agent 层短期记忆（写入、召回、上下文注入、跨用户隔离）与 tenant/user 两层长期记忆（`reports/nexent-memory-walkthrough.md` §七、§八），两件事别混。
策略本身可由 Nexent 通过 MCP 工具 `allocation_plan` 调用（`policy` 参数可传进化后的版本），
见 [P9 设计规格](design-specs/specs/2026-10-30-p9-decision-evolution-design.md) 与
[P9 报告](reports/p9-policy-evolution-report.md)。

## 评测（P8）

22 个事件用例覆盖正常、冲突、证据不足、过期数据、越权五类形态，逐例声明可核查的期望
（状态、六步、冲突编号、缺口、必须出现的对象、必须能定位的证据、引用完整率、拒答理由）：

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.urban_eval                                      # 只打印汇总，退出码 0 表示全过
uv run --locked python -m decision_poc.urban_eval --json samples/eval/latest.json \
    --report docs/reports/p8-evaluation-report.md \
    --baseline samples/eval/baseline_before_temporal_guard.json                        # 含改进前后对比
```

预期：`22/22 通过`；资产解析 19/19、未识别列 0、检索命中 100%、六步完整 100%、引用完整率 100%、
不可支撑结论 0，单用例 p50 约 10 ms 以内。改进前基线（`samples/eval/baseline_before_temporal_guard.json`）
是 17/22——差的 5 条全部是「as_of 早于上报时间 / 工单已办结」被当成正常事件推演掉的，
生成方式见 `samples/eval/make_pre_guard_baseline.py` 顶部注释。

## 可选：真实模型与平台接入

默认的测试与演示都走 `TestModel`，不联网。这一章是四条可选的接入路径，互不依赖，缺哪条都不影响主线：
真实模型（DeepSeek）、A/B 评测、本机 Nexent 联调、无平台时的 SDK 内嵌。

**第一条：真实模型。** 用它替换同一个类型化决策节点的生成：

```powershell
uv sync --group llm                          # 可选依赖（openai SDK）；默认 locked sync 不装
$env:DECISION_LLM_PROVIDER = "deepseek"
$env:DEEPSEEK_API_KEY      = "<你的 key>"    # 只放环境变量，不要写进仓库
$env:DEEPSEEK_MODEL        = "deepseek-chat" # 可选：deepseek-reasoner / deepseek-v4-flash / deepseek-v4-pro
$env:DEEPSEEK_TEMPERATURE  = "0"             # 可选，默认 0；固定采样温度，多跑几次 A/B 才有可比性
uv run --group llm python scripts/deepseek_smoke.py
```

未配置 provider 时脚本打印"跳过"并返回 0；缺 key 或缺依赖会给出明确错误且**不发请求**；
`.gitignore` 已排除 `.env` / `.env.*`，密钥不会入库。真实模型只替换 `DecisionOutput` 生成节点，
六步推演仍由确定性规则引擎产生，不参与断言生成。设计、失败语义与安全约束见
[真实模型接入设计](real-model-provider-design.md)。

加 `--out samples/eval/deepseek_smoke.json` 可把这次真实模型输出固化为证据（不含凭据）：

```powershell
uv run --group llm python scripts/deepseek_smoke.py --out samples/eval/deepseek_smoke.json
```

A/B 评测（在 P8 的 22 个事件用例上对比 rule / TestModel 地板 / 真实模型，报告见
[P8 之上的真实模型 A/B 报告](reports/p8-llm-ab-report.md)）：

```powershell
uv run --locked python scripts/llm_ab_eval.py --provider rule --provider test  # 离线
$env:DECISION_LLM_PROVIDER = "deepseek"
uv run --group llm python scripts/llm_ab_eval.py --provider rule --provider test --provider deepseek
```

接本机平台联调（可选，需自行提供凭据）：

```powershell
$env:NEXENT_BASE_URL   = "http://<nexent-host>:5013"
$env:NEXENT_API_KEY    = "<发布 Agent 后生成的 Access Key>"
$env:NEXENT_AGENT_NAME = "workbench_main"
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.nexent_smoke
```

缺凭据时脚本直接列出缺失项并返回退出码 2，不会发请求。

本机实测（Nexent v2.7.0）用 `workbench_main` 一次即返回可校验的 `DecisionOutput`；
`equipment_decision_agent`（已下线）的提示词强制「检索→推理→结论」四段中文报告，与 JSON 契约冲突，
因此对外统一走 `workbench_main`，业务报告仍由该 Agent 自己承担。原因见
[设计文档 8.2 节](nexent-northbound-transport-design.md)。

没有可用的 Nexent 平台部署时（例如只有一台 ARM64 沙箱容器、起不了 Docker 全栈），改走 SDK 内嵌：

```powershell
uv pip install "nexent==1.8.1"   # 可选依赖，不入 pyproject
$env:PYTHONPATH = "src"
uv run --locked python -c "from decision_poc.nexent_sdk_transport import NexentSdkTransport; from decision_poc.nexent_adapter import NexentAdapter; from decision_poc.contracts import DecisionRequest; t = NexentSdkTransport(model_id='<模型名>', api_key='<模型 Key>', api_base='<OpenAI 兼容地址>'); print(NexentAdapter(invoke=t).run(DecisionRequest(request_id='req-sdk', goal='choose', context={}, constraints=['safe'])))"
```

这条路径用真实模型和真实 Nexent Agent 运行时，但不验证 `/nb/v1` 北向契约；两者取舍见
[北向传输层设计](nexent-northbound-transport-design.md) 第 6 节。

## 真实用户评分采集（第二反馈信号的真实版）

P9.1 的评审是角色扮演；真实用户评分另走一条可采集通道：`/evolution` 页面上的表单，
或 CLI `python -m decision_poc.review_collect add`。四维 1–5 分只做汇总（样本/均分/前后差值），
**不参与校验**；只有同时给出"建议分配"的评分才会转成评审用例进入 P9 校验（与角色扮演评审同一条路）。

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.review_collect add --reviewer u1 --phase before --scores 4,3,5,4
uv run --locked python -m decision_poc.review_collect add --reviewer u2 --phase after --scores 5,4,5,5 --suggested "A-03=5,B-01=1"
uv run --locked python -m decision_poc.review_collect summary --markdown
uv run --locked python -m decision_poc.review_collect to-reviews   # 导出给 P9 校验消费
```

在 `/evolution` 页面上提交「进化后」评分时，后端会自动重跑一次进化校验，把候选采纳/拒绝、训练与留出偏差前后值回显在同一屏。

记录默认落 `samples/eval/review_submissions.jsonl`（追加式、幂等、默认不入 git，可用
`URBAN_TWIN_REVIEWS` 改路径）；口径固定写「真实用户评分（个人意见，非部门批复）」。
详见 [真实用户评分采集](real-feedback-channel.md)。

## 多模态：图像语义抽取（像素级，无视觉模型）

`decision_poc.image_semantics` 把 PNG 资产从"只登记尺寸"变成**可复算的像素事实**：
检测坐标轴 → 抽取响应曲线峰值频率/相对幅值（频谱图）；按颜色聚类出色块 bbox 与走向、
识别浅蓝积水范围（管线示意图）。输出可直接转成 `RegionSpec` 区域候选，被现有溯源链引用。

```powershell
$env:PYTHONPATH = "src"
uv run --locked python -m decision_poc.image_semantics --image samples/assets/vibration_spectrum.png
# 期望：kind=spectrum，峰值 [120.5, 241.0, 360.3, 480.8] Hz（生成器 ground truth 120/240/360/480）
uv run --locked python -m decision_poc.image_semantics --image samples/assets/urban/pipeline_map.png --regions artifacts/image-regions.json
# 期望：kind=schematic，6 个色块（排涝横线/燃气横线/电力竖线/通信竖线/给水竖线）+ 积水范围 bbox
```

口径：**不是 OCR、不是视觉模型**；频率轴范围来自生成器契约，图例文字含义需调用方映射。
详见 [图像语义抽取](image-semantics.md)。

## 场景数据导出

决策层与展示层用同一份场景数据：一条命令导出，格式与渲染引擎无关。

```text
uv run --locked python -m decision_poc.scene_export --out samples/assets/urban/scene.json
```

文件只负责稳定的 `twin_id`、类型、状态、`geometry_ref` 与溯源；模型资产和坐标解析属于展示层，
不参与结论生成。

## 验证状态

[平台复测命令与结果判读](nexent-live-checks.md)涵盖四单推演、台账追问、场景资源和离线测试前置步骤。

当前基线：`uv run --locked pytest -q` 共 **1006 项收集 / 992 通过 / 14 项按设计跳过（0 失败）**。
口径是**收集数**：跳过项全部是设计内——1 项需可选依赖 `openai`、1 项因未构建 `dist/map2d`、
2 项因 Blender 工具链停用、10 项因 Unreal 工程不入库，详见 `工程约定`「测试口径」一节。
**不要说"1006 项全部通过"**；
`python -m decision_poc.evidence_check` 108/108 项一致；
城市内涝主链路 Nexent 平台历史校验 8/8，当前平台快照与历史时点见 `docs/reports/nexent-evidence-index.md`；
同时要求锁文件、Python 编译和依赖一致性检查通过。
P0-P10 的验收口径与实测数字见各阶段回传报告（`docs/reports/`）。

## 仓库结构

```text
agent_poc/
├─ src/decision_poc/       # 契约、治理、认知、语义层、推演、溯源、MCP、Skills
├─ tests/                  # 契约、工具、流程、评测、基线测试
├─ samples/assets/urban/   # 19 个资产（17 合成 + 2 真实公开预案）
├─ samples/rules/          # 推演规则（每条带原文行号）
├─ samples/nexent/         # Nexent 侧绑定表（由代码生成，不手改）
├─ samples/eval/           # P8 评测用例 + P9 分配用例/人工评审/分层记忆/进化记录
├─ docs/                   # 文档导航、技术基线、回传报告
├─ pyproject.toml          # Python 与依赖约束
├─ uv.lock                 # 锁定后的完整依赖图
└─ README.md               # 项目入口说明
```

## 文档入口

- [文档导航](README.md)
- [赛题方案（三能力与证据口径）](innovation-and-evidence.md)
- [核心事件 Ground Truth](urban-scenario-ground-truth.md)
- [技术基线与风险](technical-baseline.md)
- [Nexent 集成边界](nexent-integration-boundary.md)
- [Nexent 北向传输层设计](nexent-northbound-transport-design.md)
- [城市内涝主链路 Nexent 集成实测报告](reports/nexent-live-integration-report.md)（8/8 一致性，conversation_id=120）
- [Nexent 集成设计（SSE + SKILL.md）](nexent-urban-integration-design.md)
- [平台侧证据报告（技能上传 + 界面截图）](reports/platform-evidence-report.md)
- [Nexent 侧装配与复现手册](../deploy/nexent/README.md)
- [演示运行手册](demo-runbook.md)
- [数据资产标识规范](data-asset-spec.md)
- [P8 评测报告](reports/p8-evaluation-report.md)（由评测命令生成，勿手改）
- [P9 策略演进报告](reports/p9-policy-evolution-report.md)（由进化命令生成，勿手改）
- [对外数字自检报告](reports/evidence-check-report.md)（由自检命令生成，勿手改）
- [P9 决策演进设计](design-specs/specs/2026-10-30-p9-decision-evolution-design.md)
- [本体半自动构建方案](ontology-bootstrap.md)
- [通用演进设计](design-specs/specs/2026-10-26-generic-evolution-kernel-design.md)
- [实施计划](design-specs/plans/2026-10-26-generic-evolution-kernel.md)
