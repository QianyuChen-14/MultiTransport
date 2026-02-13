"""
网络构建模块 - 构建时间展开网络
"""

import networkx as nx
import pandas as pd
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
import warnings


class TimeExpandedNetwork:
    """时间展开网络构建器"""
    
    def __init__(self, data: Dict):
        """
        初始化网络构建器
        
        Args:
            data: 包含所有数据的字典（来自 DataLoader）
        """
        self.nodes_df = data['nodes']
        self.edges_df = data['edges']
        self.timetables_df = data['timetables']
        self.transshipment_rules_df = data['transshipment_rules']
        self.kpi_config = data['kpi_config']
        
        self.graph = nx.DiGraph()
        self.node_mapping = {}  # 原始节点 -> 时间展开节点列表
        self.edge_attributes = {}  # 边属性字典
        
    def build(self, shipment: Optional[pd.Series] = None) -> nx.DiGraph:
        """
        构建时间展开网络
        
        Args:
            shipment: 可选的货物信息，用于应用特定约束
            
        Returns:
            时间展开网络图
        """
        print("Building time-expanded network...")
        
        # 1. 添加物理节点
        self._add_physical_nodes()
        
        # 2. 添加运输弧
        # 约定：时刻表用于 SEA/RAIL/AIR 等“离散班次”边；ROAD/换装等边可能没有时刻表。
        # 若仅添加时刻表弧，网络可能断连（例如缺少港区/海关/最后一公里 ROAD 边）。
        # 这里先添加“基于边”的弧保证连通性，再用时刻表弧覆盖对应 (u, v) 的边属性。
        # 注意：当前使用 DiGraph，同一对 (u, v) 只能保留最后一次 add_edge 的属性（MVP 设计取舍）。
        if not self.timetables_df.empty:
            self._add_edge_based_arcs(shipment)
            self._add_timetable_arcs(shipment)
        else:
            self._add_edge_based_arcs(shipment)
        
        # 3. 添加换装弧
        self._add_transshipment_arcs()
        
        print(f"✓ Network built: {self.graph.number_of_nodes()} nodes, {self.graph.number_of_edges()} edges")
        
        return self.graph
    
    def _add_physical_nodes(self):
        """添加物理节点到图中"""
        for _, node in self.nodes_df.iterrows():
            node_id = node['node_id']
            self.graph.add_node(
                node_id,
                node_type='physical',
                lat=node['lat'],
                lon=node['lon'],
                handling_capacity=node.get('handling_capacity_kg_per_day', 500000),
                handling_cost=node.get('handling_cost_cny_per_kg', 0.20),
                reliability=node.get('reliability_base', 0.92)
            )
    
    def _add_timetable_arcs(self, shipment: Optional[pd.Series] = None):
        """基于时刻表添加运输弧"""
        for _, tt in self.timetables_df.iterrows():
            if tt['status'] != 'ACTIVE':
                continue
            
            # 获取对应的边信息
            edge = self.edges_df[self.edges_df['edge_id'] == tt['edge_id']]
            if edge.empty:
                warnings.warn(f"Timetable {tt['timetable_id']} references non-existent edge {tt['edge_id']}")
                continue
            
            edge = edge.iloc[0]
            
            # 检查边是否激活
            if not edge.get('is_active', True):
                continue
            
            # 应用模式策略
            if shipment is not None:
                if not self._is_mode_allowed(edge['mode'], shipment):
                    continue
            
            # 计算成本、时间、碳排
            weight_kg = shipment['weight_kg'] if shipment is not None else 1000
            
            cost = (edge['cost_fixed_cny'] + edge['cost_per_kg_cny'] * weight_kg) * tt.get('price_multiplier', 1.0)
            duration_h = (tt['arrive_time'] - tt['depart_time']).total_seconds() / 3600
            co2 = edge['co2_kg_per_ton_km'] * (weight_kg / 1000) * edge['distance_km']
            
            # 添加边
            arc_id = f"arc_{tt['timetable_id']}"
            self.graph.add_edge(
                edge['from_node_id'],
                edge['to_node_id'],
                arc_id=arc_id,
                arc_type='transport',
                edge_id=edge['edge_id'],
                timetable_id=tt['timetable_id'],
                mode=edge['mode'],
                service_code=tt.get('service_code', ''),
                carrier=tt.get('carrier_name', ''),
                depart_time=tt['depart_time'],
                arrive_time=tt['arrive_time'],
                cutoff_time=tt.get('cutoff_time', tt['depart_time'] - timedelta(hours=6)),
                duration_h=duration_h,
                distance_km=edge['distance_km'],
                cost_cny=cost,
                co2_kg=co2,
                capacity_kg=tt.get('capacity_kg', 100000),
                reliability=edge.get('reliability_edge', 0.85),
                constraints_applied=['C02', 'C03']  # 时刻表截止、容量
            )
            
            self.edge_attributes[arc_id] = {
                'cost': cost,
                'time': duration_h,
                'co2': co2,
                'reliability': edge.get('reliability_edge', 0.85)
            }
    
    def _add_edge_based_arcs(self, shipment: Optional[pd.Series] = None):
        """基于边（无时刻表）添加运输弧"""
        for _, edge in self.edges_df.iterrows():
            # 检查边是否激活
            if not edge.get('is_active', True):
                continue
            
            # 应用模式策略
            if shipment is not None:
                if not self._is_mode_allowed(edge['mode'], shipment):
                    continue
            
            # 计算成本、时间、碳排
            weight_kg = shipment['weight_kg'] if shipment is not None else 1000
            
            cost = edge['cost_fixed_cny'] + edge['cost_per_kg_cny'] * weight_kg
            duration_h = edge['planned_duration_h']
            co2 = edge['co2_kg_per_ton_km'] * (weight_kg / 1000) * edge['distance_km']
            
            # 添加边
            arc_id = f"arc_{edge['edge_id']}"
            self.graph.add_edge(
                edge['from_node_id'],
                edge['to_node_id'],
                arc_id=arc_id,
                arc_type='transport',
                edge_id=edge['edge_id'],
                mode=edge['mode'],
                duration_h=duration_h,
                distance_km=edge['distance_km'],
                cost_cny=cost,
                co2_kg=co2,
                capacity_kg=edge.get('capacity_kg_per_departure', 100000),
                reliability=edge.get('reliability_edge', 0.85),
                constraints_applied=['C08']  # 边激活状态
            )
            
            self.edge_attributes[arc_id] = {
                'cost': cost,
                'time': duration_h,
                'co2': co2,
                'reliability': edge.get('reliability_edge', 0.85)
            }
    
    def _add_transshipment_arcs(self):
        """添加换装弧"""
        if self.transshipment_rules_df.empty:
            return
        
        for _, rule in self.transshipment_rules_df.iterrows():
            node_id = rule['node_id']
            
            # 查找所有进入该节点的边（from_mode）
            incoming_edges = [
                (u, v, data) for u, v, data in self.graph.edges(data=True)
                if v == node_id and data.get('mode') == rule['from_mode']
            ]
            
            # 查找所有离开该节点的边（to_mode）
            outgoing_edges = [
                (u, v, data) for u, v, data in self.graph.edges(data=True)
                if u == node_id and data.get('mode') == rule['to_mode']
            ]
            
            # 为每对可行的换装添加虚拟弧（在实际路径搜索中处理）
            # 这里我们在节点属性中记录换装规则
            if node_id in self.graph.nodes:
                if 'transshipment_rules' not in self.graph.nodes[node_id]:
                    self.graph.nodes[node_id]['transshipment_rules'] = []
                
                self.graph.nodes[node_id]['transshipment_rules'].append({
                    'rule_id': rule['rule_id'],
                    'from_mode': rule['from_mode'],
                    'to_mode': rule['to_mode'],
                    'min_dwell_h': rule.get('min_dwell_h', 4.0),
                    'max_dwell_h': rule.get('max_dwell_h', 24.0),
                    'handling_cost_cny': rule.get('handling_cost_cny', 500),
                    'handling_co2_kg': rule.get('handling_co2_kg', 15),
                    'requires_customs': rule.get('requires_customs_flag', False),
                    'customs_time_mean_h': rule.get('customs_time_mean_h', 0),
                    'constraints_applied': ['C05', 'C06']  # min/max dwell
                })
    
    def _is_mode_allowed(self, mode: str, shipment: pd.Series) -> bool:
        """
        检查模式是否允许用于该货物
        
        Args:
            mode: 运输模式
            shipment: 货物信息
            
        Returns:
            是否允许
        """
        mode_policy = self.kpi_config.get('mode_policy', {})
        
        if mode not in mode_policy:
            return True
        
        policy = mode_policy[mode]
        
        # 检查模式是否启用
        if not policy.get('enabled', True):
            return False
        
        # 特殊处理 AIR 模式
        if mode == 'AIR':
            default_allowed = policy.get('default_allowed', False)
            
            # 检查是否有覆盖权限
            if shipment.get('air_allowed_override', False):
                return True
            
            # 检查优先级
            allow_if = policy.get('allow_if', {})
            priority_threshold = allow_if.get('priority_level_gte', 3)
            if shipment.get('priority_level', 1) >= priority_threshold:
                return True
            
            return default_allowed
        
        return policy.get('default_allowed', True)
    
    def get_shortest_path_cost(self, source: str, target: str, weight: str = 'cost_cny') -> Tuple[float, List]:
        """
        获取最短路径（基于指定权重）
        
        Args:
            source: 起点
            target: 终点
            weight: 权重字段名
            
        Returns:
            (路径成本, 路径节点列表)
        """
        try:
            path = nx.shortest_path(self.graph, source, target, weight=weight)
            cost = nx.shortest_path_length(self.graph, source, target, weight=weight)
            return cost, path
        except nx.NetworkXNoPath:
            return float('inf'), []
    
    def get_all_simple_paths(self, source: str, target: str, cutoff: int = 6) -> List[List]:
        """
        获取所有简单路径
        
        Args:
            source: 起点
            target: 终点
            cutoff: 最大路径长度
            
        Returns:
            路径列表
        """
        try:
            paths = list(nx.all_simple_paths(self.graph, source, target, cutoff=cutoff))
            return paths
        except nx.NetworkXNoPath:
            return []
    
    def compute_path_metrics(self, path: List[str]) -> Dict:
        """
        计算路径的各项指标
        
        Args:
            path: 节点路径
            
        Returns:
            指标字典
        """
        if len(path) < 2:
            return {
                'cost_cny': 0,
                'time_h': 0,
                'co2_kg': 0,
                'reliability': 1.0,
                'distance_km': 0,
                'num_legs': 0
            }
        
        total_cost = 0
        total_time = 0
        total_co2 = 0
        total_reliability = 1.0
        total_distance = 0
        num_legs = 0
        
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            
            if self.graph.has_edge(u, v):
                edge_data = self.graph[u][v]
                
                total_cost += edge_data.get('cost_cny', 0)
                total_time += edge_data.get('duration_h', 0)
                total_co2 += edge_data.get('co2_kg', 0)
                total_reliability *= edge_data.get('reliability', 1.0)
                total_distance += edge_data.get('distance_km', 0)
                num_legs += 1
        
        return {
            'cost_cny': total_cost,
            'time_h': total_time,
            'co2_kg': total_co2,
            'reliability': total_reliability,
            'distance_km': total_distance,
            'num_legs': num_legs
        }


def build_network(data: Dict, shipment: Optional[pd.Series] = None) -> nx.DiGraph:
    """
    便捷函数：构建时间展开网络
    
    Args:
        data: 数据字典
        shipment: 可选的货物信息
        
    Returns:
        网络图
    """
    builder = TimeExpandedNetwork(data)
    return builder.build(shipment)


if __name__ == '__main__':
    # 测试网络构建
    import sys
    sys.path.insert(0, '..')
    from src.io.loaders import load_data
    
    data = load_data('../../data')
    graph = build_network(data)
    
    print(f"\n=== Network Summary ===")
    print(f"Nodes: {graph.number_of_nodes()}")
    print(f"Edges: {graph.number_of_edges()}")
    print(f"Density: {nx.density(graph):.4f}")
    
    # 测试连通性
    if graph.number_of_nodes() > 0:
        nodes = list(graph.nodes())
        if len(nodes) >= 2:
            source, target = nodes[0], nodes[-1]
            try:
                path = nx.shortest_path(graph, source, target, weight='cost_cny')
                print(f"\nShortest path from {source} to {target}:")
                print(f"  Path: {' -> '.join(path)}")
            except nx.NetworkXNoPath:
                print(f"\nNo path found from {source} to {target}")
