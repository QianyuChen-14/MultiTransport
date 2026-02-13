# 多式联运路径规划系统 - 前端界面

> **AI_GENERATED_DEMO**: 本系统为演示项目，所有数据均为 AI 生成的合理假设值  
> **时间范围**: 2026-02-01 ~ 2026-02-28  
> **模式策略**: AIR 默认禁用，仅高优先级可用

## 项目概述

这是一个基于 React + TypeScript + Vite + Mantine UI 的前端应用，用于演示多式联运路径规划与异常重规划系统。系统支持：

- ✅ 路径规划（Plan）：生成 Top-K 候选路径
- ✅ 异常重规划（Replan）：模拟异常事件并重新规划
- ✅ 方案对比（Compare）：多维度对比候选路径
- ✅ 指标展示（Metrics）：可行率、准时率、成本/时间/碳排等
- ✅ 数据浏览（Data）：查看货物、节点、边、异常事件
- ✅ 解释性输出：显示约束、假设、警告信息

## 技术栈

```
React 18 + TypeScript 5
Vite 5 (构建工具)
Mantine 7 (UI 组件库)
Recharts (图表库)
React Router 6 (路由)
```

## 快速开始

### 1. 安装依赖

```bash
cd MultiTransport/frontend
npm install
```

### 2. 配置后端地址

复制环境变量配置文件：

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
# 开发环境（使用 Vite 代理，默认代理到 localhost:8000）
VITE_API_BASE_URL=

# 生产环境（指定完整 URL）
# VITE_API_BASE_URL=http://your-backend-server:8000
```

### 3. 启动开发服务器

```bash
npm run dev
```

应用将在 http://localhost:3000 启动。

### 4. 启动后端（确保后端服务可用）

```bash
# 在另一个终端，启动 FastAPI 后端
cd MultiTransport
python -m src.api.server --host 0.0.0.0 --port 8000 --data_dir data

# 或使用 uvicorn
cd MultiTransport/src/api
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

## 项目结构

```
frontend/
├── src/
│   ├── types/
│   │   └── contracts.ts           # TypeScript 类型定义
│   ├── lib/
│   │   ├── apiClient.ts           # API 请求客户端
│   │   ├── endpoints.ts           # API 端点常量
│   │   ├── metricsCompute.ts      # 指标计算工具
│   │   └── csvExport.ts           # CSV/JSON/MD 导出工具
│   ├── mocks/
│   │   └── mockData.ts            # Mock 数据（后端不可用时回退）
│   ├── pages/
│   │   ├── Dashboard.tsx          # 仪表盘页面
│   │   ├── Plan.tsx               # 路径规划页面
│   │   ├── Replan.tsx             # 异常重规划页面
│   │   ├── Compare.tsx            # 方案对比页面
│   │   ├── Metrics.tsx            # 指标面板页面
│   │   └── Data.tsx               # 数据浏览页面
│   ├── components/
│   │   ├── RouteList.tsx          # 路径列表组件
│   │   ├── RouteDetail.tsx        # 路径详情组件
│   │   ├── TimelineGantt.tsx      # 时间轴甘特图
│   │   ├── TradeoffScatter.tsx    # Trade-off 散点图
│   │   ├── EventImpactPanel.tsx   # 异常事件影响面板
│   │   └── MetricsTable.tsx       # 指标表格
│   ├── App.tsx                    # 主应用组件
│   └── main.tsx                   # 应用入口
├── index.html                     # HTML 模板
├── vite.config.ts                 # Vite 配置
├── tsconfig.json                  # TypeScript 配置
├── package.json                   # 依赖配置
├── .env.example                   # 环境变量示例
└── README.md                      # 本文件
```

## 功能说明

### 1. Dashboard（仪表盘）

**功能**：
- 显示项目说明和 AI_GENERATED_DEMO 警告
- 展示数据范围（时间范围、节点/边/货物数量）
- 后端健康检查（/health）
- 数据重载按钮（/reload）

**操作**：
- 查看系统状态
- 点击"重新加载数据"按钮刷新后端数据

### 2. Plan（路径规划）

**功能**：
- 选择已有货物或手动输入参数
- 调节目标权重（cost/time/co2/reliability）
- 调用 `/plan` 生成候选路径
- 展示 Top-K 路径卡片
- 查看路径详情（legs 时间轴、transfers、KPI）
- 显示解释性字段（constraints、warnings、assumptions）

**操作**：
1. 选择货物或填写表单：
   - Origin/Destination 节点
   - 重量（weight_kg）
   - 就绪时间（ready_time）
   - 截止时间（due_time）
   - 优先级（1-3）
   - 候选数量（n_candidates）
2. 调节权重滑杆（自动归一化）
3. 点击"Plan"按钮
4. 查看候选路径列表
5. 点击路径卡片查看详情

**输入示例**：
```
Origin: BUSAN_PORT
Destination: CD_ZB_WAREHOUSE
Weight: 1000 kg
Ready Time: 2026-02-10 10:00
Due Time: 2026-02-20 18:00
Priority: 2
Candidates: 5
Weights: cost=0.45, time=0.35, co2=0.15, reliability=0.05
```

### 3. Replan（异常重规划）

**功能**：
- 选择货物和异常事件
- 调用 `/replan` 获取重规划结果
- 对比原路径 vs 新路径
- 显示变化解释（impact_summary、changes）
- 计算重规划 KPI（成本增幅、时间增幅、路径变化率、恢复时间）

**操作**：
1. 选择货物（shipment_id）
2. 选择异常事件（event_id），例如：
   - EV_TY_20260206（台风）
   - EV_RAILMAIN_20260218（铁路维护）
   - EV_EMBARGO_20260222（空运禁令）
3. 点击"Replan"按钮
4. 查看新旧路径对比和变化解释

### 4. Compare（方案对比）

**功能**：
- 以一次 plan 的 Top-K 路径为数据源
- 表格对比（cost/time/co2/reliability/on_time/eta/num_legs/num_transfers）
- 支持排序、筛选（只看 feasible=true）
- Trade-off 散点图：x=时间，y=成本，点大小=碳排
- 导出 CSV

**操作**：
1. 在 Plan 页面完成规划
2. 切换到 Compare 页面
3. 查看对比表格和散点图
4. 点击"导出 CSV"下载数据

### 5. Metrics（指标面板）

**功能**：
- 显示评估口径的指标（对齐 EVAL_SPEC.md）：
  - feasibility_rate（可行率）
  - on_time_rate（准时率）
  - avg_cost / avg_time / avg_co2
  - p50/p90 成本/时间/碳排
  - runtime_s（运行时间）
- 支持场景快捷演示（S01~S05、D01~D06、ST01~ST04）
- 批量规划并展示汇总指标

**操作**：
1. 查看当前指标汇总
2. 点击场景按钮（例如 S01）触发批量规划
3. 查看批量结果的 metrics_summary

**场景说明**：
- **S01~S05**：标准场景（正常运输、紧急交付、预算受限、碳排约束、混合优先级）
- **D01~D06**：异常场景（台风、港口拥堵、铁路维护、道路封闭、空运禁令、海关抽检）
- **ST01~ST04**：压力测试（大规模货物、复杂网络、多事件叠加、极端时间窗）

### 6. Data（数据浏览）

**功能**：
- 查看节点（Nodes）、边（Edges）、货物（Shipments）、异常事件（Events）
- 支持搜索、分页
- 查看实体详情

**操作**：
1. 切换 Tab（Nodes/Edges/Shipments/Events）
2. 浏览数据列表
3. 点击查看详情

## API 端点说明

系统对接以下后端 API（不得新增/杜撰额外端点）：

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/` | 根端点 |
| GET | `/health` | 健康检查 |
| POST | `/plan` | 路径规划 |
| POST | `/replan` | 异常重规划 |
| GET | `/shipments` | 列出货物 |
| GET | `/shipments/{id}` | 获取货物详情 |
| GET | `/nodes` | 列出节点 |
| GET | `/edges` | 列出边 |
| GET | `/events` | 列出异常事件 |
| POST | `/reload` | 重新加载数据 |

### 请求示例

#### POST /plan

```json
{
  "shipment_id": "API001",
  "origin_node_id": "BUSAN_PORT",
  "destination_node_id": "CD_ZB_WAREHOUSE",
  "weight_kg": 1000,
  "ready_time": "2026-02-10T10:00:00+08:00",
  "due_time": "2026-02-20T18:00:00+08:00",
  "priority_level": 2,
  "n_candidates": 3
}
```

#### POST /replan

```json
{
  "shipment_id": "S0001",
  "event_id": "EV_TY_20260206"
}
```

## 导出功能

系统支持三种导出格式（前端本地生成）：

### 1. 导出 routes.json
完整的路径数据（JSON 格式），包含所有字段。

### 2. 导出 compare.csv
对比表格（CSV 格式），包含关键 KPI。

格式：
```
shipment_id,route_id,rank,feasible,on_time,cost_cny,time_h,co2_kg,reliability,weighted_score,eta,num_legs,num_transfers,path
```

### 3. 导出 explanations.md
解释性文档（Markdown 格式），包含：
- 路径详情
- Leg 分段信息
- 警告和假设说明

## 场景演示流程

### 标准演示（5分钟）

1. **Dashboard** → 查看系统状态和 AI_GENERATED_DEMO 提示
2. **Plan** → 选择 DEMO001 货物 → 调节权重 → 规划 → 查看 Top-3 路径
3. **Compare** → 查看对比表格和散点图 → 导出 CSV
4. **Replan** → 选择台风事件 EV_TY_20260206 → 重规划 → 查看变化解释
5. **Metrics** → 查看指标汇总 → 点击 S01 场景按钮 → 查看批量结果

### 完整演示（10分钟）

1. **Dashboard** → 健康检查 → 数据重载
2. **Data** → 浏览节点/边/事件
3. **Plan** → 手动输入参数 → 规划 → 查看时间轴和换装详情
4. **Compare** → 筛选 feasible=true → 排序 → 对比
5. **Replan** → 选择多个事件测试 → 对比成本增幅
6. **Metrics** → 运行 D01~D06 场景 → 查看异常影响指标
7. **导出** → 下载 routes.json、compare.csv、explanations.md

## Mock 模式

当后端不可用时，系统自动启用 Mock 模式：

- 使用 `src/mocks/mockData.ts` 中的预定义数据
- 所有功能仍可演示（数据为示例）
- UI 显示"MOCK MODE"标识

## 开发指南

### 添加新页面

1. 在 `src/pages/` 创建新组件
2. 在 `App.tsx` 添加路由
3. 在侧边栏添加导航链接

### 添加新 API 端点

1. 在 `src/lib/endpoints.ts` 添加端点常量
2. 在 `src/lib/apiClient.ts` 添加方法
3. 在 `src/types/contracts.ts` 添加类型定义

### 自定义主题

编辑 `src/main.tsx` 中的 Mantine 主题配置：

```tsx
<MantineProvider theme={{
  primaryColor: 'blue',
  fontFamily: 'Inter, sans-serif',
}}>
```

## 故障排除

### 问题：API 请求失败

**解决方案**：
1. 确认后端服务已启动（http://localhost:8000）
2. 检查 `.env` 文件配置
3. 查看浏览器控制台错误信息
4. 测试后端健康检查：`curl http://localhost:8000/health`

### 问题：No data available

**解决方案**：
1. 确认后端数据目录存在（`MultiTransport/data/`）
2. 运行后端数据加载测试
3. 检查 CSV 文件格式和完整性

### 问题：前端构建失败

**解决方案**：
1. 删除 `node_modules` 和 `package-lock.json`
2. 重新安装依赖：`npm install`
3. 清除缓存：`npm run build -- --clearCache`

## 构建生产版本

```bash
# 构建
npm run build

# 预览构建结果
npm run preview

# 部署 dist/ 目录到静态服务器
```

## 注意事项

⚠️ **重要提示**：

1. **所有数据为 AI 生成演示假设值**，不代表真实企业数据
2. **时间范围固定**：2026-02-01 ~ 2026-02-28
3. **AIR 模式默认禁用**，仅 priority_level ≥ 3 可用
4. **假设标注率应为 100%**：所有路径应包含 AI_GENERATED_DEMO 标识
5. **不得新增 API 端点**：所有功能基于现有 API 实现

## 许可证

MIT License (Demo purposes only)

---

**本项目为 AI 生成的演示系统，用于展示多式联运路径规划算法。**

## Clarifications (最多 5 个澄清点)

以下是实现过程中发现的需要确认的关键点：

1. **`/plan` 响应结构**：实际响应是 `Route[]` (数组) 还是 `{ routes: Route[] }` (对象包装)？
   - 当前实现：兼容两种格式

2. **`/replan` 响应字段名**：是 `original/updated` 还是 `original_route/new_route`？
   - 当前实现：兼容两种命名

3. **权重传递**：`/plan` 请求是否支持传入 `objective_weights` 参数？
   - 当前实现：未传递，假设后端使用默认权重

4. **`solve_time_s` 字段**：路径是否包含后端求解时间？
   - 当前实现：若无则使用前端测量的请求耗时，标注为 `frontend_measured`

5. **节点坐标**：`/nodes` 是否返回 `lat/lon` 字段以支持地图可视化？
   - 当前实现：类型定义包含可选字段，若无则不显示地图

> **注意**：上述澄清点基于最小可运行假设已实现兼容处理，不影响 MVP 功能演示。
