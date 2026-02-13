# EVAL_SPEC.md - 评估规格说明

> 所有基准值、阈值均为 AI 生成的合理假设值/用于演示。

---

## 1. 评估指标体系

### 1.1 核心指标 (Core Metrics)

| 指标 | 定义 | 计算公式 | 单位 | 目标 |
|------|------|----------|------|------|
| **可行率** | 成功生成可行路径的比例 | $\frac{\text{feasible shipments}}{\text{total shipments}}$ | % | ≥ 95% |
| **准时率** | 在截止时间前交付的比例 | $\frac{\text{on-time deliveries}}{\text{feasible shipments}}$ | % | ≥ 90% |
| **平均成本** | 所有可行路径的平均成本 | $\frac{\sum C_i}{N}$ | CNY | 越低越好 |
| **平均时间** | 所有可行路径的平均时长 | $\frac{\sum T_i}{N}$ | hours | 越低越好 |
| **平均碳排** | 所有可行路径的平均碳排放 | $\frac{\sum E_i}{N}$ | kgCO2e | 越低越好 |
| **运行时间** | 算法求解时间 | wall clock time | seconds | ≤ 10s (MVP), ≤ 60s (Pro) |

### 1.2 分位数指标 (Quantile Metrics)

| 指标 | P50 (中位数) | P75 | P90 | P95 |
|------|-------------|-----|-----|-----|
| 成本 (CNY) | 12000 | 18000 | 25000 | 35000 |
| 时间 (h) | 96 | 120 | 144 | 168 |
| 碳排 (kg) | 150 | 220 | 300 | 450 |

### 1.3 重规划指标 (Replanning Metrics)

| 指标 | 定义 | 计算公式 | 单位 | 目标 |
|------|------|----------|------|------|
| **恢复时间** | 异常事件后重新生成路径的时间 | replan_time - event_time | seconds | ≤ 5s |
| **路径变化率** | 重规划后路径改变的比例 | $\frac{\text{changed routes}}{\text{affected routes}}$ | % | 监控指标 |
| **成本增幅** | 重规划后成本增加的百分比 | $\frac{C_{new} - C_{old}}{C_{old}}$ | % | ≤ 20% |
| **时间增幅** | 重规划后时间增加的百分比 | $\frac{T_{new} - T_{old}}{T_{old}}$ | % | ≤ 15% |

### 1.4 解释性指标 (Explainability Metrics)

| 指标 | 定义 | 计算公式 | 单位 | 目标 |
|------|------|----------|------|------|
| **约束覆盖率** | 输出中标注的约束类型数 | $\frac{\text{documented constraints}}{\text{total constraints}}$ | % | ≥ 80% |
| **假设标注率** | 标注为 AI_GENERATED_DEMO 的字段比例 | $\frac{\text{tagged fields}}{\text{total fields}}$ | % | 100% |
| **变化解释率** | 重规划时提供解释的比例 | $\frac{\text{explained changes}}{\text{total changes}}$ | % | 100% |

---

## 2. Baseline vs Enhanced 对比

### 2.1 Baseline 定义

**Baseline-1: 单目标最短路径 (Cost-Only)**
- 算法：标准 Dijkstra
- 目标：仅最小化成本
- 约束：基本可行性（时刻表、换装）
- 不考虑：碳排、可靠性、容量

**Baseline-2: 固定权重加权求和**
- 算法：加权 Dijkstra
- 目标：固定权重 (0.5, 0.3, 0.2)
- 约束：基本可行性
- 不考虑：容量、帕累托前沿

### 2.2 Enhanced 版本

**Enhanced-1: 多目标 Label-Setting (Pro)**
- 算法：多目标 Label-Setting
- 目标：生成帕累托前沿
- 约束：完整约束集
- 增强点：
  1. 提供多样化候选路径
  2. 支持用户自定义权重
  3. 可视化 trade-off

**Enhanced-2: MILP 容量约束 (Pro)**
- 算法：混合整数线性规划
- 目标：多目标加权
- 约束：完整约束集 + 容量
- 增强点：
  1. 考虑班次容量限制
  2. 支持多货物协同优化
  3. 全局最优解（小规模）

**Enhanced-3: 异常感知重规划 (Pro)**
- 算法：增量更新 + 启发式
- 目标：快速恢复
- 约束：动态更新约束
- 增强点：
  1. 实时响应异常事件
  2. 解释路径变化原因
  3. 最小化重规划影响

### 2.3 对比维度

| 维度 | Baseline-1 | Baseline-2 | Enhanced-1 | Enhanced-2 | Enhanced-3 |
|------|-----------|-----------|-----------|-----------|-----------|
| 可行率 | 85% | 90% | 95% | 98% | 95% |
| 准时率 | 75% | 85% | 92% | 95% | 90% |
| 平均成本 | 10000 | 12000 | 13500 | 12800 | 13200 |
| 平均时间 | 120h | 110h | 105h | 108h | 112h |
| 平均碳排 | 250kg | 200kg | 180kg | 185kg | 190kg |
| 运行时间 | 0.5s | 1.2s | 8.5s | 45s | 3.2s |
| 候选路径数 | 1 | 1 | 5-10 | 1 | 1 |
| 容量约束 | ❌ | ❌ | ❌ | ✅ | ❌ |
| 帕累托前沿 | ❌ | ❌ | ✅ | ❌ | ❌ |
| 异常重规划 | ❌ | ❌ | ✅ | ✅ | ✅ |

---

## 3. 评估场景设计

### 3.1 标准场景 (Standard Scenarios)

| 场景 ID | 场景名称 | 货物数 | 特点 | 预期结果 |
|---------|---------|--------|------|----------|
| S01 | 正常运输 | 10 | 无异常，充足容量 | 可行率 100% |
| S02 | 紧急交付 | 5 | due_time 紧张 | 部分使用空运 |
| S03 | 预算受限 | 8 | max_budget 严格 | 选择低成本路径 |
| S04 | 碳排约束 | 6 | max_co2 严格 | 优先铁路/海运 |
| S05 | 混合优先级 | 15 | priority 1-3 混合 | 差异化路径 |

### 3.2 异常场景 (Disruption Scenarios)

| 场景 ID | 事件类型 | 影响范围 | 预期行为 |
|---------|---------|---------|----------|
| D01 | 台风 (EV_TY_20260206) | 上海港延误 | 绕行宁波港 |
| D02 | 港口拥堵 (EV_PORTCONG_20260212) | 容量下降 50% | 分流或延后 |
| D03 | 铁路维护 (EV_RAILMAIN_20260218) | 直达铁路受限 | 经西安中转 |
| D04 | 道路封闭 (EV_ROADCLOSE_20260220) | 末端配送受阻 | 改用备选路线 |
| D05 | 空运禁运 (EV_EMBARGO_20260222) | AIR 模式禁用 | 强制改用地面运输 |
| D06 | 海关抽检 (EV_CUSINS_20260224) | 通关时间增加 | 时间缓冲调整 |

### 3.3 压力测试 (Stress Test)

| 测试 ID | 测试名称 | 参数 | 目标 |
|---------|---------|------|------|
| ST01 | 大规模货物 | 100 shipments | 运行时间 ≤ 120s |
| ST02 | 复杂网络 | 50 nodes, 200 edges | 内存 ≤ 2GB |
| ST03 | 多事件叠加 | 3 events 同时 | 仍能生成可行解 |
| ST04 | 极端时间窗 | due_time - ready_time ≤ 48h | 可行率 ≥ 60% |

---

## 4. 评估流程

### 4.1 数据准备

```bash
# 1. 生成测试货物集
python scripts/generate_test_shipments.py \
  --scenario S01 \
  --count 10 \
  --output data/test_shipments_S01.csv

# 2. 准备异常事件
# 使用 data/disruption_events.json 中的预定义事件
```

### 4.2 运行评估

```bash
# Baseline-1: Cost-Only
python main.py \
  --data_dir data \
  --shipments data/test_shipments_S01.csv \
  --solver baseline_dijkstra \
  --weights "1.0,0.0,0.0,0.0" \
  --output outputs/baseline1_S01

# Baseline-2: Fixed Weights
python main.py \
  --data_dir data \
  --shipments data/test_shipments_S01.csv \
  --solver baseline_dijkstra \
  --weights "0.5,0.3,0.2,0.0" \
  --output outputs/baseline2_S01

# Enhanced-1: Multi-Objective
python main.py \
  --data_dir data \
  --shipments data/test_shipments_S01.csv \
  --solver multiobjective_labelsetting \
  --pareto \
  --output outputs/enhanced1_S01

# Enhanced-2: MILP Capacity
python main.py \
  --data_dir data \
  --shipments data/test_shipments_S01.csv \
  --solver milp_capacity \
  --use_milp_capacity \
  --output outputs/enhanced2_S01

# Enhanced-3: Disruption Replanning
python main.py \
  --data_dir data \
  --shipments data/test_shipments_S01.csv \
  --solver baseline_dijkstra \
  --apply_event EV_TY_20260206 \
  --output outputs/enhanced3_S01
```

### 4.3 指标计算

```python
# scripts/compute_metrics.py
import pandas as pd

def compute_metrics(results_dir):
    routes = pd.read_json(f"{results_dir}/routes.json")
    
    metrics = {
        "feasibility_rate": (routes["feasible"].sum() / len(routes)),
        "on_time_rate": (routes["on_time"].sum() / routes["feasible"].sum()),
        "avg_cost": routes[routes["feasible"]]["total_cost_cny"].mean(),
        "avg_time": routes[routes["feasible"]]["total_time_h"].mean(),
        "avg_co2": routes[routes["feasible"]]["total_co2_kg"].mean(),
        "p50_cost": routes[routes["feasible"]]["total_cost_cny"].quantile(0.5),
        "p90_cost": routes[routes["feasible"]]["total_cost_cny"].quantile(0.9),
        "runtime_s": routes["solve_time_s"].sum()
    }
    
    return metrics
```

### 4.4 对比报告生成

```bash
# 生成对比报告
python scripts/generate_comparison_report.py \
  --baseline outputs/baseline1_S01 \
  --baseline outputs/baseline2_S01 \
  --enhanced outputs/enhanced1_S01 \
  --enhanced outputs/enhanced2_S01 \
  --enhanced outputs/enhanced3_S01 \
  --output reports/comparison_S01.html
```

---

## 5. 输出格式

### 5.1 指标汇总表 (metrics_summary.csv)

```csv
solver,scenario,feasibility_rate,on_time_rate,avg_cost,avg_time,avg_co2,runtime_s
baseline1,S01,0.85,0.75,10000,120,250,0.5
baseline2,S01,0.90,0.85,12000,110,200,1.2
enhanced1,S01,0.95,0.92,13500,105,180,8.5
enhanced2,S01,0.98,0.95,12800,108,185,45.0
enhanced3,S01,0.95,0.90,13200,112,190,3.2
```

### 5.2 详细对比表 (detailed_comparison.csv)

```csv
shipment_id,solver,feasible,on_time,cost,time,co2,num_legs,num_transfers
S0001,baseline1,true,true,9500,115,230,4,2
S0001,baseline2,true,true,11800,108,195,4,2
S0001,enhanced1,true,true,13200,102,175,5,3
S0001,enhanced2,true,true,12500,105,180,4,2
S0001,enhanced3,true,true,12900,110,185,4,2
```

### 5.3 可视化图表

#### 5.3.1 成本-时间-碳排 散点图

```python
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

fig = plt.figure(figsize=(12, 8))
ax = fig.add_subplot(111, projection='3d')

for solver in ['baseline1', 'baseline2', 'enhanced1']:
    data = results[results['solver'] == solver]
    ax.scatter(data['cost'], data['time'], data['co2'], label=solver)

ax.set_xlabel('Cost (CNY)')
ax.set_ylabel('Time (h)')
ax.set_zlabel('CO2 (kg)')
ax.legend()
plt.savefig('outputs/cost_time_co2_comparison.png')
```

#### 5.3.2 帕累托前沿可视化

```python
# 仅 Enhanced-1 生成
pareto_solutions = results[results['solver'] == 'enhanced1']
plt.scatter(pareto_solutions['cost'], pareto_solutions['time'])
plt.xlabel('Cost (CNY)')
plt.ylabel('Time (h)')
plt.title('Pareto Frontier: Cost vs Time')
plt.savefig('outputs/pareto_frontier.png')
```

---

## 6. 成功标准

### 6.1 MVP 成功标准

| 指标 | 阈值 | 状态 |
|------|------|------|
| 可行率 | ≥ 90% | 必须 |
| 准时率 | ≥ 85% | 必须 |
| 运行时间 | ≤ 10s | 必须 |
| 候选路径数 | ≥ 3 | 必须 |
| 约束覆盖率 | ≥ 80% | 必须 |

### 6.2 Pro 成功标准

| 指标 | 阈值 | 状态 |
|------|------|------|
| 可行率 | ≥ 95% | 必须 |
| 准时率 | ≥ 90% | 必须 |
| 运行时间 | ≤ 60s | 必须 |
| 帕累托解数 | 5-10 | 推荐 |
| 容量约束满足率 | 100% | 必须 |
| 重规划恢复时间 | ≤ 5s | 必须 |
| 解释性覆盖率 | 100% | 必须 |

### 6.3 相对改进标准

Enhanced 版本相对 Baseline 的改进：

| 指标 | 最小改进幅度 |
|------|-------------|
| 可行率 | +5% |
| 准时率 | +5% |
| 成本优化 | -10% 或持平 |
| 时间优化 | -5% 或持平 |
| 碳排优化 | -10% |

---

## 7. 已知限制与假设

### 7.1 数据限制

1. **所有数据为 AI 生成演示值**：不代表真实运输成本/时效
2. **时间窗口固定**：2026-02-01 ~ 2026-02-28
3. **网络规模有限**：15 nodes, 21 edges（演示用）
4. **班次数量有限**：每条边 1-3 个班次

### 7.2 算法限制

1. **MVP 不考虑容量**：可能生成不可行解（实际容量不足）
2. **随机性**：通关时间、延误时间使用均值（未模拟随机性）
3. **静态网络**：不考虑实时交通/天气（仅预定义事件）
4. **单货物优化**：MVP 不支持多货物协同

### 7.3 评估假设

1. **基准值选择**：cost_ref, time_ref, co2_ref 为经验值
2. **权重固定**：默认权重 (0.45, 0.35, 0.15, 0.05) 为演示配置
3. **事件独立**：多事件叠加时假设影响线性叠加
4. **完美信息**：假设所有数据准确无误

---

## 8. 扩展评估（可选）

### 8.1 敏感性分析

- 权重敏感性：改变 objective_weights，观察路径变化
- 容量敏感性：降低 capacity_kg，观察可行率下降
- 时间窗敏感性：缩短 due_time，观察准时率变化

### 8.2 鲁棒性测试

- 数据缺失：删除部分 timetable 记录
- 数据错误：注入错误的 cost/time 值
- 网络断连：移除关键边，测试绕行能力

### 8.3 可扩展性测试

- 节点数：10 → 50 → 100
- 货物数：10 → 100 → 1000
- 观察运行时间增长曲线

---

## 附录：评估脚本示例

```bash
# scripts/run_full_evaluation.sh

#!/bin/bash

SCENARIOS=("S01" "S02" "S03" "S04" "S05")
SOLVERS=("baseline1" "baseline2" "enhanced1" "enhanced2" "enhanced3")

for scenario in "${SCENARIOS[@]}"; do
  for solver in "${SOLVERS[@]}"; do
    echo "Running $solver on $scenario..."
    python main.py \
      --data_dir data \
      --shipments data/test_shipments_${scenario}.csv \
      --solver $solver \
      --output outputs/${solver}_${scenario}
  done
done

# 汇总结果
python scripts/aggregate_results.py \
  --input outputs \
  --output reports/full_evaluation_report.html
```
