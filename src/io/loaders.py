"""
数据加载模块 - 加载并验证多式联运数据
所有数据均为 AI_GENERATED_DEMO
"""

import pandas as pd
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import warnings


class DataLoader:
    """多式联运数据加载器"""
    
    def __init__(self, data_dir: str):
        """
        初始化数据加载器
        
        Args:
            data_dir: 数据目录路径
        """
        self.data_dir = Path(data_dir)
        self.explanations = []  # 记录所有兼容性处理和假设
        
    def load_all(self) -> Dict:
        """
        加载所有数据文件
        
        Returns:
            包含所有数据的字典
        """
        print(f"Loading data from {self.data_dir}...")
        
        data = {
            'nodes': self.load_nodes(),
            'edges': self.load_edges(),
            'timetables': self.load_timetables(),
            'transshipment_rules': self.load_transshipment_rules(),
            'shipments': self.load_shipments(),
            'disruption_events': self.load_disruption_events(),
            'kpi_config': self.load_kpi_config(),
            'explanations': self.explanations
        }
        
        # 数据验证
        self._validate_data(data)
        
        print(f"✓ Data loaded successfully. {len(self.explanations)} compatibility notes.")
        return data
    
    def load_nodes(self) -> pd.DataFrame:
        """加载节点数据"""
        file_path = self.data_dir / 'nodes.csv'
        
        if not file_path.exists():
            raise FileNotFoundError(f"nodes.csv not found in {self.data_dir}")
        
        df = pd.read_csv(file_path)
        
        # 必需字段检查
        required_cols = ['node_id', 'node_name', 'node_type', 'lat', 'lon']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns in nodes.csv: {missing_cols}")
        
        # 缺省值处理
        if 'handling_capacity_kg_per_day' not in df.columns:
            df['handling_capacity_kg_per_day'] = 500000
            self.explanations.append("nodes.handling_capacity_kg_per_day: 缺失，默认 500000 kg/day")
        
        if 'handling_cost_cny_per_kg' not in df.columns:
            df['handling_cost_cny_per_kg'] = 0.20
            self.explanations.append("nodes.handling_cost_cny_per_kg: 缺失，默认 0.20 CNY/kg")
        
        if 'handling_time_mean_h' not in df.columns:
            df['handling_time_mean_h'] = 4.0
            self.explanations.append("nodes.handling_time_mean_h: 缺失，默认 4.0 h")
        
        if 'handling_time_std_h' not in df.columns:
            df['handling_time_std_h'] = 1.5
            self.explanations.append("nodes.handling_time_std_h: 缺失，默认 1.5 h")
        
        if 'reliability_base' not in df.columns:
            df['reliability_base'] = 0.92
            self.explanations.append("nodes.reliability_base: 缺失，默认 0.92")
        
        if 'timezone' not in df.columns:
            df['timezone'] = 'Asia/Shanghai'
            self.explanations.append("nodes.timezone: 缺失，默认 Asia/Shanghai")
        
        # 数据类型转换
        df['lat'] = pd.to_numeric(df['lat'], errors='coerce')
        df['lon'] = pd.to_numeric(df['lon'], errors='coerce')
        df['handling_capacity_kg_per_day'] = pd.to_numeric(df['handling_capacity_kg_per_day'], errors='coerce')
        df['reliability_base'] = pd.to_numeric(df['reliability_base'], errors='coerce')
        
        # 数据验证
        if df['lat'].isna().any() or df['lon'].isna().any():
            warnings.warn("Some nodes have invalid lat/lon coordinates")
        
        if (df['reliability_base'] < 0).any() or (df['reliability_base'] > 1).any():
            warnings.warn("Some nodes have reliability_base outside [0,1]")
        
        return df
    
    def load_edges(self) -> pd.DataFrame:
        """加载边数据"""
        file_path = self.data_dir / 'edges.csv'
        
        if not file_path.exists():
            raise FileNotFoundError(f"edges.csv not found in {self.data_dir}")
        
        df = pd.read_csv(file_path)
        
        # 必需字段检查
        required_cols = ['edge_id', 'from_node_id', 'to_node_id', 'mode', 'distance_km']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns in edges.csv: {missing_cols}")
        
        # 缺省值处理
        if 'planned_duration_h' not in df.columns:
            if 'speed_kmph_assumed' in df.columns:
                df['planned_duration_h'] = df['distance_km'] / df['speed_kmph_assumed']
                self.explanations.append("edges.planned_duration_h: 从 distance/speed 计算")
            else:
                df['planned_duration_h'] = df['distance_km'] / 50  # 默认 50 km/h
                self.explanations.append("edges.planned_duration_h: 缺失，假设平均速度 50 km/h")
        
        if 'cost_fixed_cny' not in df.columns:
            df['cost_fixed_cny'] = 500
            self.explanations.append("edges.cost_fixed_cny: 缺失，默认 500 CNY")
        
        if 'cost_per_kg_cny' not in df.columns:
            df['cost_per_kg_cny'] = 1.5
            self.explanations.append("edges.cost_per_kg_cny: 缺失，默认 1.5 CNY/kg")
        
        if 'co2_kg_per_ton_km' not in df.columns:
            # 根据模式设置默认碳排系数
            mode_co2 = {'SEA': 0.015, 'RAIL': 0.030, 'ROAD': 0.120, 'AIR': 0.600}
            df['co2_kg_per_ton_km'] = df['mode'].map(mode_co2).fillna(0.100)
            self.explanations.append("edges.co2_kg_per_ton_km: 缺失，使用模式默认值")
        
        if 'capacity_kg_per_departure' not in df.columns:
            mode_capacity = {'SEA': 450000, 'RAIL': 180000, 'ROAD': 16000, 'AIR': 40000}
            df['capacity_kg_per_departure'] = df['mode'].map(mode_capacity).fillna(50000)
            self.explanations.append("edges.capacity_kg_per_departure: 缺失，使用模式默认值")
        
        if 'reliability_edge' not in df.columns:
            mode_reliability = {'SEA': 0.86, 'RAIL': 0.90, 'ROAD': 0.88, 'AIR': 0.92}
            df['reliability_edge'] = df['mode'].map(mode_reliability).fillna(0.85)
            self.explanations.append("edges.reliability_edge: 缺失，使用模式默认值")
        
        if 'is_active' not in df.columns:
            df['is_active'] = True
            self.explanations.append("edges.is_active: 缺失，默认 True")
        
        if 'air_restriction_flag' not in df.columns:
            df['air_restriction_flag'] = df['mode'] == 'AIR'
            self.explanations.append("edges.air_restriction_flag: 缺失，AIR 模式默认 True")
        
        # 数据类型转换
        df['distance_km'] = pd.to_numeric(df['distance_km'], errors='coerce')
        df['planned_duration_h'] = pd.to_numeric(df['planned_duration_h'], errors='coerce')
        df['cost_fixed_cny'] = pd.to_numeric(df['cost_fixed_cny'], errors='coerce')
        df['cost_per_kg_cny'] = pd.to_numeric(df['cost_per_kg_cny'], errors='coerce')
        df['is_active'] = df['is_active'].astype(bool)
        
        return df
    
    def load_timetables(self) -> pd.DataFrame:
        """加载时刻表数据"""
        file_path = self.data_dir / 'timetables.csv'
        
        if not file_path.exists():
            warnings.warn(f"timetables.csv not found, will use edge-based routing only")
            return pd.DataFrame()
        
        df = pd.read_csv(file_path)
        
        # 必需字段检查
        required_cols = ['timetable_id', 'edge_id', 'depart_time', 'arrive_time']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            warnings.warn(f"Missing required columns in timetables.csv: {missing_cols}")
            return pd.DataFrame()
        
        # 时间字段解析
        df['depart_time'] = pd.to_datetime(df['depart_time'], errors='coerce')
        df['arrive_time'] = pd.to_datetime(df['arrive_time'], errors='coerce')
        
        if 'cutoff_time' in df.columns:
            df['cutoff_time'] = pd.to_datetime(df['cutoff_time'], errors='coerce')
        else:
            # 默认截止时间为出发前 6 小时
            df['cutoff_time'] = df['depart_time'] - pd.Timedelta(hours=6)
            self.explanations.append("timetables.cutoff_time: 缺失，默认为 depart_time - 6h")
        
        # 缺省值处理
        if 'capacity_kg' not in df.columns:
            df['capacity_kg'] = 100000
            self.explanations.append("timetables.capacity_kg: 缺失，默认 100000 kg")
        
        if 'price_multiplier' not in df.columns:
            df['price_multiplier'] = 1.0
            self.explanations.append("timetables.price_multiplier: 缺失，默认 1.0")
        
        if 'status' not in df.columns:
            df['status'] = 'ACTIVE'
            self.explanations.append("timetables.status: 缺失，默认 ACTIVE")
        
        # 数据验证
        invalid_times = df['arrive_time'] <= df['depart_time']
        if invalid_times.any():
            warnings.warn(f"{invalid_times.sum()} timetables have arrive_time <= depart_time")
        
        return df
    
    def load_transshipment_rules(self) -> pd.DataFrame:
        """加载换装规则数据"""
        file_path = self.data_dir / 'transshipment_rules.csv'
        
        if not file_path.exists():
            warnings.warn(f"transshipment_rules.csv not found, will use default rules")
            return pd.DataFrame()
        
        df = pd.read_csv(file_path)
        
        # 必需字段检查
        required_cols = ['rule_id', 'node_id', 'from_mode', 'to_mode']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            warnings.warn(f"Missing required columns in transshipment_rules.csv: {missing_cols}")
            return pd.DataFrame()
        
        # 缺省值处理
        if 'min_dwell_h' not in df.columns:
            df['min_dwell_h'] = 4.0
            self.explanations.append("transshipment_rules.min_dwell_h: 缺失，默认 4.0 h")
        
        if 'max_dwell_h' not in df.columns:
            df['max_dwell_h'] = 24.0
            self.explanations.append("transshipment_rules.max_dwell_h: 缺失，默认 24.0 h")
        
        if 'handling_cost_cny' not in df.columns:
            df['handling_cost_cny'] = 500
            self.explanations.append("transshipment_rules.handling_cost_cny: 缺失，默认 500 CNY")
        
        if 'handling_co2_kg' not in df.columns:
            df['handling_co2_kg'] = 15
            self.explanations.append("transshipment_rules.handling_co2_kg: 缺失，默认 15 kg")
        
        if 'requires_customs_flag' not in df.columns:
            df['requires_customs_flag'] = False
            self.explanations.append("transshipment_rules.requires_customs_flag: 缺失，默认 False")
        
        if 'customs_time_mean_h' not in df.columns:
            df['customs_time_mean_h'] = 0.0
            self.explanations.append("transshipment_rules.customs_time_mean_h: 缺失，默认 0.0 h")
        
        if 'customs_time_std_h' not in df.columns:
            df['customs_time_std_h'] = 0.0
            self.explanations.append("transshipment_rules.customs_time_std_h: 缺失，默认 0.0 h")
        
        # 数据类型转换
        df['min_dwell_h'] = pd.to_numeric(df['min_dwell_h'], errors='coerce')
        df['max_dwell_h'] = pd.to_numeric(df['max_dwell_h'], errors='coerce')
        df['requires_customs_flag'] = df['requires_customs_flag'].astype(bool)
        
        return df
    
    def load_shipments(self) -> pd.DataFrame:
        """加载货物数据"""
        file_path = self.data_dir / 'shipments.csv'
        
        if not file_path.exists():
            warnings.warn(f"shipments.csv not found in {self.data_dir}")
            return pd.DataFrame()
        
        df = pd.read_csv(file_path)
        
        # 必需字段检查
        required_cols = ['shipment_id', 'origin_node_id', 'destination_node_id', 'weight_kg']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns in shipments.csv: {missing_cols}")
        
        # 时间字段解析
        if 'ready_time' in df.columns:
            df['ready_time'] = pd.to_datetime(df['ready_time'], errors='coerce')
        else:
            df['ready_time'] = pd.Timestamp('2026-02-01T00:00:00+08:00')
            self.explanations.append("shipments.ready_time: 缺失，默认 2026-02-01")
        
        if 'due_time' in df.columns:
            df['due_time'] = pd.to_datetime(df['due_time'], errors='coerce')
        else:
            df['due_time'] = df['ready_time'] + pd.Timedelta(days=14)
            self.explanations.append("shipments.due_time: 缺失，默认 ready_time + 14 天")
        
        # 缺省值处理
        if 'battery_flag' not in df.columns:
            df['battery_flag'] = False
            self.explanations.append("shipments.battery_flag: 缺失，默认 False")
        
        if 'priority_level' not in df.columns:
            df['priority_level'] = 2
            self.explanations.append("shipments.priority_level: 缺失，默认 2")
        
        if 'air_allowed_override' not in df.columns:
            df['air_allowed_override'] = False
            self.explanations.append("shipments.air_allowed_override: 缺失，默认 False")
        
        if 'max_budget_cny' not in df.columns:
            df['max_budget_cny'] = 999999
            self.explanations.append("shipments.max_budget_cny: 缺失，默认 999999 CNY（无限制）")
        
        if 'max_co2_kg' not in df.columns:
            df['max_co2_kg'] = 999999
            self.explanations.append("shipments.max_co2_kg: 缺失，默认 999999 kg（无限制）")
        
        # 数据类型转换
        df['weight_kg'] = pd.to_numeric(df['weight_kg'], errors='coerce')
        df['battery_flag'] = df['battery_flag'].astype(bool)
        df['air_allowed_override'] = df['air_allowed_override'].astype(bool)
        df['priority_level'] = pd.to_numeric(df['priority_level'], errors='coerce').fillna(2).astype(int)
        
        return df
    
    def load_disruption_events(self) -> List[Dict]:
        """加载异常事件数据"""
        file_path = self.data_dir / 'disruption_events.json'
        
        if not file_path.exists():
            warnings.warn(f"disruption_events.json not found, no disruptions will be applied")
            return []
        
        with open(file_path, 'r', encoding='utf-8') as f:
            events = json.load(f)
        
        # 时间字段解析
        for event in events:
            if 'start_time' in event:
                event['start_time'] = pd.to_datetime(event['start_time'])
            if 'end_time' in event:
                event['end_time'] = pd.to_datetime(event['end_time'])
            
            # 缺省值处理
            if 'delay_mean_h' not in event:
                event['delay_mean_h'] = 0
            if 'delay_std_h' not in event:
                event['delay_std_h'] = 0
            if 'capacity_reduction_pct' not in event:
                event['capacity_reduction_pct'] = 0
            if 'cost_multiplier' not in event:
                event['cost_multiplier'] = 1.0
            if 'mode_ban' not in event:
                event['mode_ban'] = []
            if 'affected_edge_ids' not in event:
                event['affected_edge_ids'] = []
            if 'affected_node_ids' not in event:
                event['affected_node_ids'] = []
        
        return events
    
    def load_kpi_config(self) -> Dict:
        """加载 KPI 配置"""
        file_path = self.data_dir / 'kpi_config.json'
        
        if not file_path.exists():
            warnings.warn(f"kpi_config.json not found, using default config")
            return self._default_kpi_config()
        
        with open(file_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # 缺省值处理
        if 'objective_weights' not in config:
            config['objective_weights'] = {
                'cost': 0.45,
                'transit_time': 0.35,
                'co2': 0.15,
                'reliability': 0.05
            }
            self.explanations.append("kpi_config.objective_weights: 缺失，使用默认权重")
        
        if 'hard_constraints' not in config:
            config['hard_constraints'] = {'max_legs': 6, 'require_on_time_delivery': True}
            self.explanations.append("kpi_config.hard_constraints: 缺失，使用默认约束")
        
        if 'mode_policy' not in config:
            config['mode_policy'] = {
                'SEA': {'enabled': True, 'default_allowed': True},
                'RAIL': {'enabled': True, 'default_allowed': True},
                'ROAD': {'enabled': True, 'default_allowed': True},
                'AIR': {'enabled': True, 'default_allowed': False}
            }
            self.explanations.append("kpi_config.mode_policy: 缺失，使用默认策略")
        
        return config
    
    def _default_kpi_config(self) -> Dict:
        """返回默认 KPI 配置"""
        return {
            'config_id': 'DEFAULT',
            'objective_weights': {
                'cost': 0.45,
                'transit_time': 0.35,
                'co2': 0.15,
                'reliability': 0.05
            },
            'hard_constraints': {
                'max_legs': 6,
                'require_on_time_delivery': True
            },
            'mode_policy': {
                'SEA': {'enabled': True, 'default_allowed': True},
                'RAIL': {'enabled': True, 'default_allowed': True},
                'ROAD': {'enabled': True, 'default_allowed': True},
                'AIR': {'enabled': True, 'default_allowed': False}
            },
            'scoring': {
                'normalization': {
                    'cost_ref_cny': 180000,
                    'time_ref_h': 160,
                    'co2_ref_kg': 10000
                }
            }
        }
    
    def _validate_data(self, data: Dict):
        """验证数据完整性和一致性"""
        nodes = data['nodes']
        edges = data['edges']
        timetables = data['timetables']
        shipments = data['shipments']
        
        # 验证边的节点引用
        node_ids = set(nodes['node_id'])
        invalid_from = ~edges['from_node_id'].isin(node_ids)
        invalid_to = ~edges['to_node_id'].isin(node_ids)
        
        if invalid_from.any():
            warnings.warn(f"{invalid_from.sum()} edges have invalid from_node_id")
        if invalid_to.any():
            warnings.warn(f"{invalid_to.sum()} edges have invalid to_node_id")
        
        # 验证时刻表的边引用
        if not timetables.empty:
            edge_ids = set(edges['edge_id'])
            invalid_edge = ~timetables['edge_id'].isin(edge_ids)
            if invalid_edge.any():
                warnings.warn(f"{invalid_edge.sum()} timetables reference non-existent edges")
        
        # 验证货物的节点引用
        if not shipments.empty:
            invalid_origin = ~shipments['origin_node_id'].isin(node_ids)
            invalid_dest = ~shipments['destination_node_id'].isin(node_ids)
            
            if invalid_origin.any():
                warnings.warn(f"{invalid_origin.sum()} shipments have invalid origin_node_id")
            if invalid_dest.any():
                warnings.warn(f"{invalid_dest.sum()} shipments have invalid destination_node_id")
        
        print(f"✓ Data validation completed")


def load_data(data_dir: str) -> Dict:
    """
    便捷函数：加载所有数据
    
    Args:
        data_dir: 数据目录路径
        
    Returns:
        包含所有数据的字典
    """
    loader = DataLoader(data_dir)
    return loader.load_all()


if __name__ == '__main__':
    # 测试数据加载
    import sys
    
    if len(sys.argv) > 1:
        data_dir = sys.argv[1]
    else:
        data_dir = 'data'
    
    data = load_data(data_dir)
    
    print("\n=== Data Summary ===")
    print(f"Nodes: {len(data['nodes'])}")
    print(f"Edges: {len(data['edges'])}")
    print(f"Timetables: {len(data['timetables'])}")
    print(f"Transshipment Rules: {len(data['transshipment_rules'])}")
    print(f"Shipments: {len(data['shipments'])}")
    print(f"Disruption Events: {len(data['disruption_events'])}")
    print(f"\n=== Compatibility Notes ({len(data['explanations'])}) ===")
    for note in data['explanations'][:10]:  # 显示前 10 条
        print(f"  - {note}")
    if len(data['explanations']) > 10:
        print(f"  ... and {len(data['explanations']) - 10} more")
