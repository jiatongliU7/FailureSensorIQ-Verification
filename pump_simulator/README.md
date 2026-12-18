# Pump Simulator V8 — 离心泵故障—传感器关系研究模拟器

> **范围**：以下步骤 1–5 和验收计数记录的是早期 V8 交付阶段。PB/OA 敏感性筛选与后来完成的 v1.10 名义工况和环境批次范围不同。当前 80 条关系见[新旧结论对照](../pump_mcp/data/RELATIONS_README.md)，后续 126 例仅用于描述和[代理评测](../surrogate/README.md)。
> 参数来源为 `demo`，`realPumpValidated=false`。此模型不是 EBARA 数字孪生。只有振动做过实泵数据对照，V9-B 是校准后的一致性检查，不构成独立验证。

> **模态后处理修正**：本版本的 `src/python/cell_modes.py` 按 `p83_matrices.m` 对每个支座的 X/Y 刚度进行同样的折减，阻尼保持原值。历史后处理忽略了这项折减。仅用矩阵单测核对，未重跑仿真，未改归档模态值、波形或判定。历史支撑故障的模态解释需核对所用版本。

---

## 1. 这个项目在做什么

[FailureSensorIQ](https://arxiv.org/abs/2506.03278) 是 IBM 研究人员等提出的故障—传感器评测基准，依据 ISO 文档构建，并包含专家评估和真实场景案例研究。因此不能笼统称其“没有经过物理验证”。本项目采用的泵关系映射为 **8 类故障 × 10 类输出，共 80 格：36 格正标签、44 格负标签**，以冻结的 [80 格映射](protocol/V8-S1-v1.3/capability_matrix_80.json)为准；这些格在本参考泵配置下尚未完成逐格仿真判定，更没有逐格实泵验证。

本模拟器的目标是比较同一工况、同一测点、同一仪表下健康/故障的读数差，按预先登记的阈值和适用域判断关系。以下是**步骤 5 计划生成的科学判定**，不是当前已经完成的结果：

| 判定 | 含义 |
|---|---|
| `SUPPORTED_WITHIN_DOMAIN` | 在说明的工况和有效域内，仿真结果支持数据集标注 |
| `REFUTED_WITHIN_DOMAIN` | 在明确收窄的命题和有效域内，仿真结果与标注相反 |
| `INCONCLUSIVE` | 机制未建模、参数不足、结果接近阈值或误差无法排除 |

实现要求以 LLM 组提供的《Pump 仿真器实现要求》（2026-10-30）为验收依据。项目定位（按项目方说明）是课程项目 *Verified FailureSensorIQ*（HPML Fall 2026）的物理仿真研究部分，并服务于后续论文；这不构成额外的模型验证证据。

---

## 2. 快速开始（约 10 分钟）

**前提**：已安装并授权 MATLAB。已验证平台为 **macOS + MATLAB R2026b**；其他版本尚未验收。健康示例不需要 Simulink、Python、外部数据或另行下载厂家资料。10 分钟目标不包括软件安装。

```matlab
cd('/替换为本目录的绝对路径/PumpSimulator_V8_Final')
r = quickstart();
```

示例为 **OP06 健康准静态停机滑行**：重新计算含 300 N 预载的健康释放平衡，积分到实际转速降至初速的 5%，并分别做积分步长与保存间隔加密检查。

- 参考结果：`t5 = 15.367802596 s`
- 参考耗时：约 7.5 s，包含健康案例和两次独立加密，不含 MATLAB 启动；不同机器会有差异
- 结果位置：命令窗口会打印 `results/<run_id>/response.json`，也可直接查看 `r.outputs`
- 每次运行自动生成新的 `run_id`，不会覆盖旧结果

以上为本机已有验收收据的结果，不是每次安装的性能保证。

---

## 3. 统一 JSON 调用接口

在运行包根目录执行：

```matlab
addpath('src');
r = v8_run('examples/healthy.json');          % 健康准静态平衡
r = v8_run('examples/coast.json');            % 准静态停机滑行
r = v8_run('examples/step3_fixture.json');    % 联合稳态 + 振动窗口（耗时较长，见第 7 节）
```

- 原有三个运行分支保持 `schema_version = "2.0"`；新增完整案例 `operation="case"` 使用 `schema_version="3.0"`。
- 输入约束见 [config/input.schema.json](config/input.schema.json) 和 [src/v8_request.m](src/v8_request.m)；schema 2.0 不开放环境/参数覆盖；case 只接受已登记环境档和整行参数情景，仍不接受任意参数覆盖。
- 可传第二个参数指定响应文件路径；响应文件和 `results/<run_id>/` 均不得已经存在。
- 重复运行同一 JSON 时，需修改其中的 `run_id`，或使用 `quickstart()`。`run_id` 须以英文字母开头，后接字母、数字、下划线或连字符，总长最多 64 字符。
- schema 2.0 除 `capabilities` 外，必需字段为 `schema_version`、`operation`、`run_id`、`op`、`family`、`level`。`op` 为整数 1–9，`level` 为整数 0–3；健康为 `family="healthy", level=0`。

| `operation` | 当前作用与限制 |
|---|---|
| `healthy` | 仅健康准静态平衡；不运行结构振动窗口 |
| `coast` | 准静态停机滑行；故障适配仅接受 L3。叶片缺损有可推导路径，端面密封只有机制代理，其余主故障没有此分支所需路径 |
| `step3_fixture` | 300 N 预载下的联合稳态、接触振动窗口、宏观配平、三级加密和守卫；属于实施检查，不是正式关系实验 |
| `case` | schema 3.0，联合稳态、正式振动窗口与真实波形；十类输出均有状态，未实现/不适用项为 null。具体字段见下文 |
| `capabilities` | 列出当前能力，不运行模型；请求只含 `schema_version`、`operation`，调用时必须显式给第二参数（响应路径） |

`family` 的合法值为 `healthy`、`unbalance`、`mounting`、`parallel`、`angular`、`outer_defect`、`bearing_wear`、`eccentric`、`blade`、`face`、`ring`。合法请求不保证工况有效；还须读取运行状态和输出状态。

### 新增 `case`：schema 3.0，联合稳态版 V8-CASE-v2.0

```matlab
addpath('src');
setenv('V8_PYTHON','/替换为已有NumPy与SciPy的Python绝对路径');
r = v8_run('examples/case_healthy_OP05.json');
% 第二例：examples/case_unbalance_L1_OP05.json
```

请求示例：

```json
{"schema_version":"3.0","operation":"case","run_id":"steady_healthy_OP05","fault_type":"healthy","severity":0,"variant":"primary","op":5,"ambient_C":25,"scenario_id":"NOM"}
```

- fault_type：healthy、bearing_damage、bearing_wear、damaged_impeller、damaged_seals、eccentric_impeller、misalignment、mounting_fault、unbalance。
- severity：0–3，healthy只能0；不平衡档位为登记的总不平衡量。variant默认输入primary；密封可选face_opening/wear_ring，不对中可选parallel_only/angular_only，变体单列。
- op：R2的1–9；ambient_C：15/25/35°C，入口液温仍25°C。可选scenario_id为NOM或冻结PB01–PB44整行；OA尚未锁定，不接受任意参数覆盖。

case将转速、流量、温度、油品黏度与平均SKF摩擦迭代至联合稳态，再完成一次正式窗口三级加密。宏观特征取稳态值，**不运行1800秒积分**。正式窗口至少5秒整转，原始高采样轨迹本地保留。此流程明显比旧quickstart昂贵，实际耗时见验收报告，不使用旧1秒窗口耗时估算。

- `outputs`：十类冻结特征及可信度；未实现/越界/数值未合格值为null。`relation_features`：本故障10格（healthy为全80格基线需求）的路径与特征；不计算效应比或关系判定。
- 顶层 `formal_relation_feature_ready=false` 表示整套关系实验尚未完整合格；单项是否可读须检查各叶节点。有效数值不代表关系已经获得支持或外部验证。
- `steady_state.values`：带单位和可信度的实际转速、主流量、扬程、两法兰压力、轴/电功率、温度、黏度等稳态值。
- `waveforms.acceleration`：正式窗口真实X/Y座加速度时间波形，0.5–10000Hz带限后保存，实际采样率不低于25.6kSa/s；Z为null。
- `waveforms.displacement`：同一实际窗口的相对X/Y位移和转子轴向位置，0–400Hz带限、严格1kSa/s。转子轴向位置不等于Z座加速度。
- `slow_variables`：空，明确标记未生成；不把稳态值复制成1800秒数组。波形未添加测量噪声。
- `phase_timings`：初始化、积分、配平、后处理、存盘及调度开销，停机实验另列；`wall_s`/`case_wall_s` 计至最终响应写出之前；验收器另外实测包括响应写出的完整调用墙钟。

所有振动类统一采用设计假设：同特征Z上界=max(X,Y)，只供横向灵敏度项；Z输出仍为null，**“Z向上界为设计假设，未建模验证”**。不对中、不平衡可能存在更大的轴向振动，相关解释须保留这一局限。油泄漏/磨屑尚无路径；TIME仍是独立准静态实验，仅OP03/06/09有候选域资格，完整事件测量资格与缺失路径分别标记。参数demo、realPumpValidated=false，CWRU范围不扩大。

原schema2.0接口不变。登记见[稳态协议](config/case_steady_REGISTRATION.md)。PB/OA筛选和正式关系判定未执行；此入口可供后续执行器/MCP调用，当前只读 [MCP 服务](../pump_mcp/README.md) 另行提供，不启动 MATLAB。

本机验收：健康 OP05 合计 990.10 s（含独立输出恢复 2.25 s），不平衡 L1 OP05 完整调用 1053.28 s。保留的旧测试 56/56、新增 166/166 均通过。完整细节和步骤5预算见 [CASE_ACCEPTANCE.md](CASE_ACCEPTANCE.md)。

实测输出摘要：[健康 OP05](examples/results/case_healthy_OP05.output.json)、[不平衡 L1 OP05](examples/results/case_unbalance_L1_OP05.output.json)。摘要含全部特征与连续波形预览；预览不是完整窗口，不能用于频谱检验，重新调用会生成完整波形。


### 读取输出

**用于解释物理结果的数值必须从 `outputs` 读取。** 每个输出带有 `value`、`unit`、`path_implemented`、`in_valid_range`、`range_reason`、`param_source`、`validated_aspects`、`evidence` 等字段。未实现或不适用的值在 JSON 中为 `null`，在 MATLAB 结构中通常为 `NaN`；不能用 0 冒充缺失，真实计算得到的 0 则允许保留。

同时检查 `execution_status` 和 `run_status`。程序正常返回不等于物理工况有效；`scientific_verdict` 当前仍为 `INCONCLUSIVE`，`formal_relation_feature_ready=false`。`MAT` 文件和 `raw_record` 是未经可信度过滤的审计字段，不直接用于科学结论；`input_echo` 也不是验证证据。

---

## 4. 参考泵与模型概况

本模型是“**基于 EBARA 3D 50-200/11 水力特性的参考泵**”，不是该商品泵的复制品。型号与水力/驱动边界见 [步骤 1 报告](reports/STEP1.html)，接触参数见 [contact_geometry.json](config/contact_geometry.json)，当前组装方式以 `src/` 中的配置函数为准。

| 部件 | 设定 | 来源 / 性质 |
|---|---|---|
| 泵 | EBARA 3D 50-200/11，单级端吸，叶轮 D₂ = 200 mm，两极 | 厂家样本 H–Q、P₂–Q、η–Q 曲线，29 点数字化 |
| 最佳效率点 | 2900 rpm 参考曲线 Q_BEP ≈ 61.5 m³/h，η ≈ 75% | 厂家曲线平台中心 |
| 法兰 | 吸入 DN65，排出 DN50，标高差 0.20 m | 厂家尺寸图；面积用名义口径近似 |
| 电机 | 11 kW 两极异步电机，有滑差，V/f 开环 | WEG W22 IE3 160M 样本，仅作电气等效参数，不采用其轴承配置 |
| 轴承 | 泵侧 6308 定位；风扇侧 6208 外圈可轴向滑移，并接近似恒力预载端口 | 型号来自 EBARA；预载结构与方向为 demo 装配假设 |
| 轴向载荷 | 静态/准静态下 6308 = 水力轴推力 + 300 N，6208 = 300 N | SKF F = k·d 估算；结构窗口摩擦使用实际两站瞬时反力，不硬锁动态反力 |
| 润滑 | 2 L 油浴，ISO VG 46 | **研究配置**：EBARA 实物为密封脂润滑轴承 |
| 接触 | 逐球 Hertz 接触，含轴向位移与接触角；6308/6208 名义 K_H ≈ 1.28×10¹⁰ / 1.14×10¹⁰ N/m^1.5 | 几何为 JTEKT/Koyo，钢材 E 参考 NSK，计算方法为 NASA TM-81691；沟曲率比 0.52、阻尼系数 4×10⁴ N·s/m^1.5 为 demo，K_H 采用名义常系数近似 |
| 摩擦 | SKF 各分项逐时刻计算后时间平均；滑行按瞬时准静态反力逐步计算 | 稳态摩擦公式用于瞬时载荷属 demo 工程近似；同一损耗不重复计入 |
| 热网络 | **三个动态温度节点：轴承、油、输送液体**；环境为边界，壳体散热折合进热导 | SKF 散热图等估参；没有独立壳体温度状态 |
| 支撑 | 健康配置总 X/Y 刚度 100/125 MN/m | 参照分离裕度的设计假设；每个实际情景仍须检查模态与几何守卫，不保证所有故障/敏感性情景避振 |
| 健康残余不平衡 | G2.5，98.7858 g·mm，固定相位 0 rad | 登记的共同振动基线，约 98.79 g·mm |

### 模块与耦合

```text
电机（有滑差） ⇄ 转速 ⇄ 泵曲线 + 管网 → 流量、扬程、压力、轴功率
       ↑                                   ↓
   负载转矩  ←  轴承/密封摩擦  ←  轴承载荷（水力 + 重力 + 轴向力 + 预载）
                    ↓                         ↑
              热网络 → 油温 → 黏度       结构窗口动载（仅联合分支）
转子—轴承—支撑动力学 → X/Y 轴承座振动、轴相对位移
```

`step3_fixture` 保留原稳态配平与短振动窗口。`case` 将流量、滑差、摩擦和温度与完整正式振动窗口迭代至联合稳态，再对最终窗口做一次三级加密；不运行1800秒慢积分。准静态滑行分支不运行振动窗口、不含这些动载贡献。

---

## 5. 工况、故障与严重度

### 9 个工况（R2）

3 档同步转速设定 × 3 档管网阻力；静扬程 8 m。实际转速由电机滑差自由决定。

| 同步设定 | K = 100000 | K = 130000 | K = 225000 |
|---|---|---|---|
| 240 rad/s | OP01 | OP02 | OP03 |
| 270 rad/s | OP04 | OP05 | OP06 |
| 300 rad/s | OP07 | OP08 | OP09 |

K 单位为 s²/m⁵，流量用 m³/s，管网扬程为 `8 + K*Q^2`。三档名义 Q/Q_BEP ≈ 1.10 / 1.00 / 0.80 是 **300 rad/s 指令、约 2.5% 滑差下的设计位置**，不是九点共同固定比例；其他转速须相对随转速缩放的 BEP 计算，并检查曲线有效域。温度类关系的 15 / 25 / 35°C 环境扫描已登记、尚未执行；原 schema 2.0 使用既定的 25°C 情景；case 接受已登记的 15/25/35°C，但本次仅验收 OP05/25°C 两个名义案例，不表示环境扫描已经执行。

### 8 类故障 × 3 档严重度

当前值见 [fault_registration.json](config/fault_registration.json)，注入方法见 [s3_config.m](src/s3_config.m)。尺寸档位或标准参照不等于完成了故障标定。

| 故障（`family`） | 物理参数 | L1 / L2 / L3 |
|---|---|---|
| 外圈局部缺陷（`outer_defect`） | 6308 缺陷宽度 | 0.1778 / 0.3556 / 0.5334 mm，采用 CWRU 尺寸档位；不继承其幅值证据 |
| 轴承间隙磨损（`bearing_wear`） | 6308 单侧径向增量 | 7.5 / 10 / 15 µm |
| 叶片外缘缺损（`blade`） | 单叶片缺口径向长度 | 1 / 2 / 4 mm；l/R ≤ 4%，R = 100 mm |
| 端面密封开隙（`face`） | 端面膜隙，健康 0.5 µm | 1.5 / 3 / 6 µm |
| 叶轮几何偏心（`eccentric`） | 几何中心偏移 | 15 / 37.5 / 75 µm |
| 平行不对中（`parallel`） | 联轴器平行偏移 | 70 / 140 / 280 µm |
| 安装故障（`mounting`） | 两站支撑 X 向刚度降低；不含松动碰撞 | 25 / 50 / 75% |
| 不平衡（`unbalance`） | **总量**，不叠加到健康 G2.5 上 | G6.3 / G16 / G40：248.940 / 632.229 / 1580.573 g·mm |

不平衡主档公式为 `U [kg·m] = m [kg] * G [mm/s] * 1e-3 / omega_ref [rad/s]`，m = 12 kg，omega_ref = 2900×2π/60 rad/s；这些是固定参考转速下登记的总量，不随每个工况重新换档。

**变体**单独报告、不替换主定义：`ring` 口环径向间隙 0.20 / 0.30 / 0.45 mm，健康 0.15 mm；`angular` 角度不对中 0.7 / 1.4 / 2.8 mrad。叶片结论仅适用于单叶片轻微外缘缺损，不推广到叶片断裂。

---

## 6. 判定方法（规则已冻结，尚未正式执行）

以 [V8-S1-v1.3 判定规则](protocol/V8-S1-v1.3/DECISION_RULES.md)及 [v1.4-TIME 追加登记](protocol/V8-S1-v1.4-TIME/README.md)为准。v1.3 在相应非零故障实施检查之前冻结；TIME 修订发生在已接受的名义准静态滑行结果之后、任何 TIME 筛选之前，**不宣称所有规则均在任何故障结果之前制定**。

1. **单条件**：r = |故障值 − 健康值| / 主阈值。主阈值为同仪表配对阈值；缺重复性资料时退回原绝对精度阈值。主/原对照阈值两套均报告。数值误差须 ≤ 0.1 倍主阈值，并满足原有更严预算。
2. **有效区间**：健康与故障均有效、相同参数情景、所有必需敏感性行均合格，才生成 [r_lo, r_hi]；不能丢掉失败行后只对成功部分取区间。滑行还要求两者均到达 t5。r_lo > 1 为可靠测出，r_hi < 1 为可靠测不出，接触或跨越 1 为不确定。
3. **L3 格判定**：25°C 下有效条件至少 3 个；过半数有效条件可靠测出 → `DETECTABLE`；全部有效条件可靠测不出 → `NOT_DETECTABLE`；否则 `INCONCLUSIVE`。没有物理路径记 `NO_MODELED_PATH`，不能当“测不出”。
4. **标签对照**：正标签下测出/测不出对应 `SUPPORTED_WITHIN_DOMAIN` / `REFUTED_WITHIN_DOMAIN`；负标签下反之；其余（包括 `NO_MODELED_PATH`）均为 `INCONCLUSIVE`。科学判定与运行成功、越界、求解失败分开。
5. **输出层级**：仅直接输出或可推导输出可进入可检测/不可检测判定；机制代理均为 `INCONCLUSIVE`，说明缺失转换。输入回传不能作证据。36 条原关系按四类覆盖单列，80 格为扩展分析。
6. **长度定义依赖**：8 个主长度格和 2 个变体均为 `definition_dependent=true`。轴相对位移及相关轴向位置定义见冻结关系表；8 主格与其余 72 格分开统计，2 变体另列、不计入 80 格分母，不将差异解读为数据集标错。
7. **主敏感性设计**：OP05 / 25°C，40 参数、PB44 + 名义共 45 情景；每输出类取前 3 名并集。0 < m ≤ 15 用 OA16 + 名义共 17 行；15 < m ≤ 31 用 OA32 + 名义共 33 行。m > 31 停止、不截断并集；没有成功输出类时不生成区间设计。某类必需案例失败则该类 `SCREENING_NOT_READY`、相关判定 `INCONCLUSIVE`，不阻断其他类；修复补跑必须新版本。
8. **TIME**：独立在 OP06 筛选，仅 PA021 为必需关系；区间资格仅 OP03/06/09，独立 OA16 + 名义共 17 逻辑行（9 个唯一配置）。PA031 维持机制代理，其余 6 格无滑行建模路径。当前前 3 名均未计算。
9. **描述与环境**：L1/L2 仅 25°C 名义情景描述，不参与可靠区间投票；温度类在 15/35°C 仅跑名义环境扫描，若与同一工况的 25°C 区间判定相反，则降为 `INCONCLUSIVE` 并标“环境依赖”；必需环境对照缺失、越界或无法确定阈值侧时也不能确认稳健结论。环境名义点不加入 25°C 的投票分母。区间仅代表所选参数在离散设计中的组合，可能低估不确定性，不是全参数空间包络。

所有结论必须保留“**仅仪表可检测性，未含运行波动**”，用途表述为“受控条件下同仪表配对可测出”。case 已提供参数行适配、联合稳态与单案例特征入口；缺失路径及仪表适用性仍按状态限制。PB/OA 执行器、筛选、区间和上述正式判定尚未执行。

---

## 7. 给 HPML 组员

### 批量调用

以下是单案例调度示例，不是已经实现的 PB/OA 执行器。在包根目录、`matlab` 已加入 PATH 的终端执行；重复前更换请求的 `run_id` 和输出路径：

```sh
matlab -batch "addpath('src'); r=v8_run('examples/healthy.json','results/out.json'); assert(strcmp(r.execution_status,'FINISHED') && strcmp(r.run_status,'SUCCESS'),r.reason)"
```

使用方式见 [MathWorks 的 -batch 文档](https://www.mathworks.com/help/matlab/ref/matlabmacos.html)。Python 标准库调度示例（用于 `healthy`、`coast`、`step3_fixture`、`case`，不用于 `capabilities`）：

```python
import json
import pathlib
import re
import subprocess

def run_case(request: dict, package_dir: str, workdir: str,
             matlab_executable: str = "matlab") -> dict:
    root = pathlib.Path(package_dir).resolve()
    work = pathlib.Path(workdir).resolve()
    run_id = request.get("run_id", "")
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", run_id):
        raise ValueError("Invalid run_id")
    if not (root / "src" / "v8_run.m").is_file():
        raise FileNotFoundError("package_dir must be the runtime package root")
    work.mkdir(parents=True, exist_ok=True)
    req = work / f"{run_id}.json"
    out = work / f"{run_id}_response.json"
    if out.exists() or (root / "results" / run_id).exists():
        raise FileExistsError("Use a fresh run_id and response path")
    with req.open("x", encoding="utf-8") as stream:
        json.dump(request, stream, ensure_ascii=False, allow_nan=False)
    def matlab_string(path):
        return "'" + str(path).replace("'", "''") + "'"
    cmd = ("addpath('src'); v8_run(" + matlab_string(req) + "," +
           matlab_string(out) + ");")
    subprocess.run([matlab_executable, "-batch", cmd], cwd=root, check=True)
    result = json.loads(out.read_text(encoding="utf-8"))
    if result.get("execution_status") != "FINISHED" or result.get("run_status") != "SUCCESS":
        raise RuntimeError(f"{result.get('run_status')}: {result.get('reason')}; receipt: {out}")
    return result
```

每个任务必须使用唯一 `run_id`，失败收据保留供审计。命令行进程成功退出本身不保证物理运行有效，所以示例额外检查响应状态。这里的命令已核对接口与路径；本次 README 修订没有重新运行 MATLAB 命令行物理案例。

常驻 MATLAB worker 可作为后续性能实验，例如使用 [MATLAB Engine for Python](https://www.mathworks.com/help/matlab/matlab_external/get-started-with-matlab-engine-for-python.html)；该方案需要另行安装 Engine 并核对 Python 兼容性。当前未实现常驻调度、未测其加速比，也没有已测的 MATLAB 启动耗时。

### 已有实测耗时参考

来源为本机 macOS / MATLAB R2026b 的历史顺序执行收据；未证明所有底层库均单线程。以下计时边界不同，不能直接相互倍乘；均不含 MATLAB 启动。

| 运行类型 | 已有实测 | 计时边界 |
|---|---|---|
| 单条有效准静态滑行 | 1.235–2.108 s | 不含初态配平、另两条数值加密；完整 quickstart 约 7.5 s |
| 健康结构细网格单窗口 | 89.43–90.88 s | 两个已测窗口；积分 58.76–60.03 s、后处理 24.40–24.53 s，另含存盘等 |
| 健康联合接口验收案例 | 314.36 s | 旧布局同一核心的完整验收：含宏观配平、重复窗口、两级额外加密及守卫；不是当前包新增性能测量 |
| 磨损 / 偏心 / 角度不对中完整检查槽 | 各类中位数 297.56 / 297.90 / 296.68 s | 含宏观配平与三级加密，各 4 个样本 |
| 叶片缺损 / 端面密封完整检查槽 | 各类中位数 383.23 / 389.25 s | 各 4 个样本，不能统一写作约 5 分钟 |
| 外圈缺陷宏观配平案例 | 1630.24–1634.94 s（27.17–27.25 min） | 两个修复后案例，仅配平阶段统计；不冒充完整含加密槽耗时 |
| 口环 OP09 L3 完整检查槽 | 414.98 s | 含三级加密，见 [步骤 3 报告](reports/STEP3.md) |

**不能假定正式运行耗时为完整检查槽的 1/3**：正式情景仍需满足冻结的数值误差要求。完整预算须在参数适配和有效复用策略验收后更新；以上不构成并行性能保证。两个健康细窗口后处理约占 27%，可作为优化候选，不能推广成所有故障的统一占比。

### 可用训练目标与尚缺内容

优先用 `outputs` 中的有效特征作目标。旧分支的稳态平衡值不是正式长窗口平均；case 的宏观特征取各案例自身联合稳态值，快特征来自稳态下至少 5 s 的整转窗口。

| 分支 | 当前公开字段示例 |
|---|---|
| `healthy` / `coast` | `speed_rpm`、`flow_m3_s`、`shaft_power_W`、`bearing_temperature_C`、`oil_temperature_C`、`fluid_temperature_C`；`t5_s` 仅滑行成功且数值检查通过时有效 |
| `step3_fixture` | `speed_rpm`、`shaft_power_W`、`suction_pressure_Pa`、`delivery_pressure_Pa`、`bearing_temperature_C`、`oil_temperature_C`、`liquid_temperature_C`、`external_leak_m3_s`；`ring_recirculation_m3_s` 仅口环分支有路径 |
| `step3_fixture` 结构窗口特征 | `housing_xy_AC_rms_m_s2`、`housing_xy_order1to4_peak_m_s2`、`relative_xy_mean_m`、`rotor_axial_mean_m`；当前为 1 s 实施诊断窗口，尚非正式仪表特征链 |

注意两分支液体温度字段分别为 `fluid_temperature_C` / `liquid_temperature_C`，不能混用。旧分支的法兰差压可由两个有效压力输出相减得到；case 独立提供 `outputs.pressure.flange_difference_mean_Pa`。case 计算 BPFO 包络峰，在统一的 Z 上界设计假设和其余守卫下提供条件性 X/Y 特征；Z 本身始终为 null。CWRU 证据不继承到本泵。

步骤 5 才能形成包含环境和敏感性参数的正式训练数据；case 接受已登记的环境档和 NOM/PB01–PB44 整行，不开放任意覆盖；合法情景不等于有效案例。训练/测试划分宜按工况及健康/故障配对、参数情景分组，避免同一运行或强相关配对泄漏到两侧；这属于未来实验设计建议，尚未执行。

---

## 8. 测试

在包根目录执行：

```matlab
addpath('src','tests');
test_contract();   % JSON 与可信输出合同，32 项，无物理计算
test_healthy();    % 健康滑行及两次数值加密，6 项断言
test_case_contract(); % case 合同、参数适配及JSON空值，158 项，不运行非零故障
```

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
```

Python 包/协议检查仍为 18 项（标准库），新增转换、Z假设与波形测试 8 项需要已有 NumPy/SciPy。此次保留的全部旧测试 56/56 通过，新增 166/166 通过。旧 OP06 的公开输出、时间轴、原始状态和接受网格均通过 isequaln。完整 case 实测验收另见 [CASE_ACCEPTANCE.md](CASE_ACCEPTANCE.md)，不将这组计数冒充所有历史版本测试。全包哈希检查忽略运行后生成的 `results/` 和 Python 缓存；冻结目录另按原清单逐文件检查。

`step3_fixture`、`case` 及新增转换测试需要 Python 的 NumPy / SciPy，默认调用 PATH 中的 `python3`，也可指定已有环境：

```matlab
setenv('V8_PYTHON','/替换为Python解释器的绝对路径');
```

不自动安装依赖。其他平台及 MATLAB/Python 组合尚需各自验收。

---

## 9. 目录结构

| 目录 / 文件 | 内容 |
|---|---|
| `quickstart.m` | 自动命名的 OP06 健康入门案例 |
| `src/` | 最终版函数及必要的构成关系 |
| `config/` | 几何、故障、求解配置及 9 份健康种子；`healthy_operating.json` 是初始化输入，不是本次观测输出 |
| `examples/` | 原三个请求、healthy OP05 与 unbalance L1 OP05 的 case 请求；results 子目录为两例的真实输出摘要 |
| `tests/` | 接口合同、健康回归、冻结与设计完整性测试；不自动运行故障或步骤 5 |
| `protocol/` | `V8-S1-v1.0`、`V8-S1-v1.3`、`V8-S1-v1.4-TIME` 三套冻结文件原样及 SHA-256，**只读，不要修改** |
| `reports/` | 最终验收报告各一份：[步骤 1](reports/STEP1.html)、[步骤 2](reports/STEP2.html)、[步骤 3](reports/STEP3.md)、[滑行](reports/COAST.md) |
| `results/` | 运行时创建，不提交 Git；全新下载可尚无该目录 |
| `CASE_ACCEPTANCE.md` | 新 case 接口、联合稳态、波形与两例验收报告 |
| `FILES.csv` / `SHA256SUMS` | 逐文件清单、大小与完整性校验 |

历史版本、逐槽收据和审计明细保存在本地归档，不随主包发布；它们不是运行依赖。冻结文档的旧状态、引用及必要附件原样保留，不能理解为当前能力声明，也不要将其中历史工具作为主测试入口。

---

## 10. 当前进度

| 阶段 | 内容 | 状态 |
|---|---|---|
| 健康模型 | 泵曲线、电机、热网络、轴承接触及预载 | 已按已登记检查验收；不是实泵验证 |
| 步骤 3 | 50 槽：10 个零增量与健康一致并复用、38 个实施检查通过、1 个已知例外、1 个 NPSH 越界 | 固定检查收尾；越界不计有效条件 |
| 纸笔估算对照 | 原汇总 84 项均满足 3 倍数量级检查，收尾另有口环 OP09 的 2 项，共 86 项 | 机制实现自检；含同公式回代，不是 86 项独立物理验证 |
| 停机滑行 | 准静态方案，OP03/06/09 名义情景可达 t5 | 部分工况有效；敏感性区间未完成 |
| 外部证据 | CWRU OR021@6 的 235/236/237，相对同记录转轴谐波的合格 BPFO 频率族，条件含 ±1% 运动学工程容差 | 仅登记范围内的试验台频率结构；不是独立转速标定 |
| 单案例入口 | case 联合稳态、正式窗口特征、实际波形与可信度 | 两个 OP05/NOM/25°C 示例已验收；其余情景仍须逐案守卫 |
| 步骤 5 | PB44 筛选、共享 OA、独立 TIME OA、80 格判定 | 尚未运行，未形成关系判定 |
| 油路 | 油封泄漏、油液磨屑 | 未实现，属于原计划步骤 4 待补模块 |

CWRU 登记原件及范围见 [cwru_evidence_original.json](protocol/V8-S1-v1.0/cwru_evidence_original.json)。36 原关系与 80 格扩展分析继续分别交付，不将实施检查通过当成关系支持。

---

## 11. 已知限制

- **参数为 demo**：厂家样本、文献和设计假设未构成针对本泵的标定；结论限于参考配置和有效域。
- **未含运行波动**：阈值只反映指定仪表能力，不包含现场正常波动；尚未形成正式可信覆盖率。
- **振动 Z 向未实现**：轴承座 Z 向加速度为缺失值；存在轴向接触自由度不等于实现了 Z 向座振测量。case 采用统一设计假设 Z 特征上界=max(X,Y) 计算横向灵敏度辅助量；该假设未建模验证，不对中与不平衡可能存在更大轴向振动。Z 仍为 null。
- **油路未实现**：油泄漏和油液磨屑两列共 16 个主格没有相应路径，不能解释为“无关得到支持”。
- **滑行范围**：仅 OP03/06/09 具名义资格；PA021 待步骤 5 判定，PA031 为机制代理、`INCONCLUSIVE`，其余 6 主格为 `NO_MODELED_PATH`。准静态模型不含振动动载，未实现端面密封瞬态外泄端口。
- **叶片缺损**：限于单叶片轻微外缘缺损 l/R ≤ 4%，不是完整叶片断裂模型。
- **热基线**：300 N 预载下 OP09 健康油温升约 39.8 K，略高于本项目采用的 API 610 参考约 39 K；400 N 候选约 42 K。本版保留研究油浴配置，不据此宣称 EBARA 实物热性能。
- **数值例外**：外圈缺陷 OP09 L3 约束残差约 1.118×10⁻⁵ N，高于原 10⁻⁵ N 预算，按授权登记为“轻微超限、已知例外”。用切线刚度换算的位置尺度为皮米量级，不等于独立证明轨迹误差；原预算未被改写，也不自动满足步骤 5 的特征误差门槛。
- **CWRU 范围**：仅 6205 试验台外圈缺陷的已登记频率结构，不推广到 6308/6208、振动幅值或整泵；当前公共输出不自动继承外部证据。

---

## 12. 版权与发布

**第三方附件的再分发权利仍需单独核实。** 仓库的可见性不能代替授权。

`protocol/V8-S1-v1.0/` 原哈希覆盖一份 EBARA 厂家 PDF 及两份守卫 MAT。为保持三套冻结文件原样，作为必要历史附件例外保留。**不得在原冻结目录内替换 PDF、删除附件或重写原哈希。** 若以后需要公开精简版，应单独建立经批准的新发布版本，记录与原冻结包的差异和来源链接；原冻结包留本地不变。

CWRU 原始信号、其他未随包的厂家资料、完整逐槽仿真轨迹不在运行依赖中。外部公开资料可按原来源取得；仿真轨迹和审计收据是本地产物，不能从文献链接下载，留存在本地归档/原工程。不能宣称所有这些材料均已压缩进同一个归档包。最终远端只发布确认后的运行包，不推送本地历史 Git 仓库及归档。
