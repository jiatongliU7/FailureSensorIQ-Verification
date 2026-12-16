"""Reporting only: reads saved evaluation tables; never fits or changes metrics."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd

LABELS={'fluid_leakage':'工艺液体泄漏','length_measurement':'长度（按定义分头）',
        'power':'功率','pressure':'压力','speed':'转速','temperature':'温度','vibration':'振动（加速度）'}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('run');args=parser.parse_args()
    out=Path(args.run).resolve()
    m=pd.read_csv(out/'metrics.csv');lat=pd.read_csv(out/'latency.csv')
    times=pd.read_csv(out/'simulation_timings.csv');meta=json.loads((out/'metadata.json').read_text())
    reg=json.loads((out/'REGISTRATION.json').read_text());wb=json.loads((out/'wandb_status.json').read_text())
    check=json.loads((out/'VERIFICATION.json').read_text())
    lines=['# 代理模型首轮结果（v1.10）','',
        f"使用 {reg['steady_rows']} 个已完成稳态案例，其中 {reg['healthy_rows']} 个健康；排除滑行和取消项。完成一次固定网格评测，训练五个种子，未按测试结果改划分、指标或阈值。原仿真和冻结文件未改。",'',
        '**读表方式：** NRMSE 越小越好；按训练分区的特征变化 RMS 归一化，因此 0.1 表示误差约为该训练尺度的 10%。下表为九次整工况留出的汇总，网络列是五个种子的均值 ± 标准差；插值为确定性结果（标准差 0）。不同长度/振动特征先分别算误差，再等权汇总。','',
        '| 输出 | 线性插值 NRMSE | 网络 NRMSE（均值 ± 标准差） | 本轮较好者 |',
        '|---|---:|---:|---|']
    comparison=[]
    for s in LABELS:
        b=m[(m.split=='A')&(m.grouping=='sensor')&(m.sensor==s)&(m.model=='interpolation')].iloc[0]
        n=m[(m.split=='A')&(m.grouping=='sensor')&(m.sensor==s)&(m.model=='mlp')].iloc[0]
        winner='网络' if n.nrmse_mean<b.nrmse_mean else '插值' if n.nrmse_mean>b.nrmse_mean else '相同'
        lines.append(f'| {LABELS[s]} | {b.nrmse_mean:.4f} | {n.nrmse_mean:.4f} ± {n.nrmse_std:.4f} | {winner} |')
        comparison.append(dict(sensor=s,baseline_nrmse=b.nrmse_mean,network_nrmse_mean=n.nrmse_mean,
            network_nrmse_std=n.nrmse_std,lower_mean_error=winner,baseline_context='local_interpolation',network_context='local_mlp'))
    pd.DataFrame(comparison).to_csv(out/'comparison.csv',index=False)
    a=m[(m.split=='A')&(m.grouping=='all')].set_index('model')
    counts=check['decision_replay']['class_counts']
    always_no=counts.get('NOT_DETECTABLE',0)/sum(counts.values())
    lines+=['',f"**总体：** 插值 NRMSE {a.loc['interpolation','nrmse_mean']:.4f}；网络 {a.loc['mlp','nrmse_mean']:.4f} ± {a.loc['mlp','nrmse_std']:.4f}。判定一致率分别为 {a.loc['interpolation','decision_accuracy_mean']:.2%} 和 {a.loc['mlp','decision_accuracy_mean']:.2%} ± {a.loc['mlp','decision_accuracy_std']*100:.2f} 个百分点。",'',
        '判定一致率是**沿用归档仪表阈值和数值误差界的条件性比较**，不是可直接部署的新工况检测器，也不是网络不确定度保证。PA010 按三个 BPFO 分量的最小 r 判定。健康恒为零的容易案例不计入这些主分数；缺失输出不补零。',
        f"本轮原判定 {counts.get('DETECTABLE',0)} 条测得出、{counts.get('NOT_DETECTABLE',0)} 条测不出、{counts.get('INCONCLUSIVE',0)} 条擦边；全部猜测不出也会有 {always_no:.2%} 一致率，因此需同时看 confusion.csv，不能只看总体准确率。擦边类没有样本时，其召回率无法评估。",'']
    speed=[]
    for model,g in lat.groupby('model'):
        byseed=g.groupby('seed').mean_us.mean()
        mu=float(byseed.mean());sd=float(byseed.std(ddof=1)) if len(byseed)>1 else 0.
        speed.append(dict(model=model,mean_inference_us=mu,std_across_seed_means_us=sd,
                          warmup=100,repeats_per_fold_seed=1000,batch_size=1,
                          context_id='local_mlp' if model=='mlp' else 'local_interpolation'))
        lines.append(f"- {'网络' if model=='mlp' else '插值'}单次特征预测：{mu:.2f} ± {sd:.2f} µs（工况平均后跨种子统计）。")
    pd.DataFrame(speed).to_csv(out/'speed_comparison.csv',index=False)
    regular=times[times.fault!='bearing_damage'].wall_s.astype(float)
    alltimes=times.wall_s.astype(float)
    lines+= [f"- 完整仿真实测：稳态中位数 {alltimes.median():.1f} 秒/例；排除外圈后中位数 {regular.median():.1f} 秒/例。详细阶段耗时保留在 simulation_timings.csv。",'',
        f"**执行条件：** {meta['hardware'].get('chip_type',meta['hardware']['machine'])}，{meta['hardware'].get('physical_memory','内存未知')}；网络 PyTorch CPU 单线程，float32（前后缩放 float64）；插值 NumPy/SciPy CPU float64。推理 batch=1、预热 100 次、每工况/种子测 1,000 次；训练整分区批次、预热 0、五种子。所有 CSV 的 context_id 对应 metadata.json。仿真是历史 MATLAB 共享云机耗时，每例一次归档成功尝试；源表未记完整硬件、dtype 和预热信息，故不能把时间比当作同硬件加速比。",'',
        '**不适用范围与下一步：** 当前只有 L3 故障，不能从本轮声称会预测 L1/L2。外圈仍只覆盖 L3。支撑近共振案例不在适用范围；此次 v1.10 支撑案例均通过原 20% 模态警戒规则，方案 B 的近共振案例未混入。边界工况留出需要线性外推；不保证网格外或多故障精度。新 126 例到齐后追加配置中的数据路径，用新输出目录重跑同一流程；B 划分才会启用。', '',
        f"B 划分状态：{'已启用' if reg['split_B']['enabled'] else '未启用'}；缺少 {reg['split_B']['missing_L1_L2_cases']} 个要求的 L1/L2 案例。油磨屑、油泄漏及稳态滑行时间不作为输出，另有部分故障—传感器路径缺失，见 omitted_outputs.csv。",'',
        f"日志：{wb['mode']}"+(f"，{wb['url']}" if wb.get('url') else '，'+wb['reason'])+'。本地训练曲线始终保留。', '',
        f"核验：原判定精确回放 {check['decision_replay']['exact_replayed_decisions']} 条；全部登记输入哈希保持不变。SELECTION_LOCK.json 在测试评测前落盘。未推送 GitHub。",'',
        '详细表格：metrics.csv（按传感器/故障/工况及组合，均值和标准差）、metrics_per_seed.csv、predictions.csv、decisions.csv、confusion.csv、latency.csv。数值与限制以完整 PROTOCOL.md 和 metadata.json 为准。']
    (out/'SUMMARY.md').write_text('\n'.join(lines)+'\n')
    files=[]
    root=Path(__file__).parent.resolve()
    for p in sorted(root.rglob('*')):
        if p.is_file() and '__pycache__' not in p.parts and not any(x.startswith('wandb') for x in p.relative_to(root).parts) and p.name not in ('FILE_LIST.csv','file_inventory.json'):
            files.append(dict(path=str(p.relative_to(root)),bytes=p.stat().st_size))
    pd.DataFrame(files).to_csv(out/'FILE_LIST.csv',index=False)
    print(json.dumps(dict(summary=str(out/'SUMMARY.md'),curated_file_count=len(files),curated_bytes=sum(f['bytes'] for f in files))))


if __name__=='__main__':main()
