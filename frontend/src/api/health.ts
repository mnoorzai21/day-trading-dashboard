// Shapes of the backend's GET /health response (see backend/app/api/routes.py)

export interface SchwabLoginStatus {
  logged_in: boolean
  expires_at: string | null // ISO time in UTC
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  version: string
  database: 'ok' | 'error'
  schwab: SchwabLoginStatus
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch('/health', { signal })
  if (!response.ok) {
    throw new Error(`Health check failed with HTTP ${response.status}`)
  }
  return (await response.json()) as HealthResponse
}
