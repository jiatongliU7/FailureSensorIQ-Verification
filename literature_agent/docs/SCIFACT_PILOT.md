# SciFact 第一阶段小样本验证

`literature_agent.pilot` 使用官方 train 抽样做开发试验，不触碰 dev 标签作为调参输入。原始语料现已支持 `doc_id`，与已有 `id` 格式兼容。

本次默认：12 条、每类 4 条、随机种子 20261023。完整 corpus 共 5,183 篇摘要。先做检索检查，再用真实模型运行四组对照。

## 数据

从 https://github.com/allenai/scifact 的官方下载入口取得 data.tar.gz，将 `corpus.jsonl` 和 `claims_train.jsonl` 放入 `data/scifact/`。数据不提交到 Git。

## 检索检查（不需要模型）

在本项目目录运行：

```bash
python -m literature_agent.pilot --data-dir data/scifact --output runs/scifact-pilot-new
```

默认使用新的输出目录；已有预测时可以加 `--resume`，检查样本、数据与模型设置一致后跳过所有已保存记录（包括错误记录），只补跑缺失样本。首次续跑保留 `predictions.before-resume.jsonl` 备份；记录以原子替换写入，同目录不能同时运行两个新版进程。中断发生在某条样本尚未落盘时，该样本可能需要重复调用；不保证样本内部逐次调用的断点恢复。旧版记录若缺少可核查的模型 provenance，会拒绝续跑。

## 真实模型验证

先配置现有模型适配器（`model_backend`、`model`、`model_base_url`、`model_key_env`），再运行：

```bash
python -m literature_agent.pilot \
  --data-dir data/scifact \
  --config /absolute/path/model-config.json \
  --output runs/scifact-pilot-model \
  --run-models
```

四组依次运行：

- direct：不检索，仅让模型判断命题。
- oracle：直接提供标注相关摘要；无证据案例提供 cited 摘要。不提供标签或标注句子编号。
- single：固定全语料，单轮检索，提取并综合证据。
- iterative：相同语料和模型预算上限，最多三轮检索。

原始不同 rationale 集合保留，当前 summary 不冒充官方 SciFact 评分。无模型配置时，`--run-models` 明确报错；检索模式的模型准确率是 null。缓存关闭针对应用层模型缓存，服务商自己的缓存策略仍可能生效。

配置默认每个单轮/多轮命题最多 10 次模型调用尝试，direct/oracle 各最多 1 次；12 条全套运行最多 264 次尝试，实际通常更少。Token 取决于文档和模型输出长度；费用估计需要填写价格配置，不能把未知费用当作 0。

## 输出

- `manifest.json`：固定样本来源、类别数、随机种子、输入文件 SHA256。
- `cases.jsonl`：用于评估的 gold 和原始替代证据集。
- `predictions.jsonl`：预测、耗时、token、模型原始输出等，逐条落盘。
- `summary.json` / `report.md`：按组汇总。

首轮实测记录见本地 `runs/scifact-pilot/report.zh.md`。其中 87.5% 是文献召回率（7/8），不是模型准确率。遗漏的 gold 文档在原 BM25 排序中为第 21 位。模型未配置，尚未运行四组真实推理。

这些样本用于开发，不能重复用作独立测试。Direct 不知道固定语料的证据缺失，故同时报告支持/反驳子集准确率。Oracle 是上限诊断条件；真实检索结果需要单独报告。

## DeepSeek 模型配置

`examples/config.deepseek-pilot.json` 使用官方 API 模型 ID `deepseek-flash`。截至 2026-10-23，官方文档说明该名称由 **DeepSeek-V4.1-Flash-1017** 提供服务；它是服务别名，不保证未来固定在该快照。不要把展示名称直接作为 API ID。适配器会保留响应中的 `model` 字段（若服务返回），供运行记录核查。

官方说明：https://api-docs.deepseek.com/api/responses

## Completed model pilot snapshot

The later 48-outcome model run has completed. See [the packaged experiment](../experiments/scifact_pilot_2026-10-29/README.md) for original predictions, error accounting and reproduction instructions. Earlier retrieval-only statements describe the initial smoke-test stage.
