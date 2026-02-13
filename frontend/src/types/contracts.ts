// API 契约类型定义

// ============ Leg (路径分段) ============
export interface Leg {
  leg_id: number;
  edge_id: string;
  from_node: string;
  to_node: string;
  mode: 'SEA' | 'RAIL' | 'ROAD' | 'AIR';
  service_code: string;
  carrier: string;
  depart_time: string; // ISO 8601
  arrive_time: string; // ISO 8601
  duration_h: number;
  distance_km: number;
  cost_cny: number;
  co2_kg: number;
  reliability: number;
  constraints_applied?: string[];
  assumptions?: string[];
}

// ============ Transfer (换装) ============
export interface Transfer {
  transfer_id: number;
  node_id: string;
  from_mode: string;
  to_mode: string;
  arrive_time: string;
  depart_time: string;
  dwell_h: number;
  min_dwell_h: number;
  max_dwell_h: number;
  handling_cost_cny: number;
  handling_co2_kg: number;
  requires_customs: boolean;
  customs_time_h?: number;
}

// ============ Route (完整路径) ============
export interface Route {
  route_id: string;
  shipment_id: string;
  rank: number;
  feasible: boolean;
  total_cost_cny: number;
  total_time_h: number;
  total_co2_kg: number;
  total_reliability: number;
  weighted_score: number;
  eta: string; // ISO 8601
  on_time: boolean;
  legs: Leg[];
  transfers: Transfer[];
  affected_constraints?: string[];
  warnings?: string[];
  assumptions_summary?: string[];
  num_legs?: number;
  num_transfers?: number;
  path_nodes?: string[];
  solve_time_s?: number;
}

// ============ Plan 请求 ============
export interface PlanRequest {
  shipment_id?: string;
  origin_node_id: string;
  destination_node_id: string;
  weight_kg: number;
  ready_time: string; // ISO 8601
  due_time: string; // ISO 8601
  priority_level: 1 | 2 | 3;
  n_candidates?: number;
  battery_flag?: boolean;
  air_allowed_override?: boolean;
  max_budget_cny?: number;
  max_co2_kg?: number;
  objective_weights?: {
    cost: number;
    transit_time: number;
    co2: number;
    reliability: number;
  };
}

// ============ Replan 请求 ============
export interface ReplanRequest {
  shipment_id: string;
  event_id: string;
}

// ============ Replan 解释 ============
export interface ImpactSummary {
  affected_edges: string[];
  delay_added_h?: number;
  cost_multiplier?: number;
  capacity_reduction?: number;
  capacity_reduction_pct?: number;
  mode_ban?: string[];
}

export interface ReplanChange {
  type: 'reroute' | 'cost_increase' | 'time_increase' | 'mode_change';
  from?: string;
  to?: string;
  delta_cny?: number;
  delta_h?: number;
  description?: string;
}

export interface ReplanExplanation {
  replan_reason: string;
  event_type: string;
  impact_summary: ImpactSummary;
  original_route: string;
  new_route: string;
  changes: ReplanChange[];
}

export interface ReplanResponse {
  original?: Route;
  updated?: Route;
  original_route?: Route;
  new_route?: Route;
  explanation: ReplanExplanation;
}

// ============ 实体类型 ============
export interface Shipment {
  shipment_id: string;
  origin_node_id: string;
  destination_node_id: string;
  weight_kg: number;
  ready_time: string;
  due_time: string;
  priority_level: number;
  battery_flag?: boolean;
  air_allowed_override?: boolean;
  max_budget_cny?: number;
  max_co2_kg?: number;
}

export interface Node {
  node_id: string;
  node_name: string;
  node_type: string;
  city?: string;
  country?: string;
  lat?: number;
  lon?: number;
  handling_time_mean_h?: number;
  handling_capacity_kg?: number;
}

export interface Edge {
  edge_id: string;
  from_node_id: string;
  to_node_id: string;
  mode: string;
  distance_km: number;
  planned_duration_h: number;
  cost_fixed_cny: number;
  cost_per_kg_cny: number;
  co2_kg_per_ton_km: number;
  reliability?: number;
  is_active: boolean;
}

export interface DisruptionEvent {
  event_id: string;
  event_type: string;
  event_name: string;
  start_time?: string;
  end_time?: string;
  affected_edges?: string[];
  affected_nodes?: string[];
  impact_type?: string;
  delay_mean_h?: number;
  cost_multiplier?: number;
  capacity_reduction_pct?: number;
  mode_ban?: string[];
}

// ============ 指标汇总 ============
export interface MetricsSummary {
  feasibility_rate: number;
  on_time_rate: number;
  avg_cost: number;
  avg_time: number;
  avg_co2: number;
  p50_cost?: number;
  p90_cost?: number;
  p50_time?: number;
  p90_time?: number;
  runtime_s: number;
  runtime_source?: 'backend' | 'frontend_measured';
  total_routes?: number;
  feasible_routes?: number;
}

export interface ReplanMetrics {
  cost_delta_pct: number;
  time_delta_pct: number;
  path_change_rate: number;
  recovery_time_s: number;
}

// ============ API 响应包装 ============
export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
  message?: string;
}

// Plan 响应可能是数组或对象包装
export type PlanResponse = Route[] | { routes: Route[] };

// ============ 健康检查 ============
export interface HealthResponse {
  status: 'healthy' | 'unhealthy';
  timestamp?: string;
  version?: string;
}

// ============ 权重配置 ============
export interface ObjectiveWeights {
  cost: number;
  transit_time: number;
  co2: number;
  reliability: number;
}
