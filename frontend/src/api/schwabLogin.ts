// The backend's Schwab login from the app: start one, and see how it's going.

export type LoginState = 'idle' | 'waiting' | 'done' | 'error'

export interface LoginStatus {
  state: LoginState // waiting = the browser is open on Schwab's login page
  error: string | null
}

const STATES: readonly string[] = ['idle', 'waiting', 'done', 'error']

function isLoginStatus(value: unknown): value is LoginStatus {
  if (typeof value !== 'object' || value === null) return false
  const state = (value as Partial<LoginStatus>).state
  return typeof state === 'string' && STATES.includes(state)
}

async function call(method: 'GET' | 'POST'): Promise<LoginStatus> {
  const response = await fetch('/api/schwab/login', { method })
  if (!response.ok) throw new Error(`Schwab login request failed (${response.status})`)
  const body: unknown = await response.json()
  if (!isLoginStatus(body)) throw new Error('Schwab login response has an unexpected shape')
  return body
}

/** Opens Schwab's login page in the browser (a second call while one waits does nothing). */
export function startSchwabLogin(): Promise<LoginStatus> {
  return call('POST')
}

export function fetchSchwabLogin(): Promise<LoginStatus> {
  return call('GET')
}
