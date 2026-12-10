// Chart time labels in the viewer's local time zone (the chart itself works in UTC seconds).

import { TickMarkType, type Time } from 'lightweight-charts'

const timeFormat = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' })
const dayFormat = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' })
const yearFormat = new Intl.DateTimeFormat(undefined, { year: 'numeric' })
const fullFormat = new Intl.DateTimeFormat(undefined, {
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
