"""
多目标 Label-Setting 求解器 - Pro 版本
生成帕累托前沿解集
"""

import networkx as nx
import heapq
from typing import Dict, List, Tuple, Optional, Set
import pandas as pd
from datetime import datetime
import time


class Label:
    """多目标标签"""
    
    def __init__(self, node: str, cost: float, time_h: float, co2: float,
                 reliability: float, path: List[str], parent: Optional['Label'] = None):
        self.node = node
        self.cost = cost
        self.time_h = time_h
        self.co2 = co2
        self.reliability = reliability
        self.path = path
        self.parent = parent
    
    def dominates(self, other: 'Label') -> bool:
        """检查当前标签是否支配另一个标签"""
        # 严格支配：至少一个目标严格更好，其他目标不差
        at_least_one_better = (
            self.cost < other.cost or
            self.time_h < other.time_h or
            self.co2 < other.co2
        )
        not_worse = (
            self.cost <= other.cost and
            self.time_h <= other.time_h and
            self.co2 <= other.co2
        )
        return at_least_one_better and not_worse
    
    def __lt__(self, other):
        # 用于堆排序，按成本+时间的加权优先
        return (self.cost + self.time_h * 100) < (other.cost + other.time_h * 100)
    
    def __repr__(self):
        return f"Label({self.node}, c={self.cost:.0f}, t={self.time_h:.1f}, e={self.co2:.1f})"


class MultiObjectiveLabelSettingSolver:
    """多目标 Label-Setting 求解器 - Pro 版本"""
    
    def __init__(self, graph: nx.DiGraph, data: Dict, weights: Dict[str, float] = None):
        """
        初始化求解器
        
        Args:
            graph: 时间展开网络
            data: 数据字典
            weights: 目标权重（用于最终排序）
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
    
    def solve(self, shipment: pd.Series, max_pareto: int = 10) -> List[Dict]:
        """
        求解单个货物的多目标路径规划
        
        Args:
            shipment: 货物信息
            max_pareto: 帕累托解的最大数量
            
        Returns:
            帕累托前沿解集
        """
        start_time = time.time()
        
        origin = shipment['origin_node_id']
        destination = shipment['destination_node_id']
        
        print(f"\nSolving (Multi-Objective) for shipment {shipment['shipment_id']}: {origin} → {destination}")
        
        # 检查节点是否存在
        if origin not in self.graph.nodes or destination not in self.graph.nodes:
            print(f"  ✗ Origin or destination not in network")
            return []
        
        # 运行 Label-Setting 算法
        pareto_labels = self._label_setting(origin, destination, shipment)
        
        if not pareto_labels:
            print(f"  ✗ No Pareto solutions found")
            return []
        
        # 构建路由
        routes = []
        for i, label in enumerate(pareto_labels[:max_pareto]):
            route = self._build_route_from_label(label, shipment)
            if route:
                route['pareto_rank'] = i + 1
                routes.append(route)
        
        solve_time = time.time() - start_time
        
        # 按加权得分排序
        routes.sort(key=lambda x: x['weighted_score'])
        
        # 添加排名
        for i, route in enumerate(routes):
            route['rank'] = i + 1
            route['solve_time_s'] = solve_time
        
        print(f"  ✓ Found {len(routes)} Pareto solutions in {solve_time:.2f}s")
        
        return routes
    
    def _label_setting(self, origin: str, destination: str, 
                       shipment: pd.Series) -> List[Label]:
        """
        执行多目标 Label-Setting 算法
        
        Args:
            origin: 起点
            destination: 终点
            shipment: 货物信息
            
        Returns:
            帕累托标签列表
        """
        # 初始化
        labels: Dict[str, List[Label]] = {node: [] for node in self.graph.nodes}
        
        # 起点标签
        initial_label = Label(
            node=origin,
            cost=0,
            time_h=0,
            co2=0,
            reliability=1.0,
            path=[origin]
        )
        labels[origin] = [initial_label]
        
        # 优先队列
        pq = [(0, id(initial_label), initial_label)]
        
        # 已处理标签集合
        processed = set()
        
        max_iterations = 10000  # 防止无限循环
        iterations = 0
        
        while pq and iterations < max_iterations:
            iterations += 1
            
            _, _, current_label = heapq.heappop(pq)
            current_node = current_label.node
            
            # 检查是否已处理
            label_id = (current_node, current_label.cost, current_label.time_h, current_label.co2)
            if label_id in processed:
                continue
            processed.add(label_id)
            
            # 如果已到达目的地，继续（可能有更好的解）
            if current_node == destination:
                continue
            
            # 扩展到所有邻居
            for neighbor in self.graph.successors(current_node):
                edge_data = self.graph[current_node][neighbor]
                
                # 计算新标签
                new_cost = current_label.cost + edge_data.get('cost_cny', 0)
                new_time = current_label.time_h + edge_data.get('duration_h', 0)
                new_co2 = current_label.co2 + edge_data.get('co2_kg', 0)
                new_reliability = current_label.reliability * edge_data.get('reliability', 1.0)
                new_path = current_label.path + [neighbor]
                
                # 检查约束
                if len(new_path) > 10:  # 最大段数
                    continue
                
                new_label = Label(
                    node=neighbor,
                    cost=new_cost,
                    time_h=new_time,
                    co2=new_co2,
                    reliability=new_reliability,
                    path=new_path,
                    parent=current_label
                )
                
                # 支配性检查
                is_dominated = False
                dominated_labels = []
                
                for existing_label in labels[neighbor]:
                    if existing_label.dominates(new_label):
                        is_dominated = True
                        break
                    if new_label.dominates(existing_label):
                        dominated_labels.append(existing_label)
                
                if not is_dominated:
                    # 移除被支配的标签
                    labels[neighbor] = [l for l in labels[neighbor] if l not in dominated_labels]
                    labels[neighbor].append(new_label)
                    
                    # 添加到优先队列
                    priority = new_cost + new_time * 10  # 简单的优先级计算
                    heapq.heappush(pq, (priority, id(new_label), new_label))
        
        # 返回目的地的帕累托标签
        return labels.get(destination, [])
    
    def _build_route_from_label(self, label: Label, shipment: pd.Series) -> Optional[Dict]:
        """从标签构建完整路径信息"""
        path = label.path
        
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
            
            # 构建 leg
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
                'reliability': edge_data.get('reliability', 1.0)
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
            'is_pareto_optimal': True,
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
    # 测试多目标求解器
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
    solver = MultiObjectiveLabelSettingSolver(graph, data)
    
    routes = solver.solve(test_shipment, max_pareto=5)
    
    print(f"\n=== Pareto Solutions ===")
    for route in routes:
        print(f"\nPareto Rank {route.get('pareto_rank', '?')}, Weighted Rank {route['rank']}:")
        print(f"  Feasible: {route['feasible']}")
        print(f"  Cost: {route['total_cost_cny']:.2f} CNY")
        print(f"  Time: {route['total_time_h']:.2f} h")
        print(f"  CO2: {route['total_co2_kg']:.2f} kg")
        print(f"  Score: {route['weighted_score']:.4f}")
        print(f"  Path: {' → '.join(route['path_nodes'])}")
