// CSV 导出工具

import type { Route } from '../types/contracts';

/**
 * 将路径数据导出为 CSV
 * @param routes 路径列表
 * @param filename 文件名
 */
export function exportRoutesToCSV(routes: Route[], filename: string = 'routes_compare.csv'): void {
  if (routes.length === 0) {
    console.warn('No routes to export');
    return;
  }

  // CSV 列
  const headers = [
    'shipment_id',
    'route_id',
    'rank',
    'feasible',
    'on_time',
    'cost_cny',
    'time_h',
    'co2_kg',
    'reliability',
    'weighted_score',
    'eta',
    'num_legs',
    'num_transfers',
    'path',
  ];

  // 构建 CSV 内容
  const rows = routes.map(route => [
    route.shipment_id,
    route.route_id,
    route.rank,
    route.feasible,
    route.on_time,
    route.total_cost_cny.toFixed(2),
    route.total_time_h.toFixed(2),
    route.total_co2_kg.toFixed(2),
    route.total_reliability.toFixed(4),
    route.weighted_score.toFixed(4),
    route.eta,
    route.num_legs || route.legs?.length || 0,
    route.num_transfers || route.transfers?.length || 0,
    (route.path_nodes || []).join(' → '),
  ]);

  // 生成 CSV 文本
  const csvContent = [
    headers.join(','),
    ...rows.map(row => row.map(cell => `"${cell}"`).join(',')),
  ].join('\n');

  // 下载
  downloadFile(csvContent, filename, 'text/csv;charset=utf-8;');
}

/**
 * 将路径数据导出为 JSON
 * @param routes 路径列表
 * @param filename 文件名
 */
export function exportRoutesToJSON(routes: Route[], filename: string = 'routes.json'): void {
  const jsonContent = JSON.stringify(routes, null, 2);
  downloadFile(jsonContent, filename, 'application/json;charset=utf-8;');
}

/**
 * 生成解释性 Markdown 并下载
 * @param routes 路径列表
 * @param filename 文件名
 */
export function exportExplanationsToMarkdown(
  routes: Route[],
  filename: string = 'explanations.md'
): void {
  let markdown = '# 多式联运路径规划 - 解释性输出\n\n';
  markdown += `生成时间: ${new Date().toLocaleString('zh-CN')}\n\n`;
  markdown += `**AI_GENERATED_DEMO**: 所有数据均为 AI 生成的演示假设值\n\n`;
  markdown += `时间范围: 2026-02-01 ~ 2026-02-28\n\n`;
  markdown += '---\n\n';

  routes.forEach(route => {
    markdown += `## Route ${route.rank} - ${route.route_id}\n\n`;
    markdown += `**Shipment**: ${route.shipment_id}\n\n`;
    markdown += `**Status**: ${route.feasible ? '✓ Feasible' : '✗ Infeasible'} | ${route.on_time ? '✓ On Time' : '✗ Late'}\n\n`;
    
    markdown += '### KPIs\n\n';
    markdown += `- **Cost**: ¥${route.total_cost_cny.toFixed(2)}\n`;
    markdown += `- **Time**: ${route.total_time_h.toFixed(2)} hours\n`;
    markdown += `- **CO2**: ${route.total_co2_kg.toFixed(2)} kg\n`;
    markdown += `- **Reliability**: ${route.total_reliability.toFixed(4)}\n`;
    markdown += `- **Weighted Score**: ${route.weighted_score.toFixed(4)}\n`;
    markdown += `- **ETA**: ${route.eta}\n\n`;

    if (route.legs && route.legs.length > 0) {
      markdown += '### Legs\n\n';
      route.legs.forEach(leg => {
        markdown += `${leg.leg_id}. **${leg.from_node}** → **${leg.to_node}** (${leg.mode})\n`;
        markdown += `   - Service: ${leg.service_code} (${leg.carrier})\n`;
        markdown += `   - Duration: ${leg.duration_h.toFixed(1)}h, Distance: ${leg.distance_km.toFixed(0)}km\n`;
        markdown += `   - Cost: ¥${leg.cost_cny.toFixed(2)}, CO2: ${leg.co2_kg.toFixed(2)}kg\n`;
        if (leg.assumptions && leg.assumptions.length > 0) {
          markdown += `   - Assumptions: ${leg.assumptions.join('; ')}\n`;
        }
        markdown += '\n';
      });
    }

    if (route.warnings && route.warnings.length > 0) {
      markdown += '### Warnings\n\n';
      route.warnings.forEach(warning => {
        markdown += `- ⚠️ ${warning}\n`;
      });
      markdown += '\n';
    }

    if (route.assumptions_summary && route.assumptions_summary.length > 0) {
      markdown += '### Assumptions\n\n';
      route.assumptions_summary.forEach(assumption => {
        markdown += `- ${assumption}\n`;
      });
      markdown += '\n';
    }

    markdown += '---\n\n';
  });

  downloadFile(markdown, filename, 'text/markdown;charset=utf-8;');
}

/**
 * 下载文件的通用方法
 */
function downloadFile(content: string, filename: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
