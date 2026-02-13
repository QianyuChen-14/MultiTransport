"""
基线求解器 - 基于 Dijkstra 的加权最短路径
"""

import networkx as nx
import heapq
from typing import Dict, List, Tuple, Optional
import pandas as pd
from datetime import datetime
import time


class BaselineDijkstraSolver:
    """基线 Dijkstra 求解器 - MVP 版本"""
    
    def __init__(self, graph: nx.DiGraph, data: Dict, weights: Dict[str, float] = None):
        """
        初始化求解器
        
        Args:
            graph: 时间展开网络
            data: 数据字典
            weights: 目标权重 {'cost': 0.45, 'time': 0.35, 'co2': 0.15, 'reliability': 0.05}
        """
        self.graph = graph
        self.data = data
        self.kpi_config = data['kpi_config']
        
        # 设置权重
        if weights is None:
            self.weights = self.kpi_config.get('objective_weights', {
                'cost': 0.45,
                'transit_time': 0.35,
                'co2': 0.15,
                'reliability': 0.05
            })
        else:
            self.weights = weights
        
        # 归一化参数
        scoring = self.kpi_config.get('scoring', {}).get('normalization', {})
        self.cost_ref = scoring.get('cost_ref_cny', 180000)
        self.time_ref = scoring.get('time_ref_h', 160)
        self.co2_ref = scoring.get('co2_ref_kg', 10000)
    
    def solve(self, shipment: pd.Series, n_candidates: int = 5) -> List[Dict]:
        """
        求解单个货物的路径规划
        
        Args:
            shipment: 货物信息
            n_candidates: 候选路径数量
            
        Returns:
            候选路径列表
        """
        start_time = time.time()
        
        origin = shipment['origin_node_id']
        destination = shipment['destination_node_id']
        
        print(f"\nSolving for shipment {shipment['shipment_id']}: {origin} → {destination}")
        
        # 检查节点是否存在
        if origin not in self.graph.nodes or destination not in self.graph.nodes:
            print(f"  ✗ Origin or destination not in network")
            return []
        
        # 为每条边计算加权成本
        self._compute_weighted_costs(shipment)
        
        # 使用 K-shortest paths 算法
        candidates = []
        
        try:
            # 方法 1: 使用 NetworkX 的 shortest_simple_paths
            paths_generator = nx.shortest_simple_paths(
                self.graph, origin, destination, weight='weighted_cost'
            )
            
            for i, path in enumerate(paths_generator):
                if i >= n_candidates * 3:  # 最多尝试 3 倍数量
                    break
                
                # 验证路径可行性
                route = self._build_route_from_path(path, shipment)
                
                if route and route['feasible']:
                    candidates.append(route)
                    
                    if len(candidates) >= n_candidates:
                        break
        
        except nx.NetworkXNoPath:
            print(f"  ✗ No path found")
            return []
        
        solve_time = time.time() - start_time
        
        # 对候选路径排序
        candidates.sort(key=lambda x: x['weighted_score'])
        
        # 添加排名
        for i, route in enumerate(candidates):
            route['rank'] = i + 1
            route['solve_time_s'] = solve_time
        
        print(f"  ✓ Found {len(candidates)} feasible routes in {solve_time:.2f}s")
        
        return candidates
    
    def _compute_weighted_costs(self, shipment: pd.Series):
        """为每条边计算加权成本"""
        for u, v, data in self.graph.edges(data=True):
            cost = data.get('cost_cny', 0)
            time_h = data.get('duration_h', 0)
            co2 = data.get('co2_kg', 0)
            reliability = data.get('reliability', 1.0)
            
            # 归一化
            norm_cost = cost / self.cost_ref
            norm_time = time_h / self.time_ref
            norm_co2 = co2 / self.co2_ref
            norm_reliability = 1 - reliability  # 转换为惩罚项
            
            # 加权求和
            weighted_cost = (
                self.weights.get('cost', 0.45) * norm_cost +
                self.weights.get('transit_time', 0.35) * norm_time +
                self.weights.get('co2', 0.15) * norm_co2 +
                self.weights.get('reliability', 0.05) * norm_reliability
            )
            
            data['weighted_cost'] = weighted_cost
    
    def _build_route_from_path(self, path: List[str], shipment: pd.Series) -> Optional[Dict]:
        """从节点路径构建完整路径信息"""
        if len(path) < 2:
            return None
        
        legs = []
        transfers = []
        
        total_cost = 0
        total_time = 0
        total_co2 = 0
        total_reliability = 1.0
        total_distance = 0
        
        current_time = shipment.get('ready_time', pd.Timestamp('2026-02-01T00:00:00+08:00'))
        
        # 构建路径段
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            
            if not self.graph.has_edge(u, v):
                return None
            
            edge_data = self.graph[u][v]
            
            # 检查时刻表截止时间
            if 'cutoff_time' in edge_data:
                if current_time > edge_data['cutoff_time']:
                    return None  # 不可行
            
            # 构建 leg
            leg = {
                'leg_id': i + 1,
                'from_node': u,
                'to_node': v,
                'mode': edge_data.get('mode', 'UNKNOWN'),
                'edge_id': edge_data.get('edge_id', ''),
                'service_code': edge_data.get('service_code', ''),
                'carrier': edge_data.get('carrier', ''),
                'distance_km': edge_data.get('distance_km', 0),
                'duration_h': edge_data.get('duration_h', 0),
                'cost_cny': edge_data.get('cost_cny', 0),
                'co2_kg': edge_data.get('co2_kg', 0),
                'reliability': edge_data.get('reliability', 1.0),
                'constraints_applied': edge_data.get('constraints_applied', [])
            }
            
            if 'depart_time' in edge_data:
                leg['depart_time'] = edge_data['depart_time'].isoformat()
                leg['arrive_time'] = edge_data['arrive_time'].isoformat()
                current_time = edge_data['arrive_time']
            else:
                current_time += pd.Timedelta(hours=edge_data.get('duration_h', 0))
            
            legs.append(leg)
            
            total_cost += edge_data.get('cost_cny', 0)
            total_time += edge_data.get('duration_h', 0)
            total_co2 += edge_data.get('co2_kg', 0)
            total_reliability *= edge_data.get('reliability', 1.0)
            total_distance += edge_data.get('distance_km', 0)
            
            # 添加换装（如果不是最后一段）
            if i < len(path) - 2:
                next_edge = self.graph[path[i + 1]][path[i + 2]]
                
                # 查找换装规则
                node_data = self.graph.nodes.get(v, {})
                transshipment_rules = node_data.get('transshipment_rules', [])
                
                current_mode = edge_data.get('mode')
                next_mode = next_edge.get('mode')
                
                matching_rule = None
                for rule in transshipment_rules:
                    if rule['from_mode'] == current_mode and rule['to_mode'] == next_mode:
                        matching_rule = rule
                        break
                
                if matching_rule:
                    transfer = {
                        'transfer_id': len(transfers) + 1,
                        'node_id': v,
                        'from_mode': current_mode,
                        'to_mode': next_mode,
                        'dwell_h': matching_rule['min_dwell_h'],
                        'handling_cost_cny': matching_rule['handling_cost_cny'],
                        'handling_co2_kg': matching_rule['handling_co2_kg'],
                        'requires_customs': matching_rule['requires_customs'],
                        'customs_time_h': matching_rule.get('customs_time_mean_h', 0)
                    }
                    
                    transfers.append(transfer)
                    
                    total_cost += matching_rule['handling_cost_cny']
                    total_time += matching_rule['min_dwell_h']
                    if matching_rule['requires_customs']:
                        total_time += matching_rule.get('customs_time_mean_h', 0)
                    total_co2 += matching_rule['handling_co2_kg']
        
        # 检查截止时间约束
        eta = current_time
        due_time = shipment.get('due_time', pd.Timestamp('2099-12-31'))
        on_time = eta <= due_time
        
        # 检查预算和碳排约束
        within_budget = total_cost <= shipment.get('max_budget_cny', float('inf'))
        within_co2 = total_co2 <= shipment.get('max_co2_kg', float('inf'))
        
        feasible = on_time and within_budget and within_co2
        
        # 计算加权得分
        norm_cost = total_cost / self.cost_ref
        norm_time = total_time / self.time_ref
        norm_co2 = total_co2 / self.co2_ref
        norm_reliability = 1 - total_reliability
        
        weighted_score = (
            self.weights.get('cost', 0.45) * norm_cost +
            self.weights.get('transit_time', 0.35) * norm_time +
            self.weights.get('co2', 0.15) * norm_co2 +
            self.weights.get('reliability', 0.05) * norm_reliability
        )
        
        # 构建完整路径
        route = {
            'shipment_id': shipment['shipment_id'],
            'origin': path[0],
            'destination': path[-1],
            'feasible': feasible,
            'on_time': on_time,
            'within_budget': within_budget,
            'within_co2': within_co2,
            'total_cost_cny': round(total_cost, 2),
            'total_time_h': round(total_time, 2),
            'total_co2_kg': round(total_co2, 2),
            'total_reliability': round(total_reliability, 4),
            'total_distance_km': round(total_distance, 2),
            'weighted_score': round(weighted_score, 4),
            'eta': eta.isoformat() if isinstance(eta, pd.Timestamp) else str(eta),
            'due_time': due_time.isoformat() if isinstance(due_time, pd.Timestamp) else str(due_time),
            'num_legs': len(legs),
            'num_transfers': len(transfers),
            'legs': legs,
            'transfers': transfers,
            'path_nodes': path,
            'warnings': [],
            'assumptions': ['AI_GENERATED_DEMO: 所有成本/时效数据为演示假设']
        }
        
        # 添加警告
        if not on_time:
            route['warnings'].append('LATE_DELIVERY')
        if not within_budget:
            route['warnings'].append('OVER_BUDGET')
        if not within_co2:
            route['warnings'].append('OVER_CO2_LIMIT')
        
        return route


if __name__ == '__main__':
    # 测试求解器
    import sys
    sys.path.append('..')
    from io.loaders import load_data
    from graph.build_network import build_network
    
    data = load_data('../../data')
    
    # 创建测试货物
    test_shipment = pd.Series({
        'shipment_id': 'TEST001',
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
    })
    
    graph = build_network(data, test_shipment)
    solver = BaselineDijkstraSolver(graph, data)
    
    routes = solver.solve(test_shipment, n_candidates=3)
    
    print(f"\n=== Solution Summary ===")
    for route in routes:
        print(f"\nRoute {route['rank']}:")
        print(f"  Feasible: {route['feasible']}")
        print(f"  Cost: {route['total_cost_cny']:.2f} CNY")
        print(f"  Time: {route['total_time_h']:.2f} h")
        print(f"  CO2: {route['total_co2_kg']:.2f} kg")
        print(f"  Score: {route['weighted_score']:.4f}")
        print(f"  Path: {' → '.join(route['path_nodes'])}")
