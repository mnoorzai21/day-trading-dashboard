import { useState } from 'react'
import type { SizingResult } from '../lib/sizing'
import { formatMoney, formatPrice, parseAmount, sizePosition } from '../lib/sizing'
import './PositionSize.css'

const RISK_KEY = 'sizing:risk'
const MAX_KEY = 'sizing:max'
const DEFAULT_RISK = '50'

function load(key: string, fallback: string): string {
  try {
    return localStorage.getItem(key) ?? fallback
  } catch {
    return fallback
  }
}

function save(key: string, value: string) {
  try {
    localStorage.setItem(key, value)
  } catch {
    // storage blocked: the value lasts for this visit only
  }
}

/** One trade being planned. entry null = follow the live price. */
interface Trade {
  symbol: string
  entry: string | null
  stop: string
}

interface PositionSizeProps {
  symbol: string // the chart's symbol
  last?: string | null // its live price
}

/** Shares to buy so a loss at the stop stays within your risk, with 2R and 3R targets. */
export function PositionSize({ symbol, last }: PositionSizeProps) {
  const [risk, setRisk] = useState(() => load(RISK_KEY, DEFAULT_RISK))
  const [max, setMax] = useState(() => load(MAX_KEY, ''))
  const [trade, setTrade] = useState<Trade>({ symbol, entry: null, stop: '' })
  // A new chart symbol starts a new trade: the entry follows its price, no stop yet
  const current: Trade = trade.symbol === symbol ? trade : { symbol, entry: null, stop: '' }
  const entry = current.entry ?? last ?? ''

  const result = sizePosition({
    risk: parseAmount(risk),
    entry: parseAmount(entry),
    stop: parseAmount(current.stop),
    maxPosition: parseAmount(max),
  })

  return (
    <div className="sizing">
      <div className="sizing-inputs">
        <Field
          label="Risk $"
          value={risk}
          onChange={(value) => {
            setRisk(value)
            save(RISK_KEY, value)
          }}
        />
        <Field
          label="Entry"
          value={entry}
          onChange={(value) => setTrade({ ...current, entry: value })}
        />
        {current.entry !== null && last && (
          <button
            type="button"
            className="sizing-reset"
            title="Follow the live price again"
            onClick={() => setTrade({ ...current, entry: null })}
          >
            Last
          </button>
        )}
        <Field
          label="Stop"
          value={current.stop}
          onChange={(value) => setTrade({ ...current, stop: value })}
        />
        <Field
          label="Max $"
          value={max}
          placeholder="none"
          onChange={(value) => {
            setMax(value)
            save(MAX_KEY, value)
          }}
        />
      </div>
      <Result result={result} />
    </div>
  )
}

function Field({
  label,
  value,
  placeholder,
  onChange,
}: {
  label: string
  value: string
  placeholder?: string
  onChange: (value: string) => void
}) {
  return (
    <label className="sizing-field">
      <span>{label}</span>
      <input
        type="text"
        inputMode="decimal"
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  )
}

function Result({ result }: { result: SizingResult }) {
  if (!result.ok) return <p className="sizing-note">{result.reason}</p>
  return (
    <p className="sizing-result">
      <strong>{result.shares.toLocaleString('en-US')} sh</strong>
      <span title="What the position costs">{formatMoney(result.cost)}</span>
      <span title="What you lose if the stop is hit">risk {formatMoney(result.actualRisk)}</span>
      <span className="sizing-target" title="Gain = 2× risk">
        2R {formatPrice(result.target2R)}
      </span>
      <span className="sizing-target" title="Gain = 3× risk">
        3R {formatPrice(result.target3R)}
      </span>
      {result.cappedByMax && <span className="sizing-capped">capped by Max $</span>}
    </p>
  )
}
