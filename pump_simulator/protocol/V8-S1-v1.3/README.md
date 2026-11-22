# V8-S1-v1.3 冻结协议

protocol_frozen=true；冻结UTC：2026-11-07T14:55:04.055175+00:00。用户已批准R3及唯一实质修订：失败输出类隔离，其他成功类继续。未运行筛选、非零故障或正式实验。

- [协议入口](REVIEW.html)、[失败隔离](FAILURE_ISOLATION.md)、[筛选](SCREENING.md)、[共享区间](SENSITIVITY.md)、[环境否决](ENVIRONMENT.md)
- [主阈值与保守对照](THRESHOLDS.md)、[判定汇总](DECISION_RULES.md)、[长度定义](LENGTH_DEFINITION.md)
- [原36条](RELATIONS36.md)、[80格扩展](CAPABILITY80.md)、[44格路径](PATHS44.md)、[PDF合规](COMPLIANCE.md)
- [预算与8/16核估时](RUN_BUDGET.md)、[冻结审计](AUDIT.md)、[SHA-256](SHA256SUMS)、[逐文件冻结元数据](FILE_METADATA.json)

所有文件受同一冻结版本和时间约束，FILE_METADATA.json覆盖无元数据字段的表格/源码/文档。JSON中历史snapshot/source_row保持原历史状态，不覆盖历史；当前协议字段为已冻结。阈值数值/公式/适用条件不变，仅登记冻结元数据。

任何后续改动须新版本并说明原因和时间，不能覆盖本目录。失败类修复须新版本，也不能改已锁定的情景和其他类判定。旧R1/R2/R3草稿均保留。参数demo、realPumpValidated=false、CWRU范围不变。

这里只包含不调用物理模型的设计参考函数；没有在冻结目录内写文件的重建入口。步骤3计划在v8/step3/G02-INTEGRATION-plan-v0.1另行审核，确认前不实施；步骤3实现检查完成前不运行筛选。
