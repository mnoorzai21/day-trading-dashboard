// Times for the chart. lightweight-charts has no time zones: it treats every timestamp as UTC,
// so it starts a new day at UTC midnight. We hand it wall-clock times instead:
//   intraday bars: shifted by the viewer's UTC offset, so the chart's midnight is local midnight;
//   daily bars:    their New York trading date at 00:00, so each candle sits on the right day.
// The formatters then read those times as UTC, which prints the wall-clock time we put in.

import { TickMarkType, type Time, type UTCTimestamp } from 'lightweight-charts'
import type { Timeframe } from '../api/bars'
import { toEt } from './levels'

/** An ISO time from the API → the time the chart should draw it at. */
export function toChartTime(iso: string, timeframe: Timeframe): UTCTimestamp {
  if (timeframe === '1d') {
    return (Date.parse(`${toEt(iso).date}T00:00:00Z`) / 1000) as UTCTimestamp
  }
  const ms = Date.parse(iso)
  // The offset is taken at that moment, so daylight-saving changes are handled bar by bar.
  const offsetSeconds = -new Date(ms).getTimezoneOffset() * 60
  return (Math.floor(ms / 1000) + offsetSeconds) as UTCTimestamp
}

const UTC = { timeZone: 'UTC' } as const
const timeFormat = new Intl.DateTimeFormat(undefined, {
  ...UTC,
  hour: 'numeric',
  minute: '2-digit',
})
const dayFormat = new Intl.DateTimeFormat(undefined, { ...UTC, month: 'short', day: 'numeric' })
const yearFormat = new Intl.DateTimeFormat(undefined, { ...UTC, year: 'numeric' })
const fullFormat = new Intl.DateTimeFormat(undefined, {
  ...UTC,
  month: 'short',
  day: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
})

function toDate(time: Time): Date | null {
  return typeof time === 'number' ? new Date(time * 1000) : null
}

/** Labels along the bottom axis. */
export function formatTick(time: Time, type: TickMarkType): string {
  const date = toDate(time)
  if (!date) return String(time)
  if (type === TickMarkType.Year) return yearFormat.format(date)
  if (type === TickMarkType.Month || type === TickMarkType.DayOfMonth) {
    return dayFormat.format(date)
  }
  return timeFormat.format(date)
}

/** Label under the crosshair. */
export function formatCrosshair(time: Time): string {
  const date = toDate(time)
  return date ? fullFormat.format(date) : String(time)
}

/**
 * Keep only the last point for each chart time. The chart throws if two points share a time,
 * which bad source data could cause (e.g. two rows for one trading day). Points must already be
 * in time order, as bars are.
 */
export function lastPerTime<T extends { time: UTCTimestamp }>(points: T[]): T[] {
  const out: T[] = []
  for (const point of points) {
    if (out.length > 0 && out[out.length - 1].time === point.time) {
      out[out.length - 1] = point
    } else {
      out.push(point)
    }
  }
  return out
}
