# FailureSensorIQ Literature Agent

可运行的研究原型：将一条“设备—故障—传感器”的**明确命题**交给文献检索与证据验证流程，输出可追溯的文献证据、结论、运行指标和仿真交接信息。保留可替换的模型接口、文献 API 接口、REST API、MCP 和旧版 CLI。

**代码已实现，不代表科学准确度已验证。** 示例语料是明确标记的虚构软件测试数据。当前交付提供 FailureSensorIQ 正向关系的模板转换器，但不内置上游数据集、50 条人工金标准、商业模型密钥或 MATLAB 模型。真实研究需要导入论文、配置模型并在人工标注集上评估。

[HPML 优化、实测数据与复现步骤](benchmarks/README.md) · 本地检索索引、缓存、并发请求合并和 SQLite 写入优化。建议复用同一个 Agent。

## 关系对 → 文献取证 → main simulator 输入

`prepare` 直接接收 `asset / fault / sensor`，保留原来的清单、检索、抽取、引用校验和缺参补搜；原 `verify` 保留为 literature-only 对照。末尾的确定性适配层输出 main 的 **case 3.0** 请求，不运行 MATLAB，不输出 relation verdict。

```text
原始关系对
  → 固定文献清单（全部待取证物理值从 null 开始）
  → 预算内检索 → 原句参数抽取 → 引用/数值/单位/冲突检查
  → 缺少文献字段则补搜
  → 将明确选择的执行配置适配为 main case 3.0 JSON
  → 返回 simulator_input、文献证据与两类缺口
```

**两类清单有不同用途：**

- `requirements.required_inputs` 是 main 真正接受的请求字段：`schema_version / operation / run_id / fault_type / severity / variant / op / ambient_C`；`scenario_id` 在 main 可省略，但本适配器要求明确指定，避免静默选择 NOM。
- `requirements.evidence_plan` 是原有的动态文献清单。其 `required_inputs / parameters / missing / retrieval_targets` 仅用于取证和补搜，不是 MATLAB 参数覆盖。目标 sensor 会改变文献清单和结果读取路径；main case 始终运行登记的组合模型，不按 sensor 关闭模块。

main 从已登记 scenario/healthy seed 加载实际泵配置，拒绝任意物理参数覆盖。lit 查到的密度、曲线、间隙等保留在证据中；不会自动换成最近的严重度档位、OP 或 PB 情景。当前适配从原始关系确定 `fault_type`，从协议确定版本、operation 与唯一允许的 variant；工况、严重度、环境和情景由明确的 `simulation_config` 给出。密封/不对中有多个合法 variant，必须明确选择。没有执行配置时仍可照常检索，报告标出缺项。

### 查看清单、准备和离线导出

只看真实接口与文献清单，不检索、不调用模型、不创建数据库：

```bash
python3 -m literature_agent requirements \
  --asset pump --fault 'bearing wear' --sensor temperature
```

用本地虚构语料 dry-run，并给出一组**演示用、人工明确选择**的执行配置：

```bash
python3 -m literature_agent --config examples/config.local.json prepare \
  --asset pump --fault 'bearing wear' --sensor temperature \
  --simulation-config examples/simulation.case-selection.json --dry-run > preparation.json
```

示例配置为 `severity=3 / variant=primary / op=5 / ambient_C=25 / scenario_id=NOM`。这些是演示选择，不表示文献检索已经支持该场景。`--simulation-config` 可省略；省略的坐标不会补默认值。真实取证需要配置真实文献源和模型并移除 `--dry-run`，可能产生模型费用；密钥不会自动从 `.env` 加载。

将已保存的准备报告或 requirements JSON 导出成可直接传入 MATLAB 的请求，无检索、模型或数据库调用：

```bash
python3 -m literature_agent export-simulation preparation.json \
  --simulation-config examples/simulation.case-selection.json --output simulator-input.json
```

若报告已经保存全部明确选择，可省略第二个参数。命令只输出原生请求，不带外层 evidence/report 字段；缺少选择、存在非法值或 fault 冲突则拒绝导出。输出文件不得已存在。自动生成新的安全 `run_id`；显式提供 run_id 时由调用方保证未使用。

```json
{
  "schema_version": "3.0",
  "operation": "case",
  "run_id": "lit_example_unique_id",
  "fault_type": "bearing_wear",
  "variant": "primary",
  "severity": 3,
  "op": 5,
  "ambient_C": 25,
  "scenario_id": "NOM"
}
```

在 MATLAB 中从 simulator 目录调用已有入口：

```matlab
addpath('src');
r = v8_run('/absolute/path/simulator-input.json');
```

### 报告字段与就绪状态

准备报告版本为 `simulation-preparation-v2`；清单版本为 `simulation-requirements-v2`。

| 字段 | 含义 |
|---|---|
| `simulation_handoff.simulator_input` | 完整且通过真实 case schema 检查的原生请求；否则 null |
| `request_template / missing` | 可包含缺项的请求模板 / 待明确选择的执行字段；不能把未完成模板当请求 |
| `request_valid / inputs_complete` | 原生请求完整、接口合法；不代表数值求解成功或物理适用性已证实 |
| `parameters / evidence / missing_evidence` | 文献物理参数、原文定位与待补搜字段；不会注入 simulator 请求 |
| `evidence_complete / evidence_ready` | 文献字段是否齐备 / 证据检查是否无阻塞 |
| `ready_to_simulate` | 请求合法且证据无阻塞；draft、合成来源、冲突或执行错误均不能自动获准 |
| `observation` | 对应 `outputs.*` 与 `relation_features.PAxxx.feature` 的读取路径和实际单位；不放进请求 |
| `contract / selection_provenance` | main 接口版本、来源提交/文件哈希，以及请求字段来自协议、关系还是明确执行选择 |

因此 dry-run 可以携带 `request_valid=true` 的原生请求，同时仍为 `ready_to_simulate=false`。这允许检查交付格式，不会声称已经查齐文献或完成 lit–sim 端到端实验。多篇文献/场景的参数仍保留待协调状态，不会靠改写标志强行拼接。

数值原句现在还须支持相应的数值—单位对，例如原文 `5 mm` 不能被作为 `5 m` 放行。字符串仍须是原文片段；两列表格与适用性解释仍需人工复核。零有效，布尔/NaN/虚构引文不算完成，区间不会自动取中点。

### 接口与维护

```python
from literature_agent.simulator import export_simulator_input
relation = {"asset": "pump", "fault": "bearing wear", "sensor": "temperature"}
selection = {"severity": 3, "variant": "primary", "op": 5, "ambient_C": 25, "scenario_id": "NOM"}
plan = agent.requirements(relation, simulation_config=selection)
report = agent.prepare_simulation(relation, dry_run=True, simulation_config=selection)
request = export_simulator_input(report)
```

- REST：`POST /v1/requirements` 与 `/v1/prepare` 接收 `relation`、可选 `simulation_config`（prepare 另接收 dry_run）；`POST /v1/export-simulation` 接收 report 和可选 simulation_config，返回 simulator_input。
- MCP：`get_simulation_requirements`、`prepare_simulation` 增加可选 simulation_config；`export_simulation_input` 只做离线导出。
- 原始 relation 中夹带的参数、gold 和评估字段仍不会进入检索/抽取提示词。执行配置只在适配器使用，不交给 LLM 决定。
- `literature_agent/rules/simulator_input.schema.json` 是 main 原生 schema 的字节副本；`simulator_contract.json` 固定 fault/观测映射、45 个情景、9 个 OP、严重度释义以及来源文件哈希。测试检查与仓库 simulator 的漂移；更新 simulator 后须复核这些快照。
- `rules/pump.json` 保留原有取证目标，明确为 `literature_evidence_only`，仍是 draft；`requirements_path` 只替换服务端文献清单，不能改变原生请求校验或开放物理覆盖。
- 本交付对齐 main 的实时 MATLAB case 接口；不使用其他分支中的归档 MCP/插值结果代替新仿真。油泄漏、磨屑、TIME、特定变体的覆盖情况以 runtime 返回的 `path_implemented / in_valid_range / formal_relation_feature_ready` 为准，不把可提交请求等同于所有观测均可用。

## 独立运行改进（v0.3）

### 跨关系有界并行与 Strong Scaling

`batch()` 和新增 `prepare_batch()` 可并行调度独立关系，仍按输入顺序返回。
每条内部使用原来的检索、抽取、补搜、引用校验、预算和停止条件。
默认 `batch_workers=1`，启用并行需在服务端配置或 CLI 明确指定。

```json
{"batch_workers": 4, "max_search_concurrency": 8, "max_model_concurrency": 8}
```

- `batch_workers`：每批独立关系的 worker 数，1–16。
- `max_search_concurrency`：同一 Agent 的提供者/PDF 实际调用并发上限，1–64，默认 8。
- `max_model_concurrency`：同一 Agent 实际模型调用并发上限，1–64，默认 8；等待合并结果不占槽。
- 原 `workers` 保留单次检索并行及 REST 接入限制。多个批次也受上述全局调用上限约束；
  这些不是每分钟请求配额，多个 Agent/进程各有自己的上限。

本地示例不会调用付费模型：

```bash
python3 -m literature_agent --config examples/config.batch.local.json prepare-batch \
  examples/pump_relations.jsonl --dry-run \
  --simulation-config examples/simulation.case-selection.json
python3 -m literature_agent --config examples/config.local.json batch \
  examples/claims.jsonl --batch-workers 4 --dry-run
```

Python：`agent.prepare_batch(relations, dry_run=True, simulation_config=selection)`。
执行配置为该批共用，多条请求不能共用一个显式 run_id。缺少执行选择仍按单条路径报告缺口。
REST 新增 `POST /v1/prepare-batch`，接收 `relations / dry_run / simulation_config`，返回 `reports`；
MCP 新增 `prepare_simulation_batch` 和 `verify_claims`。客户端不能覆盖服务端 worker/调用上限。

整个输入列表及执行配置会先校验再开始工作。每条结果照常持久化；意外异常时停止取新任务，
等待已开始的任务收尾后抛出异常。自定义模型/提供者在启用并发后须支持并发调用。

对应课程 Lecture 7 的 strong-scaling 方法，固定 80 条关系测 1/2/4/8 个 worker 的耗时、
吞吐量、p95、加速比和效率，详见[实验说明](benchmarks/STRONG_SCALING.md)。
本地 dry-run 与带可控等待的离线任务分别报告；模拟加速不是在线 LLM 或实泵仿真加速。

本项目独立于 DeepSeek Harness：**不需要安装 Harness、Cordis、Node.js，也不需要 DeepSeek 账户**。运行时、规划策略和事件记录均为本项目自行实现。借鉴的是工具分离、显式执行循环和持久化事件的设计，未复制上游代码。

新增行为：

1. **有限多轮检索**：第一轮执行原有流程；缺少证据、工况不足或存在冲突时，生成补充查询。已有确定性结论则停止，不无限追问。
2. **确定性缺口规划**：根据已校验的证据状态选择补充关键词，不额外调用模型规划，也不执行文献中的指令。当前是英文规则式查询扩展，不声称具备任意术语的语义规划能力。
3. **全程共享预算**：每条命题最多 `max_search_rounds=3` 轮、`max_total_queries=8` 个查询、`max_model_calls=10` 次模型调用尝试。缓存命中也占调用次数预算，但不重复记 token 成本。每个查询可能分别请求多个来源。
4. **跨轮次保留证据**：后续重排不能抹掉前面已发现的反例；跨轮次存在相反证据则最终弃权。
5. **显式工具注册**：检索、补充规划、全文获取和模型判断通过内部 `ToolRegistry` 调用。模型和文献不能任意注册或执行 shell 工具。
6. **持久化轨迹**：SQLite 保存按序追加的事件及每轮检查点；可读取轮次、工具执行状态、预算消耗和停止原因。检查点供诊断，**当前不提供中断后的自动续跑**。进程突然退出后，最后的 running 状态仅表示未记录完成，不表示任务仍在运行。

外部模型协议、原 REST/MCP 工具和旧 CLI 均保留。新增读取轨迹的入口：

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json trace RUN_ID
curl http://127.0.0.1:8765/v1/runs/RUN_ID
```

REST 的鉴权规则不变；MCP 新增 `get_run_trace(run_id)`。报告新增 `rounds`、`round_syntheses`、`stop_reason`、`trace_id`，schema 版本为 `3`。每轮综合判断都保留在 `round_syntheses`，顶层 `synthesis` 是最后一次综合判断。

| 停止原因 | 含义 |
|---|---|
| `conclusive_evidence` | 当前证据得到确定性结论，且没有跨轮次冲突 |
| `dry_run` | 只检索，不进行模型推理或后续轮次 |
| `no_new_documents` / `no_new_queries` | 没有新增材料或可执行的新查询 |
| `round_limit` / `query_budget` / `model_budget` | 达到轮次、查询或剩余模型预算限制 |
| `execution_error` / `search_error` | 验证或检索失败，最终保守弃权 |

设置 `max_search_rounds: 1` 可运行单轮 baseline，示例见 `examples/config.baseline.json`。对比实验应固定模型、金标准测试集和预算；多轮循环的准确率提升需要实验，不能从软件测试推断。

## 1. 快速运行

Python **3.11+**。从仓库根目录进入 `literature_agent/`，然后创建环境并安装：

```bash
cd literature_agent
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[all]'
```

先运行不消耗模型额度的检索演示：

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json verify \
  'A broken rotor bar is associated with stator current spectral sidebands at fixed load.' \
  --asset 'induction motor' --fault 'broken rotor bar' \
  --sensor 'stator current' --conditions 'fixed load' --dry-run
```

结果写到配置中的 `data_dir`，包括 SQLite、每次运行的 JSON 和 Markdown 报告。`dry_run` 的结论固定为 `INCONCLUSIVE`，不冒充文献验证结果。配置文件中的相对路径以**配置文件所在目录**为基准。

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json doctor
.venv/bin/python -m unittest discover -s tests -v
```

`doctor` 仅检查配置与本地语料能否加载，不测试远程连接。

## 2. 工作流程

```text
明确命题 + 设备/故障/传感器/工况
  → 确定性生成中性检索词（不预设答案）
  → 本地 / arXiv / OpenAlex / Semantic Scholar 检索
  → DOI / 标题 / 文本去重，保留来源别名
  → BM25 选择文献；可选公开 PDF 全文获取
  → 按原句分块、保留 PDF 页码和原句序号
  → 模型逐块提取证据
  → 代码核验文档 ID、句子 ID，并从原文重建引文
  → 模型只基于引文综合判断
  → 冲突/错误保护 → 报告、证据卡、仿真交接
```

- 结论：`SUPPORTED` / `REFUTED` / `INCONCLUSIVE`。
- 缺少证据不等于反驳；工况不同、只证实相关性而命题要求因果性等，提示模型保留判断。
- 引用校验只能证明“引文确实存在于输入”，不能机械证明模型的科学解释正确。
- 多个平台上的同一论文去重；不同论文也不自动视为独立实验。可以在本地语料标注 `study_group`，报告保留该信息，但仍标为待核查。
- 任一检索/模型/引用校验失败时，报告 `partial_error` 并拒绝确定性结论。全文下载失败可以退回摘要，并明确记录限制。
- 逐块发现同时支持和反驳的证据时保留全部证据，强制 `INCONCLUSIVE`，供人工检查工况差异。
- 摘要、PDF 抽取文本、仅有元数据分别标记；元数据不能当证据。PDF 无文本层会明确报错，不伪造 OCR。
- 仿真交接提供证据中提到的工况和待补参数，**不自动编造故障程度、采样率、物理参数或运行仿真**。

## 3. 模型接口：保留并可替换

### Ollama

编辑 `examples/config.ollama.json` 的 `model` 为本机已安装的模型名：

```bash
.venv/bin/python -m literature_agent --config examples/config.ollama.json verify \
  'A broken rotor bar is associated with stator current spectral sidebands at fixed load.'
```

使用 `/api/chat`、非流式输出和 JSON Schema。模型本身必须能遵守结构化输出要求。

### 兼容 Chat Completions 的服务

编辑 `examples/config.online.json`：

```json
{
  "data_dir": "../runs/online",
  "sources": ["arxiv", "openalex", "semantic_scholar"],
  "model_backend": "openai_compatible",
  "model": "YOUR_MODEL_ID",
  "model_base_url": "https://YOUR_ENDPOINT/v1",
  "model_key_env": "LIT_MODEL_API_KEY",
  "response_format": "json_schema"
}
```

密钥从环境变量读取，**不写入配置或提交到 Git**。`.env.example` 是变量说明文件，程序不自动加载 `.env`。

```bash
export LIT_MODEL_API_KEY='your-key'
.venv/bin/python -m literature_agent --config examples/config.online.json verify \
  'Bearing damage increases measured vibration under the stated operating conditions.' \
  --asset 'induction motor' --fault 'bearing damage' --sensor 'accelerometer'
```

`model_base_url` 是到 `/v1` 为止的基地址；适配器附加 `/chat/completions`。部分兼容服务不支持严格 JSON Schema，可显式设置 `response_format: "json_object"` 或 `"none"`；程序仍进行输出校验，不自动静默切换协议。不同后端的额外参数并不通用：Ollama 使用 `num_predict`/`num_ctx` 等选项，Chat Completions 使用 `max_completion_tokens` 等。

`LIT_MODEL`、`LIT_MODEL_BACKEND`、`LIT_MODEL_BASE_URL` 可覆盖配置。未配置价格时 `cost_usd` 为 `null`；配置 `input_usd_per_million` 和 `output_usd_per_million` 后按返回 token 数估算，不硬编码可能过期的价格。缓存命中不重复计费；历史用量在 `original_usage` 中保留。失败调用的真实计费可能未知，因此汇总用量为 `null`。

### OpenAI 小样基线配置

`examples/config.openai.luna.json` 使用 `gpt-6-luna`、`reasoning_effort=low` 和严格 JSON 输出。它是单轮小样配置：每条最多 2 个查询、3 篇文献、每篇 1 个片段、4 次模型调用；关闭模型缓存以测量实际调用耗时。来源为 arXiv / OpenAlex；2026-10-30 连通测试中 Semantic Scholar 返回 HTTP 429，暂未加入这份配置。

在本目录创建被 Git 忽略的 `.env`，填写 `LIT_MODEL_API_KEY`，然后显式加载再运行：

```bash
set -a
source .env
set +a
python3 -m literature_agent --config examples/config.openai.luna.json \
  batch data/failuresensoriq_sample.jsonl
```

本机 macOS 的 Python 3.13 未配置默认 CA 证书路径，测试时通过 `SSL_CERT_FILE=/etc/ssl/cert.pem` 使用系统 CA；HTTPS 证书验证保持开启。遇到同样的本机证书错误时，可在运行前执行 `export SSL_CERT_FILE=/etc/ssl/cert.pem`。

严格 API Schema 不支持 `uniqueItems`，因此响应 Schema 不声明该关键词；本地 `validate_decision` 仍拒绝重复句子 ID。真实模型接入后的引用校验和故障保护与其他后端相同。

`examples/config.openai.sol.json` 将模型切换为 `gpt-6.1-sol`；其余查询、推理强度、片段和调用预算与上述 Luna 配置一致，报告写入独立目录。可用同一份输入做模型对照；模型一致率和可判定覆盖率仍需与人工 gold 上的准确率区分。

`examples/config.openai.sol.multiround.json` 开启现有补搜逻辑：每条最多 3 轮、总计 6 个查询、12 次模型调用，每轮仍为最多 2 查询 / top 3 文献 / 每篇 1 片段，遇到确定性结论会提前停止。显式加载环境变量后运行：

```bash
python3 -m literature_agent --config examples/config.openai.sol.multiround.json \
  batch data/failuresensoriq_sample.jsonl
```

这里增加了总检索和模型预算，不能作为等成本对照。2026-10-30 的同样 10 条实验见工作区 `context/AGENT_PERFORMANCE_SOL_MULTIROUND.md`。本轮后两条遇到 OpenAlex 共享 IP 的日额度耗尽；可通过已有 `OPENALEX_API_KEY` 环境变量使用自己的额度，或等待额度重置。当前任一文献源报错都会使该 claim 返回 `partial_error`，应与正常 `INCONCLUSIVE` 分开统计。

### 自定义模型

保留的 Python 协议位于 `literature_agent/models.py`：

```python
from literature_agent.models import Completion
from literature_agent.agent import LiteratureAgent
from literature_agent.config import Settings

class MyModel:
    model = "my-model"
    identity = "my-model-version-and-settings-v1"  # 改模型/参数时必须变更

    def generate(self, messages: list[dict], schema: dict) -> Completion:
        # 调用自己的模型服务，返回 JSON 字符串。
        # 不要返回 Python dict；text 必须满足传入的 schema。
        text, input_tokens, output_tokens = your_model_call(messages, schema)
        return Completion(text, {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": None,
        })

agent = LiteratureAgent(Settings.load("examples/config.local.json"), model=MyModel())
result = agent.verify({"claim": "Your precise claim", "conditions": "Your conditions"})
```

这里的 `your_model_call` 是你需要实现的接入点，不是项目中现成函数。旧版 `core.verify(..., client=...)` 和 `.complete(messages) -> (text, usage)` 接口仍保留。

## 4. 文献来源与真实材料

配置 `sources` 为 `local`、`arxiv`、`openalex`、`semantic_scholar` 的组合。可设置 `OPENALEX_API_KEY`、`SEMANTIC_SCHOLAR_API_KEY`。服务限流、认证要求或网络错误都进入 `search_trace`；不会把 API 失败说成“没有论文”。arXiv 请求在进程内至少间隔三秒。

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json search 'motor rotor stator current'
```

`fetch_fulltext: true` 时尝试获取提供者返回的公开 PDF 链接。只接受公开 HTTPS 地址，校验 DNS 地址并绑定连接，限制大小和页数。不绕过付费墙，不自动下载计费的全文内容服务。保留摘要作为下载失败时的后备材料。

导入本地 PDF（需要 `[pdf]` 或 `[all]`）：

```bash
.venv/bin/python -m literature_agent ingest /absolute/path/paper.pdf \
  --title 'Actual paper title' --url 'https://doi.org/actual-doi' \
  --output /absolute/path/paper.jsonl
```

输出必须是新文件；之后把 JSONL 路径添加到配置的 `corpus_paths` 中。也支持 UTF-8 文本。PDF 页码是 PDF 文件中的一基页码，句子序号从零开始。抽取顺序可能受双栏排版影响，需要人工核对引文。

JSONL 每行一个文献：

```json
{"id":"paper-001","title":"Actual title","url":"https://...","doi":"10.x/...","text_source":"abstract","sentences":["Exact sentence one.","Exact sentence two."],"synthetic_demo":false,"study_group":"optional-manually-curated-study-id"}
```

也接受 SciFact 风格 `id/title/abstract: [句子...]`；只兼容语料格式，不代表工业领域适用性已经建立。索引检索是 BM25；当前不内置 embedding、多语言翻译、重排序模型或 OCR。

新增检索提供者实现 `SearchProvider.search(query, limit) -> list[dict]` 并通过 `LiteratureAgent(..., providers=[...])` 注入。文献结构见 `documents.document`。配置中的来源名称是已内置适配器的固定集合。

## 5. 批处理与评估

### FailureSensorIQ 基础模板转换

从本目录运行（上游 `FailureSensorIQ/` 与团队仓库并列放置）：

```bash
python3 -m literature_agent.convert_claims \
  ../../FailureSensorIQ/mcqa_preparation/data/multi_answer.json \
  --output data/failuresensoriq_claims.jsonl
```

仅取 `relevant_sensors_for_failure_mode` / `relevant_failure_modes_for_sensor` 中 `mc_targets=1` 的选项，展开并按 `(asset, fault, sensor)` 去重，保留首次出现顺序。当前上游文件的 229 条源记录生成 470 条不同命题。也支持正向 `single_answer.json`；负向 `irrelevant_*` 题型会报错，避免把“不相关”写成“相关”。

固定句式为 `For the asset type "{asset}", measurements of "{sensor}" can provide diagnostic information about "{fault}".`，输出每行一个现有 agent 输入：

```json
{"claim":"For the asset type \"electric motor\", measurements of \"current\" can provide diagnostic information about \"rotor windings fault\".","asset":"electric motor","fault":"rotor windings fault","sensor":"current","conditions":"","question_id":"fsiq-rel-<关系哈希>"}
```

原始名称只去掉首尾空格；缺失工况留空。`question_id` 根据三元组生成，在两个出题方向间保持一致。这里生成的是待验证的诊断关联命题，不含验证结论，也不保留原 MCQA 的“最相关”排序语义。

先取 10 条接入现有 agent：

```bash
python3 -m literature_agent.convert_claims \
  ../../FailureSensorIQ/mcqa_preparation/data/multi_answer.json \
  --output data/failuresensoriq_sample.jsonl --limit 10
python3 -m literature_agent --config examples/config.local.json \
  batch data/failuresensoriq_sample.jsonl --dry-run
```

默认 `max_batch=100`；完整 470 条需分批或在配置中调大该值。`config.local.json` 仅用虚构语料做软件演示，dry-run 不产生科学验证结论。

### 批处理与金标准评估

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json batch examples/claims.jsonl --dry-run
.venv/bin/python -m literature_agent --config examples/config.local.json evaluate examples/evaluation.jsonl --dry-run
```

批处理先校验整个输入列表，默认串行，可用 `batch_workers` 并行调度独立项，每条仍有独立预算。
`evaluate` 和 pilot 的评测顺序保持原样。示例评估是**软件示范**，不是项目研究结果。

评估行格式：

```json
{"input":{"claim":"A precise claim","conditions":"Known operating conditions"},"gold":"SUPPORTED","gold_documents":["paper-001"],"gold_evidence":[{"doc_id":"paper-001","sentence_ids":[0]}]}
```

`gold` 仅由评估器读取，模型只接收白名单中的命题字段。指标包括准确率、三类宏 F1、确定性结论覆盖率、状态计数、文献召回、证据句子 precision/recall、平均耗时。错误执行按 `ERROR` 保留在分类分母，不冒充正确的 `INCONCLUSIVE`；dry-run 不计算模型分类准确率。文献/证据指标只有提供对应人工标注时才有意义，未标注不是空的正确答案。

**研究流程**：先用小规模已知答案集检查检索和引用，再在 FailureSensorIQ 里选人工审阅过的关系。开发集用于改提示词、检索参数；测试集保持独立。一个源实验衍生的命题应按研究/设备组划分，避免近重复泄漏。证据句子指标使用规范化 `doc_id`，人工标注应与当前语料 ID 对齐。

## 6. REST API

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json serve
```

默认 `http://127.0.0.1:8765`。设置 `LIT_API_TOKEN` 后所有路由要求 Bearer token；绑定非回环地址必须配置 token。此服务是本地/研究用途的同步接口，公网部署还需要 TLS 反向代理和访问控制。

| 方法 | 路径 | 功能 |
|---|---|---|
| GET | `/health` | 配置/进程状态，不保证上游连通 |
| POST | `/v1/search` | 检索候选文献 |
| POST | `/v1/verify` | 验证一条命题 |
| POST | `/v1/batch` | 验证命题列表 |
| POST | `/v1/requirements` | main 请求契约与文献取证清单 |
| POST | `/v1/prepare` | 单条关系取证与原生请求适配 |
| POST | `/v1/prepare-batch` | 有界并行准备关系列表，按输入顺序返回 |
| POST | `/v1/export-simulation` | 离线导出原生 simulator 请求 |
| GET | `/v1/reports/{run_id}` | 读取保存的报告 |
| GET | `/v1/evidence/{evidence_id}` | 读取证据卡 |
| GET | `/v1/runs/{run_id}` | 读取执行状态与持久化事件 |

```bash
curl -sS http://127.0.0.1:8765/v1/verify \
  -H 'Content-Type: application/json' \
  -d '{"claim":{"claim":"Broken rotor bars are associated with stator current spectral sidebands at fixed load.","asset":"induction motor","fault":"broken rotor bar","sensor":"stator current","conditions":"fixed load"},"dry_run":true}'
```

配置了 token 时加 `-H "Authorization: Bearer $LIT_API_TOKEN"`。`/v1/search` 使用 `{"query":"motor bearing vibration"}`；`/v1/batch` 使用 `{"claims":[{"claim":"..."}],"dry_run":true}`。

请求不能更改服务端模型地址、API key、语料路径等配置。业务执行失败通过报告的 `status/errors` 返回；HTTP 200 不表示命题已证实。格式错误 400、未授权 401、过大请求 413、繁忙 429。完整协议文件见 `docs/openapi.json`。

## 7. MCP 接口

通过官方 Python MCP SDK v1、stdio 运行：

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json mcp
```

提供 `search_literature`、`verify_claim`、`verify_claims`、`get_simulation_requirements`、
`prepare_simulation`、`prepare_simulation_batch`、`export_simulation_input`、`get_evidence`、
`get_verification_report`、`get_run_trace`。MCP 客户端配置示例（替换为实际绝对路径）：

```json
{
  "mcpServers": {
    "failure-literature": {
      "command": "/absolute/path/literature-agent/.venv/bin/python",
      "args": ["-m", "literature_agent", "--config", "/absolute/path/literature-agent/examples/config.local.json", "mcp"],
      "cwd": "/absolute/path/literature-agent"
    }
  }
}
```

客户端配置字段可能不同，以客户端文档为准。不要将 REST 路由当作 MCP HTTP 端点；这里实现的是独立 stdio MCP 服务。当前未自动注册进 AssetOpsBench 的其他仓库或客户端。

## 8. 文件结构、预算和兼容性

```text
literature_agent/
  convert_claims.py 正向 MCQA 关系 → 固定句式的 agent JSONL 输入
  agent.py         有预算限制的多轮检索、证据合并与报告
  runtime.py       内部工具注册、调用事件与运行状态
  planning.py      确定性证据缺口规划
  models.py        模型协议、Ollama、Chat Completions、模型缓存
  sources.py       检索协议、四类检索源、并发与搜索缓存
  documents.py     文献规范化、去重、PDF 抽取、分块
  core.py          BM25、提示词、引用验证、旧版验证函数、报告
  config.py        配置校验
  storage.py       SQLite 缓存及报告/证据存储
  transport.py     有界网络请求与公开 PDF 下载
  evaluation.py    金标准隔离与指标
  api.py           REST 服务
  mcp_server.py    MCP 适配
  legacy.py        原 CLI
  __main__.py      新 CLI 和兼容入口
```

主要参数：`top_k=5`、`max_queries=3`、`per_source_limit=5`、`max_model_calls=10`（跨轮次共享，每轮为综合判断预留一次）、`chunk_chars=7000`、`chunks_per_document=2`、`max_context_chars=30000`、`workers=3`、`max_batch=100`。检索预算是上限，去重后查询数可能更少。没有无限自动重试或自主购买 API 额度。

检索缓存默认 24 小时；模型缓存 7 天，键包含模型身份、完整提示词和 schema。全文缓存包含页面上限。超过上下文限制时明确弃权，不隐式裁断；超长单句和大量证据可能触发该限制。模型 POST 不自动重试，避免重复计费；部分 GET 失败重试两次。缓存用于研究复现，不保证外部论文永不更新。

报告保留输入白名单、检索过程、来源文本及哈希、模型原始输出、提示词、逐块证据、综合结果、错误和耗时/token/成本。报告可能包含原文摘录和命题内容，请按团队数据管理要求保管；API keys 不进入报告。

旧命令仍支持：

```bash
.venv/bin/python -m literature_agent --claim 'rotor current' \
  --corpus examples/demo_corpus.jsonl --dry-run --output runs/legacy-demo
```

## 9. 协议参考

- [OpenAI Chat Completions / structured response format](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create)
- [Ollama Chat API](https://docs.ollama.com/api/chat)
- [OpenAlex API](https://help.openalex.org/api/)
- [Semantic Scholar API](https://api.semanticscholar.org/api-docs/)
- [arXiv API manual](https://info.arxiv.org/help/api/user-manual.html)
- [MCP Python SDK v1](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x)

## 仓库提交范围

本目录包含源码、测试、配置示例和文档。虚拟环境、API 密钥、真实论文数据及运行产物不提交；文档中的 `runs/` 路径会在本地运行后生成，验证记录中的历史运行文件不随源码提交。外层 `literature_agent/` 是项目目录，内层同名目录是 Python 包。

## Reporting and recorded experiments

- [English workflow and presentation notes](workflow.md)
- [SciFact development pilot: results, errors and reproduction](experiments/scifact_pilot_2026-10-29/README.md)
- [Download the experiment snapshot](experiments/scifact_pilot_2026-10-29.zip)

The recorded run contains 12 development claims × 4 methods. It is not held-out evaluation or evidence of industrial-domain accuracy.
