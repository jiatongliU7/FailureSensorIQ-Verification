# 5 类物理模型运行与可行性报告

已完成：电池、感应电机、永磁同步电机、燃气轮机、机器人执行器。每类包含 1 个基线和 2 个退化工况，共 15 个工况；数值与物理一致性检查全部通过。

## 阅读入口

- `reports/five_model_report.html`：带内嵌曲线的英文总报告，可独立打开。
- `reports/five_model_report.md`：方便复制到共享文档的英文总报告。
- `reports/*_report.md`：5 份独立模型报告。
- `results/`：原始 CSV、指标表、曲线、最终运行日志、检查结果与环境版本。
- `scripts/`：运行、检查、报告生成脚本。
- `provenance/`：查重依据说明、官方源码、机器人模型与来源说明。

## 查重依据

2026-10-28 运行前重新读取共享文档 Simulation model 页。Pengyu 已登记 **Centrifugal pumps / Rolling-element bearings / Power transformers**，本次均已避开。Xuanyi 与 Jiatong 栏位为空。此判断仅依据共享表，无法排除未登记的工作；没有修改共享文档中的分配记录。

## 结果范围

- 电池：PyBaMM SPMe + SEI，测试初始 SEI 厚度对放电电压的影响。
- 感应电机：motulator 对称电机模型，测试定子电阻变化；不支持据此验证断条或匝间短路。
- PMSM：motulator 均匀退磁，测试恒定 q 轴电流下的转矩下降。
- 燃气轮机：pyCycle 官方涡喷设计模型，完成压气机效率敏感性扫描；尚非固定几何下的故障轨迹。
- 机器人执行器：MuJoCo 单连杆关节阻尼测试；使用本地最小机器人模型，不是校准后的工业机器人。

这些是可复现的模型可行性与条件性物理趋势检查，不能代替真实数据验证或专家审核。完整配置、限制、数值与后续建议见报告。

## 复现

在项目根目录执行（Python 3.12）：

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt
.venv/bin/python scripts/run_models.py
.venv/bin/python scripts/verify_results.py
.venv/bin/python scripts/build_reports.py
```

依赖安装于本地 `.venv`。`numpy==2.3.5` 是 pyCycle 兼容性固定版本。原 PyBullet 构建因缺少本机 C++ 工具链失败，已改用 MuJoCo；没有运行 MATLAB 或 OpenModelica。早期失败日志和共享文档原文未上传。最终运行结果以 `results/final_run.log` 和各模型 status JSON 为准。
