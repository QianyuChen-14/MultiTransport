# Data Dictionary (AI-generated demo dataset)
> 所有字段取值、数值、坐标、时效、价格、碳排等均为 **AI 生成的合理假设值/用于演示**；不代表任何真实企业/真实线路数据。

## Global conventions
- Time format: ISO 8601 with timezone offset (e.g., 2026-02-03T20:00:00+08:00)
- Currency: CNY
- Weight: kg; Distance: km; Duration: hours; CO2: kgCO2e
- `assumption_tag`: 固定为 `AI_GENERATED_DEMO`，表示该行所有数值为演示假设

---

## Table: nodes
**PK**: `node_id`

| Field | Type | Required | Unit | Enum/Rule | Meaning | Example |
|---|---|---:|---|---|---|---|
| node_id | string | Y | - | unique | Node identifier | SH_YS_PORT |
| node_name | string | Y | - | - | Display name | Shanghai Yangshan Port |
| node_type | string | Y | - | PORT/AIRPORT/RAIL_HUB/ROAD_HUB/WAREHOUSE/CUSTOMS_HUB | Node category | PORT |
| country_code | string | Y | - | ISO-2 (demo) | Country | CN |
| timezone | string | Y | - | IANA tz | Timezone | Asia/Shanghai |
| lat | number | Y | degree | -90..90 | Latitude (demo) | 30.62 |
| lon | number | Y | degree | -180..180 | Longitude (demo) | 122.06 |
| handling_capacity_kg_per_day | number | Y | kg/day | >=0 | Daily handling capacity | 800000 |
| handling_cost_cny_per_kg | number | Y | CNY/kg | >=0 | Handling cost per kg | 0.25 |
| handling_time_mean_h | number | Y | h | >=0 | Mean handling time | 6 |
| handling_time_std_h | number | Y | h | >=0 | Std handling time | 2 |
| reliability_base | number | Y | 0..1 | 0..1 | Base node reliability | 0.92 |
| assumption_tag | string | Y | - | AI_GENERATED_DEMO | AI demo marker | AI_GENERATED_DEMO |

---

## Table: edges
**PK**: `edge_id`  
**FK**: `from_node_id -> nodes.node_id`, `to_node_id -> nodes.node_id`

| Field | Type | Required | Unit | Enum/Rule | Meaning | Example |
|---|---|---:|---|---|---|---|
| edge_id | string | Y | - | unique | Edge identifier | E010 |
| from_node_id | string | Y | - | exists in nodes | Start node | SH_RAIL_HUB |
| to_node_id | string | Y | - | exists in nodes | End node | CD_RAIL_HUB |
| mode | string | Y | - | SEA/RAIL/ROAD/AIR | Transport mode | RAIL |
| corridor_name | string | Y | - | - | Logical corridor label | SH→CD Rail Direct |
| distance_km | number | Y | km | >0 | Distance | 1960 |
| speed_kmph_assumed | number | Y | km/h | >0 | Assumed avg speed | 65 |
| planned_duration_h | number | Y | h | >0 | Planned transit time | 34 |
| cost_fixed_cny | number | Y | CNY | >=0 | Fixed cost per movement | 500 |
| cost_per_kg_cny | number | Y | CNY/kg | >=0 | Variable cost per kg | 1.20 |
| co2_kg_per_ton_km | number | Y | kgCO2e/ton-km | >=0 | Emission factor | 0.03 |
| capacity_kg_per_departure | number | Y | kg | >0 | Capacity per departure | 200000 |
| reliability_edge | number | Y | 0..1 | 0..1 | Edge reliability | 0.90 |
| is_active | boolean | Y | - | - | Active flag | true |
| air_restriction_flag | boolean | Y | - | - | True if air constraints apply | false |
| assumption_tag | string | Y | - | AI_GENERATED_DEMO | AI demo marker | AI_GENERATED_DEMO |

---

## Table: timetables
**PK**: `timetable_id`  
**FK**: `edge_id -> edges.edge_id`

| Field | Type | Required | Unit | Enum/Rule | Meaning | Example |
|---|---|---:|---|---|---|---|
| timetable_id | string | Y | - | unique | Schedule identifier | TT_RAIL_010_001 |
| edge_id | string | Y | - | exists in edges | Which edge this schedule belongs to | E010 |
| service_code | string | Y | - | - | Service/flight/train/voyage code (demo) | RAIL-DIR-01 |
| carrier_name | string | Y | - | - | Carrier (demo) | DemoRail |
| depart_time | datetime | Y | - | within TIME range | Departure time | 2026-02-03T20:00:00+08:00 |
| arrive_time | datetime | Y | - | arrive > depart | Arrival time | 2026-02-05T06:00:00+08:00 |
| cutoff_time | datetime | Y | - | <= depart | Booking/cutoff time | 2026-02-03T14:00:00+08:00 |
| capacity_kg | number | Y | kg | >0 | Available capacity | 180000 |
| price_multiplier | number | Y | - | >0 | Multiplier applied to edge costs | 1.00 |
| status | string | Y | - | ACTIVE/CANCELLED | Timetable status | ACTIVE |
| assumption_tag | string | Y | - | AI_GENERATED_DEMO | AI demo marker | AI_GENERATED_DEMO |

---

## Table: transshipment_rules
**PK**: `rule_id`  
**FK**: `node_id -> nodes.node_id`

| Field | Type | Required | Unit | Enum/Rule | Meaning | Example |
|---|---|---:|---|---|---|---|
| rule_id | string | Y | - | unique | Rule identifier | TR_SHYS_SEA_TO_ROAD |
| node_id | string | Y | - | exists in nodes | Where transshipment happens | SH_YS_PORT |
| from_mode | string | Y | - | SEA/RAIL/ROAD/AIR | Incoming mode | SEA |
| to_mode | string | Y | - | SEA/RAIL/ROAD/AIR | Outgoing mode | ROAD |
| min_dwell_h | number | Y | h | >=0 | Min dwell/connection time | 6 |
| max_dwell_h | number | Y | h | >= min | Max dwell | 24 |
| handling_cost_cny | number | Y | CNY | >=0 | Handling cost (per shipment) | 1200 |
| handling_co2_kg | number | Y | kgCO2e | >=0 | Handling emissions | 35 |
| requires_customs_flag | boolean | Y | - | - | Customs required | true |
| customs_time_mean_h | number | Y | h | >=0 | Mean customs time | 10 |
| customs_time_std_h | number | Y | h | >=0 | Std customs time | 4 |
| notes | string | N | - | - | Free text | "Bonded import flow (demo)" |
| assumption_tag | string | Y | - | AI_GENERATED_DEMO | AI demo marker | AI_GENERATED_DEMO |

---

## Table: shipments
**PK**: `shipment_id`  
**FK**: `origin_node_id -> nodes.node_id`, `destination_node_id -> nodes.node_id`

| Field | Type | Required | Unit | Enum/Rule | Meaning | Example |
|---|---|---:|---|---|---|---|
| shipment_id | string | Y | - | unique | Shipment identifier | S0007 |
| origin_node_id | string | Y | - | exists in nodes | Origin | BUSAN_PORT |
| destination_node_id | string | Y | - | exists in nodes | Destination | CD_ZB_WAREHOUSE |
| cargo_category | string | Y | - | - | Category label | Consumer Electronics |
| battery_flag | boolean | Y | - | - | Contains Li-battery (air restriction trigger) | true |
| weight_kg | number | Y | kg | >0 | Total weight | 980 |
| volume_cbm | number | Y | cbm | >0 | Total volume | 3.2 |
| declared_value_cny | number | Y | CNY | >=0 | Declared value (demo) | 420000 |
| ready_time | datetime | Y | - | within TIME range | Cargo ready time | 2026-02-10T10:00:00+08:00 |
| due_time | datetime | Y | - | > ready | Required delivery deadline | 2026-02-17T18:00:00+08:00 |
| priority_level | integer | Y | - | 1..3 | 1=low,3=high | 3 |
| air_allowed_override | boolean | Y | - | - | If true, allow air even if default restricted | false |
| max_budget_cny | number | Y | CNY | >=0 | Budget cap (demo) | 180000 |
| max_co2_kg | number | Y | kgCO2e | >=0 | CO2 cap (demo) | 9000 |
| notes | string | N | - | - | Free text | "Demo urgent replenishment" |
| assumption_tag | string | Y | - | AI_GENERATED_DEMO | AI demo marker | AI_GENERATED_DEMO |

---

## File: disruption_events.json (logical table: disruption_events)
**PK**: `event_id`  
**FK**: `affected_edge_ids[] -> edges.edge_id`, `affected_node_ids[] -> nodes.node_id`

| Field | Type | Required | Unit | Enum/Rule | Meaning | Example |
|---|---|---:|---|---|---|---|
| event_id | string | Y | - | unique | Event identifier | EV_TY_20260206 |
| event_type | string | Y | - | TYPHOON/PORT_CONGESTION/RAIL_MAINTENANCE/ROAD_CLOSURE/EMBARGO/CUSTOMS_INSPECTION | Disruption category | TYPHOON |
| start_time | datetime | Y | - | - | Start time | 2026-02-06T00:00:00+08:00 |
| end_time | datetime | Y | - | > start | End time | 2026-02-08T23:59:00+08:00 |
| severity | integer | Y | - | 1..5 | Severity | 4 |
| affected_edge_ids | array[string] | N | - | must exist | Impacted edges | ["E001","E002"] |
| affected_node_ids | array[string] | N | - | must exist | Impacted nodes | ["SH_YS_PORT"] |
| delay_mean_h | number | Y | h | >=0 | Mean delay | 18 |
| delay_std_h | number | Y | h | >=0 | Delay std | 6 |
| capacity_reduction_pct | number | Y | 0..1 | 0..1 | Capacity reduction | 0.50 |
| cost_multiplier | number | Y | - | >=1 | Cost surge multiplier | 1.15 |
| mode_ban | array[string] | N | - | subset of MODES | Temporarily banned modes | ["AIR"] |
| narrative | string | N | - | - | Explanation | "Typhoon window (demo)" |
| assumption_tag | string | Y | - | AI_GENERATED_DEMO | AI demo marker | AI_GENERATED_DEMO |

---

## File: kpi_config.json (logical table: kpi_config)
**PK**: `config_id`

| Field | Type | Required | Unit | Enum/Rule | Meaning | Example |
|---|---|---:|---|---|---|---|
| config_id | string | Y | - | unique | Config identifier | KPI_DEMO_V1 |
| objective_weights | object | Y | - | weights sum to 1 | Multi-objective weights | {"cost":0.45,...} |
| hard_constraints | object | Y | - | - | Hard constraints for solver | {"max_legs":6,...} |
| mode_policy | object | Y | - | - | Mode enablement rules | {"AIR":{"default_allowed":false,...}} |
| scoring | object | Y | - | - | Penalty & normalization | {...} |
| units | object | Y | - | - | Unit registry | {"distance":"km",...} |
| assumption_tag | string | Y | - | AI_GENERATED_DEMO | AI demo marker | AI_GENERATED_DEMO |
