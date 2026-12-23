import { useEffect, useState, type FormEvent } from 'react'
import { fetchKeys, saveKeys, type KeyName, type KeysStatus } from '../api/settings'
import './SettingsDialog.css'

const FIELDS: { name: KeyName; label: string; secret: boolean }[] = [
  { name: 'schwab_app_key', label: 'Schwab app key', secret: true },
  { name: 'schwab_app_secret', label: 'Schwab app secret', secret: true },
  { name: 'alpaca_api_key', label: 'Alpaca key (news)', secret: true },
  { name: 'alpaca_api_secret', label: 'Alpaca secret', secret: true },
  { name: 'massive_api_key', label: 'Massive key (floats)', secret: true },
  { name: 'sec_user_agent', label: 'SEC contact (your name and email)', secret: false },
]

type Values = Partial<Record<KeyName, string>>

/** The app's keys: which are saved, and a form to add or replace them. Values never come back. */
export function SettingsDialog({ onClose }: { onClose: () => void }) {
  const [status, setStatus] = useState<KeysStatus | null>(null)
  const [values, setValues] = useState<Values>({})
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetchKeys(controller.signal)
      .then(setStatus)
      .catch((problem: unknown) => {
        if (controller.signal.aborted) return
        setError(problem instanceof Error ? problem.message : 'Could not load the settings')
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [onClose])

  const editable = status?.stored_in === 'credential_store'
  // Only what was typed: an empty field leaves its saved key alone
  const changes = Object.fromEntries(
    Object.entries(values).filter(([, value]) => (value ?? '').trim() !== ''),
  ) as Values
  const hasChanges = Object.keys(changes).length > 0

  async function save(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setMessage(null)
    setError(null)
    try {
      setStatus(await saveKeys(changes))
      setValues({})
      setMessage('Saved. New Schwab keys: click Renew to sign in. Other keys: restart the app.')
    } catch (problem: unknown) {
      setError(problem instanceof Error ? problem.message : 'Could not save the keys')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="settings-backdrop">
      <div
        className="settings-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-title"
      >
        <div className="settings-head">
          <h2 id="settings-title">Settings</h2>
          <button
            type="button"
            className="settings-close"
            aria-label="Close settings"
            onClick={onClose}
          >
            ✕
          </button>
        </div>

        {!status && !error && <p className="settings-note">Loading…</p>}

        {status && (
          <form onSubmit={(event) => void save(event)}>
            <p className="settings-note">
              {editable
                ? 'Keys are kept in this computer’s credential store (Windows Credential Manager / macOS Keychain). After saving, they’re never shown again.'
                : 'In development, keys come from the repo’s .env file. The desktop app saves them in the credential store instead.'}
            </p>
            {FIELDS.map(({ name, label, secret }) => {
              const isSet = status.keys[name] === true
              return (
                <label key={name} className="settings-field">
                  <span>
                    {label}
                    {isSet ? (
                      <em className="settings-saved">saved ✓</em>
                    ) : (
                      <em className="settings-missing">not set</em>
                    )}
                  </span>
                  <input
                    type={secret ? 'password' : 'text'}
                    autoComplete="off"
                    spellCheck={false}
                    disabled={!editable}
                    placeholder={isSet ? 'Type to replace' : ''}
                    value={values[name] ?? ''}
                    onChange={(event) =>
                      setValues((current) => ({ ...current, [name]: event.target.value }))
                    }
                  />
                </label>
              )
            })}
            {editable && (
              <button type="submit" className="settings-save" disabled={!hasChanges || saving}>
                {saving ? 'Saving…' : 'Save'}
              </button>
            )}
          </form>
        )}

        {message && <p className="settings-message">{message}</p>}
        {error && (
          <p className="settings-error" role="alert">
            {error}
          </p>
        )}
      </div>
    </div>
  )
}
