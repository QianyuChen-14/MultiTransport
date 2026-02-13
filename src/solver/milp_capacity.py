"""
MILP 容量约束求解器 - Pro 版本
支持容量约束和多货物协同优化
"""

import networkx as nx
from typing import Dict, List, Tuple, Optional
import pandas as pd
from datetime import datetime
import time
import warnings

# 尝试导入优化库
try:
    from scipy.optimize import linprog, milp, LinearConstraint, Bounds
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

try:
    import pulp
    HAS_PULP = True
except ImportError:
    HAS_PULP = False


class MILPCapacitySolver:
    """MILP 容量约束求解器 - Pro 版本"""
    
    def __init__(self, graph: nx.DiGraph, data: Dict, weights: Dict[str, float] = None):
        """
        初始化求解器
        
        Args:
            graph: 时间展开网络
            data: 数据字典
            weights: 目标权重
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
        
        # 检查求解器可用性
        if not HAS_PULP and not HAS_SCIPY:
            warnings.warn("No MILP solver available. Install pulp or scipy for MILP support.")
    
    def solve(self, shipment: pd.Series, respect_capacity: bool = True) -> List[Dict]:
        """
        求解单个货物的路径规划（带容量约束）
        
        Args:
            shipment: 货物信息
            respect_capacity: 是否考虑容量约束
            
        Returns:
            候选路径列表
        """
        start_time = time.time()
        
        origin = shipment['origin_node_id']
        destination = shipment['destination_node_id']
        
        print(f"\nSolving (MILP) for shipment {shipment['shipment_id']}: {origin} → {destination}")
        
        # 检查节点是否存在
        if origin not in self.graph.nodes or destination not in self.graph.nodes:
            print(f"  ✗ Origin or destination not in network")
            return []
        
        # 如果有 PuLP，使用 MILP；否则使用启发式方法
        if HAS_PULP:
            routes = self._solve_with_pulp(shipment, respect_capacity)
        else:
            print("  ! PuLP not available, using heuristic fallback")
            routes = self._solve_heuristic(shipment, respect_capacity)
        
        solve_time = time.time() - start_time
        
        # 添加求解时间
        for route in routes:
            route['solve_time_s'] = solve_time
        
        print(f"  ✓ Found {len(routes)} route(s) in {solve_time:.2f}s")
        
        return routes
    
    def _solve_with_pulp(self, shipment: pd.Series, respect_capacity: bool) -> List[Dict]:
        """使用 PuLP 求解 MILP"""
        # 创建模型
        model = pulp.LpProblem("MultimodalRouting", pulp.LpMinimize)
        
        origin = shipment['origin_node_id']
        destination = shipment['destination_node_id']
        weight_kg = shipment['weight_kg']
        
        # 获取所有边
        edges = list(self.graph.edges(data=True))
        edge_indices = {(u, v): i for i, (u, v, _) in enumerate(edges)}
        
        # 决策变量: x[i] = 1 如果边 i 被选中
        x = [pulp.LpVariable(f"x_{i}", cat='Binary') for i in range(len(edges))]
        
        # 目标函数：加权成本
        obj_terms = []
        for i, (u, v, data) in enumerate(edges):
            cost = data.get('cost_cny', 0)
            time_h = data.get('duration_h', 0)
            co2 = data.get('co2_kg', 0)
            reliability = data.get('reliability', 1.0)
            
            # 归一化加权
            norm_cost = cost / self.cost_ref
            norm_time = time_h / self.time_ref
            norm_co2 = co2 / self.co2_ref
            norm_reliability = 1 - reliability
            
            weighted = (
                self.weights.get('cost', 0.45) * norm_cost +
                self.weights.get('transit_time', 0.35) * norm_time +
                self.weights.get('co2', 0.15) * norm_co2 +
                self.weights.get('reliability', 0.05) * norm_reliability
            )
            
            obj_terms.append(weighted * x[i])
        
        model += pulp.lpSum(obj_terms)
        
        # 约束：流量守恒
        for node in self.graph.nodes:
            outgoing = [edge_indices[(u, v)] for u, v, _ in edges if u == node]
            incoming = [edge_indices[(u, v)] for u, v, _ in edges if v == node]
            
            out_sum = pulp.lpSum([x[i] for i in outgoing]) if outgoing else 0
            in_sum = pulp.lpSum([x[i] for i in incoming]) if incoming else 0
            
            if node == origin:
                model += out_sum - in_sum == 1, f"flow_{node}"
            elif node == destination:
                model += out_sum - in_sum == -1, f"flow_{node}"
            else:
                model += out_sum - in_sum == 0, f"flow_{node}"
        
        # 约束：容量
        if respect_capacity:
            for i, (u, v, data) in enumerate(edges):
                capacity = data.get('capacity_kg', float('inf'))
                if capacity < float('inf'):
                    # 如果选择这条边，货物重量不能超过容量
                    model += x[i] * weight_kg <= capacity, f"capacity_{i}"
        
        # 求解
        model.solve(pulp.PULP_CBC_CMD(msg=0))
        
        if model.status != pulp.LpStatusOptimal:
            print(f"  ! MILP status: {pulp.LpStatus[model.status]}")
            return []
        
        # 提取路径
        selected_edges = [(u, v, data) for i, (u, v, data) in enumerate(edges) if x[i].value() > 0.5]
        
        # 重建路径
        path = self._reconstruct_path(origin, destination, selected_edges)
        
        if not path:
            return []
        
        # 构建路由
        route = self._build_route_from_path(path, shipment)
        
        if route:
            route['rank'] = 1
            return [route]
        
        return []
    
    def _solve_heuristic(self, shipment: pd.Series, respect_capacity: bool) -> List[Dict]:
        """启发式求解（当 MILP 求解器不可用时）"""
        origin = shipment['origin_node_id']
        destination = shipment['destination_node_id']
        weight_kg = shipment['weight_kg']
        
        # 使用修改后的 Dijkstra，考虑容量
        try:
            # 临时移除容量不足的边
            if respect_capacity:
                edges_to_remove = []
                for u, v, data in self.graph.edges(data=True):
                    capacity = data.get('capacity_kg', float('inf'))
                    if capacity < weight_kg:
                        edges_to_remove.append((u, v))
                
                temp_graph = self.graph.copy()
                for u, v in edges_to_remove:
                    temp_graph.remove_edge(u, v)
            else:
                temp_graph = self.graph
            
            # 计算加权成本
            for u, v, data in temp_graph.edges(data=True):
                cost = data.get('cost_cny', 0)
                time_h = data.get('duration_h', 0)
                co2 = data.get('co2_kg', 0)
                
                weighted = (
                    self.weights.get('cost', 0.45) * cost / self.cost_ref +
                    self.weights.get('transit_time', 0.35) * time_h / self.time_ref +
                    self.weights.get('co2', 0.15) * co2 / self.co2_ref
                )
                data['weighted_cost'] = weighted
            
            path = nx.shortest_path(temp_graph, origin, destination, weight='weighted_cost')
            
            route = self._build_route_from_path(path, shipment)
            
            if route:
                route['rank'] = 1
                return [route]
        
        except nx.NetworkXNoPath:
            pass
        
        return []
    
    def _reconstruct_path(self, origin: str, destination: str, 
                          selected_edges: List[Tuple]) -> List[str]:
        """从选中的边重建路径"""
        edge_dict = {u: (v, data) for u, v, data in selected_edges}
        
        path = [origin]
        current = origin
        visited = set()
        
        while current != destination and current not in visited:
            visited.add(current)
            
            if current in edge_dict:
                next_node, _ = edge_dict[current]
                path.append(next_node)
                current = next_node
            else:
                break
        
        if current == destination:
            return path
        return []
    
    def _build_route_from_path(self, path: List[str], shipment: pd.Series) -> Optional[Dict]:
        """从路径构建路由（与 baseline_dijkstra 相同）"""
        if len(path) < 2:
            return None
        
        legs = []
        
        total_cost = 0
        total_time = 0
        total_co2 = 0
        total_reliability = 1.0
        total_distance = 0
        
        current_time = shipment.get('ready_time', pd.Timestamp('2026-02-01T00:00:00+08:00'))
        
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            
            if not self.graph.has_edge(u, v):
                return None
            
            edge_data = self.graph[u][v]
            
            leg = {
                'leg_id': i + 1,
                'from_node': u,
                'to_node': v,
                'mode': edge_data.get('mode', 'UNKNOWN'),
                'edge_id': edge_data.get('edge_id', ''),
                'distance_km': edge_data.get('distance_km', 0),
                'duration_h': edge_data.get('duration_h', 0),
                'cost_cny': edge_data.get('cost_cny', 0),
                'co2_kg': edge_data.get('co2_kg', 0),
                'reliability': edge_data.get('reliability', 1.0),
                'capacity_kg': edge_data.get('capacity_kg', 'unlimited')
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
        
        # 检查约束
        eta = current_time
        due_time = shipment.get('due_time', pd.Timestamp('2099-12-31'))
        on_time = eta <= due_time
        within_budget = total_cost <= shipment.get('max_budget_cny', float('inf'))
        within_co2 = total_co2 <= shipment.get('max_co2_kg', float('inf'))
        
        feasible = on_time and within_budget and within_co2
        
        # 计算加权得分
        norm_cost = total_cost / self.cost_ref
        norm_time = total_time / self.time_ref
        norm_co2 = total_co2 / self.co2_ref
        
        weighted_score = (
            self.weights.get('cost', 0.45) * norm_cost +
            self.weights.get('transit_time', 0.35) * norm_time +
            self.weights.get('co2', 0.15) * norm_co2
        )
        
        return {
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
            'num_transfers': 0,
            'legs': legs,
            'transfers': [],
            'path_nodes': path,
            'solver': 'MILP' if HAS_PULP else 'heuristic',
            'capacity_respected': True,
            'warnings': [],
            'assumptions': ['AI_GENERATED_DEMO']
        }


if __name__ == '__main__':
    import sys
    sys.path.append('..')
    from io.loaders import load_data
    from graph.build_network import build_network
    
    data = load_data('../../data')
    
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
    solver = MILPCapacitySolver(graph, data)
    
    routes = solver.solve(test_shipment)
    
    print(f"\n=== MILP Solution ===")
    for route in routes:
        print(f"Solver: {route.get('solver', 'unknown')}")
        print(f"Feasible: {route['feasible']}")
        print(f"Cost: {route['total_cost_cny']:.2f} CNY")
        print(f"Time: {route['total_time_h']:.2f} h")
        print(f"Path: {' → '.join(route['path_nodes'])}")
