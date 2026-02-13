// API Client - 统一的API请求处理

import { notifications } from '@mantine/notifications';
import { ENDPOINTS } from './endpoints';
import type {
  PlanRequest,
  PlanResponse,
  ReplanRequest,
  ReplanResponse,
  Route,
  Shipment,
  Node,
  Edge,
  DisruptionEvent,
  HealthResponse,
} from '../types/contracts';

// 从环境变量获取基础URL，默认使用代理路径
const BASE_URL = import.meta.env.VITE_API_BASE_URL || '';
const TIMEOUT_MS = 15000; // 15秒超时

interface RequestConfig {
  timeout?: number;
  retries?: number;
  showError?: boolean;
}

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string = BASE_URL) {
    this.baseUrl = baseUrl;
  }

  /**
   * 通用请求方法
   */
  private async request<T>(
    endpoint: string,
    options: RequestInit = {},
    config: RequestConfig = {}
  ): Promise<T> {
    const { timeout = TIMEOUT_MS, retries = 1, showError = true } = config;
    const url = `${this.baseUrl}${endpoint}`;

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeout);

    try {
      const response = await fetch(url, {
        ...options,
        signal: controller.signal,
        headers: {
          'Content-Type': 'application/json',
          ...options.headers,
        },
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(
          `API Error (${response.status}): ${errorText || response.statusText}`
        );
      }

      const data = await response.json();
      return data as T;
    } catch (error: any) {
      clearTimeout(timeoutId);

      // 网络错误重试一次
      if (retries > 0 && error.name === 'TypeError') {
        console.warn(`Retrying request to ${endpoint}...`);
        return this.request<T>(endpoint, options, { ...config, retries: 0 });
      }

      if (showError) {
        const errorMessage =
          error.name === 'AbortError'
            ? `请求超时 (>${timeout / 1000}s)`
            : error.message || '网络请求失败';

        notifications.show({
          title: 'API 错误',
          message: errorMessage,
          color: 'red',
        });
      }

      throw error;
    }
  }

  /**
   * GET 请求
   */
  private async get<T>(endpoint: string, config?: RequestConfig): Promise<T> {
    return this.request<T>(endpoint, { method: 'GET' }, config);
  }

  /**
   * POST 请求
   */
  private async post<T>(
    endpoint: string,
    body: any,
    config?: RequestConfig
  ): Promise<T> {
    return this.request<T>(
      endpoint,
      {
        method: 'POST',
        body: JSON.stringify(body),
      },
      config
    );
  }

  // ============ 健康检查 ============
  async checkHealth(): Promise<HealthResponse> {
    return this.get<HealthResponse>(ENDPOINTS.HEALTH, { showError: false });
  }

  // ============ 路径规划 ============
  async plan(request: PlanRequest): Promise<Route[]> {
    const startTime = Date.now();
    const response = await this.post<PlanResponse>(ENDPOINTS.PLAN, request, {
      timeout: 30000, // 规划可能需要更长时间
    });

    // 兼容两种响应格式
    let routes: Route[];
    if (Array.isArray(response)) {
      routes = response;
    } else if ('routes' in response) {
      routes = response.routes;
    } else {
      throw new Error('Invalid plan response format');
    }

    // 添加前端测量的solve_time（如果后端没有提供）
    const elapsedSeconds = (Date.now() - startTime) / 1000;
    routes = routes.map((route) => ({
      ...route,
      solve_time_s: route.solve_time_s || elapsedSeconds,
    }));

    notifications.show({
      title: '路径规划完成',
      message: `找到 ${routes.length} 条候选路径`,
      color: 'green',
    });

    return routes;
  }

  // ============ 异常重规划 ============
  async replan(request: ReplanRequest): Promise<ReplanResponse> {
    const startTime = Date.now();
    const response = await this.post<ReplanResponse>(ENDPOINTS.REPLAN, request);

    // 兼容两种字段名
    const original = response.original || response.original_route;
    const updated = response.updated || response.new_route;

    if (!original || !updated) {
      throw new Error('Invalid replan response format');
    }

    notifications.show({
      title: '重规划完成',
      message: `事件: ${response.explanation.event_type}`,
      color: 'blue',
    });

    return {
      original,
      updated,
      original_route: original,
      new_route: updated,
      explanation: response.explanation,
    };
  }

  // ============ 货物管理 ============
  async listShipments(): Promise<Shipment[]> {
    return this.get<Shipment[]>(ENDPOINTS.SHIPMENTS);
  }

  async getShipment(id: string): Promise<Shipment> {
    return this.get<Shipment>(ENDPOINTS.SHIPMENT_BY_ID(id));
  }

  // ============ 节点/边 ============
  async listNodes(): Promise<Node[]> {
    return this.get<Node[]>(ENDPOINTS.NODES);
  }

  async listEdges(): Promise<Edge[]> {
    return this.get<Edge[]>(ENDPOINTS.EDGES);
  }

  // ============ 异常事件 ============
  async listEvents(): Promise<DisruptionEvent[]> {
    return this.get<DisruptionEvent[]>(ENDPOINTS.EVENTS);
  }

  // ============ 重新加载数据 ============
  async reload(): Promise<{ message: string }> {
    const result = await this.post<{ message: string }>(ENDPOINTS.RELOAD, {});
    notifications.show({
      title: '数据重载成功',
      message: result.message || '数据已重新加载',
      color: 'green',
    });
    return result;
  }
}

// 单例实例
export const apiClient = new ApiClient();

// 导出类以供测试
export { ApiClient };
