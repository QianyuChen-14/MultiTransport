# Assumptions (AI-generated demo)
> 以下全部为 **AI 生成的合理假设值/用于演示**。设计目标：让 Demo 在“跨境进口消费电子：BUSAN→上海→成都综保仓”场景下可被算法直接读取、可 join、可求解，并且在成本/时效/碳排/可靠性之间呈现可解释的 trade-off。

## A) 时间与时区
1. 时间范围：2026-02-01 ~ 2026-02-28（Asia/Shanghai，+08）
   - 合理性：覆盖一个完整月度窗口，便于生成多班次、并包含天气/拥堵等异常事件。

## B) 模式速度（用于 edges.speed_kmph_assumed 与 planned_duration_h）
2. SEA 平均航速：均值 30 km/h，标准差 6（演示中取 26~34）
   - 合理性：远洋/近海段航速显著低于陆运；同时存在天气影响波动。
3. RAIL 平均运行：均值 65 km/h，标准差 10（演示中取 55~80）
   - 合理性：干线铁路含编组/会让等，平均速度显著低于最高时速。
4. ROAD 平均行驶：均值 55 km/h，标准差 15（演示中取 35~70）
   - 合理性：城市拥堵、夜间限行、山区路况使速度波动大。
5. AIR 平均等效：均值 600 km/h（演示中取 550~650，另加地面操作时间）
   - 合理性：航段快，但地面操作/安检/装卸构成显著固定时间。

## C) 成本结构（CNY）
6. 成本采用“固定费 + 按重量计费”：
   - SEA：fixed 2000~2600 + 0.70~0.95 CNY/kg
   - RAIL：fixed 450~700 + 1.05~1.35 CNY/kg
   - ROAD：fixed 180~380 + 1.60~2.60 CNY/kg
   - AIR：fixed 900~1400 + 7.00~10.00 CNY/kg
   - 合理性：SEA 单位成本最低；AIR 单位成本最高；RAIL 通常低于 ROAD（长距离）。
7. 班次价差用 timetable.price_multiplier 表示（0.95~1.30）
   - 合理性：旺季/紧张班次加价，闲时折扣。

## D) 碳排系数（kgCO2e / ton-km）
8. SEA=0.015，RAIL=0.030，ROAD=0.120，AIR=0.600
   - 合理性：典型相对关系：SEA 最低，AIR 最高；RAIL 通常优于 ROAD。

## E) 节点装卸/换装与通关时间（小时）
9. 港口装卸：均值 6h（std 2h）；铁路货站：均值 4h（std 1.5h）；机场货站：均值 5h（std 2h）
   - 合理性：港口作业更复杂，铁路相对稳定。
10. 换装 dwell（transshipment_rules.min/max_dwell_h）：6~24h（含排队与衔接）
   - 合理性：保证连接可行并留出缓冲。
11. 海关（requires_customs_flag=true）：均值 8~14h，std 3~6h
   - 合理性：抽检/文件差错可显著拉长时间，演示中还额外提供“抽检事件”放大波动。

## F) 延误与可靠性（0..1）
12. 边可靠性：SEA 0.83~0.88；RAIL 0.88~0.92；ROAD 0.85~0.90；AIR 0.90~0.94（但受禁运/电池限制）
   - 合理性：铁路更可控；公路受交通影响；空运准点较高但政策/限制更强。
13. 异常事件通过 disruption_events 提供：delay_mean_h、capacity_reduction_pct、cost_multiplier、mode_ban
   - 合理性：Demo 需要可解释的“为什么 ETA 变差/成本变高/某模式不可用”。

## G) 容量（kg/班次）
14. SEA：400k~520k；RAIL：150k~200k；ROAD：12k~20k；AIR：30k~60k
   - 合理性：体现规模差异，支持“容量不足→选择替代路径/班次”的求解逻辑。

## H) AIR 默认受限（应急备选）
15. AIR 默认 `default_allowed=false`，仅在以下条件允许：
   - shipment.priority_level=3 或 air_allowed_override=true
   - battery_flag=true 时，若启用空运则施加额外成本与可能的 mode_ban（由事件或边上的 air_restriction_flag 体现）
   - 合理性：消费电子常含锂电，空运往往需要更严格合规与更高成本。

## I) 可行性设计（保证每票货至少两条可行候选路径）
16. 主路径（默认）：SEA + ROAD + RAIL + ROAD
   - BUSAN_PORT → SH_YS_PORT → SH_RAIL_HUB → CD_RAIL_HUB → CD_ZB_WAREHOUSE
17. 备选路径（示例）：
   - SEA via NGB_PORT（绕行）+ RAIL direct
   - RAIL via XIAN_RAIL_HUB（分段）+ ROAD
   - AIR（应急）+ ROAD（末端）
   - 合理性：便于展示“异常事件触发绕行/改走应急空运”的 AI 路径规划效果。
