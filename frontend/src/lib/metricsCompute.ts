// 指标计算工具函数 - 对齐评估规格

import type { Route, MetricsSummary, ReplanMetrics, ReplanResponse } from '../types/contracts';

/**
 * 计算分位数
 */
function quantile(arr: number[], q: number): number {
  if (arr.length === 0) return 0;
  const sorted = [...arr].sort((a, b) => a - b);
  const pos = (sorted.length - 1) * q;
  const base = Math.floor(pos);
  const rest = pos - base;
  if (sorted[base + 1] !== undefined) {
    return sorted[base] + rest * (sorted[base + 1] - sorted[base]);
  }
  return sorted[base];
}

/**
 * 计算指标汇总
 * @param routes 路径列表（可能来自批量plan）
 * @returns 指标汇总
 */
export function computeMetricsSummary(routes: Route[]): MetricsSummary {
  const totalRoutes = routes.length;
  
  if (totalRoutes === 0) {
    return {
      feasibility_rate: 0,
      on_time_rate: 0,
      avg_cost: 0,
      avg_time: 0,
      avg_co2: 0,
      runtime_s: 0,
      runtime_source: 'frontend_measured',
      total_routes: 0,
      feasible_routes: 0,
    };
  }

  // 可行路径
  const feasibleRoutes = routes.filter(r => r.feasible);
  const feasibleCount = feasibleRoutes.length;
  const feasibility_rate = feasibleCount / totalRoutes;

  // 准时路径
  const onTimeCount = feasibleRoutes.filter(r => r.on_time).length;
  const on_time_rate = feasibleCount > 0 ? onTimeCount / feasibleCount : 0;

  // 平均值（仅计算可行路径）
  const costs = feasibleRoutes.map(r => r.total_cost_cny);
  const times = feasibleRoutes.map(r => r.total_time_h);
  const co2s = feasibleRoutes.map(r => r.total_co2_kg);

  const avg_cost = costs.length > 0 
    ? costs.reduce((a, b) => a + b, 0) / costs.length 
    : 0;
  const avg_time = times.length > 0 
    ? times.reduce((a, b) => a + b, 0) / times.length 
    : 0;
  const avg_co2 = co2s.length > 0 
    ? co2s.reduce((a, b) => a + b, 0) / co2s.length 
    : 0;

  // 分位数
  const p50_cost = quantile(costs, 0.5);
  const p90_cost = quantile(costs, 0.9);
  const p50_time = quantile(times, 0.5);
  const p90_time = quantile(times, 0.9);

  // 运行时间
  const runtimes = routes.map(r => r.solve_time_s || 0).filter(t => t > 0);
  const runtime_s = runtimes.length > 0 
    ? runtimes.reduce((a, b) => a + b, 0) 
    : 0;
  
  // 判断运行时间来源
  const hasBackendTiming = routes.some(r => r.solve_time_s !== undefined);
  const runtime_source = hasBackendTiming ? 'backend' : 'frontend_measured';

  return {
    feasibility_rate,
    on_time_rate,
    avg_cost,
    avg_time,
    avg_co2,
    p50_cost,
    p90_cost,
    p50_time,
    p90_time,
    runtime_s,
    runtime_source,
    total_routes: totalRoutes,
    feasible_routes: feasibleCount,
  };
}

/**
 * 计算重规划指标
 * @param replanResponse 重规划响应
 * @param recoveryTimeS 恢复时间（前端测量）
 * @returns 重规划指标
 */
export function computeReplanMetrics(
  replanResponse: ReplanResponse,
  recoveryTimeS: number
): ReplanMetrics {
  const original = replanResponse.original || replanResponse.original_route;
  const updated = replanResponse.updated || replanResponse.new_route;

  if (!original || !updated) {
    return {
      cost_delta_pct: 0,
      time_delta_pct: 0,
      path_change_rate: 0,
      recovery_time_s: recoveryTimeS,
    };
  }

  // 成本增幅
  const cost_delta_pct = original.total_cost_cny > 0
    ? ((updated.total_cost_cny - original.total_cost_cny) / original.total_cost_cny) * 100
    : 0;

  // 时间增幅
  const time_delta_pct = original.total_time_h > 0
    ? ((updated.total_time_h - original.total_time_h) / original.total_time_h) * 100
    : 0;

  // 路径变化率（简化：比较 edge_id 序列）
  const originalEdges = original.legs?.map(leg => leg.edge_id) || [];
  const updatedEdges = updated.legs?.map(leg => leg.edge_id) || [];
  
  let changedLegs = 0;
  const maxLen = Math.max(originalEdges.length, updatedEdges.length);
  
  for (let i = 0; i < maxLen; i++) {
    if (originalEdges[i] !== updatedEdges[i]) {
      changedLegs++;
    }
  }
  
  const path_change_rate = maxLen > 0 ? (changedLegs / maxLen) * 100 : 0;

  return {
    cost_delta_pct,
    time_delta_pct,
    path_change_rate,
    recovery_time_s: recoveryTimeS,
  };
}

/**
 * 检查假设标注率
 * @param routes 路径列表
 * @returns 假设标注率（0-1）
 */
export function checkAssumptionAnnotationRate(routes: Route[]): number {
  if (routes.length === 0) return 0;
  
  const annotatedCount = routes.filter(route => {
    // 检查是否包含 AI_GENERATED_DEMO 标识
    const hasSummary = route.assumptions_summary?.some(
      s => s.includes('AI_GENERATED_DEMO')
    );
    const hasLegAssumptions = route.legs?.some(
      leg => leg.assumptions && leg.assumptions.length > 0
    );
    return hasSummary || hasLegAssumptions;
  }).length;

  return annotatedCount / routes.length;
}

/**
 * 格式化百分比
 */
export function formatPercent(value: number, decimals: number = 1): string {
  return `${value.toFixed(decimals)}%`;
}

/**
 * 格式化数字
 */
export function formatNumber(value: number, decimals: number = 2): string {
  return value.toFixed(decimals);
}

/**
 * 格式化货币
 */
export function formatCurrency(value: number): string {
  return `¥${value.toFixed(2)}`;
}
