# 实现审查记录（无物理参数调整）

在健康稳态后台运行时的静态审查发现：Python输出的合法JSON键`1x_peak`/`2x_peak`会被MATLAB jsondecode规范化为合法结构字段，直接按原键查找会使后续序列化失败。开发源中将访问键显式传入matlab.lang.makeValidName，新增合同断言。运行中的候选源码不修改。

若健康物理/数值门控全部通过但在此字段访问处失败，只允许从已保存steady_complete.mat重新序列化；保留原失败响应及收据，禁止藉此跳过物理/数值失败，不重做正式三级窗口。修复不改变波形、特征、阈值、Z假设或稳态标准；非零故障仍须等健康完整输出合格后才开始。

同次静态审查补齐JSON的null往返：MATLAB将标量null解码为[]，重新编码会变成空数组。波形读取适配器对未实现/不适用叶节点恢复NaN，使最终JSON仍为null；不改变任何有效数值。官方行为见[MathWorks jsondecode](https://www.mathworks.com/help/matlab/ref/jsondecode.html)。新增相应合同测试。

接口元数据同时按已登记的稳态覆盖层更新：保留每条关系的原冻结定义为frozen_definition，活动观测方法改标联合稳态/正式窗口；附窗口实际转速、载荷、温度、预载、故障登记和采样率。没有更改特征数值。

健康首轮完整数值计算于987.849秒完成，稳态、细网格稳态复核、状态/模态与特征门控均通过。之后输出报错并自动阻断故障。独立无求解审计定位了上述1x_peak字段问题，以及vc_provenance的空结构数组缺少预定义字段导致异构赋值错误；改为明确path/sha256字段并新增测试。原失败响应和所有轨迹保留，重新序列化只使用已通过门控的保存数据。

The first recovery harness attempted to write an existing immutable STATIC receipt and stopped before fault execution. Recovery receipts now have distinct names STATIC_POSTOUTPUT / HEALTHY_OUTPUT_FIXED / OUTPUT_RECOVERY_COMPLETE. Original receipts remain untouched. This only changes acceptance bookkeeping.
