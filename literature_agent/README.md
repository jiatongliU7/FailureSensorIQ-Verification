# FailureSensorIQ Literature Agent

可运行的研究原型：将一条“设备—故障—传感器”的**明确命题**交给文献检索与证据验证流程，输出可追溯的文献证据、结论、运行指标和仿真交接信息。保留可替换的模型接口、文献 API 接口、REST API、MCP 和旧版 CLI。

**代码已实现，不代表科学准确度已验证。** 示例语料是明确标记的虚构软件测试数据。当前交付提供 FailureSensorIQ 正向关系的模板转换器，但不内置上游数据集、50 条人工金标准、商业模型密钥或 MATLAB 模型。真实研究需要导入论文、配置模型并在人工标注集上评估。

## 关系对 → 必填清单 → simulator 输入准备

新增独立路径，直接输入 `asset / fault / sensor`，不要求先写完整 claim。原 `verify` 继续用于独立 literature-only 对照；`prepare` 不输出 relation verdict。

```text
原始关系对
  → 确定性规则生成必填清单、单位、依赖原因和检索目标
  → 所有待取证物理参数初始化为 null（包括基础参数）
  → 按 common / fault / observation / module 交错安排查询
  → 模型从文献原句提取参数值、单位、场景和句子编号
  → 程序校验原文、数值、类型、单位换算、范围及冲突
  → 未填写字段驱动下一轮补搜
  → 返回参数、缺口、出处、阻塞原因及候选 simulator 输入
```

只查看清单，无检索、模型调用或数据库写入：

```bash
python3 -m literature_agent requirements \
  --asset pump --fault 'bearing wear' --sensor temperature
```

用已有虚构本地语料检查软件连接，不调用模型：

```bash
python3 -m literature_agent --config examples/config.local.json prepare \
  --asset pump --fault 'bearing wear' --sensor temperature --dry-run
```

真实检索/抽取使用配置好的模型和真实语料或文献源，去掉 `--dry-run`：

```bash
python3 -m literature_agent --config examples/config.openai.sol.multiround.json prepare \
  --asset pump --fault 'bearing wear' --sensor temperature
```

该命令可能调用收费模型。密钥按下文方式显式加载；程序不会自动读取 `.env`。全程沿用配置中的轮次、查询和模型调用上限。每次报告和事件写入 `data_dir`；准备报告为 JSON，包含 `requirements`、`simulation_handoff`、剩余 `retrieval_targets`、原文定位和调用记录。

### 固定规则与状态

默认规则位于 `literature_agent/rules/pump.json`，按工作区 `PUMP_SIMULATOR_REQUIREMENTS.md` 整理，识别上游 pump 的 8 个 fault 和 10 个 sensor 标签。**它是 `status=draft` 的设计清单，字段和故障映射仍需与 simulator 源码核对，不能作为已经实现全部物理机制的证明。** 草案模式下，即使提取齐全部字段，`ready_to_simulate` 仍为 false。

规则包含版本、来源、字段定义、公共必填项、模块依赖、fault 和 sensor 对应表。程序只合并这些固定依赖；模型返回的字段列表或默认值不能修改它们。`execution=targeted` 选择本次依赖；`execution=full` 保留全部模块和观测依赖，即使目标 sensor 改变也不省略完整模型所需参数。

可以在服务端配置中用 `requirements_path` 指定与实际 simulator 一致的规则文件，路径相对配置文件位置解析。客户端不能通过 REST/MCP 指定规则路径。按实际函数/配置接口、模型方程和后处理依赖逐项核对后，可将规则标为 `confirmed`；这只表示输入契约已核对，不代表模型已通过真实设备验证。

每个字段的最小定义示例（无物理默认值）：

```json
{
  "thermal_capacity": {
    "label": "测温部件有效热容",
    "type": "number",
    "unit": "J/K",
    "exclusive_minimum": 0,
    "search_terms": "pump bearing thermal capacity experimental model"
  }
}
```

支持 `number / string / table`；table 为原文明确给出的两列数值点。字符串必须是原文片段，数值必须出现在所引原句中。常见单位由显式转换表换算；未支持的单位返回缺口，不执行模型生成的公式。区间保留为抽取限制，不自动选取中点。零是有效值，布尔值、NaN、虚构引文和超范围值不算完成。

`simulation_handoff` 区分：

- `parameters` / `missing`：字段值及仍缺的字段；初始全部为 null。
- `invalid` / `conflicts`：不合格证据和冲突参数，保留原因，不以多数票或后值覆盖前值。
- `inputs_complete`：必填项均已获得通过机械检查的值。
- `blockers`：规则草案、场景待协调、虚构语料或执行错误等。
- `ready_to_simulate` / `simulator_input`：只有输入齐备且无上述阻塞才提供候选输入字典；不等于科学验证通过，也不运行 simulator。

不同文档、设备或实验场景的参数不会静默拼成可运行配置；它们保留在证据中并标记 `parameter_scopes_require_reconciliation`。引用与数值检查不能机械证明适用性，模型的适用性判断仍需独立检查。未知 asset/fault/sensor 在检索前返回 unsupported，不以“无缺参”冒充支持。

Python / REST / MCP 入口：

```python
relation = {"asset": "pump", "fault": "bearing wear", "sensor": "temperature"}
plan = agent.requirements(relation)
report = agent.prepare_simulation(relation, dry_run=True)
```

REST：`POST /v1/requirements` 接收 `{"relation": {...}}`；`POST /v1/prepare` 接收 `{"relation": {...}, "dry_run": true}`。MCP 工具为 `get_simulation_requirements` 和 `prepare_simulation`。原始 relation 的 gold、已有参数值及其他评估字段不会进入规划或抽取提示词。

## 独立运行改进（v0.3）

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

批处理逐条执行，先校验整个输入列表；单条检索任务可以并发，但模型调用有每条命题的预算。示例评估是**软件示范**，不是项目研究结果。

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

提供 `search_literature`、`verify_claim`、`get_evidence`、`get_verification_report`、`get_run_trace` 五个工具。MCP 客户端配置示例（替换为实际绝对路径）：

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
