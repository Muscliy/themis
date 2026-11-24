const BASE = '/api/v1'

export interface ApiResponse<T> {
  code: number
  message: string
  data: T | null
}

export async function request<T>(path: string, init?: RequestInit): Promise<ApiResponse<T>> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    // 尽量把后端的 detail 透出，避免页面只显示「HTTP 500」
    let detail = ''
    try {
      const body = (await res.clone().json()) as { detail?: string; message?: string }
      detail = body?.detail ?? body?.message ?? ''
    } catch {
      /* 非 JSON 响应 */
    }
    throw new Error(detail || `HTTP ${res.status}`)
  }
  return (await res.json()) as ApiResponse<T>
}

function qs(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== '') search.set(k, String(v))
  })
  const s = search.toString()
  return s ? `?${s}` : ''
}

// ---- 类型 ----
export interface HealthInfo {
  status: string
  version: string
  run_mode?: string
}

export interface DefectType {
  code: string
  name: string
}

export interface ScenarioMeta {
  name: string
  defects: DefectType[]
}

export type DeviceKind = 'aoi' | 'infer'

export interface DeviceItem {
  id: number
  device_id: string
  kind: string
  kind_label: string
  name: string
  host: string
  port: number
  version: string
  /** 线体（客户端配置文件上报，如 L1）；空串表示没配 */
  line: string
  /** 设备描述（品牌 / 型号等，客户端配置文件上报） */
  description: string
  online: boolean
  status: string
  /** 手动注册：不依赖心跳，默认常在线 */
  manual: boolean
  /** 人工强制离线（维护中），优先级高于心跳 */
  offline_forced: boolean
  needs_heartbeat: boolean
  registered_at: string
  last_heartbeat_at: string
}

export interface DeviceList {
  items: DeviceItem[]
  total: number
  online: number
  offline_after: number
}

export interface RecordItem {
  id: number
  board_serial: string
  panel_id: string
  scenario: string
  station_id: string
  line: string
  defect_type: string
  defect_name: string
  part_ref: string
  detected_at: string
  status: string
  // 扩展元数据
  part_no?: string
  offset_x?: number
  offset_y?: number
  distance?: number
  angle?: number
  barcode?: string
  ng_name?: string
  extra?: Record<string, unknown>
}

export interface RoiItem {
  id: number
  record_id: number
  x: number
  y: number
  w: number
  h: number
  defect_type: string
}

export interface InferenceResultItem {
  id: number
  record_id: number
  model_version: string
  category: string
  category_name: string
  confidence: number
  bbox: number[]
  is_defect: boolean
  inferred_at: string
}

export interface InferenceJob {
  id: number
  scenario: string
  record_ids: number[]
  status: string
  model_version: string
  created_at: string
  finished_at: string | null
  total: number
  overkill_count: number
}

export interface RecordList {
  items: RecordItem[]
  total: number
  page: number
  page_size: number
}

export interface DashboardStats {
  total_records: number
  today_ng: number
  scenario: { pre_reflow: number; post_reflow: number }
  top_defects: { name: string; count: number }[]
  overkill_rate: number
  pending: number
  jobs: number
}

export interface DefectItem {
  scenario: string
  scenario_name: string
  code: string
  name: string
  count: number
}

export interface TrendItem {
  date: string
  count: number
}

export interface Overkill {
  total: number
  overkill_count: number
  overkill_rate: number
  miss_rate: number
}

export interface ModelMetrics {
  precision: number
  recall: number
  map: number
  samples: number
}

export interface ReviewRecord {
  id: number
  board_serial: string
  panel_id: string
  scenario: string
  station_id: string
  line: string
  defect_type: string
  defect_name: string
  part_ref: string
  detected_at: string
  review_status: string
  ai_category: string
  ai_confidence: number
  ai_is_defect: boolean
  review_label: string
  review_category: string
  reviewed_at: string
}

export interface ReviewStats {
  total: number
  pending: number
  submitted: number
  auto_reviewed: number
  pending_review: number
  reviewed: number
  auto_rate: number
  handled: number
}

export interface DatasetItem {
  id: number
  name: string
  kind: string
  scenario: string
  sample_count: number
  description: string
  created_at: string
}

export interface TrainingParams {
  epochs: number
  batch_size: number
  learning_rate: number
  optimizer: string
  model_arch: string
  augmentation: boolean
}

export interface TrainingJobItem {
  id: number
  dataset_id: number | null
  dataset_name: string
  scenario: string
  dataset_size: number
  training_mode: string
  params: Partial<TrainingParams> & Record<string, unknown>
  status: string
  metrics: Record<string, number>
  model_version_id: number | null
  model_version: string
  created_at: string
  finished_at: string | null
}

export interface ModelVersionItem {
  id: number
  scenario: string
  version: string
  name: string
  metrics: Record<string, number>
  status: string
  is_active: boolean
  training_mode: string
  params: Partial<TrainingParams> & Record<string, unknown>
  source_job_id: number | null
  deployed_to: string
  deployed_at: string | null
  test_deployed_to: string
  test_deployed_at: string | null
  created_at: string
  has_history: boolean
}

export interface TrainingStats {
  jobs: number
  running: number
  versions: number
  active_versions: number
  deployed: number
  test_deployed: number
}

export interface EpochPoint {
  epoch: number
  acc_train: number
  acc_val: number
  loss_train: number
  loss_val: number
  lr: number
}

export interface TrainingHistory {
  id: number
  version: string
  scenario: string
  name: string
  metrics: Record<string, number>
  status: string
  history: {
    epochs?: EpochPoint[]
    classes?: string[]
    confusion_matrix?: number[][]
  }
}

export interface TrainingProgress {
  status: string
  epoch: number
  total: number
  epochs: EpochPoint[]
}

// ---- 系统设置 ----
export interface RunModeMeta {
  value: string
  label: string
  desc: string
  detail: string
}

export interface LoadPolicyMeta {
  value: string
  label: string
  desc: string
}

export interface SystemConfigData {
  version: number
  system: {
    run_mode: string
    load_policy: string
  }
  updated_at?: string | null
}

export interface SystemConfigSnapshot {
  config: SystemConfigData
  path: string
  exists: boolean
  updated_at: string | null
  modes: RunModeMeta[]
  policies: LoadPolicyMeta[]
  defaults: SystemConfigData
}

// ---- 负载管理 ----
export interface LoadAoiItem {
  device_id: string
  name: string
  online: boolean
  endpoint: string
  source: string
  degraded: boolean
  infer_device_id: string
  binding?: string
  note?: string
}

export interface LoadInferNode {
  device_id: string
  name: string
  endpoint: string
  version: string
  online: boolean
  last_heartbeat_at: string
  capacity: number
  load: number
  manual_count: number
  assigned: LoadAoiItem[]
}

export interface LoadBalanceState {
  policy: string
  policy_label: string
  capacity: number
  run_mode: string
  revision: number
  updated_at: string | null
  nodes: LoadInferNode[]
  unassigned: LoadAoiItem[]
  degraded: LoadAoiItem[]
  aoi_online: number
  infer_online: number
  infer_total: number
}

export interface BindingItem {
  aoi_device_id: string
  infer_device_id: string
  note: string
  assigned_at: string
  updated_at: string
}

// ---- API ----
export const api = {
  health: () => request<HealthInfo>('/health'),

  dashboardStats: () => request<DashboardStats>('/dashboard/stats'),

  recordsMeta: () => request<{ scenarios: Record<string, ScenarioMeta> }>('/records/meta'),

  listRecords: (params: Record<string, string | number | undefined>) =>
    request<RecordList>(`/records${qs(params)}`),

  getRecord: (id: number) =>
    request<{ record: RecordItem; rois: RoiItem[]; results: InferenceResultItem[] }>(
      `/records/${id}`,
    ),

  createJob: (payload: { scenario: string; record_ids?: number[] }) =>
    request<InferenceJob>('/inference/jobs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listJobs: () => request<{ items: InferenceJob[]; total: number }>('/inference/jobs'),

  defects: (scenario?: string) =>
    request<{ items: DefectItem[]; total: number }>(
      `/analytics/defects${scenario ? `?scenario=${scenario}` : ''}`,
    ),

  trend: (scenario?: string, days = 7) =>
    request<{ items: TrendItem[] }>(
      `/analytics/trend?days=${days}${scenario ? `&scenario=${scenario}` : ''}`,
    ),

  overkill: () => request<Overkill>('/analytics/overkill'),

  modelMetrics: () => request<ModelMetrics>('/analytics/model-metrics'),

  pushNg: (payload: { vendor: string; payload: Record<string, unknown> }) =>
    request<{ record_ids: number[]; count: number }>('/reviews/push', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  simulateReview: (count = 6) =>
    request<{ record_ids: number[]; count: number }>(`/reviews/simulate?count=${count}`, {
      method: 'POST',
    }),

  reviewStats: () => request<ReviewStats>('/reviews/stats'),

  reviewQueue: (scenario?: string, page = 1, pageSize = 50) =>
    request<{ items: ReviewRecord[]; total: number }>(
      `/reviews/queue?page=${page}&page_size=${pageSize}${scenario ? `&scenario=${scenario}` : ''}`,
    ),

  reviewDetail: (id: number) =>
    request<{ record: ReviewRecord; rois: RoiItem[] }>(`/reviews/${id}`),

  submitLabel: (id: number, label: string, category = '') =>
    request<ReviewRecord>(`/reviews/${id}/label`, {
      method: 'POST',
      body: JSON.stringify({ label, category }),
    }),

  trainingStats: () => request<TrainingStats>('/training/stats'),

  trainingParams: () => request<TrainingParams>('/training/params'),

  datasets: () => request<{ items: DatasetItem[]; total: number }>('/datasets'),

  uploadDataset: (payload: {
    name: string
    scenario: string
    sample_count: number
    description?: string
  }) =>
    request<DatasetItem>('/datasets', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  trainingJobs: (scenario?: string) =>
    request<{ items: TrainingJobItem[]; total: number }>(
      `/training/jobs${scenario ? `?scenario=${scenario}` : ''}`,
    ),

  createTrainingJob: (datasetId: number, params: Partial<TrainingParams>) =>
    request<TrainingJobItem>('/training/jobs', {
      method: 'POST',
      body: JSON.stringify({ dataset_id: datasetId, params }),
    }),

  jobProgress: (id: number) => request<TrainingProgress>(`/training/jobs/${id}/progress`),

  modelVersions: (scenario?: string) =>
    request<{ items: ModelVersionItem[]; total: number }>(
      `/training/versions${scenario ? `?scenario=${scenario}` : ''}`,
    ),

  versionsHistory: (ids: number[]) =>
    request<{ items: TrainingHistory[]; total: number }>(
      `/training/history?ids=${ids.join(',')}`,
    ),

  publishVersion: (id: number) =>
    request<ModelVersionItem>(`/training/versions/${id}/publish`, { method: 'POST' }),

  rollbackVersion: (id: number) =>
    request<ModelVersionItem>(`/training/versions/${id}/rollback`, { method: 'POST' }),

  deployTest: (id: number, node: string) =>
    request<ModelVersionItem>(`/training/versions/${id}/deploy-test`, {
      method: 'POST',
      body: JSON.stringify({ node }),
    }),

  deleteVersion: (id: number) => request<{ id: number }>(`/training/versions/${id}`, { method: 'DELETE' }),

  // ---- 设备管理 ----
  devices: (kind?: 'aoi' | 'infer') =>
    request<DeviceList>(`/devices${kind ? `?kind=${kind}` : ''}`),

  /** 手动注册设备（不依赖心跳，默认常在线） */
  manualRegister: (
    kind: DeviceKind,
    payload: { device_id: string; name?: string; host?: string; port?: number },
  ) =>
    request<DeviceItem>(`/devices/${kind}/manual`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  /** 人工切换在线/离线（离线 = 不参与负载分配） */
  setDevicePresence: (kind: DeviceKind, deviceId: string, online: boolean) =>
    request<DeviceItem>(`/devices/${kind}/${encodeURIComponent(deviceId)}/presence`, {
      method: 'PATCH',
      body: JSON.stringify({ online }),
    }),

  /** 删除设备记录 + 级联清负载分配（管理侧删除，不校验设备验证码） */
  unregisterDevice: (kind: DeviceKind, deviceId: string) =>
    request<{ device_id: string }>(`/devices/${kind}/${encodeURIComponent(deviceId)}`, {
      method: 'DELETE',
    }),

  // ---- 系统设置 ----
  systemConfig: () => request<SystemConfigSnapshot>('/system/config'),

  updateSystemConfig: (system: { run_mode?: string; load_policy?: string }) =>
    request<SystemConfigSnapshot>('/system/config', {
      method: 'PUT',
      body: JSON.stringify({ system }),
    }),

  // ---- 负载管理 ----
  loadBalance: () => request<LoadBalanceState>('/devices/load-balance'),

  bindings: () => request<BindingItem[]>('/devices/load-balance/bindings'),

  setBinding: (aoiDeviceId: string, inferDeviceId: string, note = '') =>
    request<BindingItem>(`/devices/load-balance/bindings/${aoiDeviceId}`, {
      method: 'PUT',
      body: JSON.stringify({ infer_device_id: inferDeviceId, note }),
    }),

  removeBinding: (aoiDeviceId: string) =>
    request<{ aoi_device_id: string }>(`/devices/load-balance/bindings/${aoiDeviceId}`, {
      method: 'DELETE',
    }),
}

export const scenarioLabel = (scenario: string): string =>
  scenario === 'pre_reflow' ? '炉前' : scenario === 'post_reflow' ? '炉后' : scenario

