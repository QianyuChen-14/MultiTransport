"""
FastAPI 服务器 - 提供 REST API 接口
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, List, Optional
import pandas as pd
from pathlib import Path
import sys
import uvicorn

# 添加路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from io.loaders import load_data
from graph.build_network import build_network
from solver.baseline_dijkstra import BaselineDijkstraSolver
from solver.multiobjective_labelsetting import MultiObjectiveLabelSettingSolver
from solver.milp_capacity import MILPCapacitySolver
from disruption.apply_events import DisruptionManager


# 创建 FastAPI 应用
app = FastAPI(
    title="多式联运路径规划 API",
    description="多式联运路径规划与方案推荐系统 API (MVP/Pro)",
    version="1.0.0"
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局数据缓存
_data_cache: Optional[Dict] = None
_data_dir: str = "data"


# ============== Pydantic 模型 ==============

class WeightsModel(BaseModel):
    cost: float = Field(default=0.45, ge=0, le=1)
    transit_time: float = Field(default=0.35, ge=0, le=1)
    co2: float = Field(default=0.15, ge=0, le=1)
    reliability: float = Field(default=0.05, ge=0, le=1)


class PlanRequest(BaseModel):
    shipment_id: str
    origin_node_id: str
    destination_node_id: str
    weight_kg: float = Field(gt=0)
    ready_time: Optional[str] = None
    due_time: Optional[str] = None
    priority_level: int = Field(default=2, ge=1, le=3)
    battery_flag: bool = False
    air_allowed_override: bool = False
    max_budget_cny: Optional[float] = None
    max_co2_kg: Optional[float] = None
    weights: Optional[WeightsModel] = None
    n_candidates: int = Field(default=5, ge=1, le=20)
    solver: str = Field(default="dijkstra")  # dijkstra, labelsetting, milp


class ReplanRequest(BaseModel):
    shipment_id: str
    event_id: str
    weights: Optional[WeightsModel] = None


class RouteResponse(BaseModel):
    shipment_id: str
    rank: int
    feasible: bool
    on_time: bool
    total_cost_cny: float
    total_time_h: float
    total_co2_kg: float
    weighted_score: float
    path_nodes: List[str]
    num_legs: int
    num_transfers: int


class ShipmentResponse(BaseModel):
    shipment_id: str
    origin_node_id: str
    destination_node_id: str
    weight_kg: float
    ready_time: Optional[str]
    due_time: Optional[str]
    priority_level: int
    battery_flag: bool


# ============== 工具函数 ==============

def get_data() -> Dict:
    """获取或加载数据"""
    global _data_cache
    if _data_cache is None:
        _data_cache = load_data(_data_dir)
    return _data_cache


def reload_data():
    """重新加载数据"""
    global _data_cache
    _data_cache = load_data(_data_dir)
    return _data_cache


def create_shipment_series(request: PlanRequest) -> pd.Series:
    """从请求创建 shipment Series"""
    return pd.Series({
        'shipment_id': request.shipment_id,
        'origin_node_id': request.origin_node_id,
        'destination_node_id': request.destination_node_id,
        'weight_kg': request.weight_kg,
        'ready_time': pd.Timestamp(request.ready_time) if request.ready_time else pd.Timestamp('2026-02-01T00:00:00+08:00'),
        'due_time': pd.Timestamp(request.due_time) if request.due_time else pd.Timestamp('2026-02-28T23:59:59+08:00'),
        'priority_level': request.priority_level,
        'battery_flag': request.battery_flag,
        'air_allowed_override': request.air_allowed_override,
        'max_budget_cny': request.max_budget_cny or 999999,
        'max_co2_kg': request.max_co2_kg or 999999
    })


def get_weights_dict(weights: Optional[WeightsModel]) -> Dict[str, float]:
    """获取权重字典"""
    if weights is None:
        return {'cost': 0.45, 'transit_time': 0.35, 'co2': 0.15, 'reliability': 0.05}
    return {
        'cost': weights.cost,
        'transit_time': weights.transit_time,
        'co2': weights.co2,
        'reliability': weights.reliability
    }


# ============== API 端点 ==============

@app.get("/")
async def root():
    """根端点"""
    return {
        "message": "多式联运路径规划 API",
        "version": "1.0.0",
        "endpoints": ["/plan", "/replan", "/shipments/{id}", "/nodes", "/edges", "/events"]
    }


@app.get("/health")
async def health():
    """健康检查"""
    return {"status": "ok"}


@app.post("/plan", response_model=List[dict])
async def plan_route(request: PlanRequest):
    """
    路径规划接口
    
    生成从起点到终点的候选路径
    """
    try:
        data = get_data()
        shipment = create_shipment_series(request)
        weights = get_weights_dict(request.weights)
        
        # 构建网络
        graph = build_network(data, shipment)
        
        # 选择求解器
        if request.solver == "labelsetting":
            solver = MultiObjectiveLabelSettingSolver(graph, data, weights)
            routes = solver.solve(shipment, max_pareto=request.n_candidates)
        elif request.solver == "milp":
            solver = MILPCapacitySolver(graph, data, weights)
            routes = solver.solve(shipment)
        else:  # 默认 dijkstra
            solver = BaselineDijkstraSolver(graph, data, weights)
            routes = solver.solve(shipment, n_candidates=request.n_candidates)
        
        return routes
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/replan", response_model=dict)
async def replan_route(request: ReplanRequest):
    """
    重规划接口
    
    应用异常事件后重新规划路径
    """
    try:
        data = get_data()
        
        # 查找货物
        shipments_df = data['shipments']
        if shipments_df.empty or request.shipment_id not in shipments_df['shipment_id'].values:
            raise HTTPException(status_code=404, detail=f"Shipment {request.shipment_id} not found")
        
        shipment = shipments_df[shipments_df['shipment_id'] == request.shipment_id].iloc[0]
        weights = get_weights_dict(request.weights)
        
        # 原始规划
        graph_original = build_network(data, shipment)
        solver_original = BaselineDijkstraSolver(graph_original, data, weights)
        routes_original = solver_original.solve(shipment, n_candidates=1)
        
        # 应用异常事件
        manager = DisruptionManager(data)
        graph_updated, data_updated, changes = manager.apply_event(request.event_id, graph_original, data)
        
        # 重新规划
        solver_updated = BaselineDijkstraSolver(graph_updated, data_updated, weights)
        routes_updated = solver_updated.solve(shipment, n_candidates=1)
        
        # 生成解释
        original_route = routes_original[0] if routes_original else {}
        new_route = routes_updated[0] if routes_updated else {}
        
        event = [e for e in data['disruption_events'] if e['event_id'] == request.event_id]
        event = event[0] if event else {}
        
        explanation = manager.generate_replan_explanation(original_route, new_route, event, changes)
        
        return {
            "original_route": original_route,
            "new_route": new_route,
            "changes_applied": changes,
            "explanation": explanation
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/shipments/{shipment_id}", response_model=dict)
async def get_shipment(shipment_id: str):
    """
    获取货物信息
    """
    try:
        data = get_data()
        shipments_df = data['shipments']
        
        if shipments_df.empty:
            raise HTTPException(status_code=404, detail="No shipments found")
        
        shipment = shipments_df[shipments_df['shipment_id'] == shipment_id]
        
        if shipment.empty:
            raise HTTPException(status_code=404, detail=f"Shipment {shipment_id} not found")
        
        return shipment.iloc[0].to_dict()
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/shipments", response_model=List[dict])
async def list_shipments():
    """
    列出所有货物
    """
    try:
        data = get_data()
        shipments_df = data['shipments']
        
        if shipments_df.empty:
            return []
        
        return shipments_df.to_dict(orient='records')
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/nodes", response_model=List[dict])
async def list_nodes():
    """
    列出所有节点
    """
    try:
        data = get_data()
        return data['nodes'].to_dict(orient='records')
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/edges", response_model=List[dict])
async def list_edges():
    """
    列出所有边
    """
    try:
        data = get_data()
        return data['edges'].to_dict(orient='records')
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/events", response_model=List[dict])
async def list_events():
    """
    列出所有异常事件
    """
    try:
        data = get_data()
        # 转换时间戳为字符串
        events = []
        for event in data['disruption_events']:
            event_copy = event.copy()
            if 'start_time' in event_copy and hasattr(event_copy['start_time'], 'isoformat'):
                event_copy['start_time'] = event_copy['start_time'].isoformat()
            if 'end_time' in event_copy and hasattr(event_copy['end_time'], 'isoformat'):
                event_copy['end_time'] = event_copy['end_time'].isoformat()
            events.append(event_copy)
        return events
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/reload")
async def reload():
    """
    重新加载数据
    """
    try:
        reload_data()
        return {"status": "ok", "message": "Data reloaded successfully"}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============== 启动服务器 ==============

def start_server(host: str = "0.0.0.0", port: int = 8000, data_dir: str = "data"):
    """启动 API 服务器"""
    global _data_dir
    _data_dir = data_dir
    
    print(f"Starting API server on {host}:{port}")
    print(f"Data directory: {data_dir}")
    print(f"API docs: http://{host}:{port}/docs")
    
    uvicorn.run(app, host=host, port=port)


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='多式联运路径规划 API 服务器')
    parser.add_argument('--host', type=str, default='0.0.0.0', help='服务器主机')
    parser.add_argument('--port', type=int, default=8000, help='服务器端口')
    parser.add_argument('--data_dir', type=str, default='../../data', help='数据目录')
    
    args = parser.parse_args()
    
    start_server(args.host, args.port, args.data_dir)
