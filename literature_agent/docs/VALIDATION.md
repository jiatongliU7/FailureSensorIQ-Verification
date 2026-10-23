# 验证记录

更新日期：2026-10-22；版本 0.3.0；Python 3.12，项目内 `.venv`。

## 已执行

- `pip install -e '.[all]'`：安装成功，CLI entry point 可调用。
- `python -m unittest discover -s tests -v`：45 项通过。
- 覆盖旧版行为、结构与引用验证、逐块提取/综合、引用原句与 PDF 页码、重复 DOI、模型缓存隔离、冲突弃权、调用预算、错误状态、评估 gold 隔离及错误分母。
- 本地 HTTP stub 验证 Ollama 和兼容 Chat Completions 的请求/响应格式、鉴权与用量。
- 实际启动 REST 服务，验证请求、鉴权、非法输入和报告读取。
- 实际启动 MCP stdio 子进程，用官方客户端完成握手、列工具与 `verify_claim` 调用。
- CLI dry-run、batch、evaluate、doctor、旧版 CLI 运行成功。
- 构造两页软件测试 PDF 验证抽取、页码、页面上限和 JSONL 再导入。

## 独立执行循环验证（2026-10-22）

新增 11 项测试：首轮空结果后的补充检索、无新增材料时停止、全局查询预算、单轮 baseline、跨轮次模型预算、后续检索错误不被隐藏、持久化事件/检查点及 REST 读取、并发运行隔离、跨轮次文献别名保留、不执行源文本指令、重排后仍保留早先反例。

MCP 测试还实际调用了新增 `get_run_trace`，原 34 项兼容性测试均保留。完整结果见 `runs/test-results-v03.txt`。

软件演示 `runs/loop-demo/latest.json`：确定性测试模型、虚构语料；首轮无结果，第二轮找到材料，2 次模型接口调用后结束。该演示仅证明执行路径可用，不代表真实模型准确率。

当前规划策略为规则驱动的证据缺口分类和英文查询扩展；未实现自由形式的 LLM 规划、自动中断续跑或多 agent 协作。没有引入 Harness/Cordis/Node.js 运行时依赖。核心及 REST 仍可用 Python 标准库运行，PDF/MCP 为可选依赖。

## 公开 API 连通测试（2026-10-21，上一版本记录）

查询 `bearing vibration`，每个来源限制 1 条，没有配置 API key：

| 来源 | 结果 |
|---|---|
| OpenAlex | 成功返回 1 条；第二次命中缓存 |
| arXiv | 连接失败或超时 |
| Semantic Scholar | HTTP 429 限流 |

记录见 `runs/online-smoke/result.json`。这只是测试时的连通状态，不保证未来服务可用性。多源检索的任何来源失败都会让验证结果保守地标记为 `partial_error / INCONCLUSIVE`；可在配置中仅启用当前可用的来源。

## 未验证/未提供

- 未使用真实 LLM 服务进行语义验证，未消耗模型额度。HTTP stub 和确定性测试模型只验证软件机制。
- 未声称模型在 FailureSensorIQ、SciFact 或其他真实金标准上的准确率。
- 未提供 50 条真实人工标注关系或完成领域专家复核。
- 全文下载防护有测试，但没有对任意真实出版商的 PDF 下载/排版完成全面兼容性验证。
- 未实现 OCR、自动真实性判定、自动研究独立性认证、MATLAB 仿真执行或 AssetOpsBench 仓库注册。

配置真实模型与论文语料后，应先在开发集检查证据质量，再在保留测试集运行 `evaluate`。有效检索但没有可用文本属于 `no_evidence`，可作为 INCONCLUSIVE 弃权参与评估；网络/模型/校验失败单独记为 ERROR。
