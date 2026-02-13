"""
异常事件处理模块 - 应用异常事件到网络
"""

import networkx as nx
import pandas as pd
from typing import Dict, List, Optional
from datetime import datetime
import copy


class DisruptionManager:
    """异常事件管理器"""
    
    def __init__(self, data: Dict):
        """
        初始化异常事件管理器
        
        Args:
            data: 数据字典
        """
        self.events = data['disruption_events']
        self.original_edges_df = data['edges'].copy()
        self.original_nodes_df = data['nodes'].copy()
        
    def apply_event(self, event_id: str, graph: nx.DiGraph, data: Dict) -> Tuple[nx.DiGraph, Dict, List[str]]:
        """
        应用指定的异常事件到网络
        
        Args:
            event_id: 事件 ID
            graph: 网络图
            data: 数据字典
            
        Returns:
            (更新后的图, 更新后的数据, 变化说明列表)
        """
        # 查找事件
        event = None
        for e in self.events:
            if e['event_id'] == event_id:
                event = e
                break
        
        if event is None:
            raise ValueError(f"Event {event_id} not found")
        
        print(f"\nApplying disruption event: {event_id} ({event.get('event_type', 'UNKNOWN')})")
        print(f"  Period: {event.get('start_time')} to {event.get('end_time')}")
        print(f"  Severity: {event.get('severity', 0)}")
        
        changes = []
        
        # 复制图和数据
        new_graph = graph.copy()
        new_data = copy.deepcopy(data)
        
        # 1. 应用边的影响
        affected_edges = event.get('affected_edge_ids', [])
        if affected_edges:
            changes.extend(self._apply_edge_disruptions(
                new_graph, new_data, affected_edges, event
            ))
        
        # 2. 应用节点的影响
        affected_nodes = event.get('affected_node_ids', [])
        if affected_nodes:
            changes.extend(self._apply_node_disruptions(
                new_graph, new_data, affected_nodes, event
            ))
        
        # 3. 应用模式禁运
        mode_ban = event.get('mode_ban', [])
        if mode_ban:
            changes.extend(self._apply_mode_ban(
                new_graph, new_data, mode_ban, event
            ))
        
        print(f"  ✓ Applied {len(changes)} changes")
        
        return new_graph, new_data, changes
    
    def _apply_edge_disruptions(self, graph: nx.DiGraph, data: Dict, 
                                 edge_ids: List[str], event: Dict) -> List[str]:
        """应用边的异常影响"""
        changes = []
        
        delay_h = event.get('delay_mean_h', 0)
        capacity_reduction = event.get('capacity_reduction_pct', 0)
        cost_multiplier = event.get('cost_multiplier', 1.0)
        
        for u, v, edge_data in graph.edges(data=True):
            edge_id = edge_data.get('edge_id', '')
            
            if edge_id in edge_ids:
                # 增加延误
                if delay_h > 0:
                    old_duration = edge_data.get('duration_h', 0)
                    edge_data['duration_h'] = old_duration + delay_h
                    changes.append(f"Edge {edge_id}: duration {old_duration:.1f}h → {edge_data['duration_h']:.1f}h")
                
                # 降低容量
                if capacity_reduction > 0:
                    old_capacity = edge_data.get('capacity_kg', 0)
                    edge_data['capacity_kg'] = old_capacity * (1 - capacity_reduction)
                    changes.append(f"Edge {edge_id}: capacity {old_capacity:.0f}kg → {edge_data['capacity_kg']:.0f}kg")
                
                # 增加成本
                if cost_multiplier > 1.0:
                    old_cost = edge_data.get('cost_cny', 0)
                    edge_data['cost_cny'] = old_cost * cost_multiplier
                    changes.append(f"Edge {edge_id}: cost {old_cost:.2f} → {edge_data['cost_cny']:.2f} CNY")
                
                # 标记受影响
                if 'disruption_events' not in edge_data:
                    edge_data['disruption_events'] = []
                edge_data['disruption_events'].append(event['event_id'])
        
        # 同时更新 data 中的 edges DataFrame
        for idx, row in data['edges'].iterrows():
            if row['edge_id'] in edge_ids:
                if delay_h > 0:
                    data['edges'].at[idx, 'planned_duration_h'] += delay_h
                if capacity_reduction > 0:
                    data['edges'].at[idx, 'capacity_kg_per_departure'] *= (1 - capacity_reduction)
                if cost_multiplier > 1.0:
                    data['edges'].at[idx, 'cost_fixed_cny'] *= cost_multiplier
                    data['edges'].at[idx, 'cost_per_kg_cny'] *= cost_multiplier
        
        return changes
    
    def _apply_node_disruptions(self, graph: nx.DiGraph, data: Dict,
                                 node_ids: List[str], event: Dict) -> List[str]:
        """应用节点的异常影响"""
        changes = []
        
        delay_h = event.get('delay_mean_h', 0)
        capacity_reduction = event.get('capacity_reduction_pct', 0)
        
        for node_id in node_ids:
            if node_id in graph.nodes:
                node_data = graph.nodes[node_id]
                
                # 降低处理能力
                if capacity_reduction > 0:
                    old_capacity = node_data.get('handling_capacity', 0)
                    node_data['handling_capacity'] = old_capacity * (1 - capacity_reduction)
                    changes.append(f"Node {node_id}: capacity {old_capacity:.0f} → {node_data['handling_capacity']:.0f} kg/day")
                
                # 标记受影响
                if 'disruption_events' not in node_data:
                    node_data['disruption_events'] = []
                node_data['disruption_events'].append(event['event_id'])
        
        return changes
    
    def _apply_mode_ban(self, graph: nx.DiGraph, data: Dict,
                        banned_modes: List[str], event: Dict) -> List[str]:
        """应用模式禁运"""
        changes = []
        
        edges_to_remove = []
        
        for u, v, edge_data in graph.edges(data=True):
            mode = edge_data.get('mode', '')
            
            if mode in banned_modes:
                edges_to_remove.append((u, v))
                edge_id = edge_data.get('edge_id', '')
                changes.append(f"Edge {edge_id} ({mode}): BANNED")
        
        # 移除被禁用的边
        for u, v in edges_to_remove:
            graph.remove_edge(u, v)
        
        # 更新 data 中的 edges DataFrame
        for idx, row in data['edges'].iterrows():
            if row['mode'] in banned_modes:
                data['edges'].at[idx, 'is_active'] = False
        
        return changes
    
    def get_active_events(self, current_time: datetime) -> List[Dict]:
        """
        获取指定时间点的活跃事件
        
        Args:
            current_time: 当前时间
            
        Returns:
            活跃事件列表
        """
        active = []
        
        for event in self.events:
            start = event.get('start_time')
            end = event.get('end_time')
            
            if start and end:
                if start <= current_time <= end:
                    active.append(event)
        
        return active
    
    def generate_replan_explanation(self, original_route: Dict, new_route: Dict,
                                     event: Dict, changes: List[str]) -> Dict:
        """
        生成重规划解释
        
        Args:
            original_route: 原始路径
            new_route: 新路径
            event: 触发事件
            changes: 变化列表
            
        Returns:
            解释字典
        """
        explanation = {
            'replan_reason': event['event_id'],
            'event_type': event.get('event_type', 'UNKNOWN'),
            'event_narrative': event.get('narrative', ''),
            'impact_summary': {
                'affected_edges': event.get('affected_edge_ids', []),
                'affected_nodes': event.get('affected_node_ids', []),
                'delay_added_h': event.get('delay_mean_h', 0),
                'capacity_reduction': event.get('capacity_reduction_pct', 0),
                'cost_multiplier': event.get('cost_multiplier', 1.0),
                'mode_ban': event.get('mode_ban', [])
            },
            'original_route_summary': {
                'cost_cny': original_route.get('total_cost_cny', 0),
                'time_h': original_route.get('total_time_h', 0),
                'co2_kg': original_route.get('total_co2_kg', 0),
                'path': ' → '.join(original_route.get('path_nodes', []))
            },
            'new_route_summary': {
                'cost_cny': new_route.get('total_cost_cny', 0),
                'time_h': new_route.get('total_time_h', 0),
                'co2_kg': new_route.get('total_co2_kg', 0),
                'path': ' → '.join(new_route.get('path_nodes', []))
            },
            'changes': []
        }
        
        # 计算变化
        delta_cost = new_route.get('total_cost_cny', 0) - original_route.get('total_cost_cny', 0)
        delta_time = new_route.get('total_time_h', 0) - original_route.get('total_time_h', 0)
        delta_co2 = new_route.get('total_co2_kg', 0) - original_route.get('total_co2_kg', 0)
        
        if abs(delta_cost) > 0.01:
            explanation['changes'].append({
                'type': 'cost_change',
                'delta_cny': round(delta_cost, 2),
                'pct': round(delta_cost / original_route.get('total_cost_cny', 1) * 100, 1)
            })
        
        if abs(delta_time) > 0.01:
            explanation['changes'].append({
                'type': 'time_change',
                'delta_h': round(delta_time, 2),
                'pct': round(delta_time / original_route.get('total_time_h', 1) * 100, 1)
            })
        
        if abs(delta_co2) > 0.01:
            explanation['changes'].append({
                'type': 'co2_change',
                'delta_kg': round(delta_co2, 2),
                'pct': round(delta_co2 / original_route.get('total_co2_kg', 1) * 100, 1)
            })
        
        # 路径变化
        if original_route.get('path_nodes') != new_route.get('path_nodes'):
            explanation['changes'].append({
                'type': 'reroute',
                'from': ' → '.join(original_route.get('path_nodes', [])),
                'to': ' → '.join(new_route.get('path_nodes', []))
            })
        
        return explanation


if __name__ == '__main__':
    # 测试异常事件处理
    import sys
    sys.path.append('..')
    from io.loaders import load_data
    from graph.build_network import build_network
    
    data = load_data('../../data')
    graph = build_network(data)
    
    manager = DisruptionManager(data)
    
    # 应用台风事件
    new_graph, new_data, changes = manager.apply_event('EV_TY_20260206', graph, data)
    
    print(f"\n=== Changes Applied ===")
    for change in changes:
        print(f"  - {change}")
