# FailureSensorIQ Literature Agent

可运行的研究原型：将一条“设备—故障—传感器”的**明确命题**交给文献检索与证据验证流程，输出可追溯的文献证据、结论、运行指标和仿真交接信息。保留可替换的模型接口、文献 API 接口、REST API、MCP 和旧版 CLI。

**代码已实现，不代表科学准确度已验证。** 示例语料是明确标记的虚构软件测试数据。当前交付不含真实 FailureSensorIQ 数据集、50 条人工金标准、商业模型密钥或 MATLAB 模型。真实研究需要导入论文、配置模型并在人工标注集上评估。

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
