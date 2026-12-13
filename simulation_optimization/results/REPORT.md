# 57 个真实泵仿真案例的并行后处理

**最快配置为 8 进程、size priority。** 对同一批 57 个案例，原版串行 NumPy 用时 19.39 秒，最快配置用时 5.21 秒，吞吐量从 2.94 增至 10.93 个案例每秒。三轮取中位数。所有主结论限定在四通道加速度频谱处理，未执行 MATLAB 物理求解。

![批处理耗时](performance.png)

## 性能变化来自哪里

1. **串行计算**。SciPy 单线程 FFT 配合原地去均值后，耗时 17.69 秒，相对原版节约 8.8%。这两个改动一起测试。
2. **固定 8 个进程**。静态分块 5.87 秒，按文件顺序动态领取 5.72 秒，按波形长度优先 5.21 秒。长度优先相对静态节约 11.1%，相对普通动态队列节约 8.9%。这个比较隔离了调度策略的影响。
3. **资源取舍**。长度优先从 4 到 8 进程，批耗时从 5.64 到 5.21 秒。加上每轮建池预热，分别为 6.17 和 5.98 秒。对单次执行应参考含建池的数字。该数字仍不包括安装、下载、首次冷读和退出清理。
4. **独立的双轴包络实验**。对同一站点的 X 和 Y 轴，原版计算两次双通道频谱，改版复用一次。57 例逐例配对耗时比的中位数为 1.99×，每例每种方法各一次，六个峰值记录全部一致。固定 140 Hz 用于检验计算等价性，不能解释成各台泵的真实故障频率。该实验与普通 FFT 测试独立，两个倍数不能相乘。

![包络计算对照](envelope.png)

## 可复现数据

共 58 个文件，V9-B 健康 OP05 的 MAT 和 HDF5 构成一对。只计 57 个主文件，每例有两个测站的 X/Y 通道。主批次跨五组，分别为 old_controls 8、old_regression 1、rpm2070 3、v110_nom 18、v9b 27。只为计算计时而合并，不跨组推断故障关系。

所有文件分别核验哈希、通道、长度及采样率。57 个主文件共比较 35,611,172 个复数频点，58 个文件最大全频谱绝对差为 0。MAT 与 HDF5 两种表示含舍入差，见 environment.json。仅两份 MAT 具备完整模型输入，可执行完整 observe 函数，结果与原版逐项一致。其余文件只使用已保存的传感器通道。这里的加速度频谱与历史速度 RMS 使用不同单位和算子。

| FFT | 进程 | 策略 | 中位 s | 最小 s | 最大 s | 相对原版 × | 案例/s | 等效 CPU 核 | 进程 RSS 合计峰值 MiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| numpy | 1 | serial | 19.39 | 18.95 | 19.76 | 1.00 | 2.94 | 1.00 | 382.54 |
| scipy | 1 | serial | 17.69 | 17.53 | 17.90 | 1.10 | 3.22 | 1.00 | 340.10 |
| scipy | 2 | static | 10.86 | 10.66 | 10.93 | 1.79 | 5.25 | 1.75 | 816.98 |
| scipy | 2 | fifo | 9.51 | 9.20 | 9.58 | 2.04 | 5.99 | 1.98 | 840.69 |
| scipy | 2 | size | 9.60 | 9.29 | 9.73 | 2.02 | 5.93 | 1.98 | 865.45 |
| scipy | 4 | static | 6.21 | 6.21 | 6.83 | 3.12 | 9.18 | 3.33 | 1163.72 |
| scipy | 4 | fifo | 6.07 | 6.02 | 6.49 | 3.19 | 9.39 | 3.41 | 1308.29 |
| scipy | 4 | size | 5.64 | 5.62 | 5.68 | 3.44 | 10.11 | 3.93 | 1342.53 |
| scipy | 8 | static | 5.87 | 5.86 | 6.55 | 3.31 | 9.71 | 5.24 | 1645.92 |
| scipy | 8 | fifo | 5.72 | 5.57 | 5.81 | 3.39 | 9.96 | 5.73 | 1997.41 |
| scipy | 8 | size | 5.21 | 4.90 | 5.34 | 3.72 | 10.93 | 6.89 | 2109.11 |

进程 RSS 相加可能重复计入共享内存。三轮数据可展示观察范围，不能据此宣称统计显著。数据校验预热了文件缓存。图中的色条和间隔来自实测任务起止时间。

![并行扩展](scaling.png)

![时间线](timeline.png)

## 351 条历史记录的独立回放

只用 timing key 对应，只有 18 个波形案例关联该历史表。原数据包已提供调度基线和算法。独立复现 24 个场景，新增 32 与 64 GiB 共 48 个敏感性场景。100 GiB、8 个 worker 的 v1.10 回放中，分批等待 62.30 小时，动态队列 43.67 小时，故障优先 43.40 小时。大部分收益来自允许跨批动态补位，优先排序只再节约 0.62%。在 32 GiB 假设下，外圈任务占 22 GiB，另加 10 GiB 固定占用，无法与其他任务共存，优先排序几乎无额外收益。这里只改变资源约束并固定历史服务时长，不能据此估算当前 VM 的物理仿真运行费。

## 45-second presentation script

I benchmarked four-channel acceleration processing on 57 distinct pump simulations. Each run reads the original files and preserves their sampling rates and FFT lengths. On an eight-vCPU Google Cloud VM, the median batch time fell from 19.39 to 5.21 seconds. To isolate scheduling, I held the process count at eight and compared static blocks, FIFO, and longer files first. Prioritizing longer files reduced elapsed time by 11.1 percent relative to static blocks. I checked every complex FFT bin against the reference. These measurements cover signal processing only. I evaluated solver scheduling separately by replaying historical timings.
