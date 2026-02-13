# 多式联运路径规划与方案推荐系统

> 所有数据均为 **AI 生成的合理假设值/用于演示**，不代表任何真实数据。

## 项目概述

本系统实现了一个多式联运路径规划与方案推荐的最小可运行版本（MVP）和可扩展版本（Pro），支持：

1. **候选路径生成**：对任一货物，生成多条可行候选路径
2. **多目标优化**：支持成本(cost)、时间(time)、碳排(co2)的加权优化
3. **异常事件重规划**：支持注入异常事件并重新规划路径

## 快速开始

### 1. 安装依赖

```bash
cd MultiTransport
pip install -r requirements.txt
```

如果没有 requirements.txt，请安装以下依赖：

```bash
pip install pandas networkx fastapi uvicorn pydantic
# 可选（Pro 版本）
pip install pulp scipy pytest
```

### 2. MVP 运行示例

```bash
# 基本运行（使用默认权重）
python main.py --data_dir data

# 指定货物 ID
python main.py --data_dir data --shipment_id S0001

# 自定义权重 (cost, time, co2, reliability)
python main.py --data_dir data --weights "0.5,0.3,0.15,0.05"

# 指定候选路径数量
python main.py --data_dir data --n_candidates 10
```

### 3. 输出文件

运行后将在 `outputs/` 目录生成：

- `routes_{shipment_id}.json` - 候选路径详细信息
- `compare_{shipment_id}.csv` - 路径对比表
- `explanations_{shipment_id}.md` - 解释性说明文档

## Pro 版本功能

### 1. 多目标帕累托优化

```bash
# 使用多目标 Label-Setting 算法生成帕累托前沿
python main.py --data_dir data --solver labelsetting --pareto
```

### 2. MILP 容量约束

```bash
# 使用 MILP 求解器（需要安装 pulp）
python main.py --data_dir data --solver milp --use_milp_capacity
```

### 3. 异常事件重规划

```bash
# 应用台风事件
python main.py --data_dir data --apply_event EV_TY_20260206

# 应用铁路维护事件
python main.py --data_dir data --apply_event EV_RAILMAIN_20260218

# 应用空运禁令
python main.py --data_dir data --apply_event EV_EMBARGO_20260222
```

可用的异常事件 ID：
- `EV_TY_20260206` - 台风
- `EV_PORTCONG_20260212` - 港口拥堵
- `EV_RAILMAIN_20260218` - 铁路维护
- `EV_ROADCLOSE_20260220` - 道路封闭
- `EV_EMBARGO_20260222` - 空运禁令
- `EV_CUSINS_20260224` - 海关抽检

## API 服务

### 启动 API 服务器

```bash
cd MultiTransport
python -m src.api.server --host 0.0.0.0 --port 8000 --data_dir data
```

或者使用 uvicorn：

```bash
cd MultiTransport/src/api
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

### API 端点

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/` | 根端点 |
| GET | `/health` | 健康检查 |
| POST | `/plan` | 路径规划 |
| POST | `/replan` | 异常重规划 |
| GET | `/shipments/{id}` | 获取货物信息 |
| GET | `/shipments` | 列出所有货物 |
| GET | `/nodes` | 列出所有节点 |
| GET | `/edges` | 列出所有边 |
| GET | `/events` | 列出异常事件 |
| POST | `/reload` | 重新加载数据 |

### API 示例

#### 路径规划

```bash
curl -X POST "http://localhost:8000/plan" \
  -H "Content-Type: application/json" \
  -d '{
    "shipment_id": "API001",
    "origin_node_id": "BUSAN_PORT",
    "destination_node_id": "CD_ZB_WAREHOUSE",
    "weight_kg": 1000,
    "ready_time": "2026-02-10T10:00:00+08:00",
    "due_time": "2026-02-20T18:00:00+08:00",
    "priority_level": 2,
    "n_candidates": 3
  }'
```

#### 异常重规划

```bash
curl -X POST "http://localhost:8000/replan" \
  -H "Content-Type: application/json" \
  -d '{
    "shipment_id": "S0001",
    "event_id": "EV_TY_20260206"
  }'
```

### API 文档

启动服务器后，访问：

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 目录结构

```
MultiTransport/
├── data/                          # 数据目录
│   ├── nodes.csv                  # 节点数据
│   ├── edges.csv                  # 边数据
│   ├── timetables.csv             # 时刻表数据
│   ├── transshipment_rules.csv    # 换装规则
│   ├── shipments.csv              # 货物数据
│   ├── disruption_events.json     # 异常事件
│   ├── kpi_config.json            # KPI 配置
│   ├── assumptions.md             # 假设说明
│   └── data_dictionary.md         # 数据字典
├── src/                           # 源代码
│   ├── io/
│   │   └── loaders.py             # 数据加载
│   ├── graph/
│   │   └── build_network.py       # 网络构建
│   ├── solver/
│   │   ├── baseline_dijkstra.py   # 基线求解器 (MVP)
│   │   ├── multiobjective_labelsetting.py  # 多目标求解器 (Pro)
│   │   └── milp_capacity.py       # MILP 求解器 (Pro)
│   ├── disruption/
│   │   └── apply_events.py        # 异常事件处理
│   └── api/
│       └── server.py              # FastAPI 服务器
├── tests/
│   └── test_data_contract.py      # 数据契约测试
├── outputs/                       # 输出目录
├── main.py                        # 主程序
├── MODEL_SPEC.md                  # 模型规格说明
├── EVAL_SPEC.md                   # 评估规格说明
└── README.md                      # 本文件
```

## 技术规格

### 算法

- **MVP**: 加权 Dijkstra K-shortest paths
- **Pro**: 多目标 Label-Setting (帕累托前沿)
- **Pro**: 混合整数线性规划 (容量约束)

### 约束支持

| 约束 | MVP | Pro |
|------|-----|-----|
| 流量守恒 | ✅ | ✅ |
| 时刻表截止 | ✅ | ✅ |
| 交付截止 | ✅ | ✅ |
| 换装规则 | ✅ | ✅ |
| 模式策略 | ✅ | ✅ |
| 预算上限 | ✅ | ✅ |
| 碳排上限 | ✅ | ✅ |
| 容量约束 | ❌ | ✅ |
| 多货物协同 | ❌ | ✅ |

### 输出格式

- JSON: 完整路径信息（用于前端可视化）
- CSV: 对比表格（用于分析）
- Markdown: 解释性文档（用于报告）

## 测试

```bash
# 运行所有测试
cd MultiTransport
pytest tests/ -v

# 运行特定测试
pytest tests/test_data_contract.py -v
```

## 注意事项

1. **所有数据均为演示假设**：成本、时效、碳排等数值不代表真实数据
2. **时间范围**：2026-02-01 ~ 2026-02-28
3. **网络规模**：15 节点，21 边（演示用）
4. **模式策略**：AIR 默认禁用，仅高优先级可用

## 许可证

MIT License (Demo purposes only)

---

*本项目为 AI 生成的演示系统，所有数据和假设仅用于展示多式联运路径规划算法。*
