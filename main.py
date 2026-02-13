"""
多式联运路径规划与方案推荐系统 - 主程序
MVP 版本
"""

import argparse
import json
import pandas as pd
from pathlib import Path
import sys
from datetime import datetime

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from io.loaders import load_data
from graph.build_network import build_network
from solver.baseline_dijkstra import BaselineDijkstraSolver
from disruption.apply_events import DisruptionManager


def parse_weights(weights_str: str) -> dict:
    """解析权重字符串"""
    try:
        parts = weights_str.split(',')
        if len(parts) == 4:
            return {
                'cost': float(parts[0]),
                'transit_time': float(parts[1]),
                'co2': float(parts[2]),
                'reliability': float(parts[3])
            }
        else:
            raise ValueError("Weights must have 4 values")
    except Exception as e:
        print(f"Error parsing weights: {e}")
        print("Using default weights: 0.45,0.35,0.15,0.05")
        return {'cost': 0.45, 'transit_time': 0.35, 'co2': 0.15, 'reliability': 0.05}


def main():
    parser = argparse.ArgumentParser(
        description='多式联运路径规划与方案推荐系统 (MVP)'
    )
    
    parser.add_argument(
        '--data_dir',
        type=str,
        default='data',
        help='数据目录路径 (default: data)'
    )
    
    parser.add_argument(
        '--shipment_id',
        type=str,
        default=None,
        help='指定货物 ID（如不指定则处理所有货物）'
    )
    
    parser.add_argument(
        '--weights',
        type=str,
        default='0.45,0.35,0.15,0.05',
        help='目标权重: cost,time,co2,reliability (default: 0.45,0.35,0.15,0.05)'
    )
    
    parser.add_argument(
        '--n_candidates',
        type=int,
        default=5,
        help='候选路径数量 (default: 5)'
    )
    
    parser.add_argument(
        '--apply_event',
        type=str,
        default=None,
        help='应用异常事件 ID（用于重规划测试）'
    )
    
    parser.add_argument(
        '--output_dir',
        type=str,
        default='outputs',
        help='输出目录 (default: outputs)'
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("多式联运路径规划与方案推荐系统 (MVP)")
    print("=" * 80)
    print(f"Data directory: {args.data_dir}")
    print(f"Weights: {args.weights}")
    print(f"Candidates: {args.n_candidates}")
    if args.apply_event:
        print(f"Disruption event: {args.apply_event}")
    print("=" * 80)
    
    # 1. 加载数据
    print("\n[1/5] Loading data...")
    data = load_data(args.data_dir)
    
    # 2. 加载货物
    print("\n[2/5] Loading shipments...")
    shipments_df = data['shipments']
    
    if shipments_df.empty:
        print("  ✗ No shipments found. Creating demo shipment...")
        # 创建演示货物
        shipments_df = pd.DataFrame([{
            'shipment_id': 'DEMO001',
            'origin_node_id': 'BUSAN_PORT',
            'destination_node_id': 'CD_ZB_WAREHOUSE',
            'weight_kg': 1000,
            'ready_time': pd.Timestamp('2026-02-10T10:00:00+08:00'),
            'due_time': pd.Timestamp('2026-02-20T18:00:00+08:00'),
            'priority_level': 2,
            'battery_flag': False,
            'air_allowed_override': False,
            'max_budget_cny': 999999,
            'max_co2_kg': 999999
        }])
    
    # 筛选货物
    if args.shipment_id:
        shipments_df = shipments_df[shipments_df['shipment_id'] == args.shipment_id]
        if shipments_df.empty:
            print(f"  ✗ Shipment {args.shipment_id} not found")
            return
    
    print(f"  ✓ Processing {len(shipments_df)} shipment(s)")
    
    # 3. 解析权重
    weights = parse_weights(args.weights)
    print(f"\n[3/5] Objective weights:")
    for key, value in weights.items():
        print(f"  {key}: {value}")
    
    # 4. 求解
    print(f"\n[4/5] Solving routes...")
    
    all_routes = []
    all_explanations = []
    
    for idx, shipment in shipments_df.iterrows():
        print(f"\n--- Shipment {shipment['shipment_id']} ---")
        
        # 构建网络
        graph = build_network(data, shipment)
        
        # 应用异常事件（如果指定）
        if args.apply_event:
            manager = DisruptionManager(data)
            graph, data_updated, changes = manager.apply_event(args.apply_event, graph, data)
            
            explanation_text = f"## Disruption Event Applied: {args.apply_event}\n\n"
            explanation_text += f"Event Type: {[e for e in data['disruption_events'] if e['event_id'] == args.apply_event][0].get('event_type', 'UNKNOWN')}\n\n"
            explanation_text += "### Changes:\n"
            for change in changes:
                explanation_text += f"- {change}\n"
            
            all_explanations.append(explanation_text)
        
        # 创建求解器
        solver = BaselineDijkstraSolver(graph, data, weights)
        
        # 求解
        routes = solver.solve(shipment, n_candidates=args.n_candidates)
        
        if routes:
            print(f"  ✓ Found {len(routes)} feasible route(s)")
            all_routes.extend(routes)
            
            # 生成解释
            explanation = generate_explanation(shipment, routes, data)
            all_explanations.append(explanation)
        else:
            print(f"  ✗ No feasible routes found")
            
            # 生成失败解释
            explanation = f"## Shipment {shipment['shipment_id']}\n\n"
            explanation += "**Status**: No feasible routes found\n\n"
            explanation += "**Possible reasons**:\n"
            explanation += "- No path exists in the network\n"
            explanation += "- Time window too tight\n"
            explanation += "- Budget or CO2 constraints too strict\n"
            explanation += "- Required modes are banned or unavailable\n"
            
            all_explanations.append(explanation)
    
    # 5. 输出结果
    print(f"\n[5/5] Saving results...")
    
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 输出路径 JSON
    routes_file = output_dir / f"routes_{args.shipment_id or 'all'}.json"
    with open(routes_file, 'w', encoding='utf-8') as f:
        json.dump(all_routes, f, indent=2, ensure_ascii=False)
    print(f"  ✓ Routes saved to {routes_file}")
    
    # 输出对比 CSV
    if all_routes:
        compare_df = pd.DataFrame([{
            'shipment_id': r['shipment_id'],
            'rank': r['rank'],
            'feasible': r['feasible'],
            'on_time': r['on_time'],
            'cost_cny': r['total_cost_cny'],
            'time_h': r['total_time_h'],
            'co2_kg': r['total_co2_kg'],
            'reliability': r['total_reliability'],
            'weighted_score': r['weighted_score'],
            'num_legs': r['num_legs'],
            'num_transfers': r['num_transfers'],
            'path': ' → '.join(r['path_nodes'])
        } for r in all_routes])
        
        compare_file = output_dir / f"compare_{args.shipment_id or 'all'}.csv"
        compare_df.to_csv(compare_file, index=False, encoding='utf-8-sig')
        print(f"  ✓ Comparison saved to {compare_file}")
    
    # 输出解释 Markdown
    explanations_file = output_dir / f"explanations_{args.shipment_id or 'all'}.md"
    with open(explanations_file, 'w', encoding='utf-8') as f:
        f.write("# 多式联运路径规划 - 解释性输出\n\n")
        f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"数据目录: {args.data_dir}\n\n")
        f.write(f"权重配置: {args.weights}\n\n")
        f.write("---\n\n")
        f.write('\n\n---\n\n'.join(all_explanations))
    print(f"  ✓ Explanations saved to {explanations_file}")
    
    print("\n" + "=" * 80)
    print("✓ Processing completed successfully!")
    print("=" * 80)
    
    # 打印摘要
    if all_routes:
        feasible_count = sum(1 for r in all_routes if r['feasible'])
        print(f"\nSummary:")
        print(f"  Total routes: {len(all_routes)}")
        print(f"  Feasible routes: {feasible_count}")
        print(f"  Feasibility rate: {feasible_count / len(all_routes) * 100:.1f}%")
        
        if feasible_count > 0:
            feasible_routes = [r for r in all_routes if r['feasible']]
            avg_cost = sum(r['total_cost_cny'] for r in feasible_routes) / feasible_count
            avg_time = sum(r['total_time_h'] for r in feasible_routes) / feasible_count
            avg_co2 = sum(r['total_co2_kg'] for r in feasible_routes) / feasible_count
            
            print(f"  Average cost: {avg_cost:.2f} CNY")
            print(f"  Average time: {avg_time:.2f} h")
            print(f"  Average CO2: {avg_co2:.2f} kg")


def generate_explanation(shipment: pd.Series, routes: list, data: dict) -> str:
    """生成解释性文本"""
    explanation = f"## Shipment {shipment['shipment_id']}\n\n"
    explanation += f"**Origin**: {shipment['origin_node_id']}\n\n"
    explanation += f"**Destination**: {shipment['destination_node_id']}\n\n"
    explanation += f"**Weight**: {shipment['weight_kg']} kg\n\n"
    explanation += f"**Ready Time**: {shipment.get('ready_time', 'N/A')}\n\n"
    explanation += f"**Due Time**: {shipment.get('due_time', 'N/A')}\n\n"
    explanation += f"**Priority**: {shipment.get('priority_level', 'N/A')}\n\n"
    
    explanation += f"\n### Candidate Routes ({len(routes)} found)\n\n"
    
    for route in routes[:3]:  # 显示前 3 条
        explanation += f"#### Route {route['rank']}\n\n"
        explanation += f"- **Feasible**: {route['feasible']}\n"
        explanation += f"- **On Time**: {route['on_time']}\n"
        explanation += f"- **Cost**: {route['total_cost_cny']:.2f} CNY\n"
        explanation += f"- **Time**: {route['total_time_h']:.2f} hours\n"
        explanation += f"- **CO2**: {route['total_co2_kg']:.2f} kg\n"
        explanation += f"- **Reliability**: {route['total_reliability']:.4f}\n"
        explanation += f"- **Weighted Score**: {route['weighted_score']:.4f}\n"
        explanation += f"- **Path**: {' → '.join(route['path_nodes'])}\n"
        explanation += f"- **Legs**: {route['num_legs']}, **Transfers**: {route['num_transfers']}\n"
        
        if route.get('warnings'):
            explanation += f"- **Warnings**: {', '.join(route['warnings'])}\n"
        
        explanation += "\n**Leg Details**:\n\n"
        for leg in route['legs']:
            explanation += f"  {leg['leg_id']}. {leg['from_node']} → {leg['to_node']} "
            explanation += f"({leg['mode']}, {leg['distance_km']:.0f} km, {leg['duration_h']:.1f} h, "
            explanation += f"{leg['cost_cny']:.2f} CNY, {leg['co2_kg']:.2f} kg)\n"
        
        explanation += "\n"
    
    explanation += "\n### Assumptions\n\n"
    explanation += "- All data values are AI_GENERATED_DEMO for demonstration purposes\n"
    explanation += "- Costs, transit times, and emissions are hypothetical\n"
    explanation += "- Timetables and capacities are simulated\n"
    
    return explanation


if __name__ == '__main__':
    main()
