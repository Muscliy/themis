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
    throw new Error(`HTTP ${res.status}`)
  }
  return (await res.json()) as ApiResponse<T>
}

export interface HealthInfo {
  status: string
  version: string
}

export const api = {
  health: () => request<HealthInfo>('/health'),
}
