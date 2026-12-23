// The app's keys (see backend/app/api/settings.py): which are set, and saving new ones.
// Values go in, never out: the backend only says whether each key is set.

export type KeyName =
  | 'schwab_app_key'
  | 'schwab_app_secret'
  | 'alpaca_api_key'
  | 'alpaca_api_secret'
  | 'massive_api_key'
  | 'sec_user_agent'

export interface KeysStatus {
  stored_in: 'credential_store' | 'env_file' // where saving goes (env_file = development, read-only)
  keys: Partial<Record<KeyName, boolean>>
}

function isKeysStatus(value: unknown): value is KeysStatus {
  if (typeof value !== 'object' || value === null) return false
  const status = value as Partial<KeysStatus>
  return (
    (status.stored_in === 'credential_store' || status.stored_in === 'env_file') &&
    typeof status.keys === 'object' &&
    status.keys !== null
  )
}

async function readStatus(response: Response): Promise<KeysStatus> {
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail =
      typeof body === 'object' && body !== null && 'detail' in body
        ? String((body as { detail: unknown }).detail)
        : `Request failed (${response.status})`
    throw new Error(detail)
  }
  if (!isKeysStatus(body)) throw new Error('Settings response has an unexpected shape')
  return body
}

export async function fetchKeys(signal?: AbortSignal): Promise<KeysStatus> {
  return readStatus(await fetch('/api/settings/keys', { signal }))
}

/** Saves the given keys to the credential store; returns which keys are set now. */
export async function saveKeys(values: Partial<Record<KeyName, string>>): Promise<KeysStatus> {
  const response = await fetch('/api/settings/keys', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ values }),
  })
  return readStatus(response)
}
