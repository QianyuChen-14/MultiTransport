# MODEL_SPEC.md - 多式联运路径规划与方案推荐系统

> 所有数值、参数均为 AI 生成的合理假设值/用于演示。

---

## 1. 问题定义

### 1.1 网络模型选择：时间展开网络 (Time-Expanded Network)

本系统采用**时间展开网络 (TEN)** 建模方法，将时刻表约束显式地嵌入到网络结构中。

#### 为什么选择时间展开网络？

| 特性 | 时间依赖网络 (TDN) | 时间展开网络 (TEN) |
|------|-------------------|-------------------|
| 网络规模 | 紧凑，|V|+|E| | 展开后规模较大 |
| 时刻表建模 | 隐式（函数形式） | 显式（节点/边） |
| 换乘约束 | 复杂（需特殊处理） | 自然表达 |
| 最短路算法 | 需要修改 | 标准算法可用 |
| 容量约束 | 难以处理 | 易于处理 |

**选择理由**：
1. 时刻表数据已显式提供（timetables.csv），自然映射到 TEN
2. 换装规则（min_dwell, max_dwell）可通过 TEN 中的等待弧表达
3. 容量约束在 MILP 版本中易于建模
4. 多目标路径搜索在 TEN 上更易实现

#### 时间展开网络构建

```
G_TEN = (V_TEN, E_TEN)

V_TEN = ⋃_{n ∈ Nodes, t ∈ TimePoints(n)} {(n, t)}
        其中 TimePoints(n) = {depart_time, arrive_time} ∈ Timetables where n is involved

E_TEN = E_transit ∪ E_wait ∪ E_transfer

E_transit: 运输弧 (from_node, depart_time) → (to_node, arrive_time)
           对应 timetables 中每条记录

E_wait:    等待弧 (n, t1) → (n, t2) where t2 > t1
           表示在节点 n 等待

E_transfer: 换装弧 (n, t_arrive) → (n, t_depart)
            满足 transshipment_rules 中的 dwell 约束
```

---

## 2. 决策变量

### 2.1 MVP 版本

| 变量 | 类型 | 含义 |
|------|------|------|
| `x[e]` | Binary | 是否选择边 e（路径选择） |
| `path` | List[Edge] | 有序边序列，表示完整路径 |

### 2.2 Pro 版本

| 变量 | 类型 | 含义 |
|------|------|------|
| `x[e, s]` | Binary | shipment s 是否使用边 e |
| `y[tt]` | Binary | 是否选择 timetable tt |
| `f[e, s]` | Continuous | shipment s 在边 e 上的流量 (kg) |
| `t_arrive[n, s]` | Continuous | shipment s 到达节点 n 的时间 |
| `t_depart[n, s]` | Continuous | shipment s 从节点 n 出发的时间 |
| `slack_time[s]` | Continuous | shipment s 的时间松弛量 |
| `pareto_solutions` | List[Solution] | 帕累托前沿解集 |

---

## 3. 目标函数

### 3.1 加权目标函数 (MVP & Pro)

$$
\min Z = w_{cost} \cdot \hat{C} + w_{time} \cdot \hat{T} + w_{co2} \cdot \hat{E} + w_{rel} \cdot (1 - \hat{R})
$$

其中：
- $\hat{C} = \frac{C_{total}}{C_{ref}}$：归一化总成本
- $\hat{T} = \frac{T_{total}}{T_{ref}}$：归一化总时间
- $\hat{E} = \frac{E_{total}}{E_{ref}}$：归一化碳排放
- $\hat{R} = \prod_{e \in path} r_e$：路径可靠性

#### 成本计算

$$
C_{total} = \sum_{e \in path} \left( cost\_fixed_e + cost\_per\_kg_e \times weight \right) \times price\_multiplier_{tt(e)} + \sum_{tr \in transfers} handling\_cost_{tr}
$$

#### 时间计算

$$
T_{total} = arrive\_time_{destination} - depart\_time_{origin}
$$

包含：
- 运输时间：$\sum_{e \in path} planned\_duration_e$
- 等待时间：$\sum_{n \in path} wait\_time_n$
- 换装时间：$\sum_{tr \in transfers} dwell\_time_{tr}$
- 通关时间：$\sum_{tr \in transfers: customs} customs\_time_{tr}$

#### 碳排计算

$$
E_{total} = \sum_{e \in path} co2\_kg\_per\_ton\_km_e \times \frac{weight}{1000} \times distance\_km_e + \sum_{tr \in transfers} handling\_co2\_kg_{tr}
$$

### 3.2 帕累托多目标 (Pro)

求解三目标优化问题的帕累托前沿：

$$
\min \mathbf{f}(x) = \left[ C_{total}(x), T_{total}(x), E_{total}(x) \right]
$$

使用 **Label-Setting 算法** 的多目标扩展，维护非支配标签集合。

---

## 4. 约束清单

### 硬约束 (Hard Constraints)

| ID | 约束名称 | 数学表达 | 说明 |
|----|----------|----------|------|
| C01 | 流量守恒 | $\sum_{e \in \delta^+(v)} x_e - \sum_{e \in \delta^-(v)} x_e = b_v$ | $b_o=1, b_d=-1$, 其他为 0 |
| C02 | 时刻表截止时间 | $t_{arrive}(from\_node) \leq cutoff\_time_{tt}$ | 必须在截止前到达 |
| C03 | 时刻表容量 | $\sum_{s} f_{e,s} \leq capacity\_kg_{tt}$ | 班次容量限制 |
| C04 | 交付截止时间 | $t_{arrive}(destination) \leq due\_time$ | 准时交付约束 |
| C05 | 换装最小停留 | $t_{depart}(n) - t_{arrive}(n) \geq min\_dwell\_h$ | 换装衔接约束 |
| C06 | 换装最大停留 | $t_{depart}(n) - t_{arrive}(n) \leq max\_dwell\_h$ | 避免过长等待 |
| C07 | 货物就绪时间 | $t_{depart}(origin) \geq ready\_time$ | 货物可用约束 |
| C08 | 边激活状态 | $x_e = 0 \text{ if } is\_active_e = false$ | 停用边不可选 |
| C09 | 模式禁运 | $x_e = 0 \text{ if } mode_e \in mode\_ban$ | 禁运模式约束 |
| C10 | 节点处理能力 | $\sum_{s} weight_s \cdot \mathbb{1}_{s,n} \leq handling\_capacity_{n}$ | 节点吞吐限制 |
| C11 | 路径连续性 | $to\_node(e_i) = from\_node(e_{i+1})$ | 路径必须连通 |
| C12 | 最大段数 | $|path| \leq max\_legs$ | 限制转运次数 |

### 政策约束 (Policy Constraints)

| ID | 约束名称 | 数学表达 | 说明 |
|----|----------|----------|------|
| P01 | AIR 默认禁用 | $x_e = 0 \text{ if } mode_e = AIR \land \neg air\_allowed$ | 空运需显式开启 |
| P02 | AIR 优先级条件 | $air\_allowed = true \text{ if } priority\_level \geq 3$ | 高优先级可用空运 |
| P03 | AIR 锂电池限制 | $cost_e \times 1.2 \text{ if } battery\_flag \land mode_e = AIR$ | 锂电池空运加价 |
| P04 | 预算上限 | $C_{total} \leq max\_budget\_cny$ | 预算约束 |
| P05 | 碳排上限 | $E_{total} \leq max\_co2\_kg$ | 碳排放约束 |

### 异常事件约束 (Disruption Constraints)

| ID | 约束名称 | 数学表达 | 说明 |
|----|----------|----------|------|
| D01 | 事件延误 | $duration_e += delay\_mean\_h$ | 受影响边增加延误 |
| D02 | 容量下降 | $capacity_e \times (1 - capacity\_reduction\_pct)$ | 容量削减 |
| D03 | 成本上升 | $cost_e \times cost\_multiplier$ | 成本增加 |
| D04 | 临时禁运 | $x_e = 0 \text{ if } mode_e \in event.mode\_ban$ | 事件导致模式禁用 |

---

## 5. 解释性输出字段

### 5.1 路径分段明细 (Leg Detail)

```json
{
  "leg_id": 1,
  "edge_id": "E001",
  "from_node": "BUSAN_PORT",
  "to_node": "SH_YS_PORT",
  "mode": "SEA",
  "service_code": "SEA-BS-SH-01",
  "carrier": "DemoSea",
  "depart_time": "2026-02-02T18:00:00+08:00",
  "arrive_time": "2026-02-04T06:00:00+08:00",
  "duration_h": 36.0,
  "distance_km": 820,
  "cost_cny": 3233.0,
  "co2_kg": 12.3,
  "reliability": 0.86,
  "constraints_applied": ["C02", "C03"],
  "assumptions": ["speed_kmph_assumed=30", "co2_factor=0.015"]
}
```

### 5.2 完整路径输出

```json
{
  "route_id": "R001",
  "shipment_id": "S0001",
  "rank": 1,
  "feasible": true,
  "total_cost_cny": 12500.0,
  "total_time_h": 98.5,
  "total_co2_kg": 145.2,
  "total_reliability": 0.72,
  "weighted_score": 0.68,
  "eta": "2026-02-06T14:30:00+08:00",
  "on_time": true,
  "legs": [...],
  "transfers": [...],
  "affected_constraints": ["C04", "P01"],
  "warnings": ["approaching_due_time"],
  "assumptions_summary": [
    "AI_GENERATED_DEMO: 所有成本/时效数据为演示假设"
  ]
}
```

### 5.3 换装详情

```json
{
  "transfer_id": 1,
  "node_id": "SH_YS_PORT",
  "from_mode": "SEA",
  "to_mode": "ROAD",
  "arrive_time": "2026-02-04T06:00:00+08:00",
  "depart_time": "2026-02-04T14:00:00+08:00",
  "dwell_h": 8.0,
  "min_dwell_h": 6,
  "max_dwell_h": 24,
  "handling_cost_cny": 1200,
  "handling_co2_kg": 35,
  "requires_customs": true,
  "customs_time_h": 10.0
}
```

### 5.4 重规划解释

```json
{
  "replan_reason": "EV_TY_20260206",
  "event_type": "TYPHOON",
  "impact_summary": {
    "affected_edges": ["E001", "E002"],
    "delay_added_h": 18,
    "cost_multiplier": 1.15,
    "capacity_reduction": 0.50
  },
  "original_route": "R001",
  "new_route": "R002",
  "changes": [
    {"type": "reroute", "from": "via SH_YS_PORT", "to": "via NGB_PORT"},
    {"type": "cost_increase", "delta_cny": 850},
    {"type": "time_increase", "delta_h": 6}
  ]
}
```

---

## 6. 算法概述

### 6.1 MVP: 改进 Dijkstra

```
Algorithm: WeightedShortestPath(G_TEN, origin, destination, weights)
Input: 时间展开网络 G_TEN, 起点, 终点, 目标权重
Output: Top-K 候选路径

1. 构建时间展开网络 G_TEN
2. 对于每条边 e，计算加权代价:
   w(e) = w_cost * norm_cost(e) + w_time * norm_time(e) + w_co2 * norm_co2(e)
3. 应用约束过滤（时刻表、换装、禁运等）
4. 运行 K-shortest paths 算法 (Yen's algorithm)
5. 对每条路径验证可行性约束
6. 返回 Top-K 可行候选路径
```

### 6.2 Pro: 多目标 Label-Setting

```
Algorithm: MultiObjectiveLabelSetting(G_TEN, origin, destination)
Input: 时间展开网络 G_TEN, 起点, 终点
Output: 帕累托前沿解集

1. 初始化: Labels[origin] = {(0, 0, 0, [])}  # (cost, time, co2, path)
2. 优先队列 Q = [origin]
3. while Q 非空:
   a. 取出当前节点 v
   b. 对于每条出边 e = (v, w):
      - 计算新标签 l' = extend(l, e)
      - 如果 l' 不被 Labels[w] 支配:
        - 移除被 l' 支配的标签
        - 添加 l' 到 Labels[w]
        - 将 w 加入 Q
4. 返回 Labels[destination] 中的帕累托解集
```

### 6.3 Pro: MILP 容量约束

```
Model: CapacityConstrainedRouting
Decision Variables: x[e,s], f[e,s], t[n,s]

minimize Σ_s (w_cost * C_s + w_time * T_s + w_co2 * E_s)

subject to:
  Flow conservation: Σ_e x[e,s] (out) - Σ_e x[e,s] (in) = b[n,s]
  Capacity: Σ_s f[e,s] ≤ capacity[e]
  Time linking: t[to(e),s] ≥ t[from(e),s] + duration[e] - M(1-x[e,s])
  Due time: t[dest,s] ≤ due_time[s]
  ...其他约束
```

---

## 7. 假设参数清单

| 参数类别 | 参数名 | 来源 | 假设说明 |
|----------|--------|------|----------|
| 成本 | cost_fixed_cny | edges.csv | AI_GENERATED_DEMO |
| 成本 | cost_per_kg_cny | edges.csv | AI_GENERATED_DEMO |
| 时间 | planned_duration_h | edges.csv | AI_GENERATED_DEMO |
| 时间 | handling_time_mean_h | nodes.csv | AI_GENERATED_DEMO |
| 碳排 | co2_kg_per_ton_km | edges.csv | AI_GENERATED_DEMO |
| 可靠性 | reliability_edge | edges.csv | AI_GENERATED_DEMO |
| 换装 | min/max_dwell_h | transshipment_rules.csv | AI_GENERATED_DEMO |
| 通关 | customs_time_mean_h | transshipment_rules.csv | AI_GENERATED_DEMO |
| 权重 | objective_weights | kpi_config.json | 可配置 |
| 归一化 | cost_ref_cny=180000 | kpi_config.json | AI_GENERATED_DEMO |
| 归一化 | time_ref_h=160 | kpi_config.json | AI_GENERATED_DEMO |
| 归一化 | co2_ref_kg=10000 | kpi_config.json | AI_GENERATED_DEMO |

---

## 8. 版本差异

| 功能 | MVP | Pro |
|------|-----|-----|
| 候选路径生成 | ✅ Dijkstra K-shortest | ✅ Label-Setting |
| 多目标优化 | ✅ 加权求和 | ✅ 帕累托前沿 |
| 时刻表约束 | ✅ 过滤 | ✅ 显式建模 |
| 容量约束 | ❌ 忽略 | ✅ MILP |
| 异常重规划 | ✅ 重新搜索 | ✅ 增量更新 |
| 多货物协同 | ❌ 单票 | ✅ 批量 |
| API 服务 | ✅ 基础 | ✅ 完整 |
