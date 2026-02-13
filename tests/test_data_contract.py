"""
数据契约测试 - 验证数据加载和网络构建
"""

import pytest
import sys
from pathlib import Path

# 添加路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from src.io.loaders import DataLoader, load_data
from src.graph.build_network import build_network, TimeExpandedNetwork


class TestDataLoader:
    """数据加载器测试"""
    
    @pytest.fixture
    def data_dir(self):
        return Path(__file__).parent.parent / 'data'
    
    @pytest.fixture
    def loader(self, data_dir):
        return DataLoader(str(data_dir))
    
    def test_load_nodes(self, loader):
        """测试节点数据加载"""
        nodes = loader.load_nodes()
        
        # 检查必需列
        assert 'node_id' in nodes.columns
        assert 'node_name' in nodes.columns
        assert 'node_type' in nodes.columns
        assert 'lat' in nodes.columns
        assert 'lon' in nodes.columns
        
        # 检查数据不为空
        assert len(nodes) > 0
        
        # 检查 node_id 唯一性
        assert nodes['node_id'].is_unique
        
        # 检查坐标范围
        assert nodes['lat'].between(-90, 90).all()
        assert nodes['lon'].between(-180, 180).all()
    
    def test_load_edges(self, loader):
        """测试边数据加载"""
        edges = loader.load_edges()
        
        # 检查必需列
        assert 'edge_id' in edges.columns
        assert 'from_node_id' in edges.columns
        assert 'to_node_id' in edges.columns
        assert 'mode' in edges.columns
        assert 'distance_km' in edges.columns
        
        # 检查数据不为空
        assert len(edges) > 0
        
        # 检查 edge_id 唯一性
        assert edges['edge_id'].is_unique
        
        # 检查模式值
        valid_modes = {'SEA', 'RAIL', 'ROAD', 'AIR'}
        assert edges['mode'].isin(valid_modes).all()
        
        # 检查距离为正
        assert (edges['distance_km'] > 0).all()
    
    def test_load_timetables(self, loader):
        """测试时刻表数据加载"""
        timetables = loader.load_timetables()
        
        if not timetables.empty:
            # 检查必需列
            assert 'timetable_id' in timetables.columns
            assert 'edge_id' in timetables.columns
            assert 'depart_time' in timetables.columns
            assert 'arrive_time' in timetables.columns
            
            # 检查 timetable_id 唯一性
            assert timetables['timetable_id'].is_unique
            
            # 检查到达时间在出发时间之后
            assert (timetables['arrive_time'] > timetables['depart_time']).all()
    
    def test_load_transshipment_rules(self, loader):
        """测试换装规则数据加载"""
        rules = loader.load_transshipment_rules()
        
        if not rules.empty:
            # 检查必需列
            assert 'rule_id' in rules.columns
            assert 'node_id' in rules.columns
            assert 'from_mode' in rules.columns
            assert 'to_mode' in rules.columns
            
            # 检查 rule_id 唯一性
            assert rules['rule_id'].is_unique
            
            # 检查 min_dwell <= max_dwell
            assert (rules['min_dwell_h'] <= rules['max_dwell_h']).all()
    
    def test_load_all(self, loader):
        """测试加载所有数据"""
        data = loader.load_all()
        
        # 检查返回的键
        assert 'nodes' in data
        assert 'edges' in data
        assert 'timetables' in data
        assert 'transshipment_rules' in data
        assert 'disruption_events' in data
        assert 'kpi_config' in data
        assert 'explanations' in data
        
        # 检查节点和边不为空
        assert len(data['nodes']) > 0
        assert len(data['edges']) > 0
    
    def test_foreign_key_integrity(self, loader):
        """测试外键完整性"""
        data = loader.load_all()
        
        node_ids = set(data['nodes']['node_id'])
        
        # 检查边的节点引用
        assert data['edges']['from_node_id'].isin(node_ids).all(), "Invalid from_node_id in edges"
        assert data['edges']['to_node_id'].isin(node_ids).all(), "Invalid to_node_id in edges"
        
        # 检查时刻表的边引用
        if not data['timetables'].empty:
            edge_ids = set(data['edges']['edge_id'])
            assert data['timetables']['edge_id'].isin(edge_ids).all(), "Invalid edge_id in timetables"


class TestNetworkBuilder:
    """网络构建器测试"""
    
    @pytest.fixture
    def data(self):
        data_dir = Path(__file__).parent.parent / 'data'
        return load_data(str(data_dir))
    
    def test_build_network(self, data):
        """测试网络构建"""
        graph = build_network(data)
        
        # 检查图不为空
        assert graph.number_of_nodes() > 0
        assert graph.number_of_edges() > 0
    
    def test_network_connectivity(self, data):
        """测试网络连通性"""
        graph = build_network(data)
        
        # 检查主要节点存在
        expected_nodes = ['BUSAN_PORT', 'SH_YS_PORT', 'CD_ZB_WAREHOUSE']
        for node in expected_nodes:
            assert node in graph.nodes, f"Expected node {node} not in graph"
    
    def test_edge_attributes(self, data):
        """测试边属性"""
        graph = build_network(data)
        
        for u, v, edge_data in graph.edges(data=True):
            # 检查必需属性
            assert 'mode' in edge_data or 'arc_type' in edge_data
            
            # 检查成本非负
            if 'cost_cny' in edge_data:
                assert edge_data['cost_cny'] >= 0
            
            # 检查时间非负
            if 'duration_h' in edge_data:
                assert edge_data['duration_h'] >= 0
    
    def test_path_exists(self, data):
        """测试路径存在性"""
        import networkx as nx
        
        graph = build_network(data)
        
        # 检查从 BUSAN_PORT 到 CD_ZB_WAREHOUSE 是否存在路径
        origin = 'BUSAN_PORT'
        destination = 'CD_ZB_WAREHOUSE'
        
        if origin in graph.nodes and destination in graph.nodes:
            has_path = nx.has_path(graph, origin, destination)
            assert has_path, f"No path from {origin} to {destination}"


class TestKPIConfig:
    """KPI 配置测试"""
    
    @pytest.fixture
    def data(self):
        data_dir = Path(__file__).parent.parent / 'data'
        return load_data(str(data_dir))
    
    def test_objective_weights(self, data):
        """测试目标权重配置"""
        kpi_config = data['kpi_config']
        
        assert 'objective_weights' in kpi_config
        
        weights = kpi_config['objective_weights']
        
        # 检查权重存在
        assert 'cost' in weights
        assert 'transit_time' in weights
        assert 'co2' in weights
        
        # 检查权重范围
        for key, value in weights.items():
            assert 0 <= value <= 1, f"Weight {key} out of range: {value}"
    
    def test_mode_policy(self, data):
        """测试模式策略配置"""
        kpi_config = data['kpi_config']
        
        assert 'mode_policy' in kpi_config
        
        policy = kpi_config['mode_policy']
        
        # 检查所有模式都有策略
        expected_modes = ['SEA', 'RAIL', 'ROAD', 'AIR']
        for mode in expected_modes:
            assert mode in policy, f"Mode {mode} missing from policy"


class TestDisruptionEvents:
    """异常事件测试"""
    
    @pytest.fixture
    def data(self):
        data_dir = Path(__file__).parent.parent / 'data'
        return load_data(str(data_dir))
    
    def test_events_structure(self, data):
        """测试事件结构"""
        events = data['disruption_events']
        
        for event in events:
            # 检查必需字段
            assert 'event_id' in event
            assert 'event_type' in event
            assert 'start_time' in event
            assert 'end_time' in event
            
            # 检查时间顺序
            assert event['end_time'] > event['start_time']
    
    def test_events_references(self, data):
        """测试事件引用"""
        events = data['disruption_events']
        edge_ids = set(data['edges']['edge_id'])
        node_ids = set(data['nodes']['node_id'])
        
        for event in events:
            # 检查受影响的边
            affected_edges = event.get('affected_edge_ids', [])
            for edge_id in affected_edges:
                assert edge_id in edge_ids, f"Invalid edge_id {edge_id} in event {event['event_id']}"
            
            # 检查受影响的节点
            affected_nodes = event.get('affected_node_ids', [])
            for node_id in affected_nodes:
                assert node_id in node_ids, f"Invalid node_id {node_id} in event {event['event_id']}"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
