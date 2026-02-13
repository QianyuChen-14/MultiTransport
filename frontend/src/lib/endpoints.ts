// API 端点路径常量

export const ENDPOINTS = {
  ROOT: '/',
  HEALTH: '/health',
  PLAN: '/plan',
  REPLAN: '/replan',
  SHIPMENTS: '/shipments',
  SHIPMENT_BY_ID: (id: string) => `/shipments/${id}`,
  NODES: '/nodes',
  EDGES: '/edges',
  EVENTS: '/events',
  RELOAD: '/reload',
} as const;

export type EndpointKey = keyof typeof ENDPOINTS;
